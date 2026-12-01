# Louie's Recipe Drive — notities voor agents

- Site: Astro. Lokaal: `npm run dev` (bij "already running": `npm run dev -- --force`).
  Controle: `npm run build`.
- Node staat in `~/.local/node/bin` (zet dat in PATH als `npm` niet gevonden wordt).
- Python via uv: tests `uv run pytest`, lint `uv run ruff check scripts/foto_klaarzetten.py tests/`
  en `uv run ruff format scripts/foto_klaarzetten.py tests/`.
- Recepten: `src/content/recepten/<slug>.md`, foto's `src/assets/recepten/<slug>[-N].<ext>`.
  Frontmatter-velden zijn Nederlands (`titel`, `personen`, `tijd`, `ingredienten`, `toelichting`);
  `personen` en `tijd` zijn gehele getallen.
- Originele foto's staan alleen lokaal in `fotos/origineel/` (gitignored).
- Communiceer met de gebruiker in het Nederlands.
