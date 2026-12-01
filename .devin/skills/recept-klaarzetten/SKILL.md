---
name: recept-klaarzetten
description: Nieuw recept + foto klaarzetten uit een geplakte foto (bestand aanmaken, foto verbeteren, achtergrond hout/marmer, gerecht centreren, origineel bewaren)
argument-hint: "<slug> <hout|marmer|geen>  (en plak de foto in de chat)"
allowed-tools:
  - read
  - glob
  - grep
permissions:
  allow:
    - Exec(uv run scripts/foto_klaarzetten.py)
---

Je zet een recept en de bijbehorende foto klaar voor Louie's Recipe Drive.
De gebruiker geeft een **slug** (bijv. `mijn-shakshuka`), een **achtergrondstijl**
(`hout`, `marmer`, of `geen`) en plakt een **foto** in de chat. Communiceer in
het Nederlands. Al het werk loopt via `scripts/foto_klaarzetten.py`; bewerk
foto's nooit op een andere manier.

Afspraken over de bestanden (zie ook `config.yml`):

- Origineel: `fotos/origineel/<naam>.<ext>` — wordt nooit aangepast, alleen lokaal.
- Werkversie (verbeterd, eventueel met nieuwe achtergrond): `fotos/werk/<naam>.png`.
- Sitefoto (bijgesneden): `src/assets/recepten/<naam>.png`.
- Recept: `src/content/recepten/<slug>.md`.
- `<naam>` is `<slug>` voor de hoofdfoto, `<slug>-2`, `<slug>-3`, … voor extra foto's.

Alle commando's hieronder beginnen met `uv run scripts/foto_klaarzetten.py`
(afgekort: `FK`) en draaien vanuit de projectroot.

## Stappen

1. **Invoer controleren.**
   - De slug moet bestaan uit kleine letters, cijfers en `-`. Is dat niet zo,
     stel een correcte slug voor en vraag om bevestiging.
   - De stijl moet een sleutel zijn onder `openai.achtergronden` in
     `config.yml`, of `geen`. Ontbreekt de stijl, vraag ernaar.
   - Ontbreekt de foto in het bericht, vraag de gebruiker die te plakken.

2. **Hoofdfoto of extra foto?** Kijk met glob of er al
   `src/assets/recepten/<slug>.*` of `fotos/origineel/<slug>.*` bestaat. Zo ja,
   vraag of de foto de hoofdfoto vervangt (`--overschrijf`) of een extra foto
   wordt; neem dan het eerstvolgende vrije nummer (`--nummer N`).

3. **Origineel opslaan:** `FK plak <slug> [--nummer N]`.
   Het script leest de foto van het macOS-klembord (een geplakte foto staat daar
   nog). Lees het opgeslagen bestand daarna met de read-tool en controleer dat
   het dezelfde foto is als in de chat. Lukt het niet (geen afbeelding op het
   klembord, of een andere foto), vraag de gebruiker de foto opnieuw te kopiëren
   (Cmd+C) of het pad te geven, en gebruik dan `FK plak <slug> --van "<pad>"`.

4. **Recept aanmaken** (alleen bij een hoofdfoto):
   `FK recept <slug> --titel "<titel>"`. Maak een nette Nederlandse titel van de
   slug (hoofdletter alleen aan het begin en bij eigennamen; accenten waar nodig,
   bijv. `Romige paddenstoelen-gnocchisoep`). Een bestaand recept wordt nooit
   overschreven. Het nieuwe recept staat op `concept: true`; ingrediënten en
   bereiding vult de gebruiker zelf in.

5. **Bewerken:** `FK achtergrond <slug> [--nummer N] --stijl <stijl>`
   (`hout`, `marmer` of `geen`). Elke foto krijgt eerst een vaste,
   deterministische verbetering (subtiele witbalans, belichting, helderheid en
   scherpte; instellingen onder `verbeteren` in `config.yml`). Alleen bij `hout`
   of `marmer` gaat de foto daarna naar de OpenAI API voor een nieuwe
   achtergrond (kost een paar cent, duurt tot ~1 minuut). Bij `geen` wordt er
   geen AI gebruikt. Meldt het script dat de `OPENAI_API_KEY` ontbreekt,
   vraag de gebruiker die in `.env` te zetten (zie `.env.example`). Lees `.env`
   nooit zelf en toon de key nooit.

6. **Werkversie controleren.** Lees `fotos/werk/<naam>.png` met de read-tool.
   Klopt de achtergrond, en zijn bord, gerecht en bestek onveranderd? Is het
   gerecht duidelijk anders geworden (andere ingrediënten, vorm of kleur), meld
   dat en bied aan het opnieuw te proberen (eventueel met stijl `geen`).

7. **Gerecht centreren en bijsnijden.**
   - Schat in de werkversie het middelpunt van het bord (bij een rond bord het
     midden van de cirkel, anders het midden van het gerecht) als percentage
     van de breedte (X) en hoogte (Y), gemeten vanaf linksboven.
   - Run `FK bijsnijden <slug> [--nummer N] --midden X Y`. Dit maakt de
     grootste uitsnede met de verhouding uit `config.yml` (3:4 staand) waarin
     dat punt precies in het midden staat. Ligt het gerecht niet in het midden,
     dan wordt vooral boven en/of onder bijgesneden; de verhouding mag daarbij
     tot 15% afwijken.
   - Lees de sitefoto en controleer: staat het bord in het midden, en valt er
     geen stuk van het bord of gerecht weg? Zo nodig opnieuw met een bijgesteld
     midden, of met percentages per kant:
     `FK bijsnijden <slug> --links 10 --rechts 6 --boven 0 --onder 5`.
     Bijsnijden gaat altijd uit van de werkversie, dus opnieuw proberen kan
     onbeperkt.

8. **Afronden.** Run `FK info <slug> [--nummer N]` en meld kort:
   - welke bestanden zijn aangemaakt (met afmetingen);
   - dat het recept op `concept: true` staat en dat ingrediënten en bereiding
     nog ingevuld moeten worden;
   - hoe de gebruiker het kan terugdraaien:
     `FK herstel <slug>` (bijsnijden ongedaan) en
     `FK herstel <slug> --zonder-achtergrond` (ook de achtergrond ongedaan).
   Commit niets, tenzij de gebruiker daarom vraagt.

## Voorbeeld

Gebruiker: *(plakt foto)* `mijn-shakshuka marmer`

1. `FK plak mijn-shakshuka`
2. `FK recept mijn-shakshuka --titel "Mijn shakshuka"`
3. `FK achtergrond mijn-shakshuka --stijl marmer`
4. Werkversie bekijken: bord staat iets rechtsboven, midden ≈ (55%, 42%).
5. `FK bijsnijden mijn-shakshuka --midden 55 42`, resultaat bekijken.
6. `FK info mijn-shakshuka` en kort rapporteren.
