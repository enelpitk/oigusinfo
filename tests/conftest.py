import tempfile
from pathlib import Path

import pytest

RESEARCH = Path(__file__).resolve().parent.parent / "research"


def sample(name):
    p = RESEARCH / f"vos_{name}.xml"
    if not p.exists():
        pytest.skip(f"puudub {p}")
    return p.read_bytes()


@pytest.fixture(scope="session")
def lemmatizer():
    from lawdb.lemmas import Lemmatizer
    return Lemmatizer()


@pytest.fixture(scope="session")
def pg_url():
    pgserver = pytest.importorskip("pgserver")
    srv = pgserver.get_server(tempfile.mkdtemp(prefix="lawdb_pg"), cleanup_mode="stop")
    return srv.get_uri()


@pytest.fixture()
def conn(pg_url):
    import psycopg
    from lawdb import db
    with psycopg.connect(pg_url, autocommit=False) as c:
        c.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        db.apply_schema(c)
        yield c
