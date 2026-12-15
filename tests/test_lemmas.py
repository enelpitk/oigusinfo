def test_inflected_forms_share_lemma(lemmatizer):
    a = lemmatizer.lemmatize("lepingu tühistamisel").split()
    b = lemmatizer.query_terms("leping tühistamine").split()
    assert a[:2] == b[:2] == ["leping", "tühistamine"]


def test_compound_parts_indexed_but_not_in_query(lemmatizer):
    assert "seadus" in lemmatizer.lemmatize("võlaõigusseaduse").split()
    assert lemmatizer.query_terms("võlaõigusseaduse").split() == ["võlaõigusseadus"]
