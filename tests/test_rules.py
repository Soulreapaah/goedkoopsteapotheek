import pytest

from goedkoopsteapotheek import rules


@pytest.mark.parametrize("title, kind", [
    ("Dafalgan 500 mg 30 tabletten", "geneesmiddel"),
    ("Roter Paracetamol 500 mg 50 tabletten", "geneesmiddel"),
    ("Kruidvat Ibuprofen 400 mg", "geneesmiddel"),
    ("Otrivin Neusspray Menthol", "geneesmiddel"),
    ("Bepanthen Zalf 100 g", "geneesmiddel"),
    ("A.Vogel Echinaforce druppels 100 ml", "geneesmiddel"),
    ("Vichy Dercos shampoo met ketoconazol", "geneesmiddel"),
    ("Boiron Oscillococcinum 30 doses", "geneesmiddel"),
    ("Nutrilon Standaard 1 800 g", "zuigelingenvoeding"),
    ("HiPP Bio Combiotic 2 opvolgmelk", "zuigelingenvoeding"),
    ("Lucovitaal Melatonine 0,1 mg 500 tabletten", "grijze zone"),
    ("Jacob Hooy CBD olie 10 ml", "grijze zone"),
    ("Hansaplast Wondspray ontsmettend 100 ml", "grijze zone"),
    ("Nivea Giftset Creme Care", "set"),
])
def test_what_we_never_list(title, kind):
    hit = rules.blocked(title)
    assert hit and hit[0] == kind, (title, hit)


@pytest.mark.parametrize("title", [
    "La Roche-Posay Effaclar Duo+M 40 ml",
    "CeraVe SA Smoothing Cleanser met salicylzuur 236 ml",
    "Davitamon Vitamine D3 Olie 25 ml",
    "Solgar Jodium 150 mcg 100 tabletten",
    "Bepanthol Bodylotion 400 ml",
    "Avène Cicalfate+ Herstellende Crème 40 ml",
    "Elmex Anti-Cariës Tandpasta 75 ml",
    "Hansaplast Universal Pleisters 40 stuks",
    "Zwitsal Billendoekjes Sensitive 12 x 57 stuks",
    "Braun ThermoScan 7+ Oorthermometer",
])
def test_what_stays(title):
    assert rules.blocked(title) is None


def test_several_titles_and_accents():
    assert rules.blocked("Eucerin Bodylotion", "Dafalgan Forte")[1] == "dafalgan"
    assert rules.blocked("MÉDICIJNDOOS 7 dagen")  # folded: capitals and accents do not hide a word
    assert rules.blocked("", None) is None


def test_a_shop_category_tells_a_medicine():
    assert rules.feed_category_blocked("Geneesmiddelen > Pijn en koorts")
    assert rules.feed_category_blocked("Santé > Médicaments > Rhume")
    assert rules.feed_category_blocked("Baby > Zuigelingenmelk")
    assert rules.feed_category_blocked("Huidverzorging > Gezicht > Dagcrème") is None
    assert rules.feed_category_blocked("") is None


def test_what_the_first_round_showed_is_kept_out():
    for title, kind in [("Pharma Nord Bio-Rode Gist Rijst 60 tabletten", "grijze zone"), ("Lucovitaal 5-HTP 250 mg 120 capsules", "grijze zone"),
                        ("Scholl Voetschimmel Spray Schoenen 250ml", "grijze zone"), ("Scholl Eeltpleisters - 40% Salicylzuur - 4 Stuks", "grijze zone"),
                        ("Arkopharma Arkorelax Slaap & Angst 30 tabletten", "grijze zone"), ("Zwitsal - SET - Zinkzalf + Zachte crème + Bodylotion", "set"),
                        ("Vitis Whitening Tandpasta + Mondwater Pakket", "set")]:
        assert rules.blocked(title)[0] == kind, title
    for title in ["Biodermal Zonnecrème Gezicht - 2 x 50 ml - Voordeelverpakking", "Kneipp Reset Douchegel 200 ml", "Hansaplast Sunset Pleisters"]:
        assert rules.blocked(title) is None, title
