"""FastAPI: seaduste lugemine, otsing ja ristviited.

Käivitus:  uvicorn lawdb.api:app --reload      (DATABASE_URL keskkonnamuutujas)
Dokumentatsioon: /docs
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import date
from typing import Iterator

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .lemmas import Lemmatizer

CONTAINER_KINDS = ("osa", "peatykk", "jagu", "jaotis", "alljaotis")

# Redaktsioon kuupäeval %(on)s: täpne vaste; või viimane imporditud, kui `on` on pärast selle lõppu
# ja uuemat imporditud redaktsiooni pole (siis on vastus "stale").
VERSION_FILTER = """(v.validity @> %(on)s::date OR (v.valid_to < %(on)s::date AND NOT EXISTS
    (SELECT 1 FROM act_version w WHERE w.act_id = v.act_id AND w.valid_from > v.valid_from)))"""


def create_app(database_url: str | None = None, lemmatizer: Lemmatizer | None = None) -> FastAPI:
    url = database_url or os.environ.get("DATABASE_URL")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if not url:
            raise RuntimeError("DATABASE_URL puudub")
        app.state.pool = ConnectionPool(url, min_size=1, max_size=5, kwargs={"row_factory": dict_row}, open=True)
        app.state.lem = lemmatizer or Lemmatizer()
        app.state.lem.lemmatize("soojendus")  # laeb Vabamorfi enne esimest päringut
        yield
        app.state.pool.close()

    app = FastAPI(title="Eesti õigusinfo", version="0.1.0", lifespan=lifespan)
    origins = [o for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",") if o]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET"], allow_headers=["*"])

    def get_conn(request: Request) -> Iterator[psycopg.Connection]:
        with request.app.state.pool.connection() as conn:
            yield conn

    def today() -> date:
        from .rt_client import TALLINN
        from datetime import datetime
        return datetime.now(TALLINN).date()

    def act_row(conn, slug: str) -> dict:
        a = conn.execute("SELECT * FROM act WHERE slug = %s", (slug,)).fetchone()
        if not a:
            raise HTTPException(404, f"akti '{slug}' pole")
        return a

    def pick_version(conn, act_id: int, on: date) -> dict:
        v = conn.execute(
            f"SELECT v.id, v.global_id, v.valid_from, v.valid_to, v.rt_ref, v.is_future, "
            f"NOT (v.validity @> %(on)s::date) AS stale FROM act_version v "
            f"WHERE v.act_id = %(a)s AND {VERSION_FILTER} ORDER BY v.valid_from DESC LIMIT 1",
            {"a": act_id, "on": on}).fetchone()
        if not v:
            raise HTTPException(404, f"kuupäeval {on} pole redaktsiooni imporditud")
        return v

    @app.get("/health")
    def health(conn=Depends(get_conn)):
        conn.execute("SELECT 1")
        return {"ok": True}

    @app.get("/acts")
    def list_acts(q: str | None = None, limit: int = Query(50, ge=1, le=200), conn=Depends(get_conn)):
        """Aktide loend; `q` otsib pealkirjast (sisaldab) või lühendist (täpne)."""
        rows = conn.execute(
            "SELECT a.slug, a.title, a.abbreviation, a.doc_type, a.issuer, "
            "(SELECT count(*) FROM act_version v WHERE v.act_id = a.id) AS versions_imported "
            "FROM act a WHERE %(q)s::text IS NULL OR a.title ILIKE '%%' || %(q)s || '%%' "
            "OR lower(a.abbreviation) = lower(%(q)s) ORDER BY a.title LIMIT %(l)s",
            {"q": q, "l": limit}).fetchall()
        return rows

    @app.get("/acts/{slug}")
    def get_act(slug: str, on: date | None = None, conn=Depends(get_conn)):
        """Akti metaandmed ja redaktsioon kuupäeval `on` (vaikimisi täna)."""
        a = act_row(conn, slug)
        on = on or today()
        v = pick_version(conn, a["id"], on)
        a.pop("id")
        return {**a, "version": v, "on": on}

    @app.get("/acts/{slug}/versions")
    def list_versions(slug: str, conn=Depends(get_conn)):
        a = act_row(conn, slug)
        return conn.execute(
            "SELECT global_id, valid_from, valid_to, rt_ref, published_on, is_future FROM act_version "
            "WHERE act_id = %s ORDER BY valid_from DESC", (a["id"],)).fetchall()

    @app.get("/acts/{slug}/toc")
    def toc(slug: str, on: date | None = None, conn=Depends(get_conn)):
        """Sisukord: osad, peatükid, jaod ja paragrahvid (lamedalt, `depth` annab taseme)."""
        a = act_row(conn, slug)
        on = on or today()
        v = pick_version(conn, a["id"], on)
        rows = conn.execute(
            "SELECT p.id, p.parent_id, p.kind, p.cite_key, p.display_no, p.title, p.is_repealed "
            "FROM provision p WHERE p.version_id = %s AND p.kind = ANY(%s::provision_kind[]) ORDER BY p.ord",
            (v["id"], list(CONTAINER_KINDS) + ["paragrahv"])).fetchall()
        depth: dict[int, int] = {}
        for r in rows:
            r["depth"] = depth.get(r["parent_id"], -1) + 1
            depth[r["id"]] = r["depth"]
            del r["id"], r["parent_id"]
        return {"version": v, "items": rows}

    def resolve_target(conn, cache: dict, to_act_id: int | None, key: str | None, on: date) -> dict | None:
        """Sihtmärk kuupäeval `on`: {slug, cite_key} või None, kui akt/säte pole baasis."""
        if to_act_id is None or key is None:
            return None
        ck = (to_act_id, key)
        if ck not in cache:
            row = conn.execute(
                f"SELECT a.slug, p.cite_key FROM provision p JOIN act_version v ON v.id = p.version_id "
                f"JOIN act a ON a.id = v.act_id WHERE v.act_id = %(a)s AND {VERSION_FILTER} "
                f"AND p.cite_key = ANY(%(keys)s) ORDER BY v.valid_from DESC, array_position(%(keys)s, p.cite_key) "
                f"LIMIT 1",
                {"a": to_act_id, "on": on, "keys": _key_candidates(key)}).fetchone()
            cache[ck] = row
        return cache[ck]

    def _key_candidates(key: str) -> list[str]:
        out = [key]
        if "/pt" in key and "/l" not in key:  # lõiketa punktiviide -> nummerdamata lõige
            par, pt = key.split("/", 1)
            out.append(f"{par}/l~1/{pt}")
        # viide mittenumbritega lõikele ('p5/l1' ja lõige on nummerdamata) jääb leidmata; see on teadlik
        return out

    @app.get("/acts/{slug}/provisions/{cite_key:path}")
    def get_provision(slug: str, cite_key: str, on: date | None = None, conn=Depends(get_conn)):
        """Säte (nt `p42` või `p42/l3`) alluvatega, muutmismärgetega ning väljuvate ja sissetulevate viidetega."""
        a = act_row(conn, slug)
        on = on or today()
        v = pick_version(conn, a["id"], on)
        p = conn.execute("SELECT id, ord FROM provision WHERE version_id = %s AND cite_key = ANY(%s)",
                         (v["id"], _key_candidates(cite_key))).fetchone()
        if not p:
            raise HTTPException(404, f"sätet '{cite_key}' pole selles redaktsioonis")
        nodes = conn.execute(
            "WITH RECURSIVE t AS (SELECT * FROM provision WHERE id = %(id)s UNION ALL "
            "SELECT c.* FROM provision c JOIN t ON c.parent_id = t.id) "
            "SELECT t.id, t.parent_id, t.kind, t.cite_key, t.number, t.superscript, t.display_no, t.title, "
            "t.body_text, t.body_html, t.is_repealed FROM t ORDER BY t.ord", {"id": p["id"]}).fetchall()
        ids = [n["id"] for n in nodes]
        key_of = {n["id"]: n["cite_key"] for n in nodes}
        crumbs = conn.execute(
            "WITH RECURSIVE up AS (SELECT id, parent_id, kind, cite_key, display_no, title, 0 AS d FROM provision "
            "WHERE id = (SELECT parent_id FROM provision WHERE id = %(id)s) UNION ALL "
            "SELECT p.id, p.parent_id, p.kind, p.cite_key, p.display_no, p.title, up.d + 1 FROM provision p "
            "JOIN up ON p.id = up.parent_id) SELECT kind, cite_key, display_no, title FROM up ORDER BY d DESC",
            {"id": p["id"]}).fetchall()
        notes = conn.execute(
            "SELECT provision_id, amending_ref, amending_rt_id, in_force_on, note_text FROM amendment_note "
            "WHERE provision_id = ANY(%s) ORDER BY id", (ids,)).fetchall()
        out_refs = conn.execute(
            "SELECT r.from_provision_id, r.span_start, r.span_end, r.raw_text, r.to_act_id, r.to_act_hint, "
            "r.to_cite_key, r.confidence FROM reference r WHERE r.from_provision_id = ANY(%s) "
            "ORDER BY r.from_provision_id, r.span_start", (ids,)).fetchall()
        cache: dict = {}
        outgoing = []
        for r in out_refs:
            t = resolve_target(conn, cache, r["to_act_id"], r["to_cite_key"], on)
            outgoing.append({"from": key_of[r["from_provision_id"]], "span": [r["span_start"], r["span_end"]],
                             "text": r["raw_text"], "act_hint": r["to_act_hint"], "target_key": r["to_cite_key"],
                             "target": t, "confidence": r["confidence"]})
        incoming = conn.execute(
            f"SELECT a.slug, a.abbreviation, p.cite_key AS from_key, r.raw_text, left(p.body_text, 200) AS excerpt "
            f"FROM reference r JOIN provision p ON p.id = r.from_provision_id "
            f"JOIN act_version v ON v.id = p.version_id JOIN act a ON a.id = v.act_id "
            f"WHERE r.to_act_id = %(a)s AND (r.to_cite_key = ANY(%(keys)s) OR starts_with(r.to_cite_key, %(pref)s)) "
            f"AND {VERSION_FILTER} AND NOT (p.id = ANY(%(ids)s)) ORDER BY a.slug, p.id LIMIT 200",
            {"a": a["id"], "keys": _key_candidates(cite_key), "pref": cite_key + "/", "on": on, "ids": ids}
        ).fetchall()
        return {"act": slug, "version": v, "breadcrumbs": crumbs, "provision": nodes[0], "children": nodes[1:],
                "amendments": notes, "references": outgoing, "referenced_by": incoming}

    @app.get("/search")
    def search(request: Request, q: str = Query(..., min_length=2), on: date | None = None,
               act: str | None = None, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
               conn=Depends(get_conn)):
        """Lemmatiseeritud otsing: päringu sõnad on AND-seoses, vormid ei loe ('tühistamisel' leiab 'tühistab')."""
        terms = request.app.state.lem.query_terms(q)
        if not terms:
            return {"query": q, "terms": terms, "hits": [], "has_more": False}
        on = on or today()
        rows = conn.execute(
            f"SELECT a.slug, a.title AS act_title, a.abbreviation, p.kind, p.cite_key, p.display_no, "
            f"pp.title AS paragraph_title, pp.display_no AS paragraph_no, left(p.body_text, 240) AS excerpt, "
            f"ts_rank(p.search_tsv, query) AS rank, NOT (v.validity @> %(on)s::date) AS stale "
            f"FROM provision p JOIN act_version v ON v.id = p.version_id JOIN act a ON a.id = v.act_id "
            f"LEFT JOIN provision pp ON pp.version_id = p.version_id AND pp.cite_key = split_part(p.cite_key, '/', 1) "
            f"AND pp.kind = 'paragrahv', plainto_tsquery('simple', %(t)s) query "
            f"WHERE p.search_tsv @@ query AND {VERSION_FILTER} AND (%(act)s::text IS NULL OR a.slug = %(act)s) "
            f"ORDER BY rank DESC, p.id LIMIT %(l)s OFFSET %(o)s",
            {"t": terms, "on": on, "act": act, "l": limit + 1, "o": offset}).fetchall()
        return {"query": q, "terms": terms, "on": on, "hits": rows[:limit], "has_more": len(rows) > limit}

    return app


app = create_app()  # DATABASE_URL loetakse käivitamisel (lifespan)
