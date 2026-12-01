# Louie's Recipe Drive

Een snelle, statische receptensite gebouwd met [Astro](https://astro.build).
De recepten staan als losse Markdown-bestanden in `src/content/recepten/` —
dat is de enige bron van waarheid. Er is geen database en geen server.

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

Toegestane formaten: `jpg`, `jpeg`, `png`, `webp`, `avif`. De site vindt,
verkleint en optimaliseert ze automatisch — er hoeft niets in de frontmatter.
Geen foto's is ook prima: de pagina bouwt dan zonder afbeelding.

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

### Nieuw recept + foto klaarzetten (skill)

In Devin: plak je foto in de chat en typ bijvoorbeeld

```text
/recept-klaarzetten mijn-shakshuka marmer
```

De skill maakt `src/content/recepten/mijn-shakshuka.md` aan (op
`concept: true`; ingrediënten en bereiding vul je zelf in), bewaart het
origineel, verbetert de foto en snijdt hem bij naar 3:4 met het gerecht in het
midden. Elke foto krijgt een vaste, subtiele verbetering (witbalans,
belichting, helderheid, scherpte; zonder AI, instelbaar onder `verbeteren` in
`config.yml`). Alleen met `hout` of `marmer` gaat de foto daarna naar OpenAI
voor een nieuwe achtergrond; met `geen` wordt er geen AI gebruikt.

Eenmalig nodig voor `hout`/`marmer`: kopieer `.env.example` naar `.env` en vul
je `OPENAI_API_KEY` in. De prompts per achtergrondstijl, de verhouding en de
paden staan in `config.yml`.

Elke foto heeft drie versies:

| Map                    | Wat                                            | In git? |
| ---------------------- | ---------------------------------------------- | ------- |
| `fotos/origineel/`     | onbewerkte foto, wordt nooit aangepast         | nee     |
| `fotos/werk/`          | verbeterd (en eventueel nieuwe achtergrond)    | nee     |
| `src/assets/recepten/` | bijgesneden; dit gebruikt de site              | ja      |

Zelf bijsnijden of terugdraaien kan ook zonder skill:

```sh
npm run foto -- bijsnijden mijn-shakshuka --links 15 --rechts 6   # % per kant
npm run foto -- bijsnijden mijn-shakshuka --midden 50 45          # gerecht op 50%/45% centreren
npm run foto -- herstel mijn-shakshuka                            # bijsnijden ongedaan maken
npm run foto -- herstel mijn-shakshuka --zonder-achtergrond       # terug naar het origineel
npm run foto -- info mijn-shakshuka                               # versies en afmetingen
```

Bijsnijden gaat altijd uit van de werkversie, dus je kunt onbeperkt opnieuw
proberen. Gebruik `--nummer 2` voor een extra foto (`<slug>-2.png`). Heb je
een foto die nog niet via de skill is gegaan, sla hem dan eerst op als
origineel en maak een werkversie:

```sh
npm run foto -- plak mijn-shakshuka --van ~/Downloads/foto.jpg
npm run foto -- achtergrond mijn-shakshuka               # alleen vaste verbetering (stijl geen)
npm run foto -- achtergrond mijn-shakshuka --stijl hout   # plus nieuwe achtergrond via OpenAI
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
5. Pas daarna het domein in `astro.config.mjs` (`site:`) en `public/robots.txt`
   aan naar je eigen domein, en commit opnieuw.

## Structuur

```text
scripts/status.py         statusscript   → npm run status
scripts/foto_klaarzetten.py  foto's klaarzetten → npm run foto -- <commando>
.devin/skills/            Devin-skill /recept-klaarzetten
config.yml                instellingen voor foto_klaarzetten (paden, verhouding, prompts)
fotos/                    originelen en werkversies van foto's (alleen lokaal)
tests/                    pytest-tests → uv run pytest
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
