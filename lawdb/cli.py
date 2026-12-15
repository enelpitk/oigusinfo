"""Käsurida: python -m lawdb.cli <käsk>

  apply-schema [--extras]
  list-acts [--filter tekst] [--tab seadused]               kehtivate aktide loend (RT API, vahemälu 7 päeva)
  import-act --group-id 153569 [--history] [--future]       üks akt RT API-st
  import-act --xml fail.xml [--force]                       kohalik fail, ilma võrguta
  import-acts --preset core | --abbr VÕS KarS ... | --title tekst  [--history] [--dry-run]
  search "päring" [--on 2024-03-01]
Andmebaas: --database-url või keskkonnamuutuja DATABASE_URL.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date

import psycopg

from . import db
from .lemmas import Lemmatizer

# Sagedamini kasutatavad seadused (RT lühendite järgi; puuduvad kirjed teatatakse ega katkesta importi)
PRESETS = {
    # tsiviil- ja menetlusõiguse tuum (RT lühendid; kontrolli `import-acts --preset core --dry-run`)
    "core": ["PS", "VÕS", "TsÜS", "AÕS", "ÄS", "PärS", "PKS", "KRS", "KarS", "KrMS", "VTMS", "TsMS", "TMS", "HMS", "HKMS",
             "KS", "AdvS", "NotS", "PankrS", "TLS", "TvLS", "KLS", "TTOS", "TKS", "IKS", "AutÕS", "VõrdKS", "MTÜS",
             "KrtS", "KMS", "TuMS", "MKS", "RVastS", "ATS", "KOKS", "LS"],
}


def import_group(conn, rt, lem, group_id: int, history: bool = False, future: bool = False,
                 force: bool = False) -> list[dict]:
    reds = rt.redactions(group_id)
    wanted = [r for r in reds if r.is_current or (history and not r.is_future) or (future and r.is_future)]
    out = []
    for r in sorted(wanted, key=lambda r: r.valid_from or date.min):
        xml, path = rt.xml(r.global_id)
        res = db.import_xml(conn, xml, lem, xml_path=str(path), force=force)
        print(res, flush=True)
        out.append(res)
    return out


def select_acts(listing: list[dict], abbrs: list[str], titles: list[str]) -> tuple[list[dict], list[str]]:
    """Valib loendist aktid lühendi (täpne, tõstutundetu) või pealkirja osa järgi. Tagastab (valitud, ei leitud)."""
    by_abbr: dict[str, list[dict]] = {}
    for a in listing:
        if a.get("abbreviation"):
            by_abbr.setdefault(a["abbreviation"].lower(), []).append(a)
    chosen: dict[int, dict] = {}
    missing: list[str] = []
    for ab in abbrs:
        hits = by_abbr.get(ab.lower(), [])
        if not hits:
            missing.append(ab)
        for h in hits:
            chosen[h["groupId"]] = h
    for t in titles:
        hits = [a for a in listing if t.lower() in (a["title"] or "").lower()]
        if not hits:
            missing.append(t)
        for h in hits:
            chosen[h["groupId"]] = h
    return list(chosen.values()), missing


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lawdb")
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("apply-schema"); s.add_argument("--extras", action="store_true")
    la = sub.add_parser("list-acts"); la.add_argument("--filter"); la.add_argument("--tab", default="seadused")
    i = sub.add_parser("import-act")
    i.add_argument("--group-id", type=int); i.add_argument("--xml")
    i.add_argument("--history", action="store_true", help="kõik varasemad redaktsioonid")
    i.add_argument("--future", action="store_true", help="ka tulevikus kehtima hakkavad")
    i.add_argument("--force", action="store_true")
    m = sub.add_parser("import-acts")
    m.add_argument("--preset", choices=sorted(PRESETS))
    m.add_argument("--abbr", nargs="*", default=[]); m.add_argument("--title", nargs="*", default=[])
    m.add_argument("--history", action="store_true"); m.add_argument("--future", action="store_true")
    m.add_argument("--force", action="store_true"); m.add_argument("--dry-run", action="store_true")
    m.add_argument("--tab", default="seadused")
    q = sub.add_parser("search"); q.add_argument("query"); q.add_argument("--on")
    a = ap.parse_args(argv)

    if a.cmd == "list-acts":  # andmebaasi pole vaja
        from .rt_client import RTClient
        for x in RTClient().list_acts(a.tab):
            if not a.filter or a.filter.lower() in f"{x['abbreviation']} {x['title']}".lower():
                print(f"{x['abbreviation'] or '-':10} {x['groupId']:>8}  {x['title']}")
        return 0
    if a.cmd == "import-acts" and a.dry_run:
        from .rt_client import RTClient
        abbrs = a.abbr + (PRESETS[a.preset] if a.preset else [])
        chosen, missing = select_acts(RTClient().list_acts(a.tab), abbrs, a.title)
        for x in chosen:
            print(f"{x['abbreviation'] or '-':10} {x['groupId']:>8}  {x['title']}")
        print(f"{len(chosen)} akti; ei leitud: {', '.join(missing) or '-'}")
        return 0

    if not a.database_url:
        ap.error("anna --database-url või DATABASE_URL")
    with psycopg.connect(a.database_url) as conn:
        lem = Lemmatizer()
        if a.cmd == "apply-schema":
            db.apply_schema(conn, a.extras)
        elif a.cmd == "import-act":
            if a.xml:
                with open(a.xml, "rb") as f:
                    print(db.import_xml(conn, f.read(), lem, xml_path=a.xml, force=a.force))
            elif a.group_id:
                from .rt_client import RTClient
                import_group(conn, RTClient(), lem, a.group_id, a.history, a.future, a.force)
            else:
                ap.error("anna --group-id või --xml")
            print("seotud viiteid:", db.resolve_act_hints(conn, lem))
        elif a.cmd == "import-acts":
            from .rt_client import RTClient
            rt = RTClient()
            abbrs = a.abbr + (PRESETS[a.preset] if a.preset else [])
            if not abbrs and not a.title:
                ap.error("anna --preset, --abbr või --title")
            chosen, missing = select_acts(rt.list_acts(a.tab), abbrs, a.title)
            print(f"{len(chosen)} akti; ei leitud: {', '.join(missing) or '-'}", flush=True)
            failed = []
            for n, act in enumerate(chosen, 1):
                print(f"[{n}/{len(chosen)}] {act['abbreviation'] or ''} {act['title']}", flush=True)
                try:
                    import_group(conn, rt, lem, act["groupId"], a.history, a.future, a.force)
                except Exception as e:  # üks vigane akt ei katkesta ülejäänud importi
                    conn.rollback()
                    failed.append((act["title"], repr(e)))
                    print("  VIGA:", e, flush=True)
            print("seotud viiteid:", db.resolve_act_hints(conn, lem))
            if failed:
                print("ebaõnnestus:", *[f"{t}: {e}" for t, e in failed], sep="\n  ")
                return 1
        elif a.cmd == "search":
            on = date.fromisoformat(a.on) if a.on else None
            for row in db.search(conn, lem, a.query, on):
                print(*row, sep=" | ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
