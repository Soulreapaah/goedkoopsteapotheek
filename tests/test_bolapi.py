import json
from datetime import timedelta

from goedkoopsteapotheek.sources import bolapi
from goedkoopsteapotheek.util import now_utc

N = "3337875597197"
SHOP = {"id": "bol", "countries": {"BE": {"bol_api": True}, "NL": {"bol_api": True}}}
CAT = {N: {"n": N, "name": "CeraVe Hydraterende Gezichtscrème 52 ml"}}


def offer(**kw):
    return {"condition": "NEW", "price": 14.99, "url": "https://www.bol.com/be/nl/p/cerave/9200000012345678/", "isPreOrder": False, **kw}


def test_observation_new_only_and_partner_link():
    o = bolapi.observation(offer(), N, "CeraVe", "bol", "BE", "123456", "2026-12-04T10:00:00+00:00")
    assert o["n"] == N and o["price"] == 14.99 and o["in_stock"]
    assert o["url"].startswith("https://partner.bol.com/click/click?p=2&t=url&s=123456")
    assert o["extra"]["partner"] is True
    assert bolapi.observation(offer(condition="GOOD"), "1", "x", "bol", "BE", "", "t") is None
    assert bolapi.observation(offer(url="https://evil.example/p/1"), "1", "x", "bol", "BE", "", "t") is None
    assert bolapi.observation(offer(price=None), "1", "x", "bol", "BE", "", "t") is None
    plain = bolapi.observation(offer(isPreOrder=True), "1", "x", "bol", "BE", "", "t")
    assert plain["url"].startswith("https://www.bol.com/") and not plain["in_stock"] and "partner" not in plain["extra"]


class FakeBol:
    def __init__(self, answers):
        self.answers, self.calls = answers, 0

    def get(self, path, **params):
        self.calls += 1
        return self.answers.get(params.get("country-code"))


def test_collect_asks_each_country_and_remembers_misses(clean_data):
    bol = FakeBol({"BE": offer(), "NL": None})
    obs, rep = bolapi.collect(SHOP, CAT, list(CAT), {"offers": {}}, deadline=now_utc().timestamp() + 60, bol=bol, site="42")
    assert [o["country"] for o in obs] == ["BE"] and rep["found"] == 1 and rep["not_sold"] == 1
    misses = json.loads((clean_data / "cache" / "bol_misses.json").read_text())
    assert list(misses) == [f"{N}:NL"]
    # a fresh price is not asked again; the miss waits a week
    latest = {"offers": {N: {"BE": {"bol": {**obs[0], "ts": now_utc().isoformat()}}}}}
    bol2 = FakeBol({"BE": offer(), "NL": offer()})
    obs2, rep2 = bolapi.collect(SHOP, CAT, list(CAT), latest, deadline=now_utc().timestamp() + 60, bol=bol2, site="42")
    assert bol2.calls == 0 and rep2["skipped_fresh"] == 1 and obs2 == []


def test_an_old_price_is_asked_again(clean_data):
    old = (now_utc() - timedelta(hours=bolapi.FRESH_HOURS + 1)).isoformat()
    latest = {"offers": {N: {"BE": {"bol": {"extra": {"via": "api"}, "ts": old}}}}}
    bol = FakeBol({"BE": offer(), "NL": offer()})
    obs, rep = bolapi.collect(SHOP, CAT, list(CAT), latest, deadline=now_utc().timestamp() + 60, bol=bol, site="")
    assert len(obs) == 2 and rep["partner_links"] is False
    assert all(o["url"].startswith("https://www.bol.com/") and "partner" not in o["extra"] for o in obs)  # no site ID: plain links


def test_every_country_site_has_its_own_site_id(clean_data):
    shop = {"id": "bol", "countries": {"BE": {"bol_api": True, "bol_site_id": "111"}, "NL": {"bol_api": True, "bol_site_id": ""}}}
    assert bolapi.site_ids(shop, "") == {"BE": "111", "NL": ""}
    assert bolapi.site_ids(shop, "999") == {"BE": "111", "NL": "999"}  # BOL_SITE_ID fills what the config leaves open
    obs, rep = bolapi.collect(shop, CAT, list(CAT), {"offers": {}}, deadline=now_utc().timestamp() + 60, bol=FakeBol({"BE": offer(), "NL": offer()}), site="")
    by = {o["country"]: o for o in obs}
    assert "s=111" in by["BE"]["url"] and by["BE"]["extra"].get("partner") and by["NL"]["url"].startswith("https://www.bol.com/")
    assert rep["partner_links"] is True


def test_catalog_calls():
    class Rec:
        def __init__(self):
            self.seen = []

        def get(self, path, **params):
            self.seen.append((path, params))
            return {"results": [{"ean": "1"}]}
    r = Rec()
    assert bolapi.popular(r, "12493", "BE", 2) == [{"ean": "1"}]
    path, params = r.seen[0]
    assert path == "/products/lists/popular" and params["category-id"] == "12493" and params["page"] == 2 and params["page-size"] == 50
    bolapi.details(r, N, "NL")
    assert r.seen[1][0] == f"/products/{N}" and r.seen[1][1]["include-specifications"] == "true"


def test_a_refused_key_pair_is_described_without_showing_it():
    class Http:
        def post(self, *a, **kw):
            class R:
                status_code = 401

                def json(self):
                    return {"error": "invalid_client"}
            return R()
    swapped = bolapi.Bol("s3cr3t-Value_that-is-long-and-random-1234567890", "0f8fad5b-d9cb-469f-a165-70867728950e", http=Http())
    try:
        swapped._token()
        raise AssertionError("no error")
    except bolapi.BolError as e:
        text = str(e)
    assert "invalid_client" in text and "swapped?" in text and "does not have the form of a client ID" in text
    assert "s3cr3t" not in text and "0f8fad5b" not in text


def test_one_slow_answer_skips_a_product_and_five_in_a_row_end_the_round(clean_data):
    """4 dec 2026: one answer that never came ended a round after 10 of its 25 minutes."""
    class Slow:
        def __init__(self, slow):
            self.slow, self.calls = set(slow), 0

        def get(self, path, **params):
            self.calls += 1
            if self.calls in self.slow:
                raise bolapi.BolSlow("no answer")
            return offer()
    cat = {f"54000000{i:05d}": {"n": f"54000000{i:05d}", "name": "x"} for i in range(6)}
    shop = {"id": "bol", "countries": {"BE": {"bol_api": True}}}
    obs, rep = bolapi.collect(shop, cat, list(cat), {"offers": {}}, deadline=now_utc().timestamp() + 60, bol=Slow({2}), site="42")
    assert len(obs) == 5 and rep["no_answer"] == 1 and "stopped" not in rep
    obs, rep = bolapi.collect(shop, cat, list(cat), {"offers": {}}, deadline=now_utc().timestamp() + 60, bol=Slow({1, 2, 3, 4, 5}), site="42")
    assert obs == [] and "no answer" in rep["stopped"]

    class Http:  # the client itself: a dropped line twice in a row is one slow answer
        def __init__(self):
            self.n = 0

        def post(self, *a, **k):
            class R:
                status_code = 200

                def json(self):
                    return {"access_token": "t", "expires_in": 299}
            return R()

        def get(self, *a, **k):
            self.n += 1
            raise TimeoutError("read timed out")
    http = Http()
    bol = bolapi.Bol("id", "secret", http=http, pause=0)
    import pytest, time
    time_sleep, time.sleep = time.sleep, lambda s: None
    try:
        with pytest.raises(bolapi.BolSlow):
            bol.get("/products/1/offers/best")
    finally:
        time.sleep = time_sleep
    assert http.n == 2
