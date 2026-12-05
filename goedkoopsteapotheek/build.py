"""Static site generator: data/catalog.json + data/latest.json + history -> one site per country, each for its own domain.

python -m goedkoopsteapotheek.build --out dist        (writes dist/be/ and dist/nl/)

Every country of config/site.json "locales" is a site of its own: goedkoopsteapotheek.be shows the shops that deliver in
Belgium with their Belgian prices and shipping, goedkoopsteapotheek.nl the Dutch ones. Both use the same addresses
(/product/<name>-<ean>/, /merk/<brand>/, /<category>/), so a page's twin in the other country is the same path on the
other domain: that is what the hreflang links and the country note point to.

Every page is plain server-rendered HTML (indexable without JavaScript). A product page goes into search engines once at
least index_min_shops shops (2) have it in stock in that country: one shop is no comparison. It stays in for
index_grace_days (7) after it drops under that, so a shop that is out of stock for a day does not throw the page out of
the index and back in (data/index_state.json remembers the last day a page had enough shops).

What a page adds to the shops' own pages: the price per 100 ml, per 100 g or per piece, the price with shipping to the
visitor's country, and the price history. A price is judged against our own history only (lowest ever, average of 90
days), from VERDICT_MIN_DAYS days of measuring on. No product descriptions and no health claims are shown: brand, name,
content and price only.
"""
import argparse
import hashlib
import json
import math
import re
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import history, rules, traits
from .catalog import load_blocked
from .util import DATA, ROOT, env, load_json, log, save_json, setup_logging, shops_config, site_config, slugify, today

MONTHS = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]
BRUSSELS = ZoneInfo("Europe/Brussels")
INDEX_STATE = DATA / "index_state.json"  # {locale code: {ean: last day the product had enough shops in stock}}
CHART_MIN_DAYS = 7  # the chart shows from 7 measured days: a line of 2 or 3 days says nothing
VERDICT_MIN_DAYS = 14  # a judgement on today's price ("laagste ooit", "onder gemiddeld") needs two weeks of prices
DROP_MIN = 0.08  # a deal: at least 8 % under the average of the last 90 days
SPREAD_MIN = 1.5  # a price difference between shops worth a label: at least € 1,50
SPREAD_SHARE = 0.10  # ... and at least 10 % of the lowest price
ROW = 8  # cards per row on the start page
SIMILAR_MAX = 12
RATING_MIN = 5  # an average of fewer ratings says too little: "5,0" from one rating misleads
SORTS = [("", "Populair"), ("deal", "Beste deals"), ("price", "Laagste prijs"), ("spread", "Grootste prijsverschil"), ("name", "Naam")]
COMPANY_FIELDS = [("name", "Naam"), ("legal_form", "Rechtsvorm"), ("seat", "Zetel"), ("enterprise_number", "Ondernemingsnummer"),
                  ("vat", "Btw-nummer"), ("rpr", "Rechtspersonenregister"), ("email", "E-mail")]
MISSING = "[nog in te vullen]"
# addresses that are pages of the site itself: no category, theme or brand may take them
RESERVED = {"product", "merk", "merken", "deals", "zoeken", "mandje", "alarm-bevestigd", "alarm-gestopt", "hoe-we-vergelijken", "privacy", "juridische-info", "static", "api", "404"}
TITLE_MAX = 65  # longer page titles are cut off in search results: the site's name is left out first


# ---------- formatting ----------
def eur(v, decimals=2):
    if v is None:
        return "–"
    s = f"{v:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"€ {s}"


def nl_datetime(iso):
    """'2026-11-01T13:58:00+00:00' -> '1 nov 2026, 14:58' in Brussels time (prices are stored in UTC)."""
    if not iso:
        return ""
    d = datetime.fromisoformat(str(iso))
    d = (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(BRUSSELS)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}, {d:%H:%M}"


def nl_date(d):
    if not d:
        return ""
    d = date.fromisoformat(str(d)[:10])
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def nl_int(v):
    return f"{int(v):,}".replace(",", ".")


def dec1(v):
    """4.36 -> '4,4'"""
    return f"{float(v):.1f}".replace(".", ",")


def lcfirst(s):
    return s[:1].lower() + s[1:] if s and s[:1].isalpha() else (s or "")


def short(name):
    """A shop's initials for its tile in the price list: 'De Online Drogist' -> 'DO', 'bol' -> 'bol'."""
    words = [w for w in str(name).replace("-", " ").split() if w[:1].isalnum()]
    if len(words) == 1:
        return words[0][:3]
    return "".join(w[0] for w in words[:2]).upper()


def page_title(text, site_name):
    """The page title with the site's name behind it when both fit in a search result."""
    full = f"{text} | {site_name}"
    return full if len(full) <= TITLE_MAX else text


# ---------- prices ----------
def ship_cost(rule, price):
    """Shipping to this country when you order this one product at this price, or None when we do not know it. Only what
    the shop's own site confirms counts: verified = fee and threshold; free_verified = only that it is free from free_from."""
    if price is None:
        return None
    free_from = rule.get("free_from") or 0
    if rule.get("verified"):
        return 0.0 if price >= free_from else float(rule.get("ship_fee") or 0)
    if rule.get("free_verified") and price >= free_from:
        return 0.0
    return None


def unit_price(s, price):
    """{"value", "per"}: the price per 100 ml, per 100 g or per piece, from the pack's content; None when the content
    or the price is not known. Always of the product's own price, without shipping."""
    qty, unit = s.get("qty"), s.get("unit")
    if not qty or price is None or unit not in ("ml", "g", "st"):
        return None
    if unit == "st":
        if qty <= 1:
            return None
        return {"value": round(price / qty, 3 if price / qty < 0.1 else 2), "per": "stuk"}
    return {"value": round(price / qty * 100, 2), "per": f"100 {unit}"}


def unit_text(u):
    if not u:
        return ""
    decimals = 3 if u["value"] < 0.1 else 2
    return f"{eur(u['value'], decimals)} per {u['per']}"


def size_key(s):
    """Products that differ only in their content (50 ml, 200 ml) share this key: the brand and the name without the
    content at its end. A product whose content is not known has no key."""
    size, name = s.get("size") or "", s.get("name") or ""
    if not size or not name.endswith(size):
        return None
    return rules.fold(s.get("brand") or ""), rules.fold(name[:-len(size)])


def family_key(s):
    """Brand and the first two words of the name after the brand, without the content: tells 'Oral-B iO 10' from
    'Oral-B Pro Kids', while 'Vaseline Original Petroleum 250 ml' and '... Petroleum Jelly 3 x 250 ml' stay one."""
    brand, name, size = rules.fold(s.get("brand") or ""), rules.fold(s.get("name") or ""), rules.fold(s.get("size") or "")
    if size and name.endswith(size):
        name = name[:-len(size)]
    if brand and name.startswith(brand):
        name = name[len(brand):]
    words = re.findall(r"[a-z0-9+]+", name)
    return (brand, " ".join(words[:2])) if words else None


def rating_scope(items, ratings, key_of):
    """bol counts the reviews of a product family together: the same average and number at several EANs of one brand.
    Per EAN "sizes" when the others are the same product in another size (shown, with that note), "family" when they are
    other products (not shown: those numbers say little about this one). An EAN that is not listed has its own ratings.
    Below 10 ratings an equal pair is as likely a coincidence, so it counts as its own."""
    groups = {}
    for n, v in ratings.items():
        if v and v[0] and v[1] and v[1] >= 10 and n in items:
            groups.setdefault((slugify(items[n].get("brand") or ""), v[0], v[1]), []).append(n)
    scope = {}
    for ns in groups.values():
        if len(ns) > 1:
            keys = {key_of(items[n]) for n in ns}
            for n in ns:
                scope[n] = "sizes" if len(keys) == 1 and None not in keys else "family"
    return scope


def sizes_of(v, group):
    """The other contents of the same product with a price today, smallest first, for the product page: [{size, path,
    price, unit, here, cheapest_unit}]. One per content (the cheapest); None when there is no other content to show."""
    by_size = {}
    for x in group:
        if not x["best"] and x is not v:
            continue
        key = x["s"]["size"]
        old = by_size.get(key)
        if x is v or not old or (old["v"] is not v and x["best"]["total"] < old["v"]["best"]["total"]):
            by_size[key] = {"v": x}
    if len(by_size) < 2:
        return None
    rows = [{"size": x["s"]["size"], "path": Site.product_path(x["s"]), "price": x["best"]["total"] if x["best"] else None,
             "unit": x["unit"], "here": x is v, "qty": x["s"].get("qty") or 0} for x in (e["v"] for e in by_size.values())]
    rows.sort(key=lambda r: (r["qty"], r["size"]))
    units = [r["unit"]["value"] for r in rows if r["unit"] and r["price"] is not None]
    if len(units) >= 2:
        low = min(units)
        for r in rows:
            r["cheapest_unit"] = bool(r["unit"] and r["unit"]["value"] == low)
    return rows


def company_info(cfg, loc):
    co = dict(cfg.get("company") or {}, email=loc.get("contact_email") or "")
    out = []
    for key, label in COMPANY_FIELDS:
        val = str(co.get(key) or "").strip()
        if not val:
            log.warning("config/site.json company.%s is missing: /juridische-info/ shows %s", key, MISSING)
        out.append((label, val or MISSING, not val))
    return out


def verdict(st, now):
    """Our judgement on today's price, from our own history only (these products have no recommended price we can stand for)."""
    if now is None or not st or st.get("days", 0) < VERDICT_MIN_DAYS:
        return None
    if now <= st["ath"] + 0.005:
        return {"cls": "v-top", "label": "Laagste prijs ooit", "tag": "green"}
    avg = st.get("avg90")
    if avg and now <= avg * (1 - DROP_MIN):
        return {"cls": "v-good", "label": f"{round((1 - now / avg) * 100)}% onder gemiddeld", "tag": "green"}
    if avg and now > avg * 1.05:
        return {"cls": "v-wait", "label": "Boven gemiddeld", "tag": "yellow"}
    return {"cls": "v-ok", "label": "Normale prijs", "tag": "grey"}


# ---------- chart (server-side SVG; static/chart.js adds the tooltip) ----------
def nice_ticks(lo, hi, count=4):
    raw = (hi - lo) / count
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    f = raw / mag
    step = (1 if f <= 1 else 2 if f <= 2 else 2.5 if f <= 2.5 else 5 if f <= 5 else 10) * mag
    v, out = math.floor(lo / step) * step, []
    while v <= hi + step * 0.001:
        out.append(round(v, 2))
        v += step
    if out[-1] < hi:
        out.append(out[-1] + step)
    return out


def chart_order(by_shop, shops):
    return sorted(by_shop, key=lambda sh: shops.get(sh, {}).get("name", sh).lower())


def chart_json(lowest, by_shop, shops, today_s):
    """Data for static/chart.js: the lowest price per day, only on the days it changes.
    pts = [[day index, price or null (= not in stock), index of the cheapest shop], ...]."""
    days = sorted(lowest)
    start, end = date.fromisoformat(days[0]), date.fromisoformat(today_s)
    n = (end - start).days + 1
    names = chart_order(by_shop, shops)
    idx = {sh: i for i, sh in enumerate(names)}
    out, prev = [], object()
    for i in range(n):
        d = (start + timedelta(days=i)).isoformat()
        cur = (lowest[d][0], idx.get(lowest[d][1])) if d in lowest else None
        if cur != prev:
            out.append([i] + (list(cur) if cur else [None]))
            prev = cur
    return {"start": days[0], "n": n, "shops": [shops.get(sh, {}).get("name", sh) for sh in names], "rrp": None,
            "series": [{"id": "low", "name": "Laagste prijs", "pts": out}]}


def chart_svg(lowest, st, today_s, W=720, H=270, cls="lg"):
    days = sorted(lowest)[-365:]
    start = date.fromisoformat(days[0])
    end = date.fromisoformat(today_s)
    N = max(2, (end - start).days + 1)
    vals = [lowest[d][0] for d in days]
    lo, hi = min(vals), max(vals)
    span = max(hi - lo, hi * 0.08)
    ticks = nice_ticks(lo - span * 0.12, hi + span * 0.12)
    y0, y1 = ticks[0], ticks[-1]
    m = {"l": 58, "r": 16, "t": 18, "b": 30} if W >= 600 else {"l": 50, "r": 10, "t": 16, "b": 28}
    iw, ih = W - m["l"] - m["r"], H - m["t"] - m["b"]
    X = lambda d: m["l"] + ((date.fromisoformat(d) - start).days) * iw / (N - 1)
    Y = lambda v: m["t"] + (1 - (min(v, y1) - y0) / (y1 - y0)) * ih
    whole = all(float(t).is_integer() for t in ticks)
    g = []
    for t in ticks:
        y = Y(t)
        lab = f"€ {int(round(t))}" if whole else eur(t)
        g.append(f'<line class="grid" x1="{m["l"]}" x2="{m["l"] + iw}" y1="{y:.1f}" y2="{y:.1f}"/><text class="ax" x="{m["l"] - 8}" y="{y:.1f}" dy="0.32em" text-anchor="end">{lab}</text>')
    last_x, d = -1e9, start
    while d <= end:
        if d.day == 1:
            x = X(d.isoformat())
            if m["l"] + 16 < x < m["l"] + iw - 16 and x - last_x >= 58:
                lab = MONTHS[d.month - 1] + (f" ’{str(d.year)[2:]}" if d.month == 1 else "")
                g.append(f'<text class="ax" x="{x:.1f}" y="{m["t"] + ih + 20}" text-anchor="middle">{lab}</text>')
                last_x = x
        d += timedelta(days=1)
    g.append(f'<line class="axis" x1="{m["l"]}" x2="{m["l"] + iw}" y1="{m["t"] + ih}" y2="{m["t"] + ih}"/>')
    path, prev_day = "", None
    for dd in days:
        x, y = X(dd), Y(lowest[dd][0])
        path += f"M{x:.1f},{y:.1f}" if prev_day is None or (date.fromisoformat(dd) - date.fromisoformat(prev_day)).days > 1 else f"H{x:.1f}V{y:.1f}"
        prev_day = dd
    g.append(f'<path class="ln-low" d="{path}"/>')
    last = days[-1]
    if st and st.get("ath_date") in lowest and st["ath_date"] != last and abs(st["ath"] - lowest[last][0]) > 0.01:
        cx, cy = X(st["ath_date"]), Y(st["ath"])
        lx = min(max(cx, m["l"] + 64), m["l"] + iw - 64)
        ly = cy + 20 if cy + 20 <= m["t"] + ih - 4 else cy - 12
        g.append(f'<circle class="dot dot-low" cx="{cx:.1f}" cy="{cy:.1f}" r="4.5"/><text class="lab halo" x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle">Laagste ooit {eur(st["ath"])}</text>')
    ex, ey = X(last), Y(lowest[last][0])
    ny = ey - 12 if ey - 12 > m["t"] + 10 else ey + 20
    g.append(f'<circle class="dot" cx="{ex:.1f}" cy="{ey:.1f}" r="4.5"/><text class="lab strong halo" x="{ex - 6:.1f}" y="{ny:.1f}" text-anchor="end">Nu {eur(lowest[last][0])}</text>')
    g.append(f'<line class="xh" x1="0" x2="0" y1="{m["t"]}" y2="{m["t"] + ih}" visibility="hidden"/><rect class="hit" x="{m["l"]}" y="{m["t"]}" width="{iw}" height="{ih}" data-start="{days[0]}" data-n="{N}" data-l="{m["l"]}" data-iw="{iw}"/>')
    return f'<svg class="chart-svg {cls}" viewBox="0 0 {W} {H}" role="img" aria-label="Laagste prijs per dag, laatste {len(days)} dagen">{"".join(g)}</svg>'


class Site:
    def __init__(self, out):
        self.out = Path(out)
        self.cfg = site_config()
        self.shops = {s["id"]: s for s in shops_config()}
        blocked = load_blocked()
        items = (load_json(DATA / "catalog.json", {}) or {}).get("items", {})
        # what rules.py keeps out is never built, also when an old catalogue still holds it
        self.items = {n: v for n, v in items.items() if n not in blocked and not rules.blocked(v.get("name"), v.get("bol_title"))}
        latest = load_json(DATA / "latest.json", {}) or {}
        self.offers_raw, self.updated = latest.get("offers", {}), latest.get("updated")
        self.today = today()
        self.now = datetime.now(timezone.utc)
        self.locales = self.cfg["locales"]
        self.categories = self.cfg["categories"]
        self.cat_by_key = {c["key"]: c for c in self.categories}
        self.themes = [dict(t, rx=re.compile(t["match"])) for t in self.cfg.get("themes", [])]
        self.check_addresses()
        self.min_shops = int(self.cfg.get("index_min_shops", 2))
        self.grace = int(self.cfg.get("index_grace_days", 7))
        self.stale_h = float(self.cfg.get("stale_hours", 96))
        self.state = load_json(INDEX_STATE, {}) or {}
        self.asset_v, self._hist = {}, {}
        self.env = Environment(loader=FileSystemLoader(str(ROOT / "templates")), autoescape=select_autoescape(["html"]),
                               trim_blocks=True, lstrip_blocks=True)
        self.ratings = (load_json(DATA / "ratings.json", {}) or {}).get("bol", {})
        self.rating_scope = rating_scope(self.items, self.ratings, family_key)
        self.env.filters.update(eur=eur, nl_date=nl_date, nl_datetime=nl_datetime, nl_int=nl_int, slug=slugify, lcfirst=lcfirst,
                                short=short, unit_text=unit_text, dec1=dec1)
        self.env.globals.update(site=self.cfg, url=self.url, year=self.now.year, locales=self.locales, SORTS=SORTS,
                                company_name=(self.cfg.get("company") or {}).get("name", ""), updated=self.updated,
                                product_path=self.product_path, categories=self.categories, page_title=page_title)

    def check_addresses(self):
        """Every category and theme has an address of its own that no fixed page uses."""
        slugs = [c["slug"] for c in self.categories] + [t["slug"] for t in self.themes]
        twice = sorted({s for s in slugs if slugs.count(s) > 1} | (set(slugs) & RESERVED))
        if twice:
            raise SystemExit(f"config/site.json: these addresses are used twice or are reserved: {', '.join(twice)}")

    # ---------- addresses ----------
    def url(self, path):
        """A path on the site; a stylesheet or script gets ?v=<its content>, so a browser never mixes yesterday's styles
        with today's page. Every country site sits at the root of its own domain."""
        if path.startswith("/static/") and path.endswith((".css", ".js")):
            f = ROOT / path.lstrip("/")
        elif path.count("/") == 1 and path.endswith((".ico", ".svg", ".png", ".webp")):
            f = ROOT / "public" / path.lstrip("/")
        else:
            return path
        if path not in self.asset_v:
            self.asset_v[path] = hashlib.sha256(f.read_bytes()).hexdigest()[:10] if f.exists() else ""
        return f"{path}?v={self.asset_v[path]}" if self.asset_v[path] else path

    @staticmethod
    def abs_url(loc, path):
        return loc["base_url"] + path

    @staticmethod
    def product_path(s):
        return f"/product/{s['slug']}-{s['n']}/"

    @staticmethod
    def brand_path(name):
        return f"/merk/{slugify(name or 'overige')}/"

    def out_dir(self, loc):
        return self.out / loc["country"].lower()

    # ---------- offers and history ----------
    def fresh(self, o, shop):
        ts = o.get("ts")
        if not ts:
            return False
        age_h = (self.now - datetime.fromisoformat(ts)).total_seconds() / 3600
        return age_h <= float(shop.get("max_age_hours") or self.stale_h)

    def offers(self, n, country):
        """The offers for product n in a country: fresh ones only, in stock first, then by end price."""
        s, out = self.items[n], []
        for shop_id, o in ((self.offers_raw.get(n) or {}).get(country) or {}).items():
            shop = self.shops.get(shop_id)
            if not shop or country not in shop["countries"] or not self.fresh(o, shop) or o.get("price") is None:
                continue
            rule = shop["countries"][country]
            ship = ship_cost(rule, o["price"])
            extra = o.get("extra") or {}
            free_from = rule.get("free_from") if (rule.get("verified") or rule.get("free_verified")) and rule.get("free_from") else None
            out.append({"shop": {"id": shop_id, "name": shop["name"], "affiliate": shop.get("affiliate"),
                                 "source_note": shop.get("source_note", "")},
                        "price": o["price"], "ship": ship, "ship_known": ship is not None,
                        "total": round(o["price"] + (ship or 0), 2), "in_stock": bool(o.get("in_stock")), "url": o["url"],
                        "ts": o["ts"], "delivery": rule.get("delivery", ""), "unit": unit_price(s, o["price"]),
                        "paid": bool(extra.get("partner") or extra.get("via") == "feed"), "free_from": free_from,
                        "rating": extra.get("rating"),
                        "age_h": int((self.now - datetime.fromisoformat(o["ts"])).total_seconds() // 3600)})
        out.sort(key=lambda o: (not o["in_stock"], o["total"], o["shop"]["name"].lower()))
        return out

    def rating(self, n, offers):
        """The customer ratings of a product in one country, from every source we have: bol (data/ratings.json, by the
        ratings step) and the shops whose feed carries ratings. {"avg", "n", "pct", "sources": [(shop, count)]} with
        the average weighted by each source's number of ratings, or None under RATING_MIN ratings in total."""
        parts = []
        b = self.ratings.get(n)
        scope = self.rating_scope.get(n)
        if b and b[0] and b[1] and scope != "family":
            parts.append(((self.shops.get("bol") or {}).get("name", "bol"), float(b[0]), int(b[1]), "alle uitvoeringen samen" if scope == "sizes" else ""))
        seen = set()
        for o in offers:
            r = o.get("rating")
            if r and o["shop"]["id"] != "bol" and o["shop"]["id"] not in seen:
                seen.add(o["shop"]["id"])
                parts.append((o["shop"]["name"], float(r[0]), int(r[1]), ""))
        total = sum(p[2] for p in parts)
        if total < RATING_MIN:
            return None
        avg = sum(p[1] * p[2] for p in parts) / total
        return {"avg": round(avg, 2), "n": total, "pct": round(avg / 5 * 100, 1),
                "sources": [(name, count, note) for name, _, count, note in sorted(parts, key=lambda p: -p[2])]}

    def rows(self, n):
        if n not in self._hist:
            self._hist[n] = history.load(n)
        return self._hist[n]

    def total_fn(self, country):
        def fn(shop_id, price):
            shop = self.shops.get(shop_id)
            rule = (shop or {}).get("countries", {}).get(country) or {}
            return price + (ship_cost(rule, price) or 0)
        return fn

    def indexable(self, n, code, n_shops):
        """Enough shops today, or enough shops within the last index_grace_days and still for sale somewhere."""
        seen = self.state.setdefault(code, {})
        if n_shops >= self.min_shops:
            seen[n] = self.today
            return True
        last = seen.get(n)
        return bool(last and n_shops >= 1 and (date.fromisoformat(self.today) - date.fromisoformat(last)).days <= self.grace)

    # ---------- the view of one product in one country ----------
    def view(self, n, loc):
        s, country = self.items[n], loc["country"]
        offers = self.offers(n, country)
        rows = [r for r in self.rows(n) if r["country"] == country]
        if not offers and not rows:
            return None
        in_stock = [o for o in offers if o["in_stock"]]
        best = in_stock[0] if in_stock else None
        by_shop = history.daily_by_shop(rows, country, self.total_fn(country), end=date.fromisoformat(self.today)) if rows else {}
        lowest = history.daily_lowest(None, None, None, by_shop=by_shop)
        st = history.stats(lowest, self.today) if lowest else {}
        now = best["total"] if best else None
        n_shops = len({o["shop"]["id"] for o in in_stock})
        v = {"s": s, "offers": offers, "in_stock": in_stock, "best": best, "n_shops": n_shops, "st": st,
             "verdict": verdict(st, now), "spread": None, "drop": None, "low_ever": False, "unit": best["unit"] if best else None,
             "indexable": self.indexable(n, loc["code"], n_shops), "cat": self.cat_by_key.get(s.get("cat")),
             "rating": self.rating(n, offers)}
        if len(in_stock) >= 2:
            v["spread"] = round(in_stock[-1]["total"] - in_stock[0]["total"], 2)
        if now is not None and st.get("days", 0) >= VERDICT_MIN_DAYS:
            v["low_ever"] = now <= st["ath"] + 0.005
            if st.get("avg90") and now <= st["avg90"] * (1 - DROP_MIN):
                v["drop"] = {"pct": round((1 - now / st["avg90"]) * 100), "avg": st["avg90"]}
        best_sure = bool(best) and best["ship_known"] and all(best["total"] <= o["total"] for o in in_stock if not o["ship_known"])
        v["best_sure"], v["unknown_ship"] = best_sure, any(not o["ship_known"] for o in in_stock)
        v["photos"] = [s["img"]] if s.get("img") else []
        # what the basket keeps of this product (static/app.js): the links to the shops that have it in stock
        v["basket"] = {"n": n, "name": s["name"], "path": self.product_path(s), "img": s.get("img") or "", "size": s.get("size") or "",
                       "offers": {o["shop"]["id"]: [o["url"], 1 if o["paid"] else 0] for o in in_stock}}
        v["label"] = self.label(v)
        v["deal"] = self.deal_score(v)
        if st.get("days", 0) >= CHART_MIN_DAYS and lowest:
            v["chart"] = chart_svg(lowest, st, self.today)
            v["chart_sm"] = chart_svg(lowest, st, self.today, W=360, H=220, cls="sm")
            v["chart_json"] = chart_json(lowest, by_shop, self.shops, self.today)
        return v

    @staticmethod
    def big_spread(v):
        return bool(v["spread"] and v["best"] and v["spread"] >= SPREAD_MIN and v["spread"] >= SPREAD_SHARE * v["best"]["total"])

    @classmethod
    def label(cls, v):
        """At most one label per card: a real deal, else a price difference between shops worth knowing."""
        if v["best"] and v["low_ever"]:
            return ("Laagste prijs ooit", "green")
        if v["drop"]:
            return (f"{v['drop']['pct']}% onder gemiddeld", "green")
        if cls.big_spread(v):
            return (f"{eur(v['spread'])} verschil", "blue")
        return None

    @staticmethod
    def deal_score(v):
        if not v["best"]:
            return -1
        score = 0.0
        if v["low_ever"]:
            score += 30
        if v["drop"]:
            score += v["drop"]["pct"] * 2
        if v["spread"]:
            score += min(v["spread"] / max(v["best"]["total"], 1) * 100, 60)
        return score

    # ---------- planning: every page of a country, before any is written ----------
    def plan(self, loc, mine):
        """[(path, template, indexable, context)] for one country. Nothing is written yet: a page's twin in the other
        country (the hreflang link, the country note) is only known once both countries are planned."""
        code, country = loc["code"], loc["country"]
        shops_live = sorted({o["shop"]["name"] for v in mine.values() for o in v["in_stock"]}, key=str.lower)
        shops_all = sorted({s["name"] for s in self.shops.values() if country in s["countries"]}, key=str.lower)
        ctx = {"loc": loc, "shops_live": shops_live, "shops_all": shops_all, "n_shops": len(shops_live)}
        pages = []
        add = lambda path, tpl, indexable, **kw: pages.append((path, tpl, indexable, {**ctx, **kw}))
        with_price = [v for v in mine.values() if v["best"]]
        by_rank = sorted(with_price, key=lambda v: (v["s"].get("rank", 99999), v["s"]["name"]))
        any_indexable = any(v["indexable"] for v in mine.values())
        brands = {}
        for v in mine.values():
            brands.setdefault(v["s"]["brand"] or "Overige", []).append(v)
        brand_list = sorted(brands.items(), key=lambda kv: (-sum(1 for v in kv[1] if v["best"]), kv[0].lower()))
        by_cat = {c["key"]: [v for v in by_rank if v["s"].get("cat") == c["key"]] for c in self.categories}
        themes = []  # (theme, items): only the themes with enough products in this country
        for t in self.themes:
            items = [v for v in by_rank if v["s"].get("cat") in t["cats"] and t["rx"].search(rules.fold(v["s"]["name"] + " " + v["s"].get("bol_title", "")))]
            if len(items) >= int(self.cfg.get("theme_min_products", 3)):
                themes.append((t, items))
        theme_links = lambda cat_key, skip=None: [(t["name"], f"/{t['slug']}/") for t, _ in themes if cat_key in t["cats"] and t["slug"] != skip]
        groups = {}  # the same product in other contents
        for v in mine.values():
            key = size_key(v["s"])
            if key:
                groups.setdefault(key, []).append(v)

        # product pages
        for n, v in mine.items():
            s = v["s"]
            same_brand = sorted([x for x in brands.get(s["brand"] or "Overige", []) if x is not v and x["best"]],
                                key=lambda x: (x["s"].get("cat") != s.get("cat"), x["s"].get("rank", 99999)))
            cat = v["cat"]
            if same_brand:  # more of the same brand; a brand with one product here: the popular ones of the category
                similar, more = same_brand[:SIMILAR_MAX], (f"Meer {s['brand']}", f"Alle {s['brand']}", self.brand_path(s["brand"]))
            else:
                similar = [x for x in by_cat.get(s.get("cat"), []) if x is not v][:SIMILAR_MAX]
                more = (f"Ook populair in {lcfirst(cat['name'])}", f"Alle {lcfirst(cat['name'])}", f"/{cat['slug']}/") if cat else None
            group = groups.get(size_key(s)) or []
            add(self.product_path(s), "product.html", v["indexable"], kind="product", v=v, similar=similar if more else [], more=more,
                brand_path=self.brand_path(s["brand"]), sizes=sizes_of(v, group) if len(group) > 1 else None)

        # the start page
        spread = sorted([v for v in with_price if self.big_spread(v)], key=lambda v: -(v["spread"] / max(v["best"]["total"], 1)))[:ROW]
        drops = sorted([v for v in with_price if v["drop"] or v["low_ever"]], key=lambda v: -self.deal_score(v))[:ROW]
        seen = {id(v) for v in spread + drops}
        rows = [(c, [v for v in by_cat[c["key"]] if id(v) not in seen][:ROW]) for c in self.categories]
        add("/", "home.html", True, kind="home", spread=spread, drops=drops, cat_rows=[(c, items) for c, items in rows if items],
            brands=brand_list[:28], n_products=len(with_price), themes=[(t["name"], f"/{t['slug']}/") for t, _ in themes][:18])

        # lists: per category, per theme, per brand, the deals
        for c in self.categories:
            items = by_cat[c["key"]]
            add(f"/{c['slug']}/", "list.html", any(v["indexable"] for v in items), kind="category", title=c["name"],
                seo_title=f"{c['name']}: prijzen vergelijken", items=items, chips=theme_links(c["key"]),
                lead=f"{nl_int(len(items))} {'product' if len(items) == 1 else 'producten'} met de laagste prijs van vandaag in {loc['country_name']}.",
                desc=f"{c['name']} vergelijken in {loc['country_name']}: {len(items)} producten met de laagste prijs van vandaag, de prijs per eenheid en het prijsverloop.")
        for t, items in themes:
            cat = self.cat_by_key[t["cats"][0]]
            add(f"/{t['slug']}/", "list.html", any(v["indexable"] for v in items), kind="theme", title=t["name"], parent=cat,
                seo_title=f"{t['name']} kopen? Vergelijk prijzen", items=items, chips=theme_links(t["cats"][0], t["slug"]),
                lead=f"{nl_int(len(items))} producten met de laagste prijs van vandaag in {loc['country_name']}.",
                desc=f"{t['name']} vergelijken in {loc['country_name']}: {len(items)} producten met de laagste prijs van vandaag, de prijs per eenheid en het prijsverloop.")
        for name, items in brand_list:
            items = sorted(items, key=lambda v: (not v["best"], v["s"].get("rank", 99999)))
            n_brand = sum(1 for v in items if v["best"])
            add(self.brand_path(name), "list.html", any(v["indexable"] for v in items), kind="brand", title=name, brand=name,
                seo_title=f"{name} kopen? Vergelijk prijzen", items=items, chips=[],
                lead=f"{nl_int(n_brand)} {'product' if n_brand == 1 else 'producten'} van {name} met de laagste prijs van vandaag in {loc['country_name']}.",
                desc=f"{name} vergelijken in {loc['country_name']}: {n_brand} {'product' if n_brand == 1 else 'producten'} met de laagste prijs van vandaag, de prijs per eenheid en het prijsverloop.")
        add("/merken/", "brands.html", any_indexable, kind="brand", brands=brand_list)
        deals = sorted([v for v in with_price if self.deal_score(v) > 0], key=lambda v: -self.deal_score(v))[:60]
        add("/deals/", "list.html", bool(deals) and any(v["indexable"] for v in deals), kind="deals", title="Deals",
            seo_title="Deals van vandaag", items=deals, chips=[],
            lead="Producten die vandaag onder hun gemiddelde prijs zitten, op hun laagste prijs ooit, of waar je flink bespaart door de goedkoopste winkel te kiezen.",
            desc=f"De deals van vandaag in {loc['country_name']}: onder de gemiddelde prijs, laagste prijs ooit en de grootste prijsverschillen tussen winkels.")
        add("/zoeken/", "search.html", False, kind="search", brands=brand_list, traits=traits.FILTERS)
        add("/mandje/", "basket.html", False, kind="basket")
        add("/alarm-bevestigd/", "alarm.html", False, kind="other", done=True)
        add("/alarm-gestopt/", "alarm.html", False, kind="other", done=False)
        for path, tpl in (("/hoe-we-vergelijken/", "how.html"), ("/privacy/", "privacy.html"), ("/juridische-info/", "legal.html")):
            add(path, tpl, True, kind="other", company=company_info(self.cfg, loc))
        add("/404.html", "404.html", False, kind="other")
        index = [self.index_row(v) for v in sorted(mine.values(), key=lambda v: v["s"].get("rank", 99999))]
        return pages, index, shops_live

    def index_row(self, v):
        """search-index.json: [ean, name, brand, price, our page, photo, category key, content, shops in stock, label,
        cheapest shop, its link, sponsored, spread, deal score, rank, price per unit as text, traits (goedkoopsteapotheek/traits.py,
        space-separated), rating (average out of 5, number of ratings) or null]."""
        s, b = v["s"], v["best"]
        lab = v["label"] or ("", "")
        r = v.get("rating")
        return [s["n"], s["name"], s["brand"], b["total"] if b else None, self.product_path(s), s.get("img") or "", s.get("cat") or "",
                s.get("size") or "", v["n_shops"], lab[0], b["shop"]["name"] if b else "", b["url"] if b else "",
                1 if (b and b["paid"]) else 0, v["spread"] or 0, round(self.deal_score(v), 1), s.get("rank", 99999), unit_text(v["unit"]),
                " ".join(traits.of(s)), [round(r["avg"], 1), r["n"]] if r else None]

    def basket_data(self, country, mine):
        """mandje.json for the basket page (templates/basket.html, static/app.js): per product the shops that have it in
        stock with their price, and per shop what shipping costs, so the page can add up an order per shop.
        {"shops": {id: [name, fee or null, free from or null]}, "items": {ean: [[shop id, price], ...]}}"""
        shops, items = {}, {}
        for n, v in mine.items():
            rows = [[o["shop"]["id"], o["price"]] for o in v["in_stock"]]
            if rows:
                items[n] = rows
            for o in v["in_stock"]:
                if o["shop"]["id"] in shops:
                    continue
                rule = (self.shops.get(o["shop"]["id"]) or {}).get("countries", {}).get(country) or {}
                fee = float(rule.get("ship_fee") or 0) if rule.get("verified") else None
                free = float(rule.get("free_from") or 0) if (rule.get("verified") or rule.get("free_verified")) else None  # as ship_cost
                shops[o["shop"]["id"]] = [o["shop"]["name"], fee, free]
        return {"shops": shops, "items": items}

    # ---------- writing ----------
    def write(self, path, template, indexable, twins, **ctx):
        """twins: [(locale, indexable there)] for every country that has this page, this one included (ctx["loc"])."""
        loc = ctx["loc"]
        alternates = [{"hreflang": f"{l['lang']}-{l['country']}", "href": self.abs_url(l, path), "code": l["code"], "indexable": ok}
                      for l, ok in twins]
        shown = [a for a in alternates if a["indexable"]]
        if len(shown) > 1:
            alternates.append({**shown[0], "hreflang": "x-default"})
        here = {l["code"] for l, _ in twins}
        others = [{"loc": l, "href": self.abs_url(l, path if l["code"] in here and not path.endswith("404.html") else "/")}
                  for l in self.locales if l["code"] != loc["code"]]
        html = self.env.get_template(template).render(path=path, canonical=self.abs_url(loc, path), indexable=indexable,
                                                      alternates=alternates, others=others, site_url=self.abs_url(loc, "/"), **ctx)
        target = self.out_dir(loc) / path.lstrip("/")
        if path.endswith("/"):
            target = target / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")

    # ---------- the build ----------
    def build(self):
        if self.out.exists():
            shutil.rmtree(self.out)
        self.out.mkdir(parents=True)
        views = {l["code"]: {} for l in self.locales}
        for loc in self.locales:
            for n in self.items:
                v = self.view(n, loc)
                if v:
                    views[loc["code"]][n] = v
        plans = {l["code"]: self.plan(l, views[l["code"]]) for l in self.locales}
        known = {code: {path: ok for path, _, ok, _ in pages} for code, (pages, _, _) in plans.items()}
        for loc in self.locales:
            pages, index, shops_live = plans[loc["code"]]
            sitemap = []
            for path, tpl, ok, ctx in pages:
                twins = [(l, known[l["code"]][path]) for l in self.locales if path in known[l["code"]]]
                self.write(path, tpl, ok, twins, **ctx)
                if ok:
                    sitemap.append(self.abs_url(loc, path))
            out = self.out_dir(loc)
            (out / "search-index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            (out / "mandje.json").write_text(json.dumps(self.basket_data(loc["country"], views[loc["code"]]), ensure_ascii=False,
                                                        separators=(",", ":")), encoding="utf-8")
            self.write_meta(loc, sitemap, views[loc["code"]], shops_live)
            self.copy_assets(out)
            log.info("build %s: %d products, %d pages, %d in the sitemap, %d shops with prices", loc["code"], len(views[loc["code"]]),
                     len(pages), len(sitemap), len(shops_live))
        save_json(INDEX_STATE, {code: {n: d for n, d in seen.items() if n in self.items} for code, seen in self.state.items()}, compact=True)
        save_json(self.out / "sites.json", [{"code": l["code"], "dir": l["country"].lower(), "project": l["pages_project"], "base_url": l["base_url"]} for l in self.locales])

    def write_meta(self, loc, sitemap, mine, shops_live):
        out = self.out_dir(loc)
        lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for u in sorted(set(sitemap)):
            lines.append(f"<url><loc>{u}</loc><lastmod>{self.today}</lastmod></url>")
        lines.append("</urlset>")
        (out / "sitemap.xml").write_text("\n".join(lines), encoding="utf-8")
        (out / "robots.txt").write_text(f"User-agent: *\nDisallow: /zoeken/\nDisallow: /mandje/\nDisallow: /api/\nAllow: /\n\nSitemap: {self.abs_url(loc, '/sitemap.xml')}\n", encoding="utf-8")
        google = loc.get("google_site_verification") or ""
        if google.startswith("google"):
            (out / f"{google}.html").write_text(f"google-site-verification: {google}.html", encoding="utf-8")
        own_domain = not loc["base_url"].endswith(".pages.dev")
        (out / "_headers").write_text(
            "/*\n  X-Frame-Options: DENY\n  Content-Security-Policy: frame-ancestors 'none'; base-uri 'self'; object-src 'none'\n"
            "  Strict-Transport-Security: max-age=31536000\n  Referrer-Policy: strict-origin-when-cross-origin\n"
            "  X-Content-Type-Options: nosniff\n  Permissions-Policy: camera=(self), microphone=(), geolocation=(), payment=()\n"
            + ("\nhttps://:project.pages.dev/*\n  X-Robots-Tag: noindex\n\nhttps://:version.:project.pages.dev/*\n  X-Robots-Tag: noindex\n" if own_domain else ""),
            encoding="utf-8")
        key = env("INDEXNOW_KEY") or self.cfg.get("indexnow_key")
        if key:
            (out / f"{key}.txt").write_text(key, encoding="utf-8")
        page = lambda p: self.abs_url(loc, p)
        llms = [f"# {self.cfg['name']}", "",
                f"> Gratis prijsvergelijker voor parafarmacie in {loc['country_name']}: huidverzorging, zonnebrand, vitamines en supplementen, "
                f"babyverzorging, mondverzorging en EHBO. Per product (op EAN) de prijs bij elke winkel die we volgen, met de prijs per eenheid, "
                f"de verzendkosten en het prijsverloop. Geen apotheek en geen geneesmiddelen. Een initiatief van {(self.cfg.get('company') or {}).get('name', '')}.", "",
                f"- Producten met een prijs vandaag: {sum(1 for v in mine.values() if v['best'])}",
                f"- Winkels met prijzen: {', '.join(shops_live) if shops_live else 'nog geen'}",
                "- Prijzen komen uit de API van bol en uit de productfeeds van de winkels; we halen geen winkelpagina's op.",
                "- Via partnerlinks krijgen we een commissie; de volgorde is altijd de laagste prijs eerst.",
                "- We geven geen medisch advies en tonen geen gezondheidsclaims.", "",
                "## Belangrijkste pagina's", "", f"- [Start]({page('/')})", f"- [Deals]({page('/deals/')})", f"- [Merken]({page('/merken/')})"]
        llms += [f"- [{c['name']}]({page('/' + c['slug'] + '/')})" for c in self.categories] + [f"- [Hoe we vergelijken]({page('/hoe-we-vergelijken/')})", ""]
        (out / "llms.txt").write_text("\n".join(llms), encoding="utf-8")

    def copy_assets(self, out):
        shutil.copytree(ROOT / "static", out / "static", dirs_exist_ok=True)
        pub = ROOT / "public"
        if pub.exists():
            for f in pub.iterdir():
                if f.is_file():
                    shutil.copy2(f, out / f.name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dist")
    a = ap.parse_args()
    setup_logging()
    Site(a.out).build()


if __name__ == "__main__":
    main()
