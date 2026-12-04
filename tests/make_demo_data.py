"""Demo data for a local build and the tests: a small catalogue with prices at several shops and 45 days of history.

GA_DATA=/tmp/demo python tests/make_demo_data.py
GA_DATA=/tmp/demo python -m goedkoopsteapotheek.build --out /tmp/site

The EANs start with 200: that range is for a shop's own internal use, so no real product has them. Prices are made up;
nothing here is published.
"""
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from goedkoopsteapotheek import history  # noqa: E402
from goedkoopsteapotheek.util import DATA, save_json, slugify  # noqa: E402

PRODUCTS = [  # brand, name without brand, content text, quantity, unit, category, base price
    ("La Roche-Posay", "Effaclar Duo+M Crème", "40 ml", 40, "ml", "gezicht", 17.5),
    ("La Roche-Posay", "Cicaplast Baume B5+", "100 ml", 100, "ml", "lichaam", 16.9),
    ("La Roche-Posay", "Anthelios UVMune 400 onzichtbare fluide SPF50+", "50 ml", 50, "ml", "zon", 19.9),
    ("CeraVe", "Hydraterende Reinigingscrème voor normale tot droge huid", "473 ml", 473, "ml", "gezicht", 16.5),
    ("CeraVe", "Hydraterende Lotion voor droge tot zeer droge huid", "473 ml", 473, "ml", "lichaam", 17.9),
    ("Eucerin", "UreaRepair Plus 10% Urea Bodylotion voor de zeer droge huid", "400 ml", 400, "ml", "lichaam", 24.9),
    ("Eucerin", "Hyaluron-Filler Dagcrème SPF 30", "50 ml", 50, "ml", "gezicht", 34.9),
    ("Eucerin", "Sun Oil Control Gel-Crème SPF50+", "50 ml", 50, "ml", "zon", 18.5),
    ("Vichy", "Minéral 89 Hyaluronzuur Booster Serum", "50 ml", 50, "ml", "gezicht", 27.5),
    ("Avène", "Cicalfate+ Herstellende Beschermende Crème", "40 ml", 40, "ml", "gezicht", 11.9),
    ("Bioderma", "Sensibio H2O Micellair Water voor de gevoelige huid", "500 ml", 500, "ml", "gezicht", 14.9),
    ("Nivea", "Soft Crème", "2 x 300 ml", 600, "ml", "lichaam", 9.9),
    ("Davitamon", "Vitamine D3 Olie", "25 ml", 25, "ml", "supplementen", 8.9),
    ("Davitamon", "Junior Vitamine D vanaf 3 jaar citroensmaak", "150 smelttabletten", 150, "st", "supplementen", 7.5),
    ("Lucovitaal", "Magnesium Citraat 400 mg", "120 tabletten", 120, "st", "supplementen", 12.9),
    ("Solgar", "Vitamine D3 25 mcg/1000 IE", "100 softgels", 100, "st", "supplementen", 13.9),
    ("Orthica", "Magnesium 400 Bisglycinaat", "120 tabletten", 120, "st", "supplementen", 29.9),
    ("Metagenics", "Probactiol Duo", "60 capsules", 60, "st", "supplementen", 31.5),
    ("Centrum", "Women 50+ Multivitaminen", "90 tabletten", 90, "st", "supplementen", 21.9),
    ("Mustela", "Vitamin Barrier Luiercrème", "100 ml", 100, "ml", "baby", 9.5),
    ("Zwitsal", "Billendoekjes Sensitive 0% parfum", "12 x 57 stuks", 684, "st", "baby", 14.9),
    ("Elmex", "Anti-Cariës Tandpasta", "2 x 75 ml", 150, "ml", "mond", 6.9),
    ("Sensodyne", "Repair & Protect Tandpasta", "75 ml", 75, "ml", "mond", 5.9),
    ("Hansaplast", "Universal Pleisters", "40 stuks", 40, "st", "ehbo", 4.5),
    ("Braun", "ThermoScan 7+ Oorthermometer", "", None, "", "ehbo", 49.9),
    ("Omron", "M3 Comfort Bloeddrukmeter", "", None, "", "ehbo", 64.9),
]
SHOPS = {"BE": ["bol", "farmaline", "pharmamarket", "newpharma"], "NL": ["bol", "farmaline", "pharmamarket", "newpharma", "deonlinedrogist"]}
FACTOR = {"bol": 1.0, "farmaline": 0.94, "pharmamarket": 0.9, "newpharma": 0.96, "deonlinedrogist": 0.92}
SITE = {"bol": "https://www.bol.com/be/nl/p/demo/", "farmaline": "https://www.farmaline.be/", "pharmamarket": "https://www.pharmamarket.be/",
        "newpharma": "https://www.newpharma.be/", "deonlinedrogist": "https://www.deonlinedrogist.nl/"}
COLORS = ["#9fd3c7", "#9fb7d6", "#e8c98a", "#b8a1d1", "#a8cfb9", "#e4a98b", "#c7c7c7", "#f0c3d3"]


def ean13(i):
    n = f"200{i:09d}"
    return n + str((10 - sum((3 if k % 2 else 1) * int(c) for k, c in enumerate(n)) % 10) % 10)  # a valid check digit


def pack_png(path, color, label):
    """A simple picture of a pack for the demo (Pillow), so the cards are not empty."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (480, 360), "white")
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([205, 36, 275, 76], radius=8, fill="#0e4d45")
    d.rounded_rectangle([170, 72, 310, 330], radius=22, fill=color)
    d.rounded_rectangle([188, 170, 292, 240], radius=8, fill="white")
    d.text((240, 205), label[:12], fill="#0e4d45", anchor="mm")
    img.save(path)


def main():
    rnd = random.Random(42)
    today = datetime.now(timezone.utc).date()
    stamp = datetime.now(timezone.utc).replace(microsecond=0)
    imgdir = DATA / "demo-img"
    imgdir.mkdir(parents=True, exist_ok=True)
    items, offers = {}, {}
    for i, (brand, core, size, qty, unit, cat, base) in enumerate(PRODUCTS):
        n = ean13(i)
        name = " ".join(x for x in (brand, core, size) if x)
        pack_png(imgdir / f"{n}.png", COLORS[i % len(COLORS)], core)
        items[n] = {"n": n, "ean": n, "name": name, "brand": brand, "cat": cat, "root": cat, "qty": qty, "unit": unit, "size": size,
                    "img": f"/demo/{n}.png", "slug": slugify(name), "rank": i, "bol_title": name, "seen": today.isoformat()}
        for country, shops in SHOPS.items():
            here = [s for s in shops if rnd.random() < 0.8] or ["bol"]
            obs = []
            for d in range(45, -1, -1):
                day = (today - timedelta(days=d)).isoformat()
                trend = 1 + 0.06 * (rnd.random() - 0.5) + (0.05 if d > 20 else 0) - (0.07 if (i % 4 == 0 and d < 3) else 0)
                day_obs = []
                for s in here:
                    price = round(base * trend * FACTOR[s] * (1 + 0.04 * (rnd.random() - 0.5)), 2)
                    in_stock = not (s == "newpharma" and i % 5 == 0)
                    day_obs.append({"n": n, "shop": s, "country": country, "price": price, "in_stock": in_stock})
                history.record(n, day_obs, day)
                obs = day_obs
            for o in obs:
                extra = {"via": "api", "partner": True} if o["shop"] == "bol" else {"via": "feed"}
                offers.setdefault(n, {}).setdefault(country, {})[o["shop"]] = {**o, "currency": "EUR", "url": SITE[o["shop"]] + "?demo=" + n,
                                                                               "ts": stamp.isoformat(), "extra": extra}
    save_json(DATA / "catalog.json", {"built": stamp.isoformat(), "source": "demo", "parser": 1, "items": items})
    save_json(DATA / "latest.json", {"offers": offers, "checked": {}, "updated": stamp.isoformat()})
    print(f"demo data in {DATA}: {len(items)} products")


if __name__ == "__main__":
    os.environ.setdefault("GA_DATA", str(DATA))
    main()
