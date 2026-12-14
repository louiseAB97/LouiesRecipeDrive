# Louie's Recipe Drive — notities voor agents

- Site: Astro. Lokaal: `npm run dev` (bij "already running": `npm run dev -- --force`).
  Controle: `npm run build`.
- Node staat in `~/.local/node/bin` (zet dat in PATH als `npm` niet gevonden wordt).
- Python via uv: tests `uv run pytest`, lint `uv run ruff check scripts/ tests/`
  en `uv run ruff format --check scripts/ tests/`.
- Recepten: `src/content/recepten/<slug>.md`, foto's `src/assets/recepten/<slug>[-N].<ext>`.
  Frontmatter-velden zijn Nederlands (`titel`, `personen`, `tijd`, `ingredienten`, `toelichting`);
  `personen` en `tijd` zijn gehele getallen.
- Engelse recepten staan in `src/content/recipes/<slug>.md` (dezelfde Nederlandse
  frontmatter-velden) en verschijnen onder `/en/`. Veld `nl:` bevat de slug van de
  Nederlandse tegenhanger — die bepaalt zowel de taalwissel-link als de foto's
  (foto's blijven op de Nederlandse bestandsnaam staan).
- Conventie voor hoeveelheden: breuken (`1/2`, `1 1/2`, `3/4`), nooit decimalen
  (`0,5`/`0.5`) — in ingrediënten én bereidingstekst.
- Pre-commit (`pre-commit install`, draait met `uv run pre-commit run --all-files`)
  checkt o.a. de NL/EN-overeenkomst via `scripts/check_recepten.py` en ruff op
  `scripts/` en `tests/`. Handmatig: `uv run scripts/check_recepten.py`.
- Bewerk foto's desgewenst in de browser en plaats het resultaat handmatig in
  `src/assets/recepten/`; bestaande originelen en werkversies in `fotos/`
  blijven alleen lokaal (gitignored).
- Communiceer met de gebruiker in het Nederlands.
