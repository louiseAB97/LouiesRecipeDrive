# Louie's Recipe Drive

Een snelle, statische receptensite gebouwd met [Astro](https://astro.build).
De recepten staan als losse Markdown-bestanden in `src/content/recepten/` —
dat is de enige bron van waarheid voor recepten. Reacties gebruiken apart
Cloudflare D1 en Pages Functions; de receptpagina's blijven statisch.

## Benodigd

- **Node.js** — geïnstalleerd in `~/.local/node`. Zit `node` niet in je
  PATH, voeg dan deze regel toe aan `~/.zshrc` en open een nieuwe terminal:

  ```sh
  export PATH="$HOME/.local/node/bin:$PATH"
  ```

- **uv** — voor het Python-script (`status`). uv regelt zelf de
  juiste Python-versie (zie `.python-version`) en de virtuele omgeving
  (`.venv`) aan de hand van `pyproject.toml` en `uv.lock`.

## Commando's

| Commando          | Wat het doet                                                   |
| ----------------- | -------------------------------------------------------------- |
| `npm install`     | Installeert de site-afhankelijkheden (eenmalig).               |
| `npm run dev`     | Start de site lokaal op <http://localhost:4321>.               |
| `npm run build`   | Bouwt de statische site naar `dist/` (dat zet je online).      |
| `npm run preview` | Bekijkt de gebouwde versie lokaal.                             |
| `npm run status`  | Toont wat er per recept nog ontbreekt en schrijft `overzicht.json`. |
| `node --test tests/comments.test.js` | Test de reactie-API zonder live diensten. |

## Lokaal testen

1. **Opstarten:** open een terminal in deze map en run:

   ```sh
   npm run dev
   ```

   Open daarna <http://localhost:4321> in je browser. Laat de terminal open:
   zolang die draait, staat de site aan.

2. **Herladen:** niet nodig. De server houdt je bestanden in de gaten; sla
   een recept of foto op en ververs de pagina in je browser (Cmd+R).

3. **Iets klopt niet?** Kijk in de terminal waar `npm run dev` draait. Bij een
   fout in een recept staat daar welk bestand en welke regel. Zolang de fout
   er staat, toont de site de laatste versie die wél werkte.

4. **Stoppen:** klik in de terminal en druk op **Ctrl+C**.

5. **"Another astro dev server is already running"?** Er draait nog een oude
   server (of Astro denkt dat). Stop hem, of vervang hem meteen:

   ```sh
   npx astro dev stop      # oude server stoppen
   npm run dev -- --force  # of: oude negeren en opnieuw starten
   ```

   Gebruik `npx astro …` en niet `astro …`: Astro is alleen binnen dit
   project geïnstalleerd.

6. **Alles in één keer controleren:** `npm run build` bouwt de hele site en
   stopt bij de eerste fout. Handig vóór een commit of push.

### Veelvoorkomende fouten in de frontmatter

| Foutmelding                                   | Oplossing                                                        |
| --------------------------------------------- | ---------------------------------------------------------------- |
| `Expected type "number", received "string"`   | `personen` en `tijd` moeten één getal zijn: `personen: 3`, `tijd: 35`. Geen `2-3` of `5 min`. |
| `Tabs are not allowed as indentation`         | Spring in met twee spaties, niet met een tab.                    |
| `Implicit keys need to be on a single line`   | Spatie na de dubbele punt: `toelichting: \|`.                    |
| `Unexpected scalar` / iets met `*`            | Begin regels in `toelichting` met `\*` (backslash vóór de ster). |
| `Tags: kleine letters en koppeltekens`        | Tags alleen in kleine letters, bijv. `tags: [vegan, snel]`.      |

## Werkwijze

### Nederlandse en Engelse recepten bijhouden

Engelse recepten staan in `src/content/recipes/` en verwijzen met `nl:`
naar de Nederlandse slug. Als je een **gepubliceerd** Nederlands recept
wijzigt of toevoegt, werk dan ook de Engelse vertaling bij en stage
beide bestanden voor dezelfde commit. De pre-commit-hook blokkeert een
gewijzigd NL-recept zonder gestagede Engelse tegenhanger. Conceptrecepten
en `template.md` zijn uitgezonderd.
Tags blijven in beide bestanden dezelfde sleutel (ook in de URL); op de
Engelse site worden hun zichtbare namen vertaald via `src/utils/teksten.ts`.
Voeg daar bij een nieuwe tag ook een Engelse naam toe.

Bij gewijzigde paren controleert hij ook de tags (dezelfde namen,
volgorde maakt niet uit), het aantal ingrediënten, `personen`, `tijd`, `concept`
en of `intro`, `toelichting` en `prijs` in beide talen ingevuld zijn.
Oudere verschillen in tags of ingrediëntenaantal van verder ongewijzigde
recepten blijven voorlopig waarschuwingen. De hook kan **niet** bepalen of de Engelse tekst
inhoudelijk correct vertaald is: controleer ingrediënten en bereiding
zelf. `uv run scripts/check_recepten.py` toont alle huidige
verschillen; de eis om beide bestanden te stagen geldt bij een commit.

### Recept aanpassen of toevoegen

Elk recept is één bestand: `src/content/recepten/<slug>.md`. De bestandsnaam
(kleine letters, koppeltekens) wordt de URL: `/recepten/<slug>`. Bewerk de
frontmatter bovenin en de bereiding eronder (gewone Markdown).

```yaml
---
titel: Penne met room en rucola
personen: 4            # aantal personen, of null
prijs: "Circa 3 euro"  # vrij veld, of null
tags: [pasta, snel]    # kleine letters, koppeltekens, uniek
tijd: 20               # bereidingstijd in minuten (alleen het getal), of null
concept: false         # true = niet publiceren
intro: null            # persoonlijke noot; Markdown toegestaan
ingredienten:
  - Penne
  - Tofu*              # * verwijst naar de toelichting
toelichting: null      # tekst onder de ingrediënten; begint met "\* "
---

De bereiding als Markdown.
```

- **intro** — een persoonlijke noot boven de bereiding. Gebruik `intro: |`
  en laat de regels eronder met twee spaties inspringen beginnen; lege
  regels maken nieuwe alinea's.
- **toelichting** — uitleg bij een ingrediënt met `*`. Gebruik `toelichting: |` en begin
  elke regel met `\* ` (de backslash zorgt dat de ster letterlijk zichtbaar
  blijft en dat YAML niet struikelt).
- **concept: true** — het recept wordt niet gebouwd en nergens getoond.
- Velden die je niet weet: laat ze op `null` staan, haal ze niet weg.

### Foto's toevoegen

Zet foto's in `src/assets/recepten/`. De bestandsnaam bepaalt alles:

- `penne-met-room-en-rucola.jpg` → hoofdfoto
- `penne-met-room-en-rucola-2.jpg`, `-3.jpg`, … → extra foto's

Toegestane formaten: `jpg`, `jpeg`, `png`, `webp`, `avif`. Bewerk foto's naar
wens in de browser, download het resultaat en plaats het onder de Nederlandse
receptslug in `src/assets/recepten/`. Ook voor Engelse recepten worden deze
foto's gebruikt via het `nl`-veld. De site vindt, verkleint en optimaliseert
ze automatisch — er hoeft niets in de frontmatter. Geen foto's is ook prima:
de pagina bouwt dan zonder afbeelding.

**Foto tussen de stappen:** zet in de bereiding een losse regel `[foto 2]`
(met een lege regel ervoor en erna) op de plek waar foto 2 moet komen. De foto
verschijnt dan onder de stap erboven, zo breed als de staptekst en rechts
uitgelijnd. Een foto die je zo plaatst, staat niet meer bovenaan in de
galerij; foto's zonder markering blijven daar gewoon staan.

```markdown
Snijd de courgette in dunne linten.

[foto 2]

Proef of de orzo gaar is.
```

### Status bekijken

```sh
npm run status
```

Toont per recept wat ontbreekt (foto, personen, tags), hoeveel foto's er
zijn, en waarschuwt bij een `*` zonder toelichting of andersom. Schrijft
ook `overzicht.json` (automatisch gegenereerd, niet aanpassen).

## Online zetten (Cloudflare Pages)

1. Push deze repo naar GitHub.
2. Ga naar de Cloudflare-dashboard → **Workers & Pages** → **Create** →
   **Pages** → **Connect to Git** en kies de repo.
3. Instellingen: build command `npm run build`, output directory `dist`.
4. Elke `git push` naar de hoofdbranch bouwt de site dan automatisch opnieuw.
5. Voeg bij het Pages-project onder **Custom domains** `louiesrecipedrive.com`
   toe. Het domein staat al in `astro.config.mjs` (`site:`) en
   `public/robots.txt` voor canonical-links en de sitemap.
6. Controleer na publicatie de site en `https://louiesrecipedrive.com/sitemap-index.xml`.

## Reacties inschakelen

Receptpagina's worden statisch gebouwd; reacties lopen via Pages Functions
(`functions/api/`) en D1. Lokaal in `npm run dev` verschijnt tijdelijk
"Reacties zijn tijdelijk niet beschikbaar": Astro start geen Pages Functions.
Voer geen echte API-sleutels in Git in.

1. Open de aangemaakte D1-database in Cloudflare en voer de SQL uit
   `database/comments.sql` uit in de D1-console (zo nodig de `CREATE TABLE`
   en `CREATE INDEX` afzonderlijk). Dit maakt uitsluitend nieuwe tabellen/
   indexen aan. Koppel de database daarna aan het **Pages-project** onder
   **Settings → Bindings → Add → D1 database** met bindingnaam `COMMENTS_DB`.
2. Zet onder **Settings → Variables and Secrets** van hetzelfde Pages-project:
   `TURNSTILE_SITE_KEY` (gewone variabele; openbare widgetkey);
   `TURNSTILE_SECRET` (secret; **niet** de sitekey);
   `RESEND_API_KEY` (secret; Sending access);
   `COMMENTS_FROM_EMAIL` (gewone variabele, bijv.
   `Louie <reacties@mail.louiesrecipedrive.com>`). Het afzenderdomein moet
   in Resend Verified zijn. Turnstile moet `louiesrecipedrive.com` als
   toegestane hostname hebben.
3. Genereer lokaal een lange willekeurige beheersleutel met
   `openssl rand -hex 32`. Voeg de uitvoer **alleen** in Cloudflare toe als
   secret `COMMENTS_ADMIN_KEY` (niet in een bestand of chat). Bewaar hem in
   je wachtwoordmanager: zonder deze sleutel kun je niet modereren.
4. Deploy opnieuw (een push naar de hoofdbranch of **Retry deployment**).
   De binding en variabelen zijn pas na een nieuwe deployment beschikbaar.
   Test een reactie op de site: deze blijft verborgen tot je hem goedkeurt.
   Open `/beheer/reacties`, voer de beheersleutel in, keur de reactie goed
   en plaats een antwoord. Als de afzender mailmeldingen heeft aangevinkt,
   verstuurt Resend dan een eenmalige link naar je antwoord. Bij een mislukte
   mail verschijnt in het beheer de knop om het opnieuw te proberen.

Zet desgewenst via Cloudflare WAF een rate-limit op `/api/comments`.
De API verifieert Turnstile server-side; zonder geldige token wordt niets
opgeslagen. E-mailadressen worden na een verzonden melding of afwijzing
gewist; na zes maanden worden resterende adressen bij het eerstvolgende
bezoek aan het beheer opgeruimd. Controleer de beheerlijst daarom regelmatig.
De beheersleutel mag nooit aan bezoekers worden gegeven; het beheer is
niet gelinkt vanuit de site, maar de URL zelf is niet geheim.

## Structuur

```text
scripts/status.py         statusscript   → npm run status
scripts/check_recepten.py controle op receptconventies en NL/EN-overeenkomst
fotos/                    eerder bewaarde originelen/werkversies (alleen lokaal)
tests/                    pytest-tests → uv run pytest
tests/comments.test.js     tests voor de reactie-API → node --test tests/comments.test.js
database/comments.sql      D1-schema voor reacties
functions/api/             Cloudflare Pages Functions voor reacties en beheer
src/content/recepten/     de recepten (Markdown, bron van waarheid)
src/assets/recepten/      receptfoto's (naamgeving: <slug>.jpg, <slug>-2.jpg)
src/styles/               design tokens + basisstijl (kleuren, fonts, maten)
src/layouts/              Basis.astro (alles) en Recept.astro (receptpagina)
src/components/           bouwblokken (galerij, ingredienten, kaart, slots, ...)
src/pages/                routes: /, /recepten, /recepten/<slug>, /tags,
                          /tag/<naam>, /zoeken, /over, /privacy, 404
overzicht.json            gegenereerd door `npm run status` (niet bewerken)
```

## Later (al voorbereid)

- **Affiliate/advertenties**: herkenbare slot-componenten
  (`AffiliateSlot`, `NieuwsbriefBlok`) — centraal aan te passen.
- **Analytics**: privacyvriendelijk (Plausible/Umami), geen cookiebanner nodig.
- **Zoeken**: nu simpel in de browser; later uit te breiden met Pagefind.
