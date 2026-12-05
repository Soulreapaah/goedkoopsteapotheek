"""Ratings, other sizes, the shipping hint, the basket and the filters (5 dec 2026)."""
import json
from datetime import date, timedelta

from goedkoopsteapotheek import ratings, traits
from goedkoopsteapotheek.sources import bolapi, feed
from goedkoopsteapotheek.util import load_json, save_json, today
from tests.make_demo_data import ean13
from tests.test_build import product, run, site, with_shops  # noqa: F401  (site is a fixture)


class FakeBol:
    def __init__(self, answers):
        self.answers, self.asked = answers, []

    def get(self, path, **params):
        self.asked.append(path)
        return self.answers.get(path)


# ---------- the filters: only what stands on the pack ----------
def test_traits_come_from_the_name_only():
    of = lambda name, cat: set(traits.of({"name": name, "cat": cat}))
    assert "spf-50" in of("La Roche-Posay Anthelios UVMune 400 onzichtbare fluide SPF50+ 50 ml", "zon")
    assert "spf-30" in of("Eucerin Hyaluron-Filler Dagcrème SPF 30 50 ml", "gezicht")
    assert {"huid-gevoelig"} <= of("Bioderma Sensibio H2O Micellair Water voor de gevoelige huid 500 ml", "gezicht")
    assert "ing-hyaluron" in of("Vichy Minéral 89 Hyaluronzuur Booster Serum 50 ml", "gezicht")
    assert "parfumvrij" in of("Zwitsal Billendoekjes Sensitive 0% parfum 12 x 57 stuks", "baby")
    assert "parfumvrij" not in of("Zwitsal Billendoekjes 10% parfum", "baby")
    assert "ing-fluoride" in of("Elmex Anti-Cariës Tandpasta met fluoride 75 ml", "mond")
    assert "ing-fluoride" not in of("Sensodyne Tandpasta Fluoridevrij 75 ml", "mond")
    assert of("Davitamon Vitamine C 500 mg 60 tabletten", "supplementen") == set()  # no skin filters on supplements


def test_the_filters_never_name_a_complaint():
    labels = [label for _, _, options in traits.FILTERS for _, label in options]
    for word in ("acne", "eczeem", "psoriasis", "atopisch", "rosacea", "allergie"):
        assert not any(word in label.lower() for label in labels)


# ---------- ratings ----------
def test_bol_ratings_are_counted_per_star():
    bol = FakeBol({"/products/8712345678906/ratings": {"averageRating": 4.36, "ratings": [{"rating": 5, "count": 10}, {"rating": 4, "count": 3}]},
                   "/products/8712345678913/ratings": {"averageRating": 0, "ratings": []}})
    assert bolapi.rating(bol, "8712345678906") == {"avg": 4.36, "n": 13}
    assert bolapi.rating(bol, "8712345678913") == {"avg": None, "n": 0}
    assert bolapi.rating(bol, "8712345678920") is None


def test_a_feed_rating_needs_a_count_and_is_brought_to_five():
    assert feed.rating({"average_rating": "4,5", "number_of_reviews": "12"}) == [4.5, 12]
    assert feed.rating({"rating": "9", "review_count": "3"}) == [4.5, 3]
    assert feed.rating({"rating": "90", "review_count": "3"}) == [4.5, 3]
    assert feed.rating({"average_rating": "4.5"}) is None
    assert feed.rating({"average_rating": "0", "number_of_reviews": "4"}) is None


def test_the_ratings_round_asks_what_is_due_first(clean_data):
    a, b, c = ean13(1), ean13(2), ean13(3)
    day = today()
    old = (date.fromisoformat(day) - timedelta(days=20)).isoformat()
    recent = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    save_json(clean_data / "catalog.json", {"items": {a: {"n": a, "rank": 3}, b: {"n": b, "rank": 1}, c: {"n": c, "rank": 2}}})
    save_json(clean_data / "latest.json", {"offers": {a: {"BE": {"bol": {"in_stock": True}}}}})
    save_json(clean_data / "ratings.json", {"bol": {b: [4.0, 7, old], c: [3.0, 9, recent]}})
    bol = FakeBol({f"/products/{a}/ratings": {"averageRating": 4.5, "ratings": [{"rating": 5, "count": 20}]},
                   f"/products/{b}/ratings": {"averageRating": 0, "ratings": []}})
    rep = ratings.run(budget_minutes=1, bol=bol)
    assert bol.asked == [f"/products/{a}/ratings", f"/products/{b}/ratings"]  # for sale first; the recent answer is not asked again
    got = load_json(clean_data / "ratings.json")["bol"]
    assert got[a] == [4.5, 20, day] and got[b] == [None, 0, day] and got[c] == [3.0, 9, recent]
    assert rep["with_ratings"] == 2


def test_ratings_on_the_product_page_with_their_sources(site):
    data, out = site
    latest = load_json(data / "latest.json")
    n = with_shops(latest, "BE", 2, shop="farmaline")
    few = next(x for x in latest["offers"] if x != n)
    latest["offers"][n]["BE"]["farmaline"]["extra"]["rating"] = [4.0, 40]
    save_json(data / "latest.json", latest)
    save_json(data / "ratings.json", {"bol": {n: [5.0, 10, today()], few: [5.0, 3, today()]}})
    run(out)
    page = product(data, out, n)
    assert 'class="sp-rate"' in page and "4,2" in page and "50 beoordelingen" in page  # (4 x 40 + 5 x 10) / 50
    assert "Farmaline (40)" in page and "bol (10)" in page
    assert "kunnen niet nagaan" in page  # where they come from, and that we do not check them
    assert "aggregateRating" not in page  # never as structured data: they are not our own reviews
    assert 'class="sp-rate"' not in product(data, out, few)  # 3 ratings say too little
    row = next(r for r in json.loads((out / "be" / "search-index.json").read_text()) if r[0] == n)
    assert row[18] == [4.2, 50]


# ---------- other sizes ----------
def test_other_sizes_link_to_each_other(site):
    data, out = site
    cat, latest = load_json(data / "catalog.json"), load_json(data / "latest.json")
    big = next(n for n, s in cat["items"].items() if s["size"] == "473 ml" and "Lotion" in s["name"])
    small = ean13(900)
    s = dict(cat["items"][big], n=small, ean=small, size="236 ml", qty=236, name=cat["items"][big]["name"].replace("473 ml", "236 ml"))
    s["slug"] = s["slug"].replace("473", "236")
    cat["items"][small] = s
    latest["offers"][small] = json.loads(json.dumps(latest["offers"][big]).replace(big, small))
    for shops in latest["offers"][small].values():
        for o in shops.values():
            o["price"] = round(o["price"] * 0.6, 2)  # the small one costs more per ml
    save_json(data / "catalog.json", cat)
    save_json(data / "latest.json", latest)
    run(out)
    page_big, page_small = product(data, out, big), product(data, out, small)
    for page in (page_big, page_small):
        assert 'class="sizes"' in page and "236 ml" in page and "473 ml" in page
    assert f'href="/product/{s["slug"]}-{small}/"' in page_big
    assert 'aria-current="page"><b>473 ml' in page_big
    assert "voordeligst per" in page_big


# ---------- shipping: the free threshold ----------
def test_the_free_shipping_threshold_is_shown(site):
    data, out = site
    latest = load_json(data / "latest.json")
    n = next(n for n, c in latest["offers"].items() if "deonlinedrogist" in c.get("NL", {}) and c["NL"]["deonlinedrogist"]["price"] < 25
             and c["NL"]["deonlinedrogist"]["in_stock"])
    run(out)
    assert "(gratis vanaf € 25)" in product(data, out, n, "nl")


# ---------- the basket ----------
def test_the_basket_has_its_prices_and_stays_out_of_search(site):
    data, out = site
    run(out)
    basket = json.loads((out / "be" / "mandje.json").read_text())
    assert basket["shops"]["bol"][0] == "bol" and basket["shops"]["bol"][1] is None and basket["shops"]["bol"][2] == 25
    assert all(isinstance(p, float) for rows in basket["items"].values() for _, p in rows)
    nl = json.loads((out / "nl" / "mandje.json").read_text())
    assert nl["shops"]["deonlinedrogist"][1:] == [3.95, 25.0]
    page = (out / "be" / "mandje" / "index.html").read_text()
    assert 'id="basket"' in page and 'content="noindex,follow"' in page
    assert "Disallow: /mandje/" in (out / "be" / "robots.txt").read_text()
    latest = load_json(data / "latest.json")
    n = with_shops(latest, "BE", 2)
    page = product(data, out, n)
    item = json.loads(page.split('<script type="application/json" id="basket-item">')[1].split("</script>")[0])
    assert item["n"] == n and item["offers"] and all(len(x) == 2 for x in item["offers"].values())


def test_the_camera_may_only_be_used_by_the_site_itself(site):
    data, out = site
    run(out)
    headers = (out / "be" / "_headers").read_text()
    assert "camera=(self)" in headers and "microphone=()" in headers
    assert (out / "be" / "static" / "vendor" / "zxing-0.21.3.min.js").exists()


def test_ratings_bol_shares_over_other_products_are_not_shown(site):
    data, out = site
    cat, latest = load_json(data / "catalog.json"), load_json(data / "latest.json")
    by_name = {s["name"]: n for n, s in cat["items"].items()}
    thermo = by_name["Braun ThermoScan 7+ Oorthermometer"]
    blood = by_name["Omron M3 Comfort Bloeddrukmeter"]
    # another Braun with the same numbers: bol's family of products, not this thermometer
    other = ean13(901)
    cat["items"][other] = dict(cat["items"][thermo], n=other, ean=other, name="Braun Age Precision Oorthermometer", slug="braun-age-precision")
    latest["offers"][other] = json.loads(json.dumps(latest["offers"][thermo]).replace(thermo, other))
    # the same CeraVe in another size: the numbers are shared, and that is said
    big = by_name["CeraVe Hydraterende Lotion voor droge tot zeer droge huid 473 ml"]
    small = ean13(902)
    cat["items"][small] = dict(cat["items"][big], n=small, ean=small, size="236 ml", qty=236,
                               name="CeraVe Hydraterende Lotion voor droge tot zeer droge huid 236 ml", slug="cerave-lotion-236")
    latest["offers"][small] = json.loads(json.dumps(latest["offers"][big]).replace(big, small))
    save_json(data / "catalog.json", cat)
    save_json(data / "latest.json", latest)
    day = today()
    save_json(data / "ratings.json", {"bol": {thermo: [4.3, 1668, day], other: [4.3, 1668, day], big: [4.6, 139, day], small: [4.6, 139, day],
                                              blood: [4.1, 60, day]}})
    run(out)
    assert 'class="sp-rate"' not in product(data, out, thermo)
    page = product(data, out, big)
    assert 'class="sp-rate"' in page and "bij bol (alle uitvoeringen samen)" in page
    assert 'class="sp-rate"' in product(data, out, blood)
