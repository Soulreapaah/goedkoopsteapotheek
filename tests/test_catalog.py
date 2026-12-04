import json

import pytest

from goedkoopsteapotheek import catalog as c
from goedkoopsteapotheek.sources import bolapi
from goedkoopsteapotheek.util import CONFIG, load_json

BRANDS = load_json(CONFIG / "brands.json")["brands"]
INDEX = c.brand_index(BRANDS)


def parse(cat, title, specs=None):
    b, s, e = c.find_brand(title, INDEX)
    assert b, title
    it, why = c.item({"ean": "5400000000001", "title": title}, cat, 0, b, (s, e), specs)
    assert it, why
    return it


@pytest.mark.parametrize("cat, title, name, qty, unit", [
    ("gezicht", "Cetaphil Hydraterende Crème 100g", "Cetaphil Hydraterende Crème 100 g", 100, "g"),
    ("gezicht", "CeraVe Hydraterende Gezichtscrème SPF50 - voor Normale tot Droge Huid - met 3 Essentiële Ceramiden -52ml",
     "CeraVe Hydraterende Gezichtscrème SPF50 voor normale tot droge huid 52 ml", 52, "ml"),
    ("gezicht", "Neutrogena Hydro Boost Oogcrème - Intensief Hydraterend - Voor Zichtbaar Verminderde Donkere Kringen en Wallen - 15 ml",
     "Neutrogena Hydro Boost Oogcrème 15 ml", 15, "ml"),
    ("lichaam", "Neutrogena Hydro Boost Bodylotion Gel - Verfrissende en Ultralichte Body Lotion - Voor de Normale tot Droge Huid - 2 x 250 ml",
     "Neutrogena Hydro Boost Bodylotion Gel voor de normale tot droge huid 2 x 250 ml", 500, "ml"),
    ("gezicht", "La Roche-Posay Cicaplast Balsem B5 SPF50 - Ondersteunt herstel - Vermindert Geïrriteerd Gevoel - Alle huidtypes - 40ml",
     "La Roche-Posay Cicaplast Balsem B5 SPF50 40 ml", 40, "ml"),
    ("gezicht", "CeraVe - Facial Moisturizing Lotion - Gezichtscrème - 52 ml", "CeraVe Facial Moisturizing Lotion Gezichtscrème 52 ml", 52, "ml"),
    ("gezicht", "Remescar Wallen en Donkere Kringen - Oogcreme met anti aging effect voor vrouwen, verwijdert wallen en donkere kringen in slechts 2 minuten, 8 ml voor maar liefst 180 applicaties",
     "Remescar Wallen en Donkere Kringen 8 ml", 8, "ml"),
    ("gezicht", "NIVEA Q10 Anti-Rimpel Collageen Expert Rijke Dag- & Nachtbalsem voor Vrouwen - Collageen Peptide - Ceramide - 50ml",
     "Nivea Q10 Anti-Rimpel Collageen Expert Rijke Dag- & Nachtbalsem voor Vrouwen 50 ml", 50, "ml"),
    ("supplementen", "Davitamon® Junior Gummies 60 Vanaf 3 Jaar Aardbeismaak", "Davitamon Junior Gummies Vanaf 3 Jaar Aardbeismaak 60 gummies", 60, "st"),
    ("supplementen", "Davitamon Foliumzuur met Vitamine D3 - Voor -en tijdens zwangerschap - Bij kinderwens - Voedingssupplement - 2 x 84 stuks",
     "Davitamon Foliumzuur met Vitamine D3 2 x 84 stuks", 168, "st"),
    ("supplementen", "Davitamon® Junior Vitamine D 150 Smelttabletten - Vanaf 3 Jaar Citroensmaak",
     "Davitamon Junior Vitamine D vanaf 3 jaar citroensmaak 150 smelttabletten", 150, "st"),
    ("supplementen", "Lucovitaal Magnesium Citraat 400 mg voor spieren en vermoeidheid - 120 tabletten", "Lucovitaal Magnesium Citraat 400 mg 120 tabletten", 120, "st"),
    ("supplementen", "Solgar Vitamine D3 25 mcg/1000 IE - 100 softgels - ondersteunt het immuunsysteem", "Solgar Vitamine D3 25 mcg/1000 IE 100 softgels", 100, "st"),
    ("supplementen", "Vitals Zink 25 L-OptiZinc 100 capsules", "Vitals Zink 25 L-OptiZinc 100 capsules", 100, "st"),
    ("mond", "Sensodyne Repair & Protect Tandpasta voor gevoelige tanden 75 ml 3 stuks", "Sensodyne Repair & Protect Tandpasta voor gevoelige tanden 3 x 75 ml", 225, "ml"),
    ("mond", "Elmex Anti-Cariës Tandpasta - 2 x 75 ml - beschermt tegen gaatjes", "Elmex Anti-Cariës Tandpasta 2 x 75 ml", 150, "ml"),
    ("baby", "Zwitsal Billendoekjes Sensitive 0% parfum - 12 x 57 stuks - Voordeelverpakking", "Zwitsal Billendoekjes Sensitive 0% parfum 12 x 57 stuks", 684, "st"),
    ("baby", "Pampers Baby-Dry Maat 4 (9-14 kg) 174 luiers Maandbox", "Pampers Baby-Dry Maat 4 Maandbox 174 luiers", 174, "st"),
    # the first real round (4 dec 2026): a first part that only says what it is gets the parts that name it
    ("mond", "Colgate - Tandpasta - Max White - Optic - 75ml", "Colgate Tandpasta Max White Optic 75 ml", 75, "ml"),
    ("lichaam", "Kneipp Relaxing - Badolie - Lavendel - Ontspannende geur - 100 ml", "Kneipp Relaxing Badolie Lavendel 100 ml", 100, "ml"),
    ("lichaam", "Vaseline - Handcreme - Intensive Care - Healthy Hands & Stronger Nails - 6 x 75 ml", "Vaseline Handcreme Intensive Care 6 x 75 ml", 450, "ml"),
    ("ehbo", "Hansaplast Sensitive Pleisters - Wondpleisters - Wondverzorging - Gevoelige huid - 2m x 6cm", "Hansaplast Sensitive Pleisters 2m x 6cm", None, ""),
    ("ehbo", "OMRON X2 Essential-Klinisch gevalideerde bloeddrukmeter bovenarm - Indicator voor hoge bloeddruk", "Omron X2 Essential bloeddrukmeter bovenarm", None, ""),
    ("lichaam", "Scholl - Scholl Voetvijl - Navulling Velvet Smooth - Droge Huid - 2 Stuks", "Scholl Voetvijl navulling velvet smooth 2 stuks", 2, "st"),
    ("gezicht", "La Roche-Posay Toleriane Dermallergo Nachtcrème 40ml voor (zeer) gevoelige huid", "La Roche-Posay Toleriane Dermallergo Nachtcrème gevoelige huid 40 ml", 40, "ml"),
    # more ways to write a content
    ("supplementen", "Vitakruid Biotine - 2500 mcg - 90 vegacapsules", "Vitakruid Biotine 2500 mcg 90 capsules", 90, "st"),
    ("supplementen", "Golden Naturals Microbiotica 30 miljard (60 veganistische maagsapresistente capsules)", "Golden Naturals Microbiotica 30 miljard 60 capsules", 60, "st"),
    ("supplementen", "Nutrisan Cholesteril New Generation Capsules 120VCP", "Nutrisan Cholesteril New Generation Capsules 120 capsules", 120, "st"),
    ("lichaam", "Uriage Pruriced creme 100 Milliliter", "Uriage Pruriced creme 100 ml", 100, "ml"),
    ("baby", "Zwitsal - Baby Bodylotion - 400ml x 6", "Zwitsal Baby Bodylotion 6 x 400 ml", 2400, "ml"),
    ("lichaam", "Nivea Soft Crème 300 ml Duopack", "Nivea Soft Crème 2 x 300 ml", 600, "ml"),
    ("ehbo", "Braun ThermoScan 7+ IRT6525 Oorthermometer met Age Precision", "Braun ThermoScan 7+ IRT6525 Oorthermometer met Age Precision", None, ""),
])
def test_names_and_contents_from_bol_titles(cat, title, name, qty, unit):
    it = parse(cat, title)
    assert (it["name"], it["qty"], it["unit"]) == (name, qty, unit)


def test_no_claim_survives_in_a_name():
    for cat, title in [("supplementen", "Lucovitaal Magnesium helpt bij vermoeidheid en ondersteunt de spieren 60 tabletten"),
                       ("supplementen", "Solgar Vitamine C 1000 mg voor weerstand - 100 tabletten"),
                       ("lichaam", "Eucerin AtopiControl Crème tegen jeuk en eczeem 75 ml"),
                       ("gezicht", "La Roche-Posay Effaclar Gel - Vermindert puistjes - 200 ml")]:
        name = parse(cat, title)["name"].lower()
        assert not any(w in name for w in ("helpt", "ondersteunt", "weerstand", "tegen", "vermindert", "vermoeidheid")), name


def test_claims_found_in_the_first_round_are_cut():
    assert parse("supplementen", "Arkopharma - Olijfboom Bio om een Normale Bloeddruk te Behouden - 45 Capsules 15 Dagen")["name"] == "Arkopharma Olijfboom Bio 45 capsules"
    assert parse("supplementen", "Floradix Salus IJzer-tabletten Bij vermoeidheid Voedingssupplement met ijzer 147 tabletten")["name"] == "Floradix Salus IJzer-tabletten 147 tabletten"
    assert parse("lichaam", "Body Lotion A-Derma Exomega Control Verlichting van jeuk en irritatie (400 ml)")["name"] == "A-Derma Body Lotion Exomega Control 400 ml"


def test_a_pack_a_seller_made_up_and_two_products_in_one_offer_are_left_out():
    for title, why in [("6 x NIVEA - Handcrème - Verzorgend - 100 ml - Bulkverpakking", "seller's pack"),
                       ("2x Bional Zee Magnesium Calcium (40 capsules)", "seller's pack"),
                       ("Scholl Velvet Smooth + 75 ml Scholl Reparatiecrème voor zeer droge voeten", "bundle")]:
        b, s, e = c.find_brand(title, INDEX)
        assert c.item({"ean": "5400000000001", "title": title}, "lichaam", 0, b, (s, e)) == (None, why)
    assert parse("mond", "Elmex Tandpasta - Sensitive Professional - 6 x 75 ml")["qty"] == 450  # a maker's multipack stays
    assert parse("lichaam", "Beschermende crème A-Derma Dermalibour + Barrier (100 ml)")["name"] == "A-Derma Beschermende crème Dermalibour + Barrier 100 ml"


def test_the_words_of_the_title_decide_the_category():
    assert parse("lichaam", "COMPEED Blarenpleisters Small (6st- 6,0 cm x 2,0 cm). Voor kleinere blaren")["cat"] == "ehbo"
    assert parse("lichaam", "La Roche-Posay Toleriane Dermallergo Nachtcrème 40ml")["cat"] == "gezicht"
    assert parse("lichaam", "Cetaphil - Baby - Healthy Skin Lotion 399 ml")["cat"] == "baby"
    assert parse("gezicht", "Dr. Hauschka Douchecreme Citroen & Lemongrass")["cat"] == "lichaam"
    assert parse("lichaam", "Nivea - Handcrème - Q10 - Anti-age - 125ml")["cat"] == "lichaam"
    assert parse("gezicht", "Vichy Mineral 89 Booster 50 ml")["cat"] == "gezicht"


def test_a_dose_is_not_a_content_and_the_specification_is_the_fallback():
    assert c.amount_of("supplementen", "Magnesium 400 mg 25 mcg 1000 IE") == (None, "", "")
    assert c.amount_of("gezicht", "Serum zonder maat", "Inhoud: 30 ml")[:2] == (30, "ml")
    assert c.amount_of("lichaam", "Bodylotion 1 l")[:2] == (1000, "ml")
    assert c.amount_of("supplementen", "Omega 3 Visolie 30 ml 60 capsules")[:2] == (60, "st")  # pieces first for supplements
    assert c.amount_of("ehbo", "Pleisters 1 m x 6 cm")[0] is None


def test_the_brand_must_be_on_the_list():
    assert c.find_brand("Yves Rocher Hydra Plump Crème 75 ml", INDEX)[0] is None
    assert c.find_brand("L La Roche-Posay Anthelios UVMune 400 50ml", INDEX)[0]["name"] == "La Roche-Posay"
    assert c.find_brand("Zonnemelk SPF 50 van Nivea 200ml", INDEX)[0]["name"] == "Nivea"
    assert c.find_brand("Eau Thermale Avene Cicalfate", INDEX)[0]["name"] == "Avène"
    assert c.find_brand("Thermometer voor kinderen van Braun", INDEX)[0] is None  # an everyday word counts at the start only
    assert c.find_brand("Braun ThermoScan 7", INDEX)[0]["name"] == "Braun"
    assert c.find_brand("Vichyssoise soep", INDEX)[0] is None  # whole words only


def test_sun_care_is_its_own_category_and_a_day_cream_with_spf_is_not():
    assert parse("gezicht", "La Roche-Posay Anthelios UVMune 400 - Onzichtbare Zonnebrand Fluide SPF50+ - Gezicht - 50 ml")["cat"] == "zon"
    assert parse("lichaam", "Zonnemelk SPF 50 van Nivea 200ml")["cat"] == "zon"
    assert parse("gezicht", "Eucerin Hyaluron-Filler Dagcrème SPF 30 - Anti-Rimpel - 50 ml")["cat"] == "gezicht"
    assert parse("supplementen", "Vitals Zonnebloem Lecithine 100 capsules")["cat"] == "supplementen"


class FakeBol:
    """Answers the list, search and detail calls from a small made-up bol."""

    def __init__(self, lists, searches=None, details=None):
        self.lists, self.searches, self.details, self.calls, self.seen = lists, searches or {}, details or {}, 0, []

    def get(self, path, **params):
        self.calls += 1
        self.seen.append((path, params))
        if path == "/products/lists/popular":
            return {"results": self.lists.get((params["category-id"], params["country-code"], params["page"]), [])}
        if path == "/products/search":
            return {"results": self.searches.get((params["search-term"], params["category-id"], params["country-code"]), []) if params["page"] == 1 else []}
        return self.details.get(path.rsplit("/", 1)[-1])


CFG = {"catalog": {"countries": ["BE"], "brand_pages": 1, "roots": [{"key": "gezicht", "id": "12493", "name": "Gezicht", "pages": 1},
                                                                      {"key": "supplementen", "id": "12542", "name": "Supplementen", "pages": 1}]}}
SOME = [b for b in BRANDS if b["name"] in ("CeraVe", "Davitamon", "Eucerin")]


def p(ean, title):
    return {"ean": ean, "title": title, "image": {"url": f"https://img.example/{ean}.jpg"}}


def test_build_keeps_listed_brands_and_remembers_what_is_blocked(clean_data):
    bol = FakeBol(
        lists={("12493", "BE", 1): [p("3337875597197", "CeraVe Hydraterende Gezichtscrème - 52 ml"), p("0000000000017", "Yves Rocher Crème 75 ml"),
                                    p("4005800000001", "Eucerin Giftset Hyaluron-Filler")],
               ("12542", "BE", 1): [p("8710537040012", "Davitamon Vitamine D3 Olie 25 ml"), p("8710537040029", "Davitamon Melatonine 0,29 mg 30 tabletten")]},
        searches={("Eucerin", "12493", "BE"): [p("4005800000018", "Eucerin Hyaluron-Filler Dagcrème SPF 30 - 50 ml")],
                  ("CeraVe", "12493", "BE"): [p("3337875597197", "CeraVe Hydraterende Gezichtscrème - 52 ml")]},
        details={"8710537040012": {"specificationGroups": [{"specifications": [{"name": "Merk", "values": ["Davitamon"]}, {"name": "Inhoud", "values": "25 ml"}]}],
                                   "gpc": [{"level": 10000467, "name": "Vitaminen/Mineralen"}]}})
    blocked = {}
    found, rep = c.build(bol, CFG, SOME, blocked)
    assert set(found) == {"3337875597197", "8710537040012", "4005800000018"}
    assert found["3337875597197"]["rank"] == 0 and found["4005800000018"]["rank"] == c.BRAND_RANK  # a popular list ranks before a brand search
    assert found["8710537040012"]["cat"] == "supplementen" and found["8710537040012"]["qty"] == 25
    assert set(blocked) == {"4005800000001", "8710537040029"} and blocked["8710537040029"]["why"] == "grijze zone"
    assert rep["skipped"]["brand not on the list"] == 1 and rep["details_asked"] == 3
    # the brand search stays inside the brand's own categories
    assert not any(pth == "/products/search" and prm["search-term"] == "Davitamon" and prm["category-id"] == "12493" for pth, prm in bol.seen)
    specs = json.loads((clean_data / "cache" / "bol_specs.json").read_text())
    assert specs["8710537040012"]["gpc"] == ["Vitaminen/Mineralen"]


def test_a_product_keeps_its_address_and_blocked_products_leave():
    old = {"1": {"n": "1", "slug": "oude-naam", "rank": 3, "name": "Oud"}, "2": {"n": "2", "slug": "weg", "rank": 5, "name": "Uit de lijsten"}}
    new = {"1": {"n": "1", "slug": "nieuwe-naam", "rank": 0, "name": "Nieuw"}}
    out = c.merge(old, new)
    assert out["1"]["slug"] == "oude-naam" and out["1"]["name"] == "Nieuw" and out["2"]["rank"] >= 100000
    assert c.merge(old, new, reslug=True)["1"]["slug"] == "nieuwe-naam"
    items = {"5": {"n": "5", "ean": "5400000000055", "bol_title": "Eucerin UreaRepair PLUS 10% Urea Bodylotion 400 ml", "cat": "lichaam", "slug": "vast", "rank": 1},
             "6": {"n": "6", "ean": "5400000000062", "bol_title": "Eucerin crème met hydrocortison 30 g", "cat": "lichaam", "slug": "x", "rank": 2},
             "7": {"n": "7", "ean": "5400000000079", "bol_title": "Onbekend Merk Crème 50 ml", "cat": "lichaam", "slug": "y", "rank": 3}}
    blocked = {}
    out, dropped = c.reparse(items, BRANDS, blocked=blocked)
    assert list(out) == ["5"] and out["5"]["slug"] == "vast" and out["5"]["name"] == "Eucerin UreaRepair Plus 10% Urea Bodylotion 400 ml"
    assert dict(dropped) == {"6": "blocked (geneesmiddel)", "7": "brand not on the list"} and "6" in blocked


def test_a_block_ends_when_the_rule_is_gone(clean_data):
    c.save_json(c.BLOCKED, {"1": {"why": "geneesmiddel", "hit": "dafalgan", "by": "bol-title", "title": "Dafalgan 500 mg"},
                            "2": {"why": "x", "hit": "oude regel", "by": "bol-title", "title": "Solgar Jodium 150 mcg"},
                            "3": {"why": "geneesmiddel of zuigelingenvoeding", "hit": "geneesmiddel", "by": "feed-category", "title": "Een crème"}})
    assert set(c.load_blocked()) == {"1", "3"}  # a shop's own category stands; a title is judged by today's rules


def test_the_bol_calls():
    class Rec:
        def __init__(self):
            self.seen = []

        def get(self, path, **params):
            self.seen.append((path, params))
            return {"results": [{"ean": "1"}]}
    r = Rec()
    assert bolapi.search(r, "Eucerin", "12493", "NL", 2) == [{"ean": "1"}]
    path, params = r.seen[0]
    assert path == "/products/search" and params["search-term"] == "Eucerin" and params["category-id"] == "12493" and params["sort"] == "POPULARITY"
    assert params["country-code"] == "NL" and params["page"] == 2 and params["page-size"] == 50


def test_the_config_is_sound():
    cfg = load_json(CONFIG / "site.json")
    keys = {x["key"] for x in cfg["categories"]}
    assert {r["key"] for r in cfg["catalog"]["roots"]} <= keys
    assert all(set(b["cats"]) <= keys for b in BRANDS)
    root_ids = {r["id"] for r in cfg["catalog"]["roots"]}
    assert all(set(b.get("only_roots", [])) <= root_ids for b in BRANDS)
    assert not ({"12559", "12601", "50338"} & root_ids)  # zelfzorg, ontsmettingsmiddelen, CBD: never a source
    for b in BRANDS:  # no brand on the list is one the rules block
        assert c.rules.blocked(b["name"]) is None, b["name"]
