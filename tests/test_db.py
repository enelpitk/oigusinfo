from datetime import date

from lawdb import db
from .conftest import sample


def test_import_history_and_date_lookup(conn, lemmatizer):
    for n in ("175519", "108072025026", "104122026017"):
        r = db.import_xml(conn, sample(n), lemmatizer, today=date(2026, 12, 15))
        assert r["status"] == "imported"
    on = lambda d: conn.execute(  # noqa: E731
        "SELECT global_id FROM act_version WHERE act_id=153569 AND validity @> %s::date", (d,)).fetchone()
    assert on("2002-07-01")[0] == "175519"
    assert on("2003-12-26")[0] == "175519"
    assert on("2025-08-01")[0] == "108072025026"
    assert on("2026-12-20")[0] == "104122026017"
    assert on("2004-01-01") is None  # vahepealseid redaktsioone ei importinud


def test_reimport_is_skipped_and_force_replaces(conn, lemmatizer):
    x = sample("175519")
    assert db.import_xml(conn, x, lemmatizer)["status"] == "imported"
    assert db.import_xml(conn, x, lemmatizer)["status"] == "skipped"
    assert db.import_xml(conn, x, lemmatizer, force=True)["status"] == "imported"
    assert conn.execute("SELECT count(*) FROM act_version").fetchone()[0] == 1


def test_overlap_rejected(conn, lemmatizer):
    import pytest
    x = sample("175519")
    db.import_xml(conn, x, lemmatizer)
    fake = x.replace(b"<globaalID>175519</globaalID>", b"<globaalID>999</globaalID>")
    with pytest.raises(db.VersionOverlap):
        db.import_xml(conn, fake, lemmatizer)


def test_search_by_date_and_lemma(conn, lemmatizer):
    db.import_xml(conn, sample("108072025026"), lemmatizer)
    hits = db.search(conn, lemmatizer, "tarbija lepingust taganemise õigus", date(2025, 8, 1))
    assert hits and all(h[0] == "Võlaõigusseadus" for h in hits)
    assert db.search(conn, lemmatizer, "tarbija lepingust taganemise õigus", date(2026, 12, 20)) == []


def test_references_stored_and_resolvable(conn, lemmatizer):
    db.import_xml(conn, sample("104122026017"), lemmatizer)
    n_same = conn.execute("SELECT count(*) FROM reference WHERE to_act_id=153569 AND resolved").fetchone()[0]
    assert n_same > 600
    row = db.resolve_provision(conn, 153569, "p48_1/l2", date(2026, 12, 20))
    assert row and row[1] == "p48_1/l2"
    # lõiketa punktiviide langeb nummerdamata lõike alla
    assert db.resolve_provision(conn, 153569, "p3/pt1", date(2026, 12, 20))[1] == "p3/l~1/pt1"
