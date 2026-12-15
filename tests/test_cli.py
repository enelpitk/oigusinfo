from datetime import date

from lawdb import db
from lawdb.cli import PRESETS, select_acts
from .conftest import sample

LISTING = [
    {"groupId": 1, "abbreviation": "VÕS", "title": "Võlaõigusseadus"},
    {"groupId": 2, "abbreviation": "KarS", "title": "Karistusseadustik"},
    {"groupId": 3, "abbreviation": None, "title": "Eesti Vabariigi ja Belgia vaheline leping"},
]


def test_select_by_abbreviation_case_insensitive_and_missing():
    chosen, missing = select_acts(LISTING, ["võs", "kars", "XYZ"], [])
    assert {a["groupId"] for a in chosen} == {1, 2} and missing == ["XYZ"]


def test_select_by_title_substring_and_dedupe():
    chosen, missing = select_acts(LISTING, ["VÕS"], ["võlaõigus", "belgia", "puudub"])
    assert sorted(a["groupId"] for a in chosen) == [1, 3] and missing == ["puudub"]


def test_core_preset_has_no_duplicates():
    assert len(PRESETS["core"]) == len(set(PRESETS["core"]))


def test_hints_resolve_to_other_act_in_db(conn, lemmatizer):
    # VÕS viitab "tarbijakaitseseaduse § 2 lõike 1 punktis 8"; lisame sellise akti ja lahendame vihje
    db.import_xml(conn, sample("104122026017"), lemmatizer, today=date(2026, 12, 15))
    unresolved = conn.execute(
        "SELECT count(*) FROM reference WHERE to_act_hint ILIKE 'tarbijakaitseseaduse' AND to_act_id IS NULL").fetchone()[0]
    assert unresolved > 0
    conn.execute("INSERT INTO act (id, title, doc_type, slug) VALUES (999, 'Tarbijakaitseseadus', 'seadus', 'tks')")
    conn.commit()
    assert db.resolve_act_hints(conn, lemmatizer) >= unresolved
    row = conn.execute("SELECT to_act_id, resolved FROM reference WHERE to_act_hint ILIKE 'tarbijakaitseseaduse' LIMIT 1").fetchone()
    assert row == (999, True)
