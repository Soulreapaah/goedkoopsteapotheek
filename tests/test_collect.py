import io
import json

from goedkoopsteapotheek import catalog, collect, history
from goedkoopsteapotheek.sources import bolapi, feed
from goedkoopsteapotheek.util import save_json, now_utc

N1, N2, N3 = "3337875597197", "8710537040012", "5410063000011"
CAT = {N1: {"n": N1, "name": "CeraVe Hydraterende Gezichtscrème 52 ml", "rank": 0}, N2: {"n": N2, "name": "Davitamon Vitamine D3 Olie 25 ml", "rank": 1},
       N3: {"n": N3, "name": "Eucerin Bodylotion 400 ml", "rank": 2}}
FEED = ("merchant_name,product_name,search_price,aw_deep_link,ean,in_stock,merchant_category\n"
        f"Farmaline BE,CeraVe Gezichtscrème,14.50,https://www.awin1.com/a?1,{N1},1,Huidverzorging\n"
        f"Farmaline BE,Davitamon D3,8.20,https://www.awin1.com/a?2,{N2},1,Vitamines\n"
        f"Farmaline BE,Eucerin Bodylotion,19.00,https://www.awin1.com/a?3,{N3},1,Geneesmiddelen > Huid\n")


def fake_round(monkeypatch, bol_obs):
    monkeypatch.setenv("AWIN_FEED", "https://productdata.awin.com/datafeed/download/apikey/x/fid/1/")
    monkeypatch.setattr(bolapi, "enabled", lambda: True)
    monkeypatch.setattr(bolapi, "collect", lambda shop, catalog, order, latest, deadline: (bol_obs(order), {"found": 1}))
    # only the Awin feed exists in these tests; a feed link written out in config/shops.json (TradeTracker) gives nothing
    monkeypatch.setattr(feed, "_download", lambda url, timeout: (feed._wanted_rows(io.BytesIO(FEED.encode())), None) if "awin.com" in url
                        else (None, "not in this test"))


def bol_price(n, price, stamp):
    return {"n": n, "shop": "bol", "country": "BE", "price": price, "currency": "EUR", "in_stock": True,
            "url": "https://www.bol.com/be/nl/p/x/1/", "ts": stamp, "extra": {"via": "api"}}


def test_a_round_with_bol_and_a_feed(monkeypatch, clean_data):
    save_json(clean_data / "catalog.json", {"items": {n: CAT[n] for n in (N1, N2)}})
    stamp = now_utc().isoformat(timespec="seconds")

    def bol_obs(order):
        assert order[0] == N1  # popular first
        return [bol_price(N1, 15.99, stamp)]
    fake_round(monkeypatch, bol_obs)
    rep = collect.run(budget_minutes=1)
    latest = json.loads((clean_data / "latest.json").read_text())
    assert latest["offers"][N1]["BE"]["bol"]["price"] == 15.99
    assert latest["offers"][N1]["BE"]["farmaline"]["price"] == 14.5
    assert latest["offers"][N2]["BE"]["farmaline"]["in_stock"] is True
    assert rep["observations"] == 3
    rows = history.load(N1)
    assert {(r["shop"], r["price"]) for r in rows} == {("bol", 15.99), ("farmaline", 14.5)}


def test_a_product_a_shop_files_as_a_medicine_leaves_the_site(monkeypatch, clean_data):
    save_json(clean_data / "catalog.json", {"items": CAT})
    stamp = now_utc().isoformat(timespec="seconds")
    save_json(clean_data / "latest.json", {"offers": {N3: {"BE": {"bol": bol_price(N3, 21.0, stamp)}}}, "checked": {}})
    fake_round(monkeypatch, lambda order: [bol_price(N3, 20.5, stamp), bol_price(N1, 15.99, stamp)])
    rep = collect.run(budget_minutes=1)
    latest = json.loads((clean_data / "latest.json").read_text())
    assert N3 not in latest["offers"] and N1 in latest["offers"]   # also bol's price of the flagged product is gone
    assert rep["blocked_by_feed"] == [N3]
    blocked = catalog.load_blocked()
    assert blocked[N3]["by"] == "feed-category" and blocked[N3]["shop"] == "farmaline"
    # the next round does not even ask for it
    seen = {}
    fake_round(monkeypatch, lambda order: seen.setdefault("order", order) and [])
    collect.run(budget_minutes=1)
    assert N3 not in seen["order"]


def test_a_product_gone_from_a_feed_is_sold_out():
    since = "2026-12-04T10:00:00+00:00"
    old = {"in_stock": True, "ts": "2026-12-03T10:00:00+00:00", "extra": {"via": "feed"}}
    latest = {"offers": {"a": {"BE": {"far": dict(old)}}, "b": {"BE": {"far": {**old, "ts": since}}},
                         "c": {"BE": {"far": {**old, "ts": since}}}}}
    out = collect.mark_gone(latest, {("far", "BE"): 2}, since)
    assert out == {"far BE": 1} and latest["offers"]["a"]["BE"]["far"]["in_stock"] is False
    # a feed that lost more than half of its products was cut short: nothing marked
    latest2 = {"offers": {k: {"BE": {"far": dict(old)}} for k in "abcd"}}
    assert collect.mark_gone(latest2, {("far", "BE"): 1}, since) == {}
