"""Andmebaasi skeem ja redaktsiooni laadija."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import date
from pathlib import Path

import psycopg

from .lemmas import Lemmatizer
from .parser import ParsedAct, parse_act
from .refs import extract_refs

SQL_DIR = Path(__file__).resolve().parent / "sql"  # pakendatud koos paketiga (package-data)


class VersionOverlap(Exception):
    pass


def apply_schema(conn: psycopg.Connection, extras: bool = False) -> None:
    conn.execute((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
    if extras:
        conn.execute((SQL_DIR / "extras.sql").read_text(encoding="utf-8"))
    conn.commit()


def slugify(title: str) -> str:
    t = title.lower().translate(str.maketrans({"õ": "o", "ä": "a", "ö": "o", "ü": "u", "š": "s", "ž": "z"}))
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def import_xml(conn: psycopg.Connection, xml: bytes, lemmatizer: Lemmatizer, xml_path: str | None = None,
               force: bool = False, today: date | None = None) -> dict:
    """Laeb ühe redaktsiooni. Tagastab statistika; olemasolev redaktsioon jäetakse vahele (kui pole force)."""
    pa = parse_act(xml)
    m = pa.meta
    for k in ("global_id", "group_id", "valid_from", "title"):
        if not m.get(k):
            raise ValueError(f"XML-is puudub {k}")
    today = today or date.today()

    row = conn.execute("SELECT id FROM act_version WHERE global_id = %s", (m["global_id"],)).fetchone()
    if row and not force:
        return {"global_id": m["global_id"], "status": "skipped"}
    if row:
        conn.execute("DELETE FROM act_version WHERE id = %s", (row[0],))

    clash = conn.execute(
        "SELECT global_id FROM act_version WHERE act_id = %s AND global_id <> %s "
        "AND validity && daterange(%s, %s, '[]')",
        (m["group_id"], m["global_id"], m["valid_from"], m["valid_to"])).fetchone()
    if clash:
        raise VersionOverlap(f"{m['global_id']} kattub redaktsiooniga {clash[0]}")

    conn.execute(
        "INSERT INTO act (id, title, abbreviation, issuer, doc_type, adopted_on, original_ref, slug) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET "
        "abbreviation = COALESCE(EXCLUDED.abbreviation, act.abbreviation)",
        (m["group_id"], m["title"], m["abbreviation"], m["issuer"], m["doc_type"],
         m["adopted_on"], m["original_ref"], slugify(m["title"])))

    version_id = conn.execute(
        "INSERT INTO act_version (act_id, global_id, title, valid_from, valid_to, published_on, rt_ref, "
        "text_kind, is_future, xml_sha256, xml_path) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
        (m["group_id"], m["global_id"], m["title"], m["valid_from"], m["valid_to"], m["published_on"],
         m["rt_ref"], m["text_kind"], m["valid_from"] > today, hashlib.sha256(xml).hexdigest(), xml_path),
    ).fetchone()[0]

    # akti pealkiri = uusima redaktsiooni oma
    conn.execute(
        "UPDATE act SET title = %s WHERE id = %s AND NOT EXISTS "
        "(SELECT 1 FROM act_version WHERE act_id = %s AND valid_from > %s)",
        (m["title"], m["group_id"], m["group_id"], m["valid_from"]))

    provs = pa.provisions
    ids = [r[0] for r in conn.execute(
        "SELECT nextval('provision_id_seq') FROM generate_series(1, %s)", (len(provs),)).fetchall()]

    with conn.cursor() as cur:
        with cur.copy(
            "COPY provision (id, version_id, parent_id, kind, ord, xml_id, number, superscript, display_no, "
            "title, cite_key, body_text, body_html, body_lemmas, is_repealed) FROM STDIN"
        ) as cp:
            for p in provs:
                lem = lemmatizer.lemmatize(p.body_text) if p.body_text else None
                cp.write_row((ids[p.index], version_id,
                              ids[p.parent_index] if p.parent_index is not None else None,
                              p.kind, p.index, p.xml_id, p.number, p.superscript, p.display_no, p.title,
                              p.cite_key, p.body_text, p.body_html, lem, p.is_repealed))

    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO amendment_note (provision_id, version_id, amending_ref, amending_rt_id, adopted_on, "
            "published_on, in_force_on, note_text) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            [(ids[a.provision_index] if a.provision_index is not None else None, version_id, a.amending_ref,
              a.amending_rt_id, a.adopted_on, a.published_on, a.in_force_on, a.note_text)
             for a in pa.amendments])

    n_refs = 0
    with conn.cursor() as cur:
        rows = []
        for p in provs:
            if not p.body_text:
                continue
            for r in extract_refs(p.body_text, p.paragraph_key):
                rows.append((ids[p.index], r.span_start, r.span_end, r.raw_text,
                             m["group_id"] if r.same_act else None, r.act_hint, r.cite_key, r.kind,
                             "text_parse", r.same_act, r.confidence))
        cur.executemany(
            "INSERT INTO reference (from_provision_id, span_start, span_end, raw_text, to_act_id, to_act_hint, "
            "to_cite_key, to_provision_kind, source, resolved, confidence) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows)
        n_refs = len(rows)
    conn.commit()
    return {"global_id": m["global_id"], "status": "imported", "provisions": len(provs),
            "amendments": len(pa.amendments), "references": n_refs, "version_id": version_id}


def resolve_act_hints(conn: psycopg.Connection, lemmatizer: Lemmatizer) -> int:
    """Seob teistele aktidele viitavad tekstiviited (to_act_hint) baasis olevate aktidega pealkirja lemmade järgi."""
    acts = conn.execute("SELECT id, title FROM act").fetchall()
    by_title = {lemmatizer.lemmatize(t, parts=False): i for i, t in acts}
    done = 0
    hints = conn.execute(
        "SELECT DISTINCT to_act_hint FROM reference WHERE to_act_id IS NULL AND to_act_hint IS NOT NULL"
    ).fetchall()
    for (hint,) in hints:
        words = lemmatizer.lemmatize(hint, parts=False).split()
        act_id = None
        for start in range(len(words)):  # eemalda alustavaid sõnu, kuni pealkiri sobib
            act_id = by_title.get(" ".join(words[start:]))
            if act_id:
                break
        if act_id:
            cur = conn.execute("UPDATE reference SET to_act_id = %s, resolved = true "
                               "WHERE to_act_id IS NULL AND to_act_hint = %s", (act_id, hint))
            done += cur.rowcount
    conn.commit()
    return done


def search(conn: psycopg.Connection, lemmatizer: Lemmatizer, query: str, on: date | None = None,
           limit: int = 20) -> list[tuple]:
    """Otsib kehtivast tekstist kuupäeval `on` (vaikimisi täna). Tagastab (akt, cite_key, pealkiri, väljavõte)."""
    terms = lemmatizer.query_terms(query)
    if not terms:
        return []
    return conn.execute(
        "SELECT a.title, p.cite_key, p.title, left(p.body_text, 200) "
        "FROM provision p JOIN act_version v ON v.id = p.version_id JOIN act a ON a.id = v.act_id "
        "WHERE v.validity @> %s::date AND p.search_tsv @@ plainto_tsquery('simple', %s) "
        "ORDER BY ts_rank(p.search_tsv, plainto_tsquery('simple', %s)) DESC, p.id LIMIT %s",
        (on or date.today(), terms, terms, limit)).fetchall()


def resolve_provision(conn: psycopg.Connection, act_id: int, cite_key: str, on: date) -> tuple | None:
    """Leiab sätte kuupäeval. Lõiketa viide punktile ('p2/pt6') langeb tagasi ainsa nummerdamata lõike alla."""
    q = ("SELECT p.id, p.cite_key, p.body_text FROM provision p JOIN act_version v ON v.id = p.version_id "
         "WHERE v.act_id = %s AND v.validity @> %s::date AND p.cite_key = %s")
    row = conn.execute(q, (act_id, on, cite_key)).fetchone()
    if row is None and "/pt" in cite_key and "/l" not in cite_key:
        par, pt = cite_key.split("/", 1)
        row = conn.execute(q, (act_id, on, f"{par}/l~1/{pt}")).fetchone()
    return row
