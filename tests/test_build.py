import json
import re
from datetime import date, timedelta

import pytest

from goedkoopsteapotheek import build
from goedkoopsteapotheek.util import load_json, now_utc, save_json, today

BE, NL = "https://goedkoopsteapotheek.be", "https://goedkoopsteapotheek.nl"


@pytest.fixture
def site(clean_data, tmp_path, monkeypatch):
    from tests import make_demo_data
    make_demo_data.main()
    monkeypatch.setenv("CF_LIVE_BASE_URLS", json.dumps({"nl-be": BE, "nl-nl": NL}))
    return clean_data, tmp_path / "dist"


def run(out):
    build.Site(out).build()
    return out


def pages(out):
    return {p.relative_to(out).as_posix(): p.read_text(encoding="utf-8") for p in out.rglob("*.html")}


def product(data, out, n, country="be"):
    item = load_json(data / "catalog.json")["items"][n]
    return (out / country / "product" / f"{item['slug']}-{n}" / "index.html").read_text(encoding="utf-8")


def with_shops(latest, country, at_least=2, shop=None):
    return next(n for n, c in latest["offers"].items() if len(c.get(country, {})) >= at_least and (shop is None or shop in c[country]))


def test_both_country_sites_are_built(site):
    data, out = site
    run(out)
    for c in ("be", "nl"):
        for f in ["index.html", "gezichtsverzorging/index.html", "lichaamsverzorging/index.html", "zonnebrand/index.html",
                  "vitamines-supplementen/index.html", "baby/index.html", "mondverzorging/index.html", "ehbo-hulpmiddelen/index.html",
                  "vitamine-d/index.html", "merken/index.html", "merk/eucerin/index.html", "merk/la-roche-posay/index.html", "deals/index.html",
                  "zoeken/index.html", "mandje/index.html", "mandje.json", "hoe-we-vergelijken/index.html", "privacy/index.html", "juridische-info/index.html", "404.html",
                  "sitemap.xml", "robots.txt", "_headers", "llms.txt", "search-index.json", "static/app.js", "static/base.css",
                  "static/apotheek.css", "favicon.svg", "share.png", "32a4aa4db2e357229313ba54b194d342.txt"]:
            assert (out / c / f).exists(), f"{c}/{f}"
        assert not (out / c / "magnesium").exists()  # a theme needs 3 products: the demo has 2 with magnesium
    sites = json.loads((out / "sites.json").read_text())
    assert [(s["dir"], s["project"], s["base_url"]) for s in sites] == [("be", "goedkoopsteapotheek-be", BE), ("nl", "goedkoopsteapotheek-nl", NL)]
    html = pages(out)
    assert len(html) > 100
    for name, text in html.items():
        assert not re.search(r"LEGO|Clikkaboo|Brickset|Eau de Prix|eaudeprix|damesparfum|herenparfum|nl-be/|nl-nl/", text), name
        assert "Prijsvergelijker, geen apotheek." in text and "geen medisch advies" in text, name  # on every page
        assert "location.replace" not in text and 'http-equiv="refresh"' not in text, name  # nobody is ever sent elsewhere
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
            json.loads(block)
    index = json.loads((out / "be/search-index.json").read_text())
    assert index and all(len(r) == 19 for r in index)
    robots = (out / "be/robots.txt").read_text()
    assert "Disallow: /zoeken/" in robots and f"Sitemap: {BE}/sitemap.xml" in robots
    assert "X-Robots-Tag: noindex" in (out / "be/_headers").read_text()  # the pages.dev address stays out of search engines


def test_every_page_knows_its_twin_on_the_other_domain(site):
    data, out = site
    run(out)
    latest = load_json(data / "latest.json")
    n = next(n for n, c in latest["offers"].items() if len(c.get("BE", {})) >= 2 and len(c.get("NL", {})) >= 2)
    item = load_json(data / "catalog.json")["items"][n]
    path = f"/product/{item['slug']}-{n}/"
    be, nl = product(data, out, n, "be"), product(data, out, n, "nl")
    assert f'<link rel="canonical" href="{BE}{path}">' in be and f'<link rel="canonical" href="{NL}{path}">' in nl
    for page in (be, nl):
        assert f'<link rel="alternate" hreflang="nl-BE" href="{BE}{path}">' in page
        assert f'<link rel="alternate" hreflang="nl-NL" href="{NL}{path}">' in page
        assert f'<link rel="alternate" hreflang="x-default" href="{BE}{path}">' in page
    # the country note and the switch in the header link to this page in the other country; the note starts hidden
    assert re.search(rf'<aside class="land-note" data-tz="Europe/Amsterdam" data-code="nl-nl" hidden>.*?href="{re.escape(NL + path)}"', be, re.S)
    assert re.search(rf'<aside class="land-note" data-tz="Europe/Brussels" data-code="nl-be" hidden>.*?href="{re.escape(BE + path)}"', nl, re.S)
    assert f'<a class="land-b" href="{NL}{path}"' in be
    home = (out / "be/index.html").read_text()
    assert f'<link rel="alternate" hreflang="nl-NL" href="{NL}/">' in home
    assert f"<loc>{BE}{path}</loc>" in (out / "be/sitemap.xml").read_text() and f"<loc>{NL}{path}</loc>" in (out / "nl/sitemap.xml").read_text()
    assert NL not in (out / "be/sitemap.xml").read_text()


def test_one_shop_is_no_comparison(site):
    data, out = site
    latest = load_json(data / "latest.json")
    n = with_shops(latest, "BE")
    first = next(iter(latest["offers"][n]["BE"]))
    latest["offers"][n]["BE"] = {first: latest["offers"][n]["BE"][first]}
    save_json(data / "latest.json", latest)
    run(out)
    page = product(data, out, n)
    assert '<meta name="robots" content="noindex,follow">' in page and 'rel="alternate"' not in page
    item = load_json(data / "catalog.json")["items"][n]
    assert f"/product/{item['slug']}-{n}/" not in (out / "be/sitemap.xml").read_text()
    assert "We vonden dit product nu bij één winkel" in page
    # the Dutch page of the same product does not point to a Belgian page that is kept out of search engines
    if '<meta name="robots"' not in product(data, out, n, "nl"):
        assert '<link rel="alternate" hreflang="nl-BE"' not in product(data, out, n, "nl")


def test_a_page_stays_indexed_for_a_week_after_a_shop_drops_out(site):
    data, out = site
    run(out)  # today the product has enough shops: remembered
    latest = load_json(data / "latest.json")
    n = with_shops(latest, "BE")
    state = load_json(data / "index_state.json")
    assert state["nl-be"][n] == today()
    first = next(iter(latest["offers"][n]["BE"]))
    latest["offers"][n]["BE"] = {first: latest["offers"][n]["BE"][first]}
    save_json(data / "latest.json", latest)
    state["nl-be"][n] = (date.fromisoformat(today()) - timedelta(days=6)).isoformat()
    save_json(data / "index_state.json", state)
    run(out)
    assert '<meta name="robots"' not in product(data, out, n)  # one shop, but two of them 6 days ago: stays
    state["nl-be"][n] = (date.fromisoformat(today()) - timedelta(days=8)).isoformat()
    save_json(data / "index_state.json", state)
    run(out)
    assert '<meta name="robots" content="noindex,follow">' in product(data, out, n)


def test_old_prices_are_not_shown(site):
    data, out = site
    latest = load_json(data / "latest.json")
    n = with_shops(latest, "BE", 3, "bol")
    latest["offers"][n]["BE"]["bol"]["ts"] = (now_utc() - timedelta(hours=40)).isoformat()  # bol: at most 36 hours
    save_json(data / "latest.json", latest)
    run(out)
    page = product(data, out, n)
    assert "Gegevens van bol" not in page and 'data-go="bol|BE"' not in page


def test_prices_cheapest_first_with_unit_price_and_verdict(site):
    data, out = site
    run(out)
    latest = load_json(data / "latest.json")
    n = next(n for n, c in latest["offers"].items() if len(c.get("BE", {})) >= 3 and load_json(data / "catalog.json")["items"][n]["unit"] == "ml")
    page = product(data, out, n)
    rows = re.findall(r'<li class="(offer[^"]*)">.*?<div class="o-final"><strong>€\xa0?\s?([\d.,]+)</strong>', page, re.S)
    assert len(rows) >= 3
    in_stock = [float(x.replace(".", "").replace(",", ".")) for cls, x in rows if "oos" not in cls]
    assert in_stock == sorted(in_stock) and "is-best" in rows[0][0]
    assert [("oos" in cls) for cls, _ in rows] == sorted("oos" in cls for cls, _ in rows)  # sold out goes last
    assert re.search(r"€ [\d.,]+ per 100 ml", page)  # the price per unit, at the top and per shop
    assert "kopen? Vergelijk prijzen vanaf €" in re.search(r"<title>(.*?)</title>", page).group(1)
    assert "Prijsverloop" in page and 'id="chart-json"' in page  # 46 days of demo history
    assert any(w in page for w in ("Laagste prijs ooit", "onder gemiddeld", "Normale prijs", "Boven gemiddeld"))
    assert "geen productbeschrijving" in page


def test_a_partner_link_says_so_at_the_button(site):
    data, out = site
    latest = load_json(data / "latest.json")
    n = with_shops(latest, "BE", 2, "bol")
    latest["offers"][n]["BE"]["bol"]["extra"] = {"via": "api"}  # bol without a site ID: a plain link, no commission
    save_json(data / "latest.json", latest)
    run(out)
    page = product(data, out, n)
    rows = re.findall(r'<li class="offer.*?</li>', page, re.S)
    assert rows
    for row in rows:
        if 'data-go="bol|BE"' in row:
            assert "Partnerlink" not in row and 'rel="nofollow noopener"' in row
        else:
            assert '<span class="o-paid">Partnerlink</span>' in row and 'rel="sponsored nofollow noopener"' in row
    lists = (out / "be/vitamines-supplementen/index.html").read_text() + (out / "be/gezichtsverzorging/index.html").read_text()
    cards = re.findall(r'<article class="pcard.*?</article>', lists, re.S)
    assert cards
    for card in cards:  # on a card too: the note sits under every button that is a partner link
        assert ('rel="sponsored nofollow noopener"' in card) == ("Partnerlink: wij krijgen commissie" in card)
    how = (out / "be/hoe-we-vergelijken/index.html").read_text()
    assert 'id="geld"' in how and 'id="volgorde"' in how and "Geneesmiddelen vergelijken we niet" in how


def test_what_the_rules_block_is_never_built(site):
    data, out = site
    cat = load_json(data / "catalog.json")
    latest = load_json(data / "latest.json")
    a, b = list(cat["items"])[:2]
    cat["items"][a]["name"] = cat["items"][a]["bol_title"] = "Dafalgan Forte 1 g 30 tabletten"
    save_json(data / "catalog.json", cat)
    save_json(data / "blocked.json", {b: {"why": "geneesmiddel of zuigelingenvoeding", "hit": "geneesmiddel", "by": "feed-category", "title": "x"}})
    run(out)
    for n in (a, b):
        assert not list((out / "be/product").glob(f"*-{n}")) and n in latest["offers"]
    everything = "".join(pages(out).values()) + (out / "be/search-index.json").read_text()
    assert "Dafalgan" not in everything and b not in everything


def test_an_empty_start(clean_data, tmp_path):
    out = run(tmp_path / "dist")
    home = (out / "be/index.html").read_text()
    assert "De eerste prijzen komen eraan" in home
    assert "goedkoopsteapotheek-be.pages.dev" in home  # without a live domain: the project's pages.dev address
    assert json.loads((out / "be/search-index.json").read_text()) == []
    sitemap = (out / "nl/sitemap.xml").read_text()
    assert "<loc>https://goedkoopsteapotheek-nl.pages.dev/</loc>" in sitemap and "/product/" not in sitemap and "/merken/" not in sitemap


def test_unit_prices():
    assert build.unit_price({"qty": 40, "unit": "ml"}, 17.5) == {"value": 43.75, "per": "100 ml"}
    assert build.unit_price({"qty": 120, "unit": "st"}, 12.9) == {"value": 0.11, "per": "stuk"}
    assert build.unit_text(build.unit_price({"qty": 684, "unit": "st"}, 12.13)) == "€ 0,018 per stuk"
    assert build.unit_price({"qty": None, "unit": ""}, 49.9) is None and build.unit_price({"qty": 1, "unit": "st"}, 5) is None
    assert build.page_title("Kort", "GoedkoopsteApotheek") == "Kort | GoedkoopsteApotheek"
    assert build.page_title("x" * 60, "GoedkoopsteApotheek") == "x" * 60


def test_addresses_are_unique(site, monkeypatch):
    data, out = site
    from goedkoopsteapotheek import util
    cfg = util.site_config()
    cfg["themes"].append({"slug": "deals", "name": "Fout", "cats": ["gezicht"], "match": "x"})
    monkeypatch.setattr(build, "site_config", lambda: cfg)
    with pytest.raises(SystemExit):
        build.Site(out)
