"""Catalogue: the parapharmacy products we compare, keyed by EAN, from bol's lists.

python -m goedkoopsteapotheek.catalog [--if-older-than 7] [--reslug]

Two sources, both from bol's Marketing Catalog API (goedkoopsteapotheek/sources/bolapi.py):
- per category of config/site.json "catalog.roots" and per country: bol's most popular products, page by page;
- per brand of config/brands.json: bol's search results for the brand within the categories of that brand.
Only products of a brand on that list are kept: the brands Belgian and Dutch online pharmacies and drugstores sell.
Never kept: what goedkoopsteapotheek/rules.py blocks (medicines, infant formula, grey-zone products, gift sets). A
blocked EAN is remembered in data/blocked.json, so it stays out when a shop's feed offers it too.

A new EAN is asked once more for its specifications (brand, content); those answers are cached, so a weekly refresh
costs the list pages and the new products only.

What a product is called here comes from bol's title, cleaned: the brand as we write it, the product's own name, the
variant (skin type, flavour, SPF, age) and the content. Sellers' sales talk and health claims in a title are dropped:
we show what the product is, never what it is said to do (Regulation 1924/2006, Belgian KB 17/4/1980).
A product keeps its slug (its address) for good; it stays in the catalogue when it drops out of bol's lists.
"""
import argparse
import re
from datetime import datetime, timezone

from . import rules
from .sources import bolapi
from .util import CACHE, CONFIG, DATA, load_json, log, save_json, setup_logging, site_config, slugify

CATALOG = DATA / "catalog.json"
SPECS = CACHE / "bol_specs.json"  # EAN -> {"brand", "content", "gpc", "img"} from /products/{ean}
BLOCKED = DATA / "blocked.json"  # EAN -> {"why", "hit", "by", "title", "since"}: never listed (rules.py)

# Version of the title rules below. A higher number re-reads every stored product once (names, sizes and categories can
# change then); a product keeps its slug, so its address stays the same.
PARSER = 2  # 4 dec 2026, after the first real round: fuller names, more units, claims, categories by their words, no bundles
BRAND_RANK = 1000  # a product found by brand search only ranks after every product of a popular list

# ---------- content: how much is in the pack ----------
_VOL = {"ml": 1, "milliliter": 1, "cl": 10, "l": 1000, "lt": 1000, "liter": 1000}
_WGT = {"g": 1, "gr": 1, "gram": 1, "kg": 1000}
_CNT = ("stuks", "stuk", "st", "tabletten", "tablet", "tabl", "tabs", "tab", "capsules", "capsule", "caps", "softgels", "gummies",
        "kauwtabletten", "smelttabletten", "smelttabletjes", "zuigtabletten", "bruistabletten", "dragees", "pillen", "sachets",
        "zakjes", "sticks", "ampullen", "doekjes", "pleisters", "strips", "ragers", "luiers", "vcaps", "vegicaps", "licaps",
        "parels", "kauwgoms", "tandenstokers", "kompressen", "applicaties", "vegacaps", "vegacapsules", "vegicapsules", "vcp",
        "softgel", "pcs", "kauwtabs", "zuigtabs")
# '60 vegetarische capsules', '180 veganistische maagsapresistente capsules': words between the number and the unit
_ADJ = r"(?:(?:vegetarische|veganistische|vegan|plantaardige|maagsapresistente)\s+){0,2}"
_UNIT = "|".join(sorted(list(_VOL) + list(_WGT) + list(_CNT), key=len, reverse=True))
_NUM = r"(\d{1,4}(?:[.,]\d{1,2})?)"
MULTI = re.compile(rf"(?<![\w.,])(\d{{1,2}})\s*[x×]\s*{_NUM}\s*{_ADJ}({_UNIT})(?!\w|-\w)", re.I)
SINGLE = re.compile(rf"(?<![\w.,/+-]){_NUM}\s*{_ADJ}({_UNIT})(?!\w|-\w)", re.I)
MULTI_AFTER = re.compile(rf"(?<![\w.,/+-]){_NUM}\s*({_UNIT})\s*[x×]\s*(\d{{1,2}})(?![\w.,]|\s*(?:{_UNIT})\b)", re.I)
REVERSED = re.compile(rf"(?<![\w.,])(gummies|tabletten|capsules|smelttabletten|kauwtabletten|softgels|zuigtabletten|bruistabletten|dragees|tabl|caps)\.?\s+(\d{{2,4}})(?![\w.,%]|\s*(?:mg|mcg|µg|ie|iu|ml|g|jaar|maand))", re.I)
PACK = re.compile(r"(?<![\w.,])(\d{1,2})\s*(?:stuks?|x|-?pack|verpakkingen|flacons?|tubes?|flessen)(?![\w-])|(?<![\w.,])(?:duo|trio)(?:\s*-?\s*pack|verpakking)?(?![\w-])", re.I)
SIZE_WORDS = re.compile(rf"(?<![\w.,])(?:\d{{1,2}}\s*[x×]\s*)?\d{{1,4}}(?:[.,]\d{{1,2}})?\s*{_ADJ}(?:{_UNIT})(?!\w|-\w)", re.I)


def _clean(text):
    t = re.sub(r"[®™©]", "", str(text or "")).replace("’", "'").replace("`", "'")
    t = re.sub(r"(?<=\s)[-–—](?=\d)", "- ", t)  # 'Ceramiden -52ml': the hyphen is a separator, not a minus
    return re.sub(r"\s+", " ", t).strip()


def _num(s):
    v = float(s.replace(",", "."))
    return int(v) if v.is_integer() else v


def _kind(unit):
    u = unit.lower()
    return "ml" if u in _VOL else "g" if u in _WGT else "st"


def _text(count, value, unit):
    u = unit.lower()
    u = {"st": "stuks", "stuk": "stuks", "pcs": "stuks", "gr": "g", "gram": "g", "liter": "l", "lt": "l", "milliliter": "ml",
         "tabl": "tabletten", "tab": "tabletten", "tabs": "tabletten", "tablet": "tabletten", "capsule": "capsules", "caps": "capsules",
         "vegacaps": "capsules", "vegacapsules": "capsules", "vegicapsules": "capsules", "vegicaps": "capsules", "vcaps": "capsules",
         "vcp": "capsules", "softgel": "softgels", "kauwtabs": "kauwtabletten", "zuigtabs": "zuigtabletten"}.get(u, u)
    v = f"{value:g}".replace(".", ",")
    return f"{count} x {v} {u}" if count > 1 else f"{v} {u}"


def amount_of(cat, *texts):
    """(quantity, unit, text) of a pack: unit 'ml', 'g' or 'st' (pieces), the quantity summed over a multipack, and the
    text as the site writes it ('2 x 200 ml', '120 tabletten'). (None, '', '') when no text names a content.
    A dose ('400 mg', '25 mcg', '1000 IE') is not a content. For supplements the number of pieces comes first, for
    everything else the volume or the weight."""
    for raw in texts:
        t = _clean(raw)
        if not t:
            continue
        m, after = MULTI.search(t), MULTI_AFTER.search(t)
        if not m and after and 1 < int(after.group(3)) <= 12:
            m = re.match(r"(.+)\|(.+)\|(.+)", f"{after.group(3)}|{after.group(1)}|{after.group(2)}")
        if m:
            count, value, unit = int(m.group(1)), _num(m.group(2)), m.group(3)
            k = _kind(unit)
            return count * value * (_VOL.get(unit.lower()) or _WGT.get(unit.lower()) or 1), k, _text(count, value, unit)
        found = [(_num(m.group(1)), m.group(2)) for m in SINGLE.finditer(t)]
        measures = [f for f in found if _kind(f[1]) != "st"]
        pieces = [f for f in found if _kind(f[1]) == "st"]
        if cat == "supplementen" and pieces:
            value, unit = pieces[0]
            return value, "st", _text(1, value, unit)
        if measures:
            value, unit = measures[0]
            few = [v for v, u in pieces if u.lower() in ("stuks", "stuk", "st") and v == int(v) and 1 < v <= 12]
            p = PACK.search(SINGLE.sub(" ", t))
            count = int(few[0]) if few else (int(p.group(1)) if p.group(1) else (2 if "duo" in p.group(0).lower() else 3)) if p else 1
            count = count if 1 < count <= 12 else 1
            factor = _VOL.get(unit.lower()) or _WGT.get(unit.lower())
            return count * value * factor, _kind(unit), _text(count, value, unit)
        if pieces:
            value, unit = pieces[0]
            return value, "st", _text(1, value, unit)
        m = REVERSED.search(t)
        if m:
            return int(m.group(2)), "st", _text(1, int(m.group(2)), m.group(1))
    return None, "", ""


# ---------- the brand ----------
def _fold1(text):
    """Folded like rules.fold, but with as many characters as the text, so a place in it is a place in the text."""
    out = []
    for c in text:
        f = rules.fold(c)
        out.append(f if len(f) == 1 else (c.lower() if len(c.lower()) == 1 else c))
    return "".join(out)


def brand_index(brands):
    """[(folded spelling, brand)] of every brand and its other spellings, the longest spelling first."""
    keys = []
    for b in brands:
        for spelling in [b["name"], *b.get("aliases", [])]:
            keys.append((_fold1(_clean(spelling)), b))
    return sorted(keys, key=lambda kv: -len(kv[0]))


def find_brand(title, index):
    """(brand, start, end): the brand of our list that a bol title names, and where. A title names a brand when it starts
    with it, or (unless the brand is an everyday word, "start_only") holds it as whole words in its first 60 characters:
    'L La Roche-Posay Anthelios', 'Zonnemelk van Nivea'. (None, 0, 0) when it names none."""
    low = _fold1(_clean(title))
    edge = lambda i: i < 0 or i >= len(low) or not (low[i].isalnum() or low[i] in "&'")
    for key, b in index:
        if low.startswith(key) and edge(len(key)):
            return b, 0, len(key)
    best = None
    for key, b in index:
        if b.get("start_only"):
            continue
        i = low.find(key, 0, 60 + len(key))
        while i >= 0 and not (edge(i - 1) and edge(i + len(key))):
            i = low.find(key, i + 1, 60 + len(key))
        if i >= 0 and (best is None or i < best[1] or (i == best[1] and len(key) > best[2] - best[1])):
            best = (b, i, i + len(key))
    return best or (None, 0, 0)


# ---------- the name ----------
SEP = re.compile(r"\s+[-–—|]+\s*|[–—|]+\s+|:\s+|\s*[•·]\s*|\s*[\[\]()]\s*|\s+/\s+")
# a later part of a title that says which variant it is (kept); every other later part is sales talk (dropped)
VARIANT = re.compile(r"\bvoor\b[^,]{0,32}\bhuid\b|\bspf\s?\d+|\bfactor\s?\d+|smaak\b|vanaf\s+\d+\s+(?:jaar|maand)|\b\d+\s?\+\s?(?:jaar|maand)|"
                     r"\bkinderen\b|\bkids\b|\bjunior\b|\bbaby\b|\bvolwassenen\b|\bparfumvrij\b|\bongeparfumeerd\b|\bgetint\b|"
                     r"\b(?:light|medium|dark|fair)\b|\bmaat\s+\w+|\bnavulling\b|\brefill\b|"
                     r"^(?:zwart|wit|blauw|roze|rood|groen|grijs|paars|black|white|pink|blue)$|"
                     r"\d+(?:[.,]\d+)?\s?(?:mm|cm|m)?\s?x\s?\d+(?:[.,]\d+)?\s?(?:mm|cm|m)\b", re.I)
DULL = re.compile(r"^(?:voor\s+)?alle\s+huidtype|^geschikt\s+voor\s+alle", re.I)
# from these words on a title tells what the product is said to do: never shown
CLAIM = re.compile(r"\s+(?:tegen|helpt|vermindert|verwijdert|behandelt|bestrijdt|ondersteunt|verzacht|verlicht|voorkomt|herstelt|geneest|"
                   r"beschermt|draagt\s+bij|goed\s+voor|bij\s+o\.?a\.?|werkt|kalmeert|versterkt|stimuleert|bevordert|verbetert|"
                   r"zorgt\s+voor|geeft|hydrateert|voedt|reinigt|verstevigt|verzorgt|verfrist|absorbeert|egaliseert|matteert|vult|"
                   r"maakt|laat|houdt|biedt|bevat|verrijkt|ontwikkeld|klinisch|dermatologisch|getest|"
                   r"om\s+(?:een|de|het|je|uw|te)|ter\s+(?:ondersteuning|bevordering|bescherming|verlichting|verzorging)|"
                   r"verlichting\s+van|met\s+hoge\s+concentratie|snellere?\s+\w+|genezing|"
                   r"bij\s+(?!(?:kinderen|kids|kind|baby|baby's|volwassenen)\b)\w+)\b.*$", re.I)
# a later part of a title that is sales talk or a shelf, never a part of the name
NOISE = re.compile(r"verpakking|multipack|voordeel|bulk|handbagage|reisformaat|\bnieuw\b|gratis|supplement|\w+verzorging\b|"
                   r"^verzorging$|^vitamines?$|^mineralen$|strips\b|douchemop|\bvegan\b|vegetarisch|glutenvrij|^biologisch$|"
                   r"^(?:zeer|heel|erg|very|o\.?a\.?)$|^(?:kruiden|aminozu\w+|vitaminen|multivitaminen?|probiotica|enzymen\w*|"
                   r"\w+preparaat|mondwater|mondspoeling)$|hoge\s+dosering|hoog\s+gedoseerd|limited\s+edition|unisex|hypoallergeen|\bper\s+stuk\b|\b1\s*paar\b|\b\d+\s*(?:stuks?|x)\b|^\W*\d[\d\s.,]*\W*$|"
                   r"\w+(?:erend|gend|dend|tend|mend|lend|send|nend)e?\b|\b\d+\s*(?:dagen|weken|maanden)\b|^100\s?%|"
                   r"^(?:intense?|intensieve?|extra|langdurige?|optimale|maximale|dagelijkse|snelle|directe|krachtige)\s+"
                   r"(?:hydratatie|verzorging|voeding|bescherming|werking|reiniging|frisheid|opname|formule)", re.I)
DANGLING = re.compile(r"(?:\s+(?:voor|met|van|by|door|en|de|het|een|tot|bij|in|op|zonder|aan|of|&|\+))+\s*$", re.I)
RESELLER = re.compile(r"^\s*\d{1,2}\s*[x×]\s+\S", re.I)  # '6 x NIVEA - Handcrème ...': a pack a bol seller made up
# in a supplement's name "voor ..." is a claim ('voor spieren'), unless it says for whom ('voor kinderen')
FOR_CLAIM = re.compile(r"\s+voor\s+(?!(?:de\s+|het\s+|een\s+)?(?:kinderen|kids|kind|volwassenen|vrouwen|mannen|baby|baby's|zwangere|"
                       r"zwangerschap|senioren|ouderen|tieners|iedereen|het\s+hele\s+gezin|hem|haar\b|\d)).*$", re.I)
BY = re.compile(r"\s+(?:van|by|door)\s*$", re.I)
ACRONYMS = {"SPF", "UVA", "UVB", "UV", "AHA", "BHA", "LHA", "PHA", "DHA", "EPA", "MSM", "CBD", "ECO", "XL", "XXL", "SA", "PM", "AM",
            "DS", "AR", "AI", "MK", "NMF", "II", "III", "IV", "USA", "BIO", "HA", "TR", "KS", "UK"}
# sun care, told by its words; a day cream with an SPF is face care
SUN = re.compile(r"zonnebrand|zonnecr[eè]me|zonnemelk|zonnespray|zonnestick|zonneolie|zonbescherming|zonnebescherming|zonneproduct|"
                 r"\bsun\s?(?:screen|block|protect|care|spray|lotion|fluid|cream|milk|stick|oil|gel|mist)|\bsunscreen|\bafter\s?-?sun|"
                 r"\banthelios\b|\bphotoderm\b|capital\s+soleil|\bbari[eé]sun\b|fotoprotector|\bsolaire\b|\bnivea\s+sun\b", re.I)


def _caps(word):
    """'HYDRA' -> 'Hydra'; what is written in capitals on purpose stays ('SPF50+', 'B12', 'Q10', 'UVMune')."""
    bare = re.sub(r"[^A-Za-zÀ-ÿ]", "", word)
    if len(bare) > 3 and bare.isupper() and bare not in ACRONYMS and not re.search(r"\d", word):
        return word[:1] + word[1:].lower()
    return word


def _strip(seg):
    seg = re.sub(r"\s+", " ", seg).strip(" -–—|,;:/.").lstrip("+ ")
    seg = seg if re.search(r"\d\+$", seg) else seg.rstrip("+ ")
    return DANGLING.sub("", seg).strip(" -–—|,;:/.")  # 'Nachtcrème 40ml voor (gevoelige huid)': no loose 'voor' at the end


def _piece(seg, cat):
    seg = MULTI_AFTER.sub(" ", seg)
    seg = SIZE_WORDS.sub(" ", seg)
    seg = REVERSED.sub(lambda m: m.group(1), seg)
    seg = PACK.sub(" ", seg) if re.search(r"\b(?:duo|trio)", seg, re.I) else seg
    seg = CLAIM.sub("", " " + seg)
    if cat == "supplementen":
        seg = FOR_CLAIM.sub("", seg)
    seg = _strip(seg)
    return " ".join(_caps(w) for w in seg.split(" ")) if seg else ""


def _lower(piece):
    """A later part of the title in lower case ('voor normale tot droge huid'); 'SPF50+' and 'B12' stay."""
    keep = lambda w: any(ch.isdigit() for ch in w) or re.sub(r"[^A-Za-z]", "", w) in ACRONYMS or (w[1:] != w[1:].lower() and not w.isupper())
    return " ".join(w if keep(w) else w.lower() for w in piece.split(" "))


def core_name(title, span, cat, limit=80):
    """The product's own name from a bol title, without the brand and the content: the first part of the title, plus
    the later parts that name a variant. 'CeraVe Hydraterende Gezichtscrème SPF50 - voor Normale tot Droge Huid - met 3
    Essentiële Ceramiden -52ml' -> 'Hydraterende Gezichtscrème SPF50 voor normale tot droge huid'."""
    t = _clean(title)
    s, e = span
    before, after = BY.sub("", t[:s]).strip(" -–—|,;:"), t[e:]
    body = (before + " " + after) if len(before) > 3 else after
    body = re.sub(r"\s*-?\s*klinisch\s+gevalideerde?\b", " ", body, flags=re.I)
    body = re.sub(rf"^(?:\W*{re.escape(t[s:e])}\b)+", "", body, flags=re.I) if e > s else body  # 'Scholl - Scholl Voetvijl'
    parts = []
    for seg in SEP.split(body):
        for sub in seg.split(", "):
            sub = sub.strip(" -–—|,;:")
            if sub:
                parts.append(sub)
    kept, later = [], 0
    words = lambda: len(" ".join(kept).split())
    for seg in parts:
        if not kept:
            piece = _piece(seg, cat)
            if piece and re.search(r"[A-Za-zÀ-ÿ]", piece):
                if len(piece) > limit:
                    piece = _strip(piece[:limit].rsplit(" ", 1)[0])
                kept.append(piece)
            continue
        later += 1
        if len(seg) <= 48 and VARIANT.search(seg) and not DULL.search(seg):
            piece = _lower(re.sub(r"^geschikt\s+", "", _piece(seg, cat), flags=re.I))
            if not piece or not VARIANT.search(piece):
                continue
        elif later <= 2 and words() < 4 and len(seg) <= 40 and not NOISE.search(seg) and not DULL.search(seg):
            # 'Colgate - Tandpasta - Max White - Optic': the first part only says what it is, the next ones name it
            piece = _piece(seg, cat)
            if not piece or rules.fold(piece) != rules.fold(_strip(SIZE_WORDS.sub(" ", seg))) or len(piece.split()) > 4 \
                    or not (re.search(r"[A-Za-zÀ-ÿ]{3}", piece) or re.fullmatch(r"\d[\d.,]*\s?(?:mg|mcg|µg|ie|iu)", piece, re.I)):
                continue
        else:
            continue
        low = rules.fold(piece)
        if any(low in rules.fold(k) for k in kept) or len(" ".join(kept + [piece])) > limit:
            continue
        if " " not in low and any(len(w) > 4 and w in low for k in kept for w in rules.fold(k).split()):
            continue  # 'Pleisters - Wondpleisters': the same word again
        kept.append(piece)
    return " ".join(kept)


def display_name(brand, core, size):
    return _clean(" ".join(x for x in (brand, core, size) if x))


PLASTER = re.compile(r"pleister", re.I)
BABY_WORDS = re.compile(r"\bbaby'?s?\b|\bb[eé]b[eé]\b|\bbillen|\bluier", re.I)
FACE_WORDS = re.compile(r"gezicht|\bface\b|\bfacial\b|\bvisage\b|\boog(?:cr[eè]me|contour|gel|serum|balsem)|\b(?:dag|nacht)cr[eè]me|"
                        r"\b(?:day|night|eye)\s?cream|\bserum\b|\blip(?:pen)?(?:balsem|verzorging|stift)|\blip\s?balm|micella|\btoner\b|"
                        r"reinigingsmelk|make-?up", re.I)
BODY_WORDS = re.compile(r"lichaam|\bbody|douche|shower|\bbad(?:olie|schuim|melk|zout|je)?\b|deodorant|\bdeo\b|\bhand|\bvoet|\bhiel|"
                        r"\bintiem|\bzeep\b", re.I)


def category_of(root_key, title):
    """Our category for a product found under a bol category. bol files a product under more than one shelf, so the words
    of the title decide: sun care is 'zon', a plaster is first aid, a baby product is 'baby', and face and body care go
    by what they are for."""
    if root_key in ("gezicht", "lichaam", "baby", "zon") and SUN.search(title):
        return "zon"
    if root_key in ("gezicht", "lichaam", "baby") and PLASTER.search(title):
        return "ehbo"
    if root_key in ("gezicht", "lichaam") and BABY_WORDS.search(title):
        return "baby"
    face, body = FACE_WORDS.search(title), BODY_WORDS.search(title)
    if root_key == "lichaam" and face and not body:
        return "gezicht"
    if root_key == "gezicht" and body and not face:
        return "lichaam"
    return root_key


def bundle(title, brand_text):
    """Why a bol title is not one product a pharmacy sells too: a pack a seller made up ('6 x Nivea ...') or two products
    in one offer ('Scholl Velvet Smooth + Scholl Voetcrème'). None for a single product."""
    if RESELLER.match(title):
        return "seller's pack"
    b = rules.fold(brand_text)
    if b and rules.fold(title).count(b) >= 2 and re.search(r"\s[+&]\s", title):
        return "bundle"
    return None


def spec_values(product):
    """{lowercased specification name or key: 'value, value'} of a bol product (include-specifications)."""
    out = {}
    for group in (product or {}).get("specificationGroups") or []:
        for sp in group.get("specifications") or []:
            values = sp.get("values")
            values = values if isinstance(values, list) else [values]
            value = ", ".join(_clean(v) for v in values if _clean(v))
            if not value:
                continue
            for k in (sp.get("name"), sp.get("key")):
                if k:
                    out.setdefault(_clean(k).lower(), value)
    return out


def specs_of(product):
    """What we keep of a product's specifications: brand, content (text) and bol's product classes (gpc)."""
    s = spec_values(product)
    pick = lambda *names: next((v for n in names for k, v in s.items() if k == n or k.startswith(n)), "")
    return {"brand": pick("merk", "brand"), "content": pick("inhoud", "netto inhoud", "volume", "content", "aantal stuks"),
            "gpc": [_clean(g.get("name")) for g in (product or {}).get("gpc") or [] if _clean(g.get("name"))][:4]}


def item(product, root_key, rank, brand, span, specs=None, today=None):
    """A catalogue entry from a bol ProductResponse, or (None, reason) when it is not compared."""
    ean = bolapi.ean13(product.get("ean"))
    title = _clean(product.get("title"))
    if not ean or not title:
        return None, "no EAN or title"
    specs = specs or {}
    why = bundle(title, brand["name"])
    if why:
        return None, why
    qty, unit, size = amount_of(root_key, title, specs.get("content"))
    cat = category_of(root_key, title)
    core = core_name(title, span, cat)
    name = display_name(brand["name"], core, size)
    hit = rules.blocked(name)  # a name we made must not bring back what the rules keep out
    if hit:
        return None, f"blocked ({hit[0]})"
    img = (product.get("image") or {}).get("url") or specs.get("img") or ""
    return {"n": ean, "ean": ean, "name": name, "brand": brand["name"], "cat": cat, "qty": qty, "unit": unit, "size": size,
            "img": img if img.startswith("https://") else "", "slug": slugify(name) or ean, "rank": rank,
            "bol_title": title[:300], "seen": today or datetime.now(timezone.utc).date().isoformat()}, None


# ---------- what is never listed ----------
def load_blocked():
    """data/blocked.json, without the EANs that today's rules no longer block: a rule that was too strict lets go."""
    stored = load_json(BLOCKED, {}) or {}
    return {n: v for n, v in stored.items() if v.get("by") == "feed-category" or rules.blocked(v.get("title"))}


def block(blocked, ean, hit, by, title, today=None):
    blocked.setdefault(ean, {"why": hit[0], "hit": hit[1], "by": by, "title": _clean(title)[:200],
                             "since": today or datetime.now(timezone.utc).date().isoformat()})


def merge(old, new, reslug=False):
    """The catalogue after a refresh: every product of the new lists with its best rank, then the old ones that dropped
    out of bol's lists (ranked after every listed product, in their old order). A product keeps its slug."""
    out = {}
    for n, v in (old or {}).items():
        if n not in new:
            out[n] = dict(v, rank=100000 + int(v.get("rank", 99999)) % 100000)
    for n, v in new.items():
        prev = (old or {}).get(n) or {}
        out[n] = {**v, **({} if reslug or not prev.get("slug") else {"slug": prev["slug"]})}
    return out


def reparse(items, brands, specs_cache=None, blocked=None, reslug=False):
    """Every stored product read again from its bol title with today's rules (no bol calls). A product the rules now leave
    out is dropped. Returns (items, dropped)."""
    index, specs_cache = brand_index(brands), specs_cache or {}
    out, dropped = {}, []
    for n, v in (items or {}).items():
        title = v.get("bol_title") or v.get("name")
        hit = rules.blocked(title)
        if hit:
            if blocked is not None:
                block(blocked, n, hit, "bol-title", title)
            dropped.append((n, f"blocked ({hit[0]})"))
            continue
        brand, s, e = find_brand(title, index)
        if not brand:
            dropped.append((n, "brand not on the list"))
            continue
        root = v.get("root") or v.get("cat")
        it, why = item({"ean": v.get("ean") or n, "title": title, "image": {"url": v.get("img") or ""}}, root, v.get("rank", 99999),
                       brand, (s, e), specs_cache.get(n), v.get("seen"))
        if not it:
            dropped.append((n, why))
            continue
        it["root"] = root
        if not it["qty"] and v.get("qty") and v.get("size"):  # the stored title was cut before its content: keep what was read
            it.update(qty=v["qty"], unit=v["unit"], size=v["size"], name=display_name(it["name"], "", v["size"]))
            it["slug"] = slugify(it["name"]) or n
        if v.get("slug") and not reslug:
            it["slug"] = v["slug"]
        out[n] = it
    return out, dropped


def build(bol, cfg, brands, blocked, max_details=None):
    """({ean: entry}, report). bol: a bolapi.Bol (or a test double with .get). blocked is filled with what the rules stop."""
    cat = cfg["catalog"]
    index = brand_index(brands)
    specs_cache = load_json(SPECS, {}) or {}
    today = datetime.now(timezone.utc).date().isoformat()
    found, rep = {}, {"lists": {}, "brands": {}, "skipped": {}, "details_asked": 0}
    limit = max_details if max_details is not None else cat.get("max_details_per_run", 1500)
    countries = cat.get("countries", ["BE", "NL"])

    def skip(why):
        rep["skipped"][why] = rep["skipped"].get(why, 0) + 1

    def take(p, root_key, rank, country):
        """True when the product is (now) in the catalogue."""
        ean, title = bolapi.ean13(p.get("ean")), _clean(p.get("title"))
        if not ean or not title:
            return False
        if ean in found:
            found[ean]["rank"] = min(found[ean]["rank"], rank)
            return True
        if ean in blocked:
            skip("blocked")
            return False
        hit = rules.blocked(title)
        if hit:
            block(blocked, ean, hit, "bol-title", title, today)
            skip(f"blocked ({hit[0]})")
            return False
        brand, s, e = find_brand(title, index)
        if not brand:
            skip("brand not on the list")
            return False
        if ean not in specs_cache and rep["details_asked"] < limit:
            d = bolapi.details(bol, ean, country)
            rep["details_asked"] += 1
            specs_cache[ean] = specs_of(d) if d else {}
            if d and (d.get("image") or {}).get("url"):
                specs_cache[ean]["img"] = d["image"]["url"]
        it, why = item(p, root_key, rank, brand, (s, e), specs_cache.get(ean), today)
        if not it:
            skip(why)
            return False
        it["root"] = root_key
        found[ean] = it
        return True

    try:
        for root in cat["roots"]:
            for country in countries:
                got = 0
                for page in range(1, int(root.get("pages", 4)) + 1):
                    results = bolapi.popular(bol, root["id"], country, page)
                    got += sum(take(p, root["key"], (page - 1) * bolapi.PAGE_SIZE + i, country) for i, p in enumerate(results))
                    if len(results) < bolapi.PAGE_SIZE:
                        break
                rep["lists"][f"{root['name']} {country}"] = got
        for b in brands:
            got = 0
            for root in cat["roots"]:
                if root["key"] not in b["cats"] or (b.get("only_roots") and root["key"] == "ehbo" and root["id"] not in b["only_roots"]):
                    continue
                for country in countries:
                    for page in range(1, int(cat.get("brand_pages", 2)) + 1):
                        results = bolapi.search(bol, b["name"], root["id"], country, page)
                        got += sum(take(p, root["key"], BRAND_RANK + (page - 1) * bolapi.PAGE_SIZE + i, country) for i, p in enumerate(results))
                        if len(results) < bolapi.PAGE_SIZE:
                            break
            rep["brands"][b["name"]] = sum(1 for v in found.values() if v["brand"] == b["name"])
    except bolapi.BolError as e:
        rep["stopped"] = str(e)
        log.warning("bol list stopped: %s", e)
    save_json(SPECS, specs_cache)
    rep["calls"] = getattr(bol, "calls", None)
    return found, rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--if-older-than", type=float, default=0, help="days; skip when the catalogue is fresher")
    ap.add_argument("--reslug", action="store_true", help="give every product a new slug from its name (before the site is in search engines only)")
    a = ap.parse_args()
    setup_logging()
    brands = load_json(CONFIG / "brands.json")["brands"]
    blocked = load_blocked()
    old = load_json(CATALOG, {}) or {}
    if old.get("items") and (int(old.get("parser") or 0) < PARSER or a.reslug):  # new title rules: every stored product read again
        items, dropped = reparse(old["items"], brands, load_json(SPECS, {}) or {}, blocked, a.reslug)
        old = dict(old, items=items, parser=PARSER)
        save_json(CATALOG, old)
        save_json(BLOCKED, blocked)
        log.info("catalogue read again with rules v%d: %d products, %d left out", PARSER, len(items), len(dropped))
        for n, why in dropped[:40]:
            log.info("  left out %s: %s", n, why)
    if a.if_older_than and old.get("built") and old.get("items"):
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(old["built"])).days
        if age < a.if_older_than:
            log.info("catalogue is %d days old: kept", age)
            return
    if not bolapi.enabled():
        log.warning("BOL_CLIENT_ID / BOL_CLIENT_SECRET not set: the catalogue cannot be built (kept as it is)")
        return
    found, rep = build(bolapi.Bol(), site_config(), brands, blocked)
    save_json(BLOCKED, blocked)
    if not found:
        log.warning("bol gave no products (%s): the catalogue is kept as it is", rep.get("stopped") or "empty lists")
        return
    old_items = {n: v for n, v in (old.get("items") or {}).items() if n not in blocked}
    items = merge(old_items, found, a.reslug)
    save_json(CATALOG, {"built": datetime.now(timezone.utc).isoformat(timespec="seconds"), "source": "bol", "parser": PARSER,
                        "report": rep, "items": items})
    log.info("catalogue: %d products (%d from this refresh), %d blocked; lists %s; skipped %s; details %s; calls %s", len(items), len(found),
             len(blocked), rep["lists"], rep["skipped"], rep["details_asked"], rep.get("calls"))
    for v in sorted(found.values(), key=lambda v: v["rank"])[:12]:
        log.info("  %s  %s  (bol: %s)", v["n"], v["name"], v["bol_title"])


if __name__ == "__main__":
    main()
