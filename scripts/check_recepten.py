"""Controleert recepten op conventies en NL/EN-overeenkomst.

Draait als pre-commit hook en handmatig via ``uv run scripts/check_recepten.py``.

Controleert per recept:

- de frontmatter is geldige YAML met de verplichte velden;
- er staan geen decimalen in het bestand (conventie: breuken zoals ``1/2``);
- elk Engels recept in ``src/content/recipes/`` verwijst via ``nl:`` naar een
  bestaand Nederlands recept in ``src/content/recepten/`` en komt daarmee
  overeen (``personen`` en ``tijd`` gelijk als beide ingevuld zijn).

Ontbrekende Engelse tegenhangers en verschillen in ingrediënten/tags zijn
waarschuwingen en blokkeren de commit niet.
"""

from __future__ import annotations

import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MAPPEN = {
    "nl": ROOT / "src" / "content" / "recepten",
    "en": ROOT / "src" / "content" / "recipes",
}
DECIMAAL = re.compile(r"\d[,.]\d")
VERPLICHTE_VELDEN = ("titel", "ingredienten")
OPTIONELE_TEKSTVELDEN = ("intro", "toelichting", "prijs")
NIET_SLUG = re.compile(r"[^a-z0-9]+")


def slug_van(pad: Path) -> str:
    """Bepaal de URL-slug zoals Astro die uit de bestandsnaam maakt."""
    return NIET_SLUG.sub("-", pad.stem.lower()).strip("-")


logger = logging.getLogger("check_recepten")


@dataclass
class ReceptInfo:
    """Een receptbestand met zijn frontmatter."""

    slug: str
    pad: Path
    data: dict


def lees_recepten(map_pad: Path) -> tuple[dict[str, ReceptInfo], list[str]]:
    """Lees alle recepten in een map en parse de frontmatter.

    Args:
        map_pad: Map met Markdown-bestanden.

    Returns:
        Tupel met de recepten per slug en een lijst met parseerfouten.
    """
    recepten: dict[str, ReceptInfo] = {}
    fouten: list[str] = []
    for pad in sorted(map_pad.glob("*.md")):
        tekst = pad.read_text(encoding="utf-8")
        delen = tekst.split("---", 2)
        if len(delen) < 3:
            fouten.append(f"{pad.name}: geen geldige frontmatter gevonden")
            continue
        try:
            data = yaml.safe_load(delen[1]) or {}
        except yaml.YAMLError as exc:
            fouten.append(f"{pad.name}: frontmatter is geen geldige YAML ({exc})")
            continue
        recepten[slug_van(pad)] = ReceptInfo(slug=slug_van(pad), pad=pad, data=data)
    return recepten, fouten


class ReceptenChecker:
    """Voert alle conventie- en overeenkomstchecks uit op twee receptenmappen."""

    def __init__(self, nl: dict[str, ReceptInfo], en: dict[str, ReceptInfo]) -> None:
        """Sla de receptenverzamelingen per taal op.

        Args:
            nl: Nederlandse recepten per slug.
            en: Engelse recepten per slug.
        """
        self.nl = nl
        self.en = en
        self.fouten: list[str] = []
        self.waarschuwingen: list[str] = []

    def controleer(self) -> None:
        """Voer alle checks uit en vul fouten en waarschuwingen."""
        for recept in (*self.nl.values(), *self.en.values()):
            self._check_velden(recept)
            self._check_decimalen(recept)
        for recept in self.en.values():
            self._check_engels_paar(recept)
        self._check_nederlands_zonder_paar()

    def _check_velden(self, recept: ReceptInfo) -> None:
        """Controleer dat de verplichte frontmatter-velden aanwezig zijn.

        Optionele tekstvelden mogen ``null`` zijn, maar geen lege string —
        dat faalt het collectieschema bij de build.
        """
        for veld in VERPLICHTE_VELDEN:
            if veld not in recept.data:
                self.fouten.append(f"{recept.pad.name}: verplicht veld '{veld}' ontbreekt")
        for veld in OPTIONELE_TEKSTVELDEN:
            if recept.data.get(veld) == "":
                self.fouten.append(
                    f"{recept.pad.name}: '{veld}' is leeg, gebruik 'null' of vul tekst in"
                )

    def _check_decimalen(self, recept: ReceptInfo) -> None:
        """Controleer dat er geen decimalen in het bestand staan.

        De conventie is breuken zoals ``1/2`` en ``1 1/2``, dus ``0,5`` en
        ``0.5`` zijn niet toegestaan.
        """
        for regel in recept.pad.read_text(encoding="utf-8").splitlines():
            if DECIMAAL.search(regel):
                self.fouten.append(
                    f"{recept.pad.name}: decimaal getal gevonden, "
                    f"gebruik een breuk: {regel.strip()}"
                )

    def _check_engels_paar(self, recept: ReceptInfo) -> None:
        """Controleer de koppeling van een Engels recept naar het Nederlandse."""
        nl_slug = recept.data.get("nl")
        if not nl_slug:
            self.fouten.append(f"{recept.pad.name}: veld 'nl' ontbreekt (slug NL-tegenhanger)")
            return
        tegenhanger = self.nl.get(nl_slug)
        if tegenhanger is None:
            self.fouten.append(
                f"{recept.pad.name}: 'nl: {nl_slug}' verwijst naar een bestand dat niet bestaat"
            )
            return
        for veld in ("personen", "tijd"):
            eigen, ander = recept.data.get(veld), tegenhanger.data.get(veld)
            if eigen is not None and ander is not None and eigen != ander:
                self.fouten.append(
                    f"{recept.pad.name}: '{veld}' ({eigen}) verschilt van NL-tegenhanger ({ander})"
                )
        if len(recept.data.get("ingredienten", [])) != len(
            tegenhanger.data.get("ingredienten", [])
        ):
            self.waarschuwingen.append(
                f"{recept.pad.name}: aantal ingrediënten verschilt van NL-tegenhanger"
            )
        if sorted(recept.data.get("tags", [])) != sorted(tegenhanger.data.get("tags", [])):
            self.waarschuwingen.append(f"{recept.pad.name}: tags verschillen van NL-tegenhanger")

    def _check_nederlands_zonder_paar(self) -> None:
        """Waarschuw voor Nederlandse recepten zonder Engelse tegenhanger."""
        gekoppeld = {r.data.get("nl") for r in self.en.values()}
        for recept in self.nl.values():
            if recept.slug == "template":
                continue
            if recept.slug not in gekoppeld:
                self.waarschuwingen.append(
                    f"{recept.pad.name}: geen Engelse tegenhanger in src/content/recipes/"
                )


def main() -> int:
    """Draai alle receptchecks en rapporteer fouten en waarschuwingen.

    Returns:
        0 als alles in orde is (waarschuwingen tellen niet mee), 1 bij fouten.
    """
    nl_recepten, nl_fouten = lees_recepten(MAPPEN["nl"])
    en_recepten, en_fouten = lees_recepten(MAPPEN["en"])

    checker = ReceptenChecker(nl_recepten, en_recepten)
    checker.controleer()

    for waarschuwing in checker.waarschuwingen:
        logger.warning(waarschuwing)
    for fout in (*nl_fouten, *en_fouten, *checker.fouten):
        logger.error(fout)

    if nl_fouten or en_fouten or checker.fouten:
        aantal = len(nl_fouten) + len(en_fouten) + len(checker.fouten)
        logger.error("%d fout(en) gevonden — commit geblokkeerd", aantal)
        return 1
    logger.info("Alle receptchecks zijn geslaagd")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sys.exit(main())
