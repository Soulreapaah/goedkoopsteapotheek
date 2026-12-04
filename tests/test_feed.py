import gzip
import io
import json

from goedkoopsteapotheek.sources import feed
from goedkoopsteapotheek import util

A, B = "3337875597197", "8710537040012"
CAT = {A: {"n": A}, B: {"n": B}}
HEAD = "merchant_name,product_name,search_price,aw_deep_link,ean,in_stock,condition,currency,merchant_deep_link,merchant_image_url,merchant_category\n"
ROWS = [
    f"Farmaline BE,CeraVe Hydraterende Gezichtscrème 52ml,14.50,https://www.awin1.com/a?b=1,{A},1,new,EUR,https://www.farmaline.be/p/1,https://img.example/1.jpg,Huidverzorging > Gezicht",
    f"Farmaline BE,CeraVe Hydraterende Gezichtscrème 52ml,13.00,https://www.awin1.com/a?b=2,{A},0,new,EUR,https://www.farmaline.be/p/1b,,Huidverzorging > Gezicht",
    f"Farmaline BE,Davitamon D3 Olie 25ml,8.90,https://www.awin1.com/a?b=3,0{B},1,new,EUR,https://www.farmaline.be/p/2,,Vitamines",
    f"Farmaline NL,CeraVe Hydraterende Gezichtscrème 52ml,13.90,https://www.awin1.com/a?b=4,{A},1,new,EUR,https://www.farmaline.nl/p/1,,Huidverzorging",
    "Farmaline BE,Shampoo,5.00,https://www.awin1.com/a?b=5,8712345678906,1,new,EUR,https://www.farmaline.be/p/9,,Haar",
    f"Viata BE,CeraVe Hydraterende Gezichtscrème 52ml,12.90,https://www.awin1.com/a?b=6,{A},1,new,EUR,https://www.viata.be/p/1,,Gezicht",
    f"Viata BE,CeraVe Hydraterende Gezichtscrème 52ml,9.00,https://www.awin1.com/a?b=7,{A},1,used,EUR,https://www.viata.be/p/1u,,Gezicht",
]


def text(rows=ROWS):
    return HEAD + "\n".join(rows) + "\n"


def test_only_rows_with_our_eans_are_kept():
    feed.want(CAT)
    for raw in (text().encode(), gzip.compress(text().encode())):
        kept = feed._wanted_rows(io.BytesIO(raw))
        assert kept.startswith("merchant_name,")
        assert "Shampoo" not in kept and kept.count("\n") == 1 + 6


def test_parse_cheapest_in_stock_per_product_and_merchant():
    feed.forget()
    feed.want(CAT)
    kept = feed._wanted_rows(io.BytesIO(text().encode()))
    obs, rep = feed.parse(kept, "farmaline", "BE", CAT, merchant=r"^farmaline(?!.*\bnl\b)")
    by = {o["n"]: o for o in obs}
    assert set(by) == {A, B}  # a leading zero in the feed's EAN is fine
    assert by[A]["price"] == 14.5 and by[A]["in_stock"]  # in stock beats a cheaper sold-out row
    assert by[A]["extra"]["imgs"] == ["https://img.example/1.jpg"]
    assert rep["found"] == 2 and "blocked_rows" not in rep and not feed.FLAGGED
    obs_used, _ = feed.parse(kept, "viata", "BE", CAT, merchant="^viata be$")
    assert [o["price"] for o in obs_used] == [12.9]  # the used row never counts


def test_a_row_the_shop_files_as_a_medicine_is_never_an_offer():
    feed.forget()
    feed.want(CAT)
    rows = [f"Farmaline BE,CeraVe Hydraterende Gezichtscrème 52ml,14.50,https://www.awin1.com/a?b=1,{A},1,new,EUR,https://www.farmaline.be/p/1,,Geneesmiddelen > Huid",
            f"Farmaline BE,Dafalgan Forte 1 g 30 tabletten,8.90,https://www.awin1.com/a?b=3,{B},1,new,EUR,https://www.farmaline.be/p/2,,Pijn en koorts"]
    obs, rep = feed.parse(feed._wanted_rows(io.BytesIO(text(rows).encode())), "farmaline", "BE", CAT)
    assert obs == [] and rep["blocked_rows"] == 2
    assert feed.FLAGGED[A]["by"] == "feed-category" and feed.FLAGGED[A]["shop"] == "farmaline"
    assert feed.FLAGGED[B]["by"] == "feed-title" and feed.FLAGGED[B]["hit"] == "dafalgan"
    feed.forget()
    assert not feed.FLAGGED


def test_a_shop_that_calls_our_product_a_set_still_counts():
    feed.forget()
    feed.want(CAT)
    rows = [f"Farmaline BE,CeraVe Hydraterende Gezichtscrème 52ml (set),14.50,https://www.awin1.com/a?b=1,{A},1,new,EUR,https://www.farmaline.be/p/1,,Huid"]
    obs, rep = feed.parse(feed._wanted_rows(io.BytesIO(text(rows).encode())), "farmaline", "BE", CAT)
    assert [o["n"] for o in obs] == [A] and "blocked_rows" not in rep and not feed.FLAGGED


def test_a_department_named_after_medicines_takes_nothing_off_the_site():
    """A shop that files half of our products under 'Geneesmiddelen & gezondheid' names a shelf, not a medicine."""
    eans = [f"54000000{i:05d}" for i in range(40)]
    cat = {e: {"n": e} for e in eans}
    feed.forget()
    feed.want(cat)
    rows = [f"Farmaline BE,Product {i},9.50,https://www.awin1.com/a?b={i},{e},1,new,EUR,https://www.farmaline.be/p/{i},,"
            + ("Geneesmiddelen & gezondheid > Pleisters" if i < 20 else "Huid") for i, e in enumerate(eans)]
    obs, rep = feed.parse(feed._wanted_rows(io.BytesIO(text(rows).encode())), "farmaline", "BE", cat)
    assert len(obs) == 40 and rep["category_flags_ignored"] == 20 and "blocked_rows" not in rep and not feed.FLAGGED
    # a title that names a medicine still takes its product off, whatever the shelf
    rows[30] = f"Farmaline BE,Dafalgan Forte 1 g,9.50,https://www.awin1.com/a?b=30,{eans[30]},1,new,EUR,https://www.farmaline.be/p/30,,Huid"
    feed.forget()
    feed.want(cat)
    obs, rep = feed.parse(feed._wanted_rows(io.BytesIO(text(rows).encode())), "farmaline", "BE", cat)
    assert len(obs) == 39 and rep["blocked_rows"] == 1 and list(feed.FLAGGED) == [eans[30]]
    feed.forget()


def test_a_tradetracker_feed_is_read():
    """De Online Drogist (TradeTracker): semicolons, quoted fields, its own column names, medicines in the same file."""
    feed.forget()
    feed.want(CAT)
    text = ('"product ID";"name";"currency";"price";"description";"productURL";"imageURL";"categories";"EAN";"brand";"stock"\n'
            f'"1";"CeraVe Hydraterende Gezichtscrème 52ml";"EUR";"13.49";"x";"https://tc.tradetracker.net/?c=10063&m=1&a=525969&u=%2Fp1";"https://img.example/1.jpg";"Gezicht";"{A}";"CeraVe";"12"\n'
            f'"2";"Davitamon D3 olie; 25 ml";"EUR";"7.99";"x";"https://tc.tradetracker.net/?c=10063&m=1&a=525969&u=%2Fp2";"https://img.example/2.jpg";"Geneesmiddelen";"{B}";"Davitamon";"3"\n'
            '"3";"Shampoo";"EUR";"2.99";"x";"https://tc.tradetracker.net/?c=10063&m=1&a=525969&u=%2Fp3";"";"Haar";"8712345678906";"X";"1"\n')
    kept = feed._wanted_rows(io.BytesIO(text.encode()))
    obs, rep = feed.parse(kept, "deonlinedrogist", "BE", CAT)
    assert [(o["n"], o["price"], o["in_stock"]) for o in obs] == [(A, 13.49, True)]
    assert obs[0]["url"].startswith("https://tc.tradetracker.net/")
    assert rep["blocked_rows"] == 1 and feed.FLAGGED[B]["by"] == "feed-category"
    feed.forget()


def test_collect_and_adopt_a_new_merchant(monkeypatch, clean_data):
    feed.forget()
    feed.want(CAT)
    monkeypatch.setenv("AWIN_FEED", "https://productdata.awin.com/datafeed/download/apikey/x/fid/1/")
    kept = feed._wanted_rows(io.BytesIO(text().encode()))
    monkeypatch.setattr(feed, "_download", lambda url, timeout: (kept, None))
    shops = util.shops_config()
    farmaline = next(s for s in shops if s["id"] == "farmaline")
    obs, rep = feed.collect(farmaline, "NL", CAT)
    assert [(o["n"], o["price"]) for o in obs] == [(A, 13.9)]
    obs, rep = feed.collect(farmaline, "BE", CAT)
    assert sorted((o["n"], o["price"]) for o in obs) == [(A, 14.5), (B, 8.9)]
    new = feed.adopt(shops)
    assert new == ["Viata"]
    auto = json.loads((clean_data / "auto_shops.json").read_text())["shops"]
    assert auto[0]["id"] == "viata" and list(auto[0]["countries"]) == ["BE"]
    assert "viata" in {s["id"] for s in util.shops_config()}
    assert feed.adopt(util.shops_config()) == []  # once is enough


FEED_LIST = '''Advertiser ID,Advertiser Name,Primary Region,Membership Status,Feed ID,Feed Name,Language,Vertical,Last Imported,URL
110550,Farmaline BE,BE,active,31449,Farmaline BE - NL,nl,ShoppingNL,2026-12-04 06:00:00,x
110551,Farmaline NL,NL,active,31333,Farmaline NL,nl,ShoppingNL,2026-12-04 06:00:00,x
110550,Farmaline BE,BE,active,31450,Farmaline BE - FR,fr,ShoppingNL,2026-12-04 06:00:00,x
27022,Douglas_BE,BE,notjoined,40001,Douglas BE,nl,ShoppingNL,2026-12-04 06:00:00,x
'''


class Got:
    def __init__(self, body, status=200):
        self.status_code, self.content = status, body.encode()


def test_an_awin_link_without_feeds_gets_every_joined_feed(monkeypatch):
    """Create-a-Feed's download page can show a link without feeds. With its columns, the feed list gives the joined
    feeds, in the language of our pages; a link without columns stays as it is."""
    import requests
    head = "https://productdata.awin.com/datafeed/download/apikey/k3y/"
    tail = "columns/aw_deep_link,product_name,search_price,ean,merchant_category/format/csv/delimiter/%2C/compression/gzip/adultcontent/1/"
    monkeypatch.setattr(requests, "get", lambda url, timeout, **kw: Got(FEED_LIST))
    links, info = feed._awin_links(head + tail, 10)
    assert links == [head + "language/nl/fid/31333,31449/" + tail]       # the French feed and Douglas (not joined) stay out
    assert info["joined"] == ["Farmaline BE", "Farmaline NL"] and "k3y" not in str(info)
    links, info = feed._awin_links(head + "language/nl/" + tail, 10)      # a language without feeds: the same
    assert links == [head + "language/nl/fid/31333,31449/" + tail]
    assert feed._awin_links(head, 10) == ([head], None)                    # no columns: as it is
