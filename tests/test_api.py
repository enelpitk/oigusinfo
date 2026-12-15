from datetime import date

import psycopg
import pytest
from fastapi.testclient import TestClient

from lawdb import db
from lawdb.api import create_app
from .conftest import sample


@pytest.fixture(scope="module")
def client(pg_url, lemmatizer):
    with psycopg.connect(pg_url) as c:
        c.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        db.apply_schema(c)
        for n in ("108072025026", "104122026017"):
            db.import_xml(c, sample(n), lemmatizer, today=date(2026, 12, 15))
    with TestClient(create_app(pg_url, lemmatizer)) as cl:
        yield cl


def test_health_and_acts(client):
    assert client.get("/health").json() == {"ok": True}
    acts = client.get("/acts", params={"q": "VÕS"}).json()
    assert [a["slug"] for a in acts] == ["volaoigusseadus"] and acts[0]["versions_imported"] == 2
    assert client.get("/acts", params={"q": "õigus"}).json()[0]["title"] == "Võlaõigusseadus"
    assert client.get("/acts", params={"q": "olematu"}).json() == []


def test_act_version_by_date(client):
    r = client.get("/acts/volaoigusseadus", params={"on": "2025-08-01"}).json()
    assert r["version"]["global_id"] == "108072025026" and not r["version"]["stale"]
    r = client.get("/acts/volaoigusseadus", params={"on": "2026-12-20"}).json()
    assert r["version"]["global_id"] == "104122026017"
    # pärast viimase imporditud lõppu: vastus on 'stale', mitte vale vaikne
    r = client.get("/acts/volaoigusseadus", params={"on": "2027-06-01"}).json()
    assert r["version"]["global_id"] == "104122026017" and r["version"]["stale"]
    # lünk imporditud redaktsioonide vahel -> 404, mitte vale tekst
    assert client.get("/acts/volaoigusseadus", params={"on": "2025-12-01"}).status_code == 404
    assert client.get("/acts/volaoigusseadus", params={"on": "2001-01-01"}).status_code == 404
    assert client.get("/acts/pole").status_code == 404


def test_versions_and_toc(client):
    v = client.get("/acts/volaoigusseadus/versions").json()
    assert [x["global_id"] for x in v] == ["104122026017", "108072025026"]
    toc = client.get("/acts/volaoigusseadus/toc", params={"on": "2026-12-20"}).json()["items"]
    assert toc[0]["kind"] == "osa" and toc[0]["depth"] == 0
    assert any(i["cite_key"] == "p1" and i["title"] == "Seaduse kohaldamine" and i["depth"] >= 1 for i in toc)
    assert sum(1 for i in toc if i["kind"] == "paragrahv") == 1172


def test_provision_with_children_and_breadcrumbs(client):
    r = client.get("/acts/volaoigusseadus/provisions/p1", params={"on": "2026-12-20"}).json()
    assert r["provision"]["title"] == "Seaduse kohaldamine" and len(r["children"]) == 6
    assert r["breadcrumbs"][0]["kind"] == "osa"
    assert any(a["amending_rt_id"] == "131122013001" for a in r["amendments"])
    sub = client.get("/acts/volaoigusseadus/provisions/p1/l4", params={"on": "2026-12-20"}).json()
    assert sub["provision"]["display_no"] == "(4)" and sub["children"] == []
    assert client.get("/acts/volaoigusseadus/provisions/p99999").status_code == 404


def test_provision_diffs_between_dates(client):
    a = client.get("/acts/volaoigusseadus/provisions/p52", params={"on": "2025-08-01"}).json()
    b = client.get("/acts/volaoigusseadus/provisions/p52", params={"on": "2026-12-20"}).json()
    ta = [c["body_text"] for c in a["children"]]
    tb = [c["body_text"] for c in b["children"]]
    assert a["version"]["global_id"] != b["version"]["global_id"] and ta != tb  # § 52 muutus 2025-07 -> 2026-12


def test_references_outgoing_and_incoming(client):
    r = client.get("/acts/volaoigusseadus/provisions/p49", params={"on": "2026-12-20"}).json()
    out = [x for x in r["references"] if x["text"].startswith("§ 48")]
    assert out and out[0]["target"]["slug"] == "volaoigusseadus"
    p48 = client.get("/acts/volaoigusseadus/provisions/p48", params={"on": "2026-12-20"}).json()
    assert any(x["from_key"].startswith("p49") for x in p48["referenced_by"])
    # viide paragrahvile, mida baasis pole (teine akt) -> target None
    ext = [x for x in client.get("/acts/volaoigusseadus/provisions/p2", params={"on": "2026-12-20"}).json()["references"]
           if x["act_hint"]]
    assert all(x["target"] is None for x in ext)


def test_search_lemmatized_and_dated(client):
    r = client.get("/search", params={"q": "lepingust taganemise õigus tarbija", "on": "2026-12-20"}).json()
    assert r["hits"] and r["hits"][0]["slug"] == "volaoigusseadus"
    assert "taganemine" in r["terms"] and r["hits"][0]["paragraph_title"]
    assert client.get("/search", params={"q": "tarbija", "on": "2025-12-01"}).json()["hits"] == []
    assert client.get("/search", params={"q": "x"}).status_code == 422
    page = client.get("/search", params={"q": "tarbija", "on": "2026-12-20", "limit": 5}).json()
    assert len(page["hits"]) == 5 and page["has_more"]
    page2 = client.get("/search", params={"q": "tarbija", "on": "2026-12-20", "limit": 5, "offset": 5}).json()
    assert {h["cite_key"] for h in page["hits"]}.isdisjoint({h["cite_key"] for h in page2["hits"]})
