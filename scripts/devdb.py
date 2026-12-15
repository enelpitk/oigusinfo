"""Kohalik arendusandmebaas ilma Postgresi paigaldamata (pgserver). Andmed: data/pg.
Käivitus:  python scripts/devdb.py   -> trükib DATABASE_URL ja jääb tööle (Ctrl+C lõpetab)."""
import time
from pathlib import Path

import pgserver

srv = pgserver.get_server(Path(__file__).resolve().parent.parent / "data" / "pg", cleanup_mode=None)
print(srv.get_uri(), flush=True)
try:
    while True:
        time.sleep(3600)
except KeyboardInterrupt:
    srv.cleanup()
