from lawdb.refs import extract_refs


def keys(text, par=None):
    return [(r.cite_key, r.same_act, r.kind) for r in extract_refs(text, par)]


def test_full_chain_same_act():
    assert keys("käesoleva seaduse § 42 lõike 3 punktis 14 nimetatud") == [("p42/l3/pt14", True, "alampunkt")]


def test_superscript_paragraph():
    assert keys("vastavalt § 48¹ lõikele 2")[0][0] == "p48_1" or keys("§ 48¹ lõikes 2")[0][0] == "p48_1/l2"


def test_other_act_gets_hint():
    r = extract_refs("Vabariigi Valitsuse seaduse § 107³ lõike 4 alusel")[0]
    assert not r.same_act and r.cite_key == "p107_3/l4" and r.act_hint.endswith("Valitsuse seaduse")


def test_multiple_paragraphs():
    assert [k for k, *_ in keys("§§ 5 ja 6 kohaselt")] == ["p5", "p6"]


def test_relative_reference_needs_context():
    assert keys("lõikes 2 nimetatud") == []
    assert keys("lõikes 2 nimetatud", "p42") == [("p42/l2", True, "loige")]
    assert keys("direktiivi artikli 5 lõikes 2", "p42") == []
