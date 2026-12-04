"""What the site never lists, whatever a shop or a list offers: the legal limits of a price comparer that earns a commission.

- Medicines, with or without prescription. A comparer with partner links is advertising for the public (Directive
  2001/83 art. 86; the Dutch CPG needs prior approval and forbids price offers; Belgium needs a prior notification).
  So no product that is, or may be, a registered medicine: known medicine brands, active substances and wordings.
  Homeopathic remedies are medicines in law as well.
- Infant formula and follow-on milk (Regulation 2016/127 art. 10: no advertising to the public, no price promotions).
- What is in a grey zone or needs claims we will not make: CBD, melatonin, nicotine, disinfectants (biocides or
  medicines), slimming and potency products.
- Gift sets, bundles and advent calendars: not one product that compares.

blocked(title) is asked for every bol title and for every shop's own title of the same EAN (feeds); feed_category_blocked
for the category a shop files the product under. One hit and the product is left out everywhere (data/blocked.json).
Too strict is fine here: a cosmetic we wrongly leave out costs a page, a medicine we wrongly list is an offence.
"""
import re
import unicodedata


def fold(text):
    """Lowercase without accents, so 'Avène' and 'avene' are one spelling."""
    t = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def _rx(words):
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(words) + r")(?![a-z0-9])")


# active substances of medicines sold without prescription in Belgium or the Netherlands (as a word in the title)
SUBSTANCES = [
    "paracetamol", "ibuprofen", "naproxen", "diclofenac", "acetylsalicylzuur", "aspirine?", "carbasalaat",
    "xylometazoline", "oxymetazoline", "tramazoline", "cetirizine", "levocetirizine", "loratadine", "desloratadine",
    "loperamide", "bisacodyl", "macrogol", "lactulose", "omeprazol\\w*", "pantoprazol\\w*", "esomeprazol\\w*", "famotidine",
    "miconazol\\w*", "clotrimazol\\w*", "terbinafine", "ketoconazol\\w*", "aciclovir", "hydrocortison\\w*", "lidoca[iï]ne",
    "dextromethorfan", "noscapine", "broomhexine", "acetylcyste[iï]ne", "carbociste[iï]ne", "guaifenesine", "minoxidil",
    "povidon\\w*[\\s-]?jood", "chloorhexidine", "chlorhexidine", "nicotine", "mebendazol", "domperidon", "simeticon",
    "meclozine", "cinnarizine", "pseudo-?efedrine", "fenylefrine", "code[iï]ne", "benzoylperoxide",
]
# medicine brands (and wordings) of Belgian and Dutch pharmacies and drugstores; a brand with medicines in its range is
# blocked as a whole
MEDICINE_BRANDS = [
    "dafalgan", "panadol", "perdolan", "nurofen", "brufen", "advil", "aleve", "spidifen", "voltaren", "flector", "aspro",
    "excedrin", "sinutab", "algostase", "lemsip", "antigrippine", "finimal", "saridon", "sedergine", "perdofemina",
    "chefarine", "witte kruis", "otrivin", "rhinospray", "nasivin", "vibrocil", "sofrasolone", "bisolvon", "bisoltussin",
    "bronchostop", "toularynx", "lysomucil", "fluimucil", "mucoangin", "strepsils", "strepfen", "orofar", "colludol",
    "neo-?angin", "trachitol", "dobendan", "kaloba", "vicks", "darolan", "natterman", "rhinathiol", "siroxyl", "balsoclase",
    "prospan", "bronchipret", "zyrtec", "reactine", "claritine", "aerius", "allergodil", "livocab", "flixonase", "nasonex",
    "beconase", "rennie", "gaviscon", "maalox", "riopan", "losec", "nexium", "zantac", "imodium", "diacure", "motilium",
    "buscopan", "dulcolax", "microlax", "laxoberon", "movicolon?", "forlax", "duphalac", "importal", "metamucil", "norit",
    "enterol", "ercefuryl", "daktarin", "canesten", "lamisil", "nizoral", "zovirax", "fenistil", "azaron", "iso-?betadine",
    "betadine", "sterilon", "hibiscrub", "hacdil", "bepanthen", "sudocrem", "nicorette", "nicotinell", "niquitin",
    "regaine", "alopexy", "valdispert", "sedistress", "dormeasan", "a\\.?\\s?vogel", "echinaforce", "d-cure", "steovit",
    "pantogar", "corsodyl", "hextril", "duraphat", "perio-?aid", "combudoron", "infludoron", "echinadoron", "rhinodoron",
    "arnica\\s+d\\d+", "oscillococcinum", "boiron", "homeopath\\w*", "hom[eo]opat\\w*", "geneesmiddel\\w*", "medicijn\\w*",
    "pijnstiller\\w*", "hoestdrank", "hoestsiroop", "neusspray\\s+xylo\\w*", "zetpil\\w*", "maagzuurremmer\\w*", "laxeer\\w*",
    "antihistamin\\w*", "kruidengeneesmiddel\\w*",
]
FORMULA = [
    "zuigelingenmelk", "zuigelingenvoeding", "flesvoeding", "opvolgmelk", "groeimelk", "peutermelk", "kunstvoeding",
    "babymelk", "dreumesmelk", "melkpoeder", "standaard\\s?[123]", "nutrilon", "aptamil", "nan\\s?(?:optipro|pro|supreme|expert|sensitive)",
    "hero\\s+baby", "kabrita", "combiotic", "novalac", "similac", "frisolac", "friso", "kendamil", "nutramigen", "neocate",
    "althera", "pepti\\s?(?:junior|syneo)?",
]
GREY = [
    "cbd", "cannabi\\w*", "hennepolie", "hemp\\s?oil", "melatonine?", "nicotinezakjes", "snus", "afslank\\w*", "vetverbrander\\w*",
    "fatburner\\w*", "eetlustremmer\\w*", "libido", "erectie\\w*", "potentie\\w*", "testosteron\\w*", "viagra", "kamagra",
    "ontsmet\\w*", "desinfect\\w*", "handalcohol", "alcohol\\s?70", "dettol",
    # first round of 4 dec 2026: red yeast rice holds a statin (monacolin K), 5-HTP is a medicine in some countries,
    # sprays against foot fungus are biocides, and corn plasters, wart and nail fungus products are self-care medical
    # devices or medicines (to be checked apart, later). A supplement named after a complaint claims to treat it.
    "rode\\s+gist\\w*", "red\\s+yeast\\w*", "monacolin\\w*", "5-?htp", "griffonia", "voetschimmel\\w*", "schimmelnagel\\w*",
    "nagelschimmel\\w*", "kalknagel\\w*", "wrat(?:ten\\w*)?", "eeltpleisters?", "likdoorn\\w*", "angst\\w*",
    "pijnlijke\\s+menstruatie", "menstruatiepijn\\w*",
]
SETS = [
    "gift\\s?sets?", "giftbox", "geschenksets?", "geschenkverpakking", "geschenkdoos", "cadeausets?", "cadeau\\s?box",
    "cadeauverpakking", "coffret", "adventskalender", "advent\\s?calendar", "kerstpakket", "tester", "proefverpakking",
    # several products sold as one: no shop sells the same pack, so there is nothing to compare
    "sets?", "\\w*pakket(?:ten)?", "bundel", "combideal", "combi\\s?pack",
]
RULES = [("geneesmiddel", _rx(SUBSTANCES + MEDICINE_BRANDS)), ("zuigelingenvoeding", _rx(FORMULA)), ("grijze zone", _rx(GREY)),
         ("set", _rx(SETS))]
# the category a shop files a product under (a column of its product feed)
FEED_CATEGORY = re.compile(r"geneesmiddel|medicijn|medicament|medicines?(?![a-z])|medication|arzneimittel|homeopat|homoeopat|"
                           r"zelfzorgmedic|zuigelingen|babymelk|flesvoeding|opvolgmelk|lait\s+infantile")


def blocked(*titles):
    """(kind, the words that hit) for the first title that names something we never list, else None."""
    for title in titles:
        t = fold(title)
        if not t:
            continue
        for kind, rx in RULES:
            m = rx.search(t)
            if m:
                return kind, m.group(0)
    return None


def feed_category_blocked(category):
    """The words of a shop's category that say it is a medicine or infant formula ('Geneesmiddelen > Pijn'), else None."""
    m = FEED_CATEGORY.search(fold(category))
    return m.group(0) if m else None
