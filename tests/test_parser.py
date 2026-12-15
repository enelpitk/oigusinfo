from datetime import date

from lawdb.parser import parse_act
from .conftest import sample


def test_counts_match_xml_census():
    pa = parse_act(sample("104122026017"))
    kinds = {}
    for p in pa.provisions:
        kinds[p.kind] = kinds.get(p.kind, 0) + 1
    assert kinds["paragrahv"] == 1172 and kinds["loige"] == 3454 and kinds["alampunkt"] == 1285
    assert kinds["osa"] == 11 and kinds["peatykk"] == 53 and kinds["jagu"] == 78 and kinds["jaotis"] == 21
    assert len(pa.amendments) == 1134  # kõik muutmismärked, sh akti tasand


def test_metadata_and_dates():
    m = parse_act(sample("104122026017")).meta
    assert m["group_id"] == 153569 and m["global_id"] == "104122026017"
    assert m["valid_from"] == date(2026, 12, 14) and m["valid_to"] == date(2026, 12, 31)
    assert m["abbreviation"] == "VÕS" and m["original_ref"] == "RT I 2001, 81, 487"
    old = parse_act(sample("175519")).meta  # tz-sufiks "+03:00", kaks metaandmed elementi
    assert old["valid_from"] == date(2002, 7, 1) and old["valid_to"] == date(2003, 12, 26)


def test_cite_keys_unique_and_stable_shape():
    pa = parse_act(sample("104122026017"))
    keys = [p.cite_key for p in pa.provisions]
    assert len(keys) == len(set(keys))
    by = {p.cite_key: p for p in pa.provisions}
    assert by["p1/l4"].display_no == "(4)"
    assert by["osa1/ptk1"].kind == "peatykk"
    assert by["p3/l~1/pt1"].body_text == "lepingust;"  # nummerdamata lõige
    assert "p48_1" in by  # ülaindeksiga paragrahv § 48¹


def test_repealed_paragraph_and_superscript_text():
    pa = parse_act(sample("104122026017"))
    by = {p.cite_key: p for p in pa.provisions}
    assert by["p716"].is_repealed and not by["p1"].is_repealed
    assert any("§ 48¹ lõikes 2" in (p.body_text or "") for p in pa.provisions)
    assert any("<i>lepingu ese</i>" in (p.body_html or "") for p in pa.provisions)


def test_amendment_note_fields():
    pa = parse_act(sample("104122026017"))
    by = {p.index: p for p in pa.provisions}
    a = next(a for a in pa.amendments if a.provision_index is not None and by[a.provision_index].cite_key == "p1/l4")
    assert a.amending_rt_id == "131122013001" and a.in_force_on == date(2014, 6, 13)
    assert a.amending_ref == "RT I, 31.12.2013, 1"


def test_old_redaction_has_fewer_paragraphs():
    assert len([p for p in parse_act(sample("175519")).provisions if p.kind == "paragrahv"]) == 1068


def test_display_numbers_have_no_markup():
    pa = parse_act(sample("104122026017"))
    assert not [p for p in pa.provisions if "<" in (p.display_no or "") or "<" in (p.title or "")]
    by = {p.cite_key: p for p in pa.provisions}
    assert by["p49/l1_1"].display_no == "(1¹)"
