"""Recepten en receptfoto's klaarzetten voor de site.

Gebruik (vanuit de projectroot):

    uv run scripts/foto_klaarzetten.py plak mijn-shakshuka
    uv run scripts/foto_klaarzetten.py recept mijn-shakshuka
    uv run scripts/foto_klaarzetten.py achtergrond mijn-shakshuka --stijl marmer
    uv run scripts/foto_klaarzetten.py bijsnijden mijn-shakshuka --midden 48 55
    uv run scripts/foto_klaarzetten.py bijsnijden mijn-shakshuka --links 15 --rechts 6
    uv run scripts/foto_klaarzetten.py herstel mijn-shakshuka
    uv run scripts/foto_klaarzetten.py info mijn-shakshuka

Elke foto doorloopt drie versies:

1. ``fotos/origineel/<naam>.<ext>`` — de onbewerkte foto (wordt nooit aangepast).
2. ``fotos/werk/<naam>.png`` — na de vaste verbetering (witbalans, belichting,
   scherpte) en, bij stijl hout/marmer, een nieuwe achtergrond via OpenAI.
3. ``src/assets/recepten/<naam>.png`` — bijgesneden; dit gebruikt de site.

Bijsnijden gaat altijd uit van de werkversie, dus opnieuw bijsnijden of
``herstel`` maakt een eerdere uitsnede ongedaan. Met ``--nummer 2`` werk je
aan een extra foto (``<slug>-2.png``). Het script gebruikt ``sips`` en
``osascript`` (voor HEIC-foto's en het klembord), dus het werkt alleen op macOS.
"""

from __future__ import annotations

import argparse
import base64
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import yaml
from PIL import Image, ImageFilter, ImageOps, ImageStat

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PAD = ROOT / "config.yml"
ENV_PAD = ROOT / ".env"
OPENAI_URL = "https://api.openai.com/v1/images/edits"
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
FOTO_EXTENSIES = (".png", ".jpg", ".jpeg", ".webp", ".heic", ".tiff", ".avif")
GEEN_STIJL = "geen"

logger = logging.getLogger("foto_klaarzetten")


class FotoFout(Exception):
    """Een fout die de gebruiker zelf kan oplossen; wordt zonder traceback getoond."""


def setup_logger() -> None:
    """Configureer de logger voor gebruik op de commandoregel."""
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s  %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def lees_env(pad: Path) -> dict[str, str]:
    """Lees een eenvoudig ``.env``-bestand (``KEY=waarde`` per regel).

    Args:
        pad: Pad naar het ``.env``-bestand.

    Returns:
        De gevonden variabelen; leeg als het bestand niet bestaat.
    """
    if not pad.is_file():
        return {}
    waarden: dict[str, str] = {}
    for regel in pad.read_text(encoding="utf-8").splitlines():
        regel = regel.strip()
        if not regel or regel.startswith("#") or "=" not in regel:
            continue
        sleutel, _, waarde = regel.partition("=")
        waarden[sleutel.strip()] = waarde.strip().strip("\"'")
    return waarden


def titel_uit_slug(slug: str) -> str:
    """Maak een leesbare voorlopige titel van een slug.

    Args:
        slug: Bijvoorbeeld ``mijn-shakshuka``.

    Returns:
        Bijvoorbeeld ``Mijn shakshuka``.
    """
    tekst = slug.replace("-", " ")
    return tekst[:1].upper() + tekst[1:]


def parse_verhouding(tekst: str) -> float:
    """Zet een verhouding als ``"3:4"`` om naar breedte gedeeld door hoogte.

    Args:
        tekst: Verhouding in de vorm ``breedte:hoogte``.

    Returns:
        De verhouding als getal, bijv. ``0.75``.

    Raises:
        FotoFout: Als de tekst geen geldige verhouding is.
    """
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)\s*", tekst)
    if not match or float(match.group(2)) == 0:
        raise FotoFout(f"Ongeldige verhouding '{tekst}', gebruik bijv. '3:4'.")
    return float(match.group(1)) / float(match.group(2))


@dataclass(frozen=True)
class VerbeterInstellingen:
    """Instellingen voor de vaste fotoverbetering (zie ``verbeteren`` in ``config.yml``)."""

    witbalans_sterkte: float = 0.3
    witbalans_max: float = 0.08
    contrast_cutoff: float = 0.5
    contrast_menging: float = 0.5
    helderheid_radius: float = 20
    helderheid_percent: int = 12
    scherpte_radius: float = 1.5
    scherpte_percent: int = 60
    scherpte_drempel: int = 3

    @classmethod
    def van_dict(cls, data: dict | None) -> VerbeterInstellingen:
        """Maak instellingen van het ``verbeteren``-blok; ontbrekende waarden krijgen de standaard.

        Args:
            data: Het ingelezen ``verbeteren``-blok, of ``None``.

        Returns:
            De verbeterinstellingen.
        """
        data = data or {}
        helderheid = data.get("helderheid", {})
        scherpte = data.get("scherpte", {})
        standaard = cls()
        return cls(
            witbalans_sterkte=float(data.get("witbalans_sterkte", standaard.witbalans_sterkte)),
            witbalans_max=float(data.get("witbalans_max", standaard.witbalans_max)),
            contrast_cutoff=float(data.get("contrast_cutoff", standaard.contrast_cutoff)),
            contrast_menging=float(data.get("contrast_menging", standaard.contrast_menging)),
            helderheid_radius=float(helderheid.get("radius", standaard.helderheid_radius)),
            helderheid_percent=int(helderheid.get("percent", standaard.helderheid_percent)),
            scherpte_radius=float(scherpte.get("radius", standaard.scherpte_radius)),
            scherpte_percent=int(scherpte.get("percent", standaard.scherpte_percent)),
            scherpte_drempel=int(scherpte.get("drempel", standaard.scherpte_drempel)),
        )


@dataclass(frozen=True)
class Instellingen:
    """Instellingen uit ``config.yml``."""

    originelen: Path
    werk: Path
    fotos_site: Path
    recepten: Path
    verhouding: float
    speling: float
    model: str
    kwaliteit: str
    achtergronden: dict[str, str]
    richtlijnen: str = ""
    verbeteren: VerbeterInstellingen = VerbeterInstellingen()
    sjabloon: Path | None = None

    @property
    def stijlen(self) -> list[str]:
        """Alle geldige stijlnamen: ``geen`` plus de stijlen uit ``config.yml``."""
        return [GEEN_STIJL, *self.achtergronden]

    def prompt(self, stijl: str) -> str:
        """Geef de volledige prompt voor een achtergrondstijl.

        Args:
            stijl: Naam van de stijl uit ``config.yml``.

        Returns:
            De stijlprompt, gevolgd door de algemene richtlijnen.
        """
        return f"{self.achtergronden[stijl]} {self.richtlijnen}".strip()

    @classmethod
    def laad(cls, pad: Path = CONFIG_PAD, root: Path = ROOT) -> Instellingen:
        """Laad de instellingen uit een YAML-bestand.

        Args:
            pad: Pad naar ``config.yml``.
            root: Map waartegen relatieve paden worden opgelost.

        Returns:
            De ingelezen instellingen.
        """
        with pad.open(encoding="utf-8") as bestand:
            data = yaml.safe_load(bestand)
        paden = data["paden"]
        openai = data["openai"]
        return cls(
            originelen=root / paden["originelen"],
            werk=root / paden["werk"],
            fotos_site=root / paden["fotos_site"],
            recepten=root / paden["recepten"],
            verhouding=parse_verhouding(str(data["foto"]["verhouding"])),
            speling=float(data["foto"].get("speling", 0.15)),
            model=openai["model"],
            kwaliteit=openai["kwaliteit"],
            achtergronden=dict(openai["achtergronden"]),
            richtlijnen=openai.get("richtlijnen", ""),
            verbeteren=VerbeterInstellingen.van_dict(data.get("verbeteren")),
            sjabloon=root / paden["sjabloon"] if paden.get("sjabloon") else None,
        )


@dataclass(frozen=True)
class Uitsnede:
    """Een rechthoek binnen een afbeelding, in pixels."""

    x: int
    y: int
    breedte: int
    hoogte: int

    @classmethod
    def van_percentages(
        cls,
        breedte: int,
        hoogte: int,
        links: float = 0,
        rechts: float = 0,
        boven: float = 0,
        onder: float = 0,
    ) -> Uitsnede:
        """Bepaal een uitsnede door per kant een percentage weg te halen.

        Args:
            breedte: Breedte van de bronafbeelding.
            hoogte: Hoogte van de bronafbeelding.
            links: Percentage dat links wordt weggesneden.
            rechts: Percentage dat rechts wordt weggesneden.
            boven: Percentage dat boven wordt weggesneden.
            onder: Percentage dat onder wordt weggesneden.

        Returns:
            De resulterende uitsnede.

        Raises:
            FotoFout: Als de percentages niets van de foto overlaten.
        """
        if any(p < 0 for p in (links, rechts, boven, onder)):
            raise FotoFout("Percentages mogen niet negatief zijn.")
        if links + rechts >= 100 or boven + onder >= 100:
            raise FotoFout("Samen moeten links+rechts en boven+onder onder 100% blijven.")
        x = round(breedte * links / 100)
        y = round(hoogte * boven / 100)
        return cls(
            x=x,
            y=y,
            breedte=breedte - x - round(breedte * rechts / 100),
            hoogte=hoogte - y - round(hoogte * onder / 100),
        )

    @classmethod
    def rond_midden(
        cls,
        breedte: int,
        hoogte: int,
        midden_x: float,
        midden_y: float,
        verhouding: float,
        speling: float = 0.15,
    ) -> Uitsnede:
        """Bepaal de grootste uitsnede waarin een punt (het gerecht) precies in het midden staat.

        Eerst wordt het grootste venster met de doelverhouding genomen. Ligt het
        punt niet in het midden, dan wordt alleen aan de te ruime kant(en)
        bijgesneden (bijv. alleen boven). De verhouding mag daardoor hooguit
        ``speling`` afwijken; daarbuiten wordt ook de andere richting kleiner.

        Args:
            breedte: Breedte van de bronafbeelding.
            hoogte: Hoogte van de bronafbeelding.
            midden_x: Horizontale positie van het punt, in procenten (0-100).
            midden_y: Verticale positie van het punt, in procenten (0-100).
            verhouding: Gewenste breedte gedeeld door hoogte.
            speling: Toegestane relatieve afwijking van de verhouding (0.15 = 15%).

        Returns:
            De resulterende uitsnede.

        Raises:
            FotoFout: Als het punt buiten de foto ligt.
        """
        if not (0 < midden_x < 100 and 0 < midden_y < 100):
            raise FotoFout("Het midden moet binnen de foto liggen (tussen 0 en 100%).")
        cx = breedte * midden_x / 100
        cy = hoogte * midden_y / 100

        venster_b = min(breedte, hoogte * verhouding)
        venster_h = venster_b / verhouding
        venster_b = min(venster_b, 2 * min(cx, breedte - cx))
        venster_h = min(venster_h, 2 * min(cy, hoogte - cy))

        r = venster_b / venster_h
        if r > verhouding * (1 + speling):
            venster_b = venster_h * verhouding * (1 + speling)
        elif r < verhouding * (1 - speling):
            venster_h = venster_b / (verhouding * (1 - speling))

        b, h = int(venster_b), int(venster_h)
        x = min(max(round(cx - b / 2), 0), breedte - b)
        y = min(max(round(cy - h / 2), 0), hoogte - h)
        return cls(x=x, y=y, breedte=b, hoogte=h)


class Sips:
    """Dunne wrapper om de macOS-tool ``sips`` voor afbeeldingsbewerking."""

    def _run(self, *args: str) -> str:
        try:
            resultaat = subprocess.run(["sips", *args], check=True, capture_output=True, text=True)
        except FileNotFoundError as fout:
            raise FotoFout("'sips' niet gevonden; dit script werkt alleen op macOS.") from fout
        except subprocess.CalledProcessError as fout:
            raise FotoFout(f"sips mislukte: {fout.stderr.strip()}") from fout
        return resultaat.stdout

    def afmetingen(self, pad: Path) -> tuple[int, int]:
        """Geef breedte en hoogte van een afbeelding in pixels.

        Args:
            pad: Pad naar de afbeelding.

        Returns:
            ``(breedte, hoogte)``.
        """
        uitvoer = self._run("-g", "pixelWidth", "-g", "pixelHeight", str(pad))
        breedte = int(re.search(r"pixelWidth:\s*(\d+)", uitvoer).group(1))
        hoogte = int(re.search(r"pixelHeight:\s*(\d+)", uitvoer).group(1))
        return breedte, hoogte

    def naar_png(self, bron: Path, doel: Path) -> None:
        """Sla een afbeelding op als PNG.

        Args:
            bron: Bronafbeelding (elk formaat dat macOS kent, ook HEIC).
            doel: Pad voor de PNG.
        """
        self._run("-s", "format", "png", str(bron), "--out", str(doel))

    def bijsnijden(self, bron: Path, doel: Path, uitsnede: Uitsnede) -> None:
        """Snijd een afbeelding bij en sla het resultaat op als PNG.

        Args:
            bron: Bronafbeelding.
            doel: Pad voor het resultaat.
            uitsnede: Het deel van de bron dat overblijft.
        """
        self._run(
            "-s", "format", "png",
            "--cropToHeightWidth", str(uitsnede.hoogte), str(uitsnede.breedte),
            "--cropOffset", str(uitsnede.y), str(uitsnede.x),
            str(bron), "--out", str(doel),
        )  # fmt: skip


class Klembord:
    """Leest een afbeelding (of gekopieerd bestand) van het macOS-klembord."""

    def _osascript(self, script: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["osascript", "-e", script], capture_output=True, text=True)

    def bewaar(self, doel_zonder_extensie: Path) -> Path:
        """Sla de afbeelding op het klembord op.

        Een in Finder gekopieerd bestand wordt in het originele formaat
        gekopieerd; een gekopieerde afbeelding (uit Foto's, een browser of de
        chat) wordt als PNG opgeslagen.

        Args:
            doel_zonder_extensie: Pad zonder extensie; de extensie volgt uit de bron.

        Returns:
            Het pad van het opgeslagen bestand.

        Raises:
            FotoFout: Als er geen afbeelding op het klembord staat.
        """
        bestand = self._osascript("POSIX path of (the clipboard as «class furl»)")
        if bestand.returncode == 0:
            bron = Path(bestand.stdout.strip())
            if bron.suffix.lower() in FOTO_EXTENSIES and bron.is_file():
                doel = doel_zonder_extensie.with_suffix(bron.suffix.lower())
                shutil.copy2(bron, doel)
                return doel

        doel = doel_zonder_extensie.with_suffix(".png")
        script = (
            f'set f to open for access POSIX file "{doel}" with write permission\n'
            "set eof of f to 0\n"
            "write (the clipboard as «class PNGf») to f\n"
            "close access f"
        )
        resultaat = self._osascript(script)
        if resultaat.returncode != 0 or not doel.is_file() or doel.stat().st_size == 0:
            doel.unlink(missing_ok=True)
            raise FotoFout(
                "Geen afbeelding op het klembord gevonden. Kopieer de foto opnieuw "
                "(Cmd+C) of geef een bestand op met --van <pad>."
            )
        return doel


class FotoVerbeteraar:
    """Vaste, deterministische verbetering: witbalans, belichting, helderheid en scherpte."""

    def __init__(self, instellingen: VerbeterInstellingen) -> None:
        """Initialiseer de verbeteraar.

        Args:
            instellingen: Sterkte van de verschillende correcties.
        """
        self.instellingen = instellingen

    def witbalans(self, beeld: Image.Image) -> Image.Image:
        """Trek een kleurzweem subtiel richting neutraal (gray world).

        Args:
            beeld: RGB-afbeelding.

        Returns:
            De gecorrigeerde afbeelding.
        """
        gemiddelden = ImageStat.Stat(beeld).mean
        neutraal = sum(gemiddelden) / 3
        kanalen = []
        for kanaal, gemiddelde in zip(beeld.split(), gemiddelden, strict=True):
            factor = 1 + self.instellingen.witbalans_sterkte * (neutraal / max(gemiddelde, 1) - 1)
            grens = self.instellingen.witbalans_max
            factor = min(max(factor, 1 - grens), 1 + grens)
            kanalen.append(kanaal.point([min(255, round(v * factor)) for v in range(256)]))
        return Image.merge("RGB", kanalen)

    def belichting(self, beeld: Image.Image) -> Image.Image:
        """Rek het contrast een beetje op, zonder de kleurtoon te veranderen.

        Args:
            beeld: RGB-afbeelding.

        Returns:
            De gecorrigeerde afbeelding.
        """
        gerekt = ImageOps.autocontrast(
            beeld, cutoff=self.instellingen.contrast_cutoff, preserve_tone=True
        )
        return Image.blend(beeld, gerekt, self.instellingen.contrast_menging)

    def verscherp(self, beeld: Image.Image) -> Image.Image:
        """Verhoog lokaal contrast (helderheid) en scherpte een beetje.

        Args:
            beeld: RGB-afbeelding.

        Returns:
            De verscherpte afbeelding.
        """
        s = self.instellingen
        beeld = beeld.filter(
            ImageFilter.UnsharpMask(s.helderheid_radius, s.helderheid_percent, threshold=0)
        )
        return beeld.filter(
            ImageFilter.UnsharpMask(s.scherpte_radius, s.scherpte_percent, s.scherpte_drempel)
        )

    def verbeter(self, bron: Path, doel: Path) -> None:
        """Verbeter een foto en sla hem op als PNG.

        Args:
            bron: Bronafbeelding.
            doel: Pad voor de verbeterde PNG.
        """
        with Image.open(bron) as origineel:
            beeld = ImageOps.exif_transpose(origineel).convert("RGB")
        beeld = self.verscherp(self.belichting(self.witbalans(beeld)))
        beeld.save(doel, "PNG")


class AchtergrondBewerker:
    """Vervangt de achtergrond van een foto via de OpenAI Images API."""

    def __init__(self, api_key: str, model: str, kwaliteit: str) -> None:
        """Initialiseer de bewerker.

        Args:
            api_key: OpenAI API-key.
            model: Naam van het GPT Image-model.
            kwaliteit: Kwaliteitsniveau (bijv. ``high``).
        """
        self.api_key = api_key
        self.model = model
        self.kwaliteit = kwaliteit

    def verzoek(self, png: bytes, prompt: str) -> dict:
        """Bouw de JSON-body voor het bewerkingsverzoek.

        Args:
            png: De bronfoto als PNG-bytes.
            prompt: Beschrijving van de gewenste bewerking.

        Returns:
            De request-body.
        """
        data_url = "data:image/png;base64," + base64.b64encode(png).decode("ascii")
        return {
            "model": self.model,
            "images": [{"image_url": data_url}],
            "prompt": prompt,
            "quality": self.kwaliteit,
            "size": "auto",
            "output_format": "png",
            "n": 1,
        }

    def bewerk(self, bron: Path, doel: Path, prompt: str) -> None:
        """Stuur de foto naar OpenAI en sla het resultaat op.

        Args:
            bron: PNG-bestand dat bewerkt wordt.
            doel: Pad voor het bewerkte resultaat.
            prompt: Beschrijving van de gewenste bewerking.

        Raises:
            FotoFout: Als de API een fout teruggeeft.
        """
        body = json.dumps(self.verzoek(bron.read_bytes(), prompt)).encode("utf-8")
        request = urllib.request.Request(
            OPENAI_URL,
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=300) as antwoord:
                resultaat = json.load(antwoord)
        except urllib.error.HTTPError as fout:
            melding = fout.read().decode("utf-8", errors="replace")
            raise FotoFout(f"OpenAI gaf fout {fout.code}: {melding}") from fout
        except urllib.error.URLError as fout:
            raise FotoFout(f"Kon OpenAI niet bereiken: {fout.reason}") from fout
        doel.write_bytes(base64.b64decode(resultaat["data"][0]["b64_json"]))


class ReceptSjabloon:
    """Maakt een nieuw receptbestand op basis van het sjabloon (``template.md``)."""

    STANDAARD = """---
titel: Titel
personen: null
prijs: null
tags: []
tijd: null
concept: true
intro: null
ingredienten: []
toelichting: null
---

"""
    TITEL_RE = re.compile(r"^titel:.*$", re.MULTILINE)

    def __init__(self, sjabloon: Path | None = None) -> None:
        """Initialiseer het sjabloon.

        Args:
            sjabloon: Pad naar het sjabloonbestand. Ontbreekt het, dan wordt een
                minimaal ingebouwd sjabloon gebruikt.
        """
        self.sjabloon = sjabloon

    def tekst(self, titel: str) -> str:
        """Geef de inhoud van het nieuwe recept: het sjabloon met de juiste titel.

        Args:
            titel: Titel voor in de frontmatter.

        Returns:
            De volledige inhoud van het receptbestand.
        """
        if self.sjabloon and self.sjabloon.is_file():
            basis = self.sjabloon.read_text(encoding="utf-8")
        else:
            if self.sjabloon:
                logger.warning("Sjabloon %s niet gevonden; ingebouwd sjabloon gebruikt.",
                               self.sjabloon)
            basis = self.STANDAARD
        regel = f"titel: {json.dumps(titel, ensure_ascii=False)}"
        if self.TITEL_RE.search(basis):
            return self.TITEL_RE.sub(lambda _: regel, basis, count=1)
        return basis.replace("---\n", f"---\n{regel}\n", 1)

    def maak(self, map_: Path, slug: str, titel: str) -> Path:
        """Schrijf ``<slug>.md`` als die nog niet bestaat.

        Args:
            map_: Map met receptbestanden.
            slug: Bestandsnaam zonder extensie.
            titel: Titel voor in de frontmatter.

        Returns:
            Het pad van het (nieuwe of al bestaande) receptbestand.
        """
        pad = map_ / f"{slug}.md"
        if pad.exists():
            logger.info("Recept bestaat al, niet aangepast: %s", pad.relative_to(ROOT))
            return pad
        pad.write_text(self.tekst(titel), encoding="utf-8")
        logger.info("Recept aangemaakt: %s", pad.relative_to(ROOT))
        return pad


class FotoWerkstroom:
    """Voert de stappen uit voor één foto van één recept."""

    def __init__(self, instellingen: Instellingen, slug: str, nummer: int = 1) -> None:
        """Initialiseer de werkstroom.

        Args:
            instellingen: Ingelezen ``config.yml``.
            slug: Bestandsnaam van het recept.
            nummer: Fotonummer; 1 is de hoofdfoto, 2 wordt ``<slug>-2``.

        Raises:
            FotoFout: Als de slug of het nummer ongeldig is.
        """
        if not SLUG_RE.fullmatch(slug):
            raise FotoFout(f"Ongeldige naam '{slug}': alleen kleine letters, cijfers en '-'.")
        if nummer < 1:
            raise FotoFout("Het fotonummer moet 1 of hoger zijn.")
        self.instellingen = instellingen
        self.slug = slug
        self.naam = slug if nummer == 1 else f"{slug}-{nummer}"
        self.sips = Sips()
        for map_ in (instellingen.originelen, instellingen.werk, instellingen.fotos_site):
            map_.mkdir(parents=True, exist_ok=True)

    @property
    def werkversie(self) -> Path:
        """Pad van de versie na achtergrondbewerking."""
        return self.instellingen.werk / f"{self.naam}.png"

    @property
    def sitefoto(self) -> Path:
        """Pad van de foto die de site gebruikt."""
        return self.instellingen.fotos_site / f"{self.naam}.png"

    def origineel(self) -> Path:
        """Zoek het originele bestand.

        Returns:
            Pad van het origineel.

        Raises:
            FotoFout: Als er nog geen origineel is opgeslagen.
        """
        kandidaten = sorted(self.instellingen.originelen.glob(f"{self.naam}.*"))
        kandidaten = [k for k in kandidaten if k.suffix.lower() in FOTO_EXTENSIES]
        if not kandidaten:
            raise FotoFout(f"Geen origineel gevonden voor '{self.naam}'. Gebruik eerst 'plak'.")
        return kandidaten[0]

    def _waarschuw_andere_extensies(self) -> None:
        for pad in self.instellingen.fotos_site.glob(f"{self.naam}.*"):
            if pad != self.sitefoto and pad.suffix.lower() in FOTO_EXTENSIES:
                logger.warning(
                    "Er staat ook nog %s; verwijder die, anders toont de site beide.",
                    pad.relative_to(ROOT),
                )

    def plak(self, van: Path | None = None, overschrijf: bool = False) -> Path:
        """Sla het origineel op vanaf het klembord of een bestaand bestand.

        Args:
            van: Optioneel bronbestand in plaats van het klembord.
            overschrijf: Bestaand origineel vervangen.

        Returns:
            Het pad van het opgeslagen origineel.

        Raises:
            FotoFout: Als er al een origineel is en ``overschrijf`` uit staat.
        """
        bestaande = list(self.instellingen.originelen.glob(f"{self.naam}.*"))
        if bestaande and not overschrijf:
            raise FotoFout(
                f"Er is al een origineel: {bestaande[0].relative_to(ROOT)}. "
                "Gebruik --overschrijf om het te vervangen."
            )
        for pad in bestaande:
            pad.unlink()
        basis = self.instellingen.originelen / self.naam
        if van:
            if not van.is_file():
                raise FotoFout(f"Bestand niet gevonden: {van}")
            doel = basis.with_suffix(van.suffix.lower())
            shutil.copy2(van, doel)
        else:
            doel = Klembord().bewaar(basis)
        breedte, hoogte = self.sips.afmetingen(doel)
        logger.info("Origineel opgeslagen: %s (%dx%d)", doel.relative_to(ROOT), breedte, hoogte)
        return doel

    def achtergrond(self, stijl: str, api_key: str | None) -> Path:
        """Maak de werkversie: vaste verbetering, en bij een stijl een nieuwe achtergrond.

        Elke foto krijgt eerst de vaste (deterministische) verbetering. Alleen
        bij een andere stijl dan ``geen`` gaat de foto daarna naar OpenAI.

        Args:
            stijl: ``geen`` of de naam van een stijl uit ``config.yml``.
            api_key: OpenAI API-key (alleen nodig bij een andere stijl dan ``geen``).

        Returns:
            Pad van de werkversie.

        Raises:
            FotoFout: Bij een onbekende stijl of ontbrekende API-key.
        """
        if stijl not in self.instellingen.stijlen:
            opties = ", ".join(self.instellingen.stijlen)
            raise FotoFout(f"Onbekende stijl '{stijl}'. Kies uit: {opties}.")
        if stijl != GEEN_STIJL and not api_key:
            raise FotoFout("Geen OPENAI_API_KEY gevonden. Zet die in .env.")
        bron_png = self.instellingen.werk / f"{self.naam}.bron.png"
        verbeterd = self.instellingen.werk / f"{self.naam}.verbeterd.png"
        self.sips.naar_png(self.origineel(), bron_png)
        try:
            FotoVerbeteraar(self.instellingen.verbeteren).verbeter(bron_png, verbeterd)
            logger.info("Vaste verbetering toegepast (witbalans, belichting, scherpte).")
            if stijl == GEEN_STIJL:
                shutil.move(verbeterd, self.werkversie)
            else:
                logger.info("Achtergrond '%s' wordt gemaakt via OpenAI (kan ~1 min duren)…", stijl)
                AchtergrondBewerker(
                    api_key, self.instellingen.model, self.instellingen.kwaliteit
                ).bewerk(verbeterd, self.werkversie, self.instellingen.prompt(stijl))
        finally:
            bron_png.unlink(missing_ok=True)
            verbeterd.unlink(missing_ok=True)
        breedte, hoogte = self.sips.afmetingen(self.werkversie)
        logger.info("Werkversie: %s (%dx%d)", self.werkversie.relative_to(ROOT), breedte, hoogte)
        return self.werkversie

    def bijsnijden(self, uitsnede_voor: Callable[[int, int], Uitsnede]) -> Path:
        """Snijd de werkversie bij en zet het resultaat klaar voor de site.

        Args:
            uitsnede_voor: Functie die bij ``(breedte, hoogte)`` een ``Uitsnede`` geeft.

        Returns:
            Pad van de sitefoto.

        Raises:
            FotoFout: Als er nog geen werkversie is.
        """
        if not self.werkversie.is_file():
            raise FotoFout(f"Nog geen werkversie voor '{self.naam}'. Gebruik eerst 'achtergrond'.")
        breedte, hoogte = self.sips.afmetingen(self.werkversie)
        uitsnede = uitsnede_voor(breedte, hoogte)
        self.sips.bijsnijden(self.werkversie, self.sitefoto, uitsnede)
        logger.info(
            "Sitefoto: %s (%dx%d, verhouding %.2f)",
            self.sitefoto.relative_to(ROOT),
            uitsnede.breedte,
            uitsnede.hoogte,
            uitsnede.breedte / uitsnede.hoogte,
        )
        self._waarschuw_andere_extensies()
        return self.sitefoto

    def herstel(self, zonder_achtergrond: bool = False) -> Path:
        """Maak bijsnijden (en eventueel de achtergrond) ongedaan.

        Args:
            zonder_achtergrond: Zet het origineel terug in plaats van de werkversie.

        Returns:
            Pad van de sitefoto.

        Raises:
            FotoFout: Als de benodigde versie ontbreekt.
        """
        if zonder_achtergrond:
            self.sips.naar_png(self.origineel(), self.sitefoto)
            logger.info("Origineel teruggezet als sitefoto (zonder bewerkingen).")
        else:
            if not self.werkversie.is_file():
                raise FotoFout(f"Geen werkversie voor '{self.naam}' om naar terug te gaan.")
            shutil.copyfile(self.werkversie, self.sitefoto)
            logger.info("Werkversie teruggezet als sitefoto (bijsnijden ongedaan gemaakt).")
        return self.sitefoto

    def info(self) -> None:
        """Toon welke versies er zijn en hun afmetingen."""
        versies = {"origineel": None, "werkversie": self.werkversie, "sitefoto": self.sitefoto}
        try:
            versies["origineel"] = self.origineel()
        except FotoFout:
            pass
        for label, pad in versies.items():
            if pad and pad.is_file():
                breedte, hoogte = self.sips.afmetingen(pad)
                logger.info(
                    "%-10s %s (%dx%d, %.2f)",
                    label,
                    pad.relative_to(ROOT),
                    breedte,
                    hoogte,
                    breedte / hoogte,
                )
            else:
                logger.info("%-10s ontbreekt", label)


def maak_parser() -> argparse.ArgumentParser:
    """Bouw de argumentparser met alle subcommando's.

    Returns:
        De parser.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="commando", required=True)

    def met_slug(naam: str, hulp: str) -> argparse.ArgumentParser:
        p = sub.add_parser(naam, help=hulp)
        p.add_argument("slug", help="bestandsnaam van het recept, bijv. mijn-shakshuka")
        p.add_argument("--nummer", type=int, default=1, help="fotonummer (2 = <slug>-2)")
        return p

    plak = met_slug("plak", "origineel opslaan vanaf het klembord (of --van)")
    plak.add_argument("--van", type=Path, help="bestand gebruiken in plaats van het klembord")
    plak.add_argument("--overschrijf", action="store_true", help="bestaand origineel vervangen")

    sub_recept = sub.add_parser("recept", help="leeg receptbestand aanmaken")
    sub_recept.add_argument("slug")
    sub_recept.add_argument("--titel", help="titel (standaard afgeleid van de slug)")

    achtergrond = met_slug(
        "achtergrond", "werkversie maken: vaste verbetering, en bij hout/marmer OpenAI"
    )
    achtergrond.add_argument(
        "--stijl", default="geen", help="stijl uit config.yml: hout, marmer of geen (standaard)"
    )

    bijsnijden = met_slug("bijsnijden", "werkversie bijsnijden naar de sitefoto")
    bijsnijden.add_argument(
        "--midden",
        nargs=2,
        type=float,
        metavar=("X", "Y"),
        help="midden van het gerecht in %% (breedte, hoogte)",
    )
    bijsnijden.add_argument("--verhouding", help="breedte:hoogte (standaard uit config.yml)")
    for kant in ("links", "rechts", "boven", "onder"):
        bijsnijden.add_argument(f"--{kant}", type=float, default=0, help=f"%% eraf aan {kant}")

    herstel = met_slug("herstel", "bijsnijden ongedaan maken")
    herstel.add_argument(
        "--zonder-achtergrond",
        action="store_true",
        help="ook de achtergrondbewerking ongedaan maken",
    )

    met_slug("info", "versies en afmetingen tonen")
    return parser


def voer_uit(args: argparse.Namespace, instellingen: Instellingen) -> None:
    """Voer het gekozen subcommando uit.

    Args:
        args: Geparste argumenten.
        instellingen: Ingelezen ``config.yml``.
    """
    if args.commando == "recept":
        if not SLUG_RE.fullmatch(args.slug):
            raise FotoFout(f"Ongeldige naam '{args.slug}': alleen kleine letters, cijfers en '-'.")
        ReceptSjabloon(instellingen.sjabloon).maak(
            instellingen.recepten, args.slug, args.titel or titel_uit_slug(args.slug)
        )
        return

    werkstroom = FotoWerkstroom(instellingen, args.slug, args.nummer)
    if args.commando == "plak":
        werkstroom.plak(args.van, args.overschrijf)
    elif args.commando == "achtergrond":
        api_key = os.environ.get("OPENAI_API_KEY") or lees_env(ENV_PAD).get("OPENAI_API_KEY")
        werkstroom.achtergrond(args.stijl, api_key)
    elif args.commando == "bijsnijden":
        if args.midden:
            verhouding = (
                parse_verhouding(args.verhouding) if args.verhouding else instellingen.verhouding
            )
            x, y = args.midden
            werkstroom.bijsnijden(
                lambda b, h: Uitsnede.rond_midden(b, h, x, y, verhouding, instellingen.speling)
            )
        else:
            werkstroom.bijsnijden(
                lambda b, h: Uitsnede.van_percentages(
                    b, h, args.links, args.rechts, args.boven, args.onder
                )
            )
    elif args.commando == "herstel":
        werkstroom.herstel(args.zonder_achtergrond)
    elif args.commando == "info":
        werkstroom.info()


def main(argv: list[str] | None = None) -> int:
    """Startpunt voor de commandoregel.

    Args:
        argv: Argumenten (standaard ``sys.argv[1:]``).

    Returns:
        Exitcode: 0 bij succes, 1 bij een fout.
    """
    setup_logger()
    args = maak_parser().parse_args(argv)
    try:
        voer_uit(args, Instellingen.laad())
    except FotoFout as fout:
        logger.error("%s", fout)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
