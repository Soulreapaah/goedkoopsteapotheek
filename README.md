# GoedkoopsteApotheek

Gratis prijsvergelijker voor parafarmacie in België (goedkoopsteapotheek.be) en Nederland (goedkoopsteapotheek.nl), een
initiatief van Mavitec BV. Geen apotheek: de site verkoopt niets, geeft geen advies en toont geen geneesmiddelen.
Zelfde basis als Clikkaboo en Eau de Prix: elke ronde haalt GitHub Actions de prijzen op, bouwt de sites als gewone
HTML-pagina's en zet ze op Cloudflare Pages. De verzamelde gegevens staan op de tak `data`.

## Zo werkt het
1. **Catalogus** (`python -m goedkoopsteapotheek.catalog`, wekelijks): via de Marketing Catalog API van het
   bol-partnerprogramma de populairste producten per categorie (`config/site.json` > `catalog.roots`) en per merk van
   `config/brands.json` een zoekopdracht binnen de categorieën van dat merk. Alleen merken van die lijst komen erin.
   Per product: EAN, merk, een opgeschoonde naam (zonder verkooppraat en zonder gezondheidsclaims), inhoud en foto.
2. **Wat nooit op de site komt** (`goedkoopsteapotheek/rules.py`): geneesmiddelen (ook zonder voorschrift),
   zuigelingenmelk, CBD, melatonine, ontsmettingsmiddelen, afslank- en potentiemiddelen en giftsets. Wat de regels
   tegenhouden, staat in `data/blocked.json` en blijft overal weg. Deelt een winkel in haar feed een product van ons in
   als geneesmiddel, dan verdwijnt het van de site.
3. **Prijzen** (`python -m goedkoopsteapotheek.collect`, 4 keer per dag): bol via de API (per EAN), de andere winkels via
   hun productfeed bij Awin, Daisycon of TradeTracker (één download per ronde, gekoppeld op EAN). Geen crawler.
4. **Sites** (`python -m goedkoopsteapotheek.build --out dist`): `dist/be/` en `dist/nl/`, elk voor zijn eigen domein en
   met dezelfde adressen (`/product/<naam>-<ean>/`, `/merk/<merk>/`, `/<categorie>/`, `/<thema>/`). Hreflang en de
   landmelding wijzen naar dezelfde pagina op het andere domein; niemand wordt doorgestuurd. Een productpagina gaat pas
   in Google vanaf 2 winkels en blijft er 7 dagen in als een winkel wegvalt (`data/index_state.json`).
5. **Publiceren**: `goedkoopsteapotheek.cloud` maakt per land een Cloudflare Pages-project
   (`goedkoopsteapotheek-be`, `goedkoopsteapotheek-nl`), koppelt het domein en de gedeelde opslag voor de anonieme
   doorkliks; wrangler zet beide sites online.

## Eenmalig instellen (GitHub: Settings > Secrets and variables > Actions)
- `CLOUDFLARE_API_TOKEN`: Cloudflare-token met Account / Cloudflare Pages / Edit, Account / Workers KV Storage / Edit,
  Zone / Zone / Read en Zone / DNS / Edit (alle zones).
- `BOL_CLIENT_ID` en `BOL_CLIENT_SECRET`: de API-sleutels van het bol-partneraccount (dezelfde als bij Clikkaboo en
  Eau de Prix).
- Later, per goedgekeurd partnerprogramma: `AWIN_FEED` (de link uit Awin > Create-a-Feed, met de kolommen
  `merchant_category` en `category_name` erbij), `DAISYCON_FEED`, `TT_NEWPHARMA_BE`, `TT_NEWPHARMA_NL`,
  `TT_DEONLINEDROGIST_NL`.
- De site-ID's van bol (één per land, uit het partneraccount) zijn geen geheim: ze staan in `config/shops.json`
  (`bol_site_id`). Zonder krijgen bol-prijzen een gewone link, zonder commissie en zonder het label "Partnerlink".

## Een ronde starten
- Vanzelf: 4 keer per dag (zie `.github/workflows/site.yml`).
- Een push naar `main` herbouwt de sites met de laatste prijzen. Met `[ronde]` in de commitboodschap haalt hij ook
  prijzen op, met `[catalogus]` ververst hij ook de catalogus, met `[reslug]` krijgt elk product een nieuw adres uit
  zijn naam (alleen zolang de site nog niet in Google staat).

## Lokaal testen
```
pip install -r requirements.txt pytest
python -m pytest -q
GA_DATA=/tmp/demo python tests/make_demo_data.py
GA_DATA=/tmp/demo python -m goedkoopsteapotheek.build --out /tmp/site
cd /tmp/site/be && python -m http.server 8000
```
De demo gebruikt verzonnen prijzen en EAN's uit de reeks 200 (die bestaan niet als echt product).

## Overzicht
- `goedkoopsteapotheek/`: catalogus, regels, prijzen (`sources/bolapi.py`, `sources/feed.py`), geschiedenis, sites
  bouwen, Cloudflare, IndexNow, doorkliks
- `config/`: `site.json` (landen, categorieën, thema's), `brands.json` (toegelaten merken), `shops.json` (winkels)
- `templates/`, `static/`: de pagina's; `static/base.css` is het ontwerp van Clikkaboo, `static/apotheek.css` de kleuren
- `functions/api/clicks`: telt anoniem de doorkliks naar winkels (Cloudflare Pages Function)
- `tools/make_icons.py`: maakt de iconen en de deelafbeelding in `public/`
- `PLAN.md`: beslissingen, juridische grenzen en stand van zaken
