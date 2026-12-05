# GoedkoopsteApotheek: bouwplan en stand van zaken

Werknotities voor wie verder bouwt (ook Claude na een onderbreking). Beslissingen staan vast tenzij Marvin ze wijzigt.

## Beslissingen (3 en 4 dec 2026)
- Naam GoedkoopsteApotheek, domeinen goedkoopsteapotheek.be en .nl (gekocht bij Junda op 4 dec 2026, DNS bij Cloudflare).
  Geen .com: Marvin koos twee landdomeinen.
- Elk land is een eigen site op zijn eigen domein, met dezelfde adressen. Hreflang tussen de twee; een melding voor wie
  uit het andere land komt (tijdzone van het toestel), nooit een doorverwijzing.
- Basis: Eau de Prix (zelfde pijplijn). Pakketnaam `goedkoopsteapotheek`, gegevens op de tak `data`.
- Sleutels: Marvin koos op 4 dec voor eigen sleutels in deze repo (CLOUDFLARE_API_TOKEN, BOL_CLIENT_ID,
  BOL_CLIENT_SECRET), niet de sleutels van de Eau de Prix-repo.
- Productsleutel = EAN-13. Catalogus alleen uit merken van `config/brands.json`.
- Adressen liggen vast zodra de site in Google staat (slug per product wordt nooit meer gewijzigd; `--reslug` alleen
  ervoor).

## Juridische grenzen (dubbele review van 4 dec 2026: Feitencontroleur + SEO-specialist)
- Alleen parafarmacie: huidverzorging, zonnebrand, vitamines en supplementen, baby, mondverzorging, pleisters en
  hulpmiddelen (thermometers, bloeddrukmeters).
- Nooit geneesmiddelen, ook niet zonder voorschrift: een vergelijker met commissie is publieksreclame (Richtlijn
  2001/83 art. 86; NL: CPG, vooraf goedkeuring en geen prijsaanbiedingen; BE: melding vooraf, KB 7 april 1995).
- Geen zuigelingenmelk (Verordening 2016/127 art. 10).
- Geen gezondheidsclaims: alleen merk, naam, inhoud en prijs; geen productteksten van winkels (Verordening 1924/2006,
  BE KB 17/4/1980, NL CAG). Thema's per merk, soort product, huidtype en ingrediënt, nooit per kwaal.
- Zichtbare commissiemelding bij elke knop die een partnerlink is, en een pagina over de rangschikking
  (ACM, art. 6:193e-f BW; BE: omzetting van de Omnibus-richtlijn). Elke pagina toont hoeveel winkels we vergelijken en
  wanneer de prijzen bijgewerkt zijn.
- Overal: "Prijsvergelijker, geen apotheek", geen medisch advies. Geen apothekerskruis in het logo.
- Colofon: naam, rechtsvorm, zetel, ondernemingsnummer, btw-nummer, RPR en e-mail.

## Bronnen
- bol Marketing Catalog API: categorieën opgezocht op bol.com op 4 dec 2026 (zie `config/site.json`). Bewust niet:
  zelfzorgproducten (12559), ontsmettingsmiddelen (12601), CBD (50338), sportvoeding (14693), babyvoeding.
- Partnerprogramma's (aan te vragen zodra de site live is): Farmaline (Awin, BE), PharmaMarket BE en NL (Daisycon,
  16143 en 16144), Newpharma BE en NL en De Online Drogist (TradeTracker, met Marvins account), bol (website toevoegen
  voor de site-ID's). Drogisterij.net: geen programma gevonden.
- Verzendkosten per winkel pas invullen in `config/shops.json` als ze op de site van de winkel zijn nagekeken.

## Later (niet nu)
- Catalogus uitbreiden met producten die in minstens twee winkelfeeds zitten (dan de indeling van de winkels gebruiken
  om geneesmiddelen te weren).
- Luiers, haarverzorging, zelfzorghulpmiddelen (neussprays op zeewater, luizenmiddelen) na een aparte controle.
- Frans voor België.

## Eerste echte ronde (4 dec 2026) en wat ze leerde
- bol gaf 10.515 producten van 140 van de 154 merken; 191 tegengehouden (Bepanthen, A.Vogel, Valdispert, Dettol,
  melatonine, CBD, cadeausets). Geen geneesmiddel of zuigelingenmelk in de catalogus gevonden.
- Bijgestuurd (regels v2, `PARSER = 2`, alles opnieuw gelezen zonder bol-oproepen, adressen opnieuw gemaakt):
  - Niet meer in de catalogus: pakken die een verkoper op bol zelf samenstelt (titel begint met "6 x ..."), bundels van
    twee producten, sets en pakketten. Geen apotheek verkoopt dat pak, dus er valt niets te vergelijken. Blijft: 8.884.
  - Grijze zone erbij: rode gist rijst (monacoline), 5-HTP, middelen tegen voetschimmel, kalknagel, wratten en eelt-
    en likdoornpleisters, supplementen die naar een klacht heten.
  - Namen: als het eerste deel van de titel alleen zegt wat het is ("Colgate - Tandpasta - Max White - Optic"), komen
    de delen erna in de naam. Claims als "om een normale bloeddruk te behouden" en "bij vermoeidheid" vallen weg.
  - Inhoud: milliliter, vegacaps, VCP, "60 vegetarische capsules", "400 ml x 6". Maten van pleisters blijven in de naam.
  - Australian Gold van de merkenlijst: bijna alleen zonnebankcrèmes, geen apotheekmerk, en het stond bovenaan Zonnebrand.
  - Categorie volgt de woorden van de titel (pleister = EHBO, baby, gezicht of lichaam): bol zet een product op
    meer dan één plank.
- Een ronde haalt nu 25 minuten prijzen op (was 10): 8.884 producten x 2 landen vragen ongeveer 100 minuten per dag.
- Zolang alleen bol prijzen levert, staat geen productpagina of lijst in Google (regel van 2 winkels). De sitemap telt
  dan 4 pagina's. Dat verandert vanzelf met de eerste goedgekeurde winkelfeed.
- Een winkelfeed die een groot deel van onze producten onder een categorie met 'geneesmiddel' zet (meer dan 10 en
  meer dan 5%), noemt een afdeling en geen geneesmiddel: dan haalt de categorie niets van de site, de titel wel.
- Nog na te kijken: 14 merken zonder product (o.a. Solgar, Physiogel, HiPP, Huggies, Ladival): staan ze anders op bol?

## Stand
- [x] Repo, code, tests, proefbouw met demodata nagekeken (desktop en mobiel) - 4 dec 2026
- [x] Beide Pages-projecten, DNS en de gedeelde KV staan er; beide domeinen zijn actief (4 dec 2026)
- [x] Cloudflare (4 dec 2026): www naar het hoofddomein (301), info@ van beide domeinen naar Marvins Gmail,
      Web Analytics en Crawler Hints aan. DNSSEC bewust niet: weinig winst voor deze site, en een fout DS-record
      bij Junda maakt het domein onbereikbaar.
- [x] Search Console (4 dec 2026): domeinproperty voor .be en .nl, bevestigd met een TXT-record in Cloudflare
      (laten staan), sitemap van beide ingediend.
- [x] Bing Webmaster (4 dec 2026): beide sites toegevoegd (BingSiteAuth.xml), sitemaps ingediend.
- [x] bol: site-ID's 1567436 (.be) en 1567443 (.nl) in `config/shops.json` (status bij bol: Nieuw); Marvin plakte
      BOL_CLIENT_ID en BOL_CLIENT_SECRET opnieuw, bol aanvaardt ze.
- [x] Eerste echte ronde gedraaid, catalogus en namen nagekeken, regels bijgestuurd (zie hierboven). Na de tweede
      ronde: 2.595 producten met prijs in België, 3.007 in Nederland; de rest volgt in de volgende rondes.
      Na de ronde van 15.00 uur UTC (met De Online Drogist): België 4.987 producten met prijs, 2.819 aanbiedingen
      van De Online Drogist, 1.209 pagina's in de sitemap (IndexNow nam er 1.205 aan); Nederland 3.767 producten,
      alleen bol, 4 pagina's in de sitemap.
- [ ] Partnerprogramma's (4 dec 2026):
  - Awin (publisher 3152573): beide domeinen als promotieruimte toegevoegd; Farmaline BE (110550) aangevraagd, in
    afwachting. Er is op Awin alleen een Farmaline BE-programma gevonden. De profieltekst van het account is op
    4 dec herschreven: Mavitec BV met drie prijsvergelijkers (Clikkaboo, Eau de Prix, GoedkoopsteApotheek), geen
    geneesmiddelen, geen kortingscodes of cashback. Promotietype blijft Vergelijker (primair), de primaire site
    blijft clikkaboo.com.
  - TradeTracker (account 341725): affiliatesite 525969 (.be, België, bevestigd met de meta-tag) en 525970 (.nl,
    Nederland), beide onder beoordeling. Newpharma.be (campagne 41229, 8%) aangevraagd voor 525969. Nederland kan
    pas gekozen worden als 525970 aanvaard is: dan de site bevestigen (meta in `loc.verification_meta` van nl-nl)
    en Newpharma NL en De Online Drogist aanvragen.
  - Daisycon (4 dec 2026): media 456824 (GoedkoopsteApotheek.be, België) en 456829 (GoedkoopsteApotheek.nl,
    Nederland) aangemaakt als Vergelijker / Shoppingportal en bevestigd met de meta van het account. Beide wachten
    nog op keuring door Daisycon zelf (zoals Eau de Prix, 456339). PharmaMarket BE (16143) en NL (16144)
    aangevraagd: een aanvraag bij de ene campagne staat meteen ook bij de andere, dus beide media staan bij beide
    op 'Aangevraagd'. Voorwaarden: 1, 2 of 4% naargelang de categorie (verzorging, voeding en supplementen, baby,
    dieren 4%; wondzorg, thuiszorg, natuur 1%; de rest 2%), cookie 30 dagen, keuring van een verkoop tot 61 dagen,
    vergelijkers toegestaan. Feeds: Algemeen (nl-BE) 24.172 producten, Algemeen (NL) 28.731. De feedlink volgt na
    de goedkeuring; staat er geen sleutel in, dan mag hij als "url" in `config/shops.json`.
  - Marvin zei op 4 dec ja op extra winkels. Pazzox.be BENL (33955, Apotheek Dessein, 5% bestaande en 7% nieuwe
    klanten, geen commissie op babyvoeding en geneesmiddelen) aangevraagd voor 525969: onder beoordeling.
    Neapharma.be (33718) niet aangevraagd: het is een merk van sportvoeding, geen apotheek.
  - De Online Drogist: campagne 10063 staat ook op TradeTracker België en aanvaardde 525969 meteen (4 dec 2026,
    6,65%). De feed (27.900 producten, dagelijks) staat als link in `config/shops.json` (geen sleutel in de link) en
    levert prijzen voor België; verzending nagekeken op hun site (3,95 euro, gratis vanaf 25 euro, ook naar België).
    Dit is de eerste tweede winkel: vanaf nu komen Belgische productpagina's met twee winkels in Google en liggen
    hun adressen vast.
  - TradeTracker-feedlinks bevatten geen sleutel (alleen site- en feed-ID). Ze mogen dus in `config/shops.json`
    ("url") in plaats van in een geheim: geen stap voor Marvin.
  - Ronde 2 van de aanvragen (4 dec 2026, Marvin: "ze allemaal"), na een zoektocht op Awin, Daisycon en
    TradeTracker België:
    - Awin, alle vier in behandeling: Pazzox NL (24313, enkel Nederland; bevestigingsratio maar 9,7%),
      Babydrogist NL (FamilyBlend), Holland & Barrett BE en Holland and Barrett NL. Promotieruimte telkens het
      domein van het land.
    - Daisycon, nog aan te vragen zodra Marvin opnieuw ingelogd is (sessie verlopen): Plein.nl (3366, 6%, feed
      40.621 producten), Plein.be (14720, 6%, 34.109), 24Pharma NL (14296, 2,5%, 2.759) en BE (11966, 2,5%, 4.432;
      geen commissie op geneesmiddelen, Louis Widmer en Kijimea), Vitaminstore, Vitamines.com, BrandSaver BE en NL.
      Plein en 24Pharma laten vergelijkers toe.
    - Later via TradeTracker Nederland (na aanvaarding van 525970): De Online Drogist NL, Newpharma NL,
      Drogist.nl (volgens affi.io open, tot 12%; nog te bevestigen).
    - Niet mogelijk: Apotheek Online (programma op Daisycon gesloten), Medibib (alleen nog via Sale Gains, waar we
      geen account hebben). Optiphar, Kruidvat, Etos, Viata en Medi-Market staan niet in de gezondheidslijsten
      van de drie netwerken.
- [ ] Na elke goedkeuring: het feedgeheim (Marvin plakt het in GitHub), verzendkosten van de winkel nakijken en in
      `config/shops.json` zetten. Farmaline meldt in zijn programma: gratis levering vanaf 39 euro (nog nakijken
      op farmaline.be).

## Functies van 5 dec 2026 ("Bouw alles binnen opus")
- [x] Beoordelingen per product: `goedkoopsteapotheek/ratings.py` (bol /products/{ean}/ratings, elk product om de
      14 dagen, 4 minuten per ronde; eerste ronde: 701 gevraagd, 478 met beoordelingen) en de eigen kolommen van een
      winkelfeed (`sources/feed.py rating`). Getoond vanaf 5 beoordelingen, gewogen gemiddelde, met de bronnen en de
      melding dat we ze niet controleren (Omnibus). Geen reviewteksten (gezondheidsclaims), geen aggregateRating in
      schema.org (Google-richtlijn: geen beoordelingen van andere sites). bol telt beoordelingen soms samen voor een
      hele reeks (Oral-B iO 6, iO 10 en Pro Kids: dezelfde 1.668): zo'n cijfer tonen we niet als het andere producten
      zijn (merk + eerste twee woorden verschillen), wel met "alle uitvoeringen samen" als het andere formaten zijn.
- [x] Andere formaten op de productpagina (zelfde merk en naam, andere inhoud) met prijs per eenheid; adressen blijven.
- [x] "Gratis vanaf" bij de winkels die het op hun eigen site zeggen (bol, De Online Drogist).
- [x] Mandje (`/mandje/`, `mandje.json`, localStorage): per winkel het totaal van wat ze heeft, met verzending op de
      hele bestelling; partnerlinks gemeld; noindex en niet in robots.
- [x] Streepjescode scannen: BarcodeDetector, anders ZXing 0.21.3 (Apache 2.0, `static/vendor`, pas geladen bij het
      scannen); Permissions-Policy camera=(self). End-to-end getest met een nepcamera (CeraVe-streepjescode).
- [x] Filters op de zoekpagina: huidtype, ingrediënt, SPF, parfumvrij, met beoordelingen (`traits.py`: alleen wat in
      de naam staat; nooit een aandoening).
- [x] Prijsalarm per product (`functions/api/alerts`, `goedkoopsteapotheek/alerts.py` na de publicatie van een
      ronde). Aan zodra het geheim BREVO_API_KEY bestaat: dan zet de Cloudflare-stap Brevo klaar voor
      alarm@goedkoopsteapotheek.be (domein, DNS, authenticatie, testmail) en verschijnt het formulier.
- [ ] Marvin: BREVO_API_KEY plakken (dezelfde sleutel als Clikkaboo kan). Brevo gratis: 300 mails per dag voor de
      drie sites samen.
- [ ] Look en logo: Marvin kiest een richting op de keuzepagina; daarna bouwen.
- Let op: de geplande rondes van GitHub lopen soms uren te laat (de ronde van 19.47 UTC op 4 dec startte om 22.45,
  die van 5.47 UTC op 5 dec was er om 7.30 nog niet). Een push met [ronde] start er meteen een.
