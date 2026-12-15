"""Käsurida: python -m lawdb.cli <käsk>

  apply-schema [--extras]
  import-act --group-id 153569 [--history] [--future]     (RT API, aeglane, vahemälu data/raw/)
  import-act --xml fail.xml [--force]                      (kohalik fail, ilma võrguta)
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lawdb")
    ap.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("apply-schema"); s.add_argument("--extras", action="store_true")
    i = sub.add_parser("import-act")
    i.add_argument("--group-id", type=int); i.add_argument("--xml")
    i.add_argument("--history", action="store_true", help="kõik varasemad redaktsioonid")
    i.add_argument("--future", action="store_true", help="ka tulevikus kehtima hakkavad")
    i.add_argument("--force", action="store_true")
    q = sub.add_parser("search"); q.add_argument("query"); q.add_argument("--on")
    a = ap.parse_args(argv)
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
                rt = RTClient()
                reds = rt.redactions(a.group_id)
                wanted = [r for r in reds if r.is_current or (a.history and not r.is_future)
                          or (a.future and r.is_future)]
                for r in sorted(wanted, key=lambda r: r.valid_from or date.min):
                    xml, path = rt.xml(r.global_id)
                    print(db.import_xml(conn, xml, lem, xml_path=str(path), force=a.force), flush=True)
            else:
                ap.error("anna --group-id või --xml")
            print("seotud viiteid:", db.resolve_act_hints(conn, lem))
        elif a.cmd == "search":
            on = date.fromisoformat(a.on) if a.on else None
            for row in db.search(conn, lem, a.query, on):
                print(*row, sep=" | ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
