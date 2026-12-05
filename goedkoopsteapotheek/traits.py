"""What a product is, read from its own name (and bol's title): skin type, ingredient, sun protection factor, without
perfume. These are the filters of the search page (templates/search.html, static/app.js). Our legal line
(PLAN.md): filters by brand, kind of product, skin type and ingredient, never by complaint or condition, so there is no
"acne", "eczeem" or "atopische huid" here. Only words that stand on the pack count: no guesses.

of(item) -> ["huid-droog", "ing-niacinamide", "spf-50", "parfumvrij", ...]
"""
import re

from .rules import fold

# (tag, label, pattern on the folded name): skin types as the packs name them, Dutch, English and French
SKIN = [
    ("huid-droog", "Droge huid", r"\bdroge?\b(?:\s+(?:tot\s+(?:zeer\s+)?droge|en\s+\w+))?\s+huid|\bdry\s+skin|\bpeau(?:x)?\s+seches?"),
    ("huid-vet", "Vette huid", r"\bvette?\b(?:\s+(?:tot\s+\w+|en\s+\w+))?\s+huid|\boily\s+skin|\bpeau(?:x)?\s+grasses?"),
    ("huid-gemengd", "Gemengde huid", r"\bgemengde?\b(?:\s+(?:tot\s+\w+|en\s+\w+))?\s+huid|\bcombination\s+skin|\bpeau(?:x)?\s+mixtes?"),
    ("huid-gevoelig", "Gevoelige huid", r"\bgevoelige?\b(?:\s+(?:tot\s+\w+|en\s+\w+))?\s+huid|\bsensitive\s+skin|\bpeau(?:x)?\s+sensibles?"),
    ("huid-normaal", "Normale huid", r"\bnormale?\b(?:\s+(?:tot\s+\w+|en\s+\w+))?\s+huid|\bnormal\s+skin|\bpeau(?:x)?\s+normales?"),
    ("huid-rijp", "Rijpe huid", r"\brijpe?\s+huid|\bmature\s+skin|\bpeau(?:x)?\s+matures?"),
]
INGREDIENT = [
    ("ing-niacinamide", "Niacinamide", r"\bniacinamide\b"),
    ("ing-retinol", "Retinol", r"\bretinol\b|\bretinal\b|\bretinoid"),
    ("ing-hyaluron", "Hyaluronzuur", r"\bhyalur\w*"),
    ("ing-vitc", "Vitamine C (in verzorging)", r"\bvitamine?\s+c\b(?!\s*\d)"),
    ("ing-salicyl", "Salicylzuur", r"\bsalicyl\w*|\bbha\b"),
    ("ing-ceramide", "Ceramiden", r"\bceramide\w*"),
    ("ing-panthenol", "Panthenol", r"\b(?:d\s?-?)?panthenol\b"),
    ("ing-aloe", "Aloë vera", r"\baloe\b"),
    ("ing-squalaan", "Squalaan", r"\bsquala(?:an|ne)\b"),
    ("ing-fluoride", "Fluoride", r"\bfluori(?:de|des)?\b(?!\s*-?\s*(?:vrij|free))"),
]
SPF = re.compile(r"\b(?:spf|lsf|ip|fps|factor)\s?(\d{1,2})\b")
NO_FLUORIDE = re.compile(r"fluor\w*vrij|zonder\s+fluor|fluorid\w*\s*-?\s*free|sans\s+fluor")
FRAGRANCE_FREE = re.compile(r"\bparfumvrij|\bzonder\s+parfum|\bongeparfumeerd|\bfragrance\s?-?\s?free|\bparfum\s?-?\s?free|\bsans\s+parfum|\bperfume\s?-?\s?free|(?<![\d,.])0\s?%\s?(?:parfum|perfume|fragrance)")
# where a kind of filter makes sense: skin types and skin ingredients not on toothpaste, fluoride only on teeth
SKIN_CATS = {"gezicht", "lichaam", "zon", "baby"}
SPF_CATS = {"zon", "gezicht", "lichaam", "baby"}
TEETH_CATS = {"mond"}

_SKIN = [(t, l, re.compile(p)) for t, l, p in SKIN]
_ING = [(t, l, re.compile(p)) for t, l, p in INGREDIENT]

# the filters of the search page: (form field, label, [(tag, label)])
FILTERS = [
    ("huid", "Huidtype", [(t, l) for t, l, _ in SKIN]),
    ("ing", "Ingrediënt", [(t, l) for t, l, _ in INGREDIENT]),
    ("spf", "Zonbescherming", [("spf-laag", "SPF 6 tot 25"), ("spf-30", "SPF 30"), ("spf-50", "SPF 50 en 50+")]),
]


def spf_tag(value):
    v = int(value)
    if v >= 50:
        return "spf-50"
    if v >= 30:
        return "spf-30"
    return "spf-laag" if v >= 6 else None


def of(item):
    """The tags of one catalogue item, from its name and bol's title (folded: lower case, no accents)."""
    text = fold(" ".join(x for x in (item.get("name"), item.get("bol_title")) if x))
    cat = item.get("cat") or ""
    tags = []
    if cat in SKIN_CATS:
        tags += [t for t, _, rx in _SKIN if rx.search(text)]
        tags += [t for t, _, rx in _ING if t != "ing-fluoride" and rx.search(text)]
    if cat in TEETH_CATS and not NO_FLUORIDE.search(text):
        tags += [t for t, _, rx in _ING if t == "ing-fluoride" and rx.search(text)]
    if cat in SPF_CATS:
        m = SPF.search(text)
        tag = spf_tag(m.group(1)) if m else None
        if tag:
            tags.append(tag)
    if cat in SKIN_CATS and FRAGRANCE_FREE.search(text):
        tags.append("parfumvrij")
    return tags
