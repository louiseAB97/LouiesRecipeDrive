"""Tests voor scripts/foto_klaarzetten.py."""

import base64
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

import foto_klaarzetten as fk

HEEFT_SIPS = shutil.which("sips") is not None


@pytest.fixture
def instellingen(tmp_path: Path) -> fk.Instellingen:
    return fk.Instellingen(
        originelen=tmp_path / "fotos" / "origineel",
        werk=tmp_path / "fotos" / "werk",
        fotos_site=tmp_path / "site",
        recepten=tmp_path / "recepten",
        verhouding=0.75,
        speling=0.15,
        model="test-model",
        kwaliteit="high",
        achtergronden={"marmer": "marble please"},
    )


@pytest.fixture(autouse=True)
def root_naar_tmp(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(fk, "ROOT", tmp_path)


def maak_png(pad: Path, breedte: int, hoogte: int) -> Path:
    """Maak een effen PNG via sips (alleen macOS)."""
    pad.parent.mkdir(parents=True, exist_ok=True)
    bron = pad.with_suffix(".bmp")
    rij = b"\x00\x80\xff" * breedte + b"\x00" * ((4 - breedte * 3 % 4) % 4)
    pixels = rij * hoogte
    header = (
        b"BM"
        + (54 + len(pixels)).to_bytes(4, "little")
        + b"\x00" * 4
        + (54).to_bytes(4, "little")
        + (40).to_bytes(4, "little")
        + breedte.to_bytes(4, "little")
        + hoogte.to_bytes(4, "little")
        + (1).to_bytes(2, "little")
        + (24).to_bytes(2, "little")
        + b"\x00" * 24
    )
    bron.write_bytes(header + pixels)
    subprocess.run(
        ["sips", "-s", "format", "png", str(bron), "--out", str(pad)],
        check=True,
        capture_output=True,
    )
    bron.unlink()
    return pad


class TestHulpfuncties:
    def test_titel_uit_slug(self):
        assert fk.titel_uit_slug("mijn-shakshuka") == "Mijn shakshuka"

    def test_parse_verhouding(self):
        assert fk.parse_verhouding("3:4") == 0.75

    @pytest.mark.parametrize("tekst", ["3/4", "abc", "3:0"])
    def test_parse_verhouding_ongeldig(self, tekst):
        with pytest.raises(fk.FotoFout):
            fk.parse_verhouding(tekst)

    def test_lees_env(self, tmp_path):
        env = tmp_path / ".env"
        env.write_text('# commentaar\nOPENAI_API_KEY="sk-test"\nLEEG\n', encoding="utf-8")
        assert fk.lees_env(env) == {"OPENAI_API_KEY": "sk-test"}

    def test_lees_env_ontbreekt(self, tmp_path):
        assert fk.lees_env(tmp_path / "bestaat-niet") == {}

    def test_instellingen_laden_uit_projectconfig(self):
        instellingen = fk.Instellingen.laad(fk.CONFIG_PAD, Path("/root"))
        assert instellingen.verhouding == 0.75
        assert {"hout", "marmer"} <= set(instellingen.achtergronden)
        assert "Never add or remove ingredients" in instellingen.prompt("marmer")


class TestUitsnede:
    def test_percentages(self):
        uitsnede = fk.Uitsnede.van_percentages(1448, 1086, links=15, rechts=6)
        assert uitsnede == fk.Uitsnede(x=217, y=0, breedte=1144, hoogte=1086)

    def test_percentages_te_veel(self):
        with pytest.raises(fk.FotoFout):
            fk.Uitsnede.van_percentages(100, 100, links=60, rechts=40)

    def test_midden_in_het_midden_houdt_hele_foto(self):
        assert fk.Uitsnede.rond_midden(1086, 1448, 50, 50, 0.75) == fk.Uitsnede(0, 0, 1086, 1448)

    def test_midden_hoog_snijdt_alleen_onderkant(self):
        uitsnede = fk.Uitsnede.rond_midden(1086, 1448, 50, 45, 0.75)
        assert uitsnede.x == 0 and uitsnede.y == 0 and uitsnede.breedte == 1086
        assert uitsnede.hoogte == round(2 * 0.45 * 1448)
        assert uitsnede.breedte / uitsnede.hoogte <= 0.75 * 1.15

    def test_midden_ver_weg_blijft_binnen_speling(self):
        uitsnede = fk.Uitsnede.rond_midden(1086, 1448, 50, 25, 0.75)
        assert uitsnede.breedte / uitsnede.hoogte == pytest.approx(0.75 * 1.15, rel=0.01)
        midden_y = uitsnede.y + uitsnede.hoogte / 2
        assert midden_y == pytest.approx(0.25 * 1448, abs=1)

    def test_liggende_foto_wordt_staand(self):
        uitsnede = fk.Uitsnede.rond_midden(1448, 1086, 50, 50, 0.75)
        assert uitsnede.hoogte == 1086
        assert uitsnede.breedte == int(1086 * 0.75)
        assert uitsnede.x == round(724 - uitsnede.breedte / 2)

    def test_midden_buiten_foto(self):
        with pytest.raises(fk.FotoFout):
            fk.Uitsnede.rond_midden(100, 100, 0, 50, 0.75)


class TestReceptSjabloon:
    def test_maakt_bestand(self, tmp_path):
        pad = fk.ReceptSjabloon().maak(tmp_path, "mijn-shakshuka", "Mijn shakshuka")
        tekst = pad.read_text(encoding="utf-8")
        assert tekst.startswith('---\ntitel: "Mijn shakshuka"\n')
        assert "concept: true" in tekst

    def test_overschrijft_niet(self, tmp_path):
        pad = tmp_path / "x.md"
        pad.write_text("eigen tekst", encoding="utf-8")
        fk.ReceptSjabloon().maak(tmp_path, "x", "X")
        assert pad.read_text(encoding="utf-8") == "eigen tekst"

    def test_gebruikt_sjabloonbestand_met_nieuwe_titel(self, tmp_path):
        sjabloon = tmp_path / "template.md"
        sjabloon.write_text(
            "---\ntitel: Slug\npersonen: 4\nintro: \"hoi.\"\n---\n\nStap 1\n\n[foto 2]\n",
            encoding="utf-8",
        )
        pad = fk.ReceptSjabloon(sjabloon).maak(tmp_path / "uit", "pasta", "Pasta") if (
            (tmp_path / "uit").mkdir() is None
        ) else None
        assert pad.read_text(encoding="utf-8") == (
            "---\ntitel: \"Pasta\"\npersonen: 4\nintro: \"hoi.\"\n---\n\nStap 1\n\n[foto 2]\n"
        )

    def test_ontbrekend_sjabloon_valt_terug_op_standaard(self, tmp_path):
        tekst = fk.ReceptSjabloon(tmp_path / "bestaat-niet.md").tekst("X")
        assert tekst.startswith('---\ntitel: "X"\n')

    def test_projectsjabloon_geeft_geldige_frontmatter(self):
        import yaml

        instellingen = fk.Instellingen.laad(fk.CONFIG_PAD, Path(__file__).resolve().parents[1])
        tekst = fk.ReceptSjabloon(instellingen.sjabloon).tekst("Pasta carciofi")
        data = yaml.safe_load(tekst.split("---")[1])
        assert data["titel"] == "Pasta carciofi"
        assert data["concept"] is True

    def test_frontmatter_is_geldige_yaml(self, tmp_path):
        import yaml

        pad = fk.ReceptSjabloon().maak(tmp_path, "a", "Pasta: 'snel' & \"lekker\"")
        data = yaml.safe_load(pad.read_text(encoding="utf-8").split("---")[1])
        assert data["titel"] == "Pasta: 'snel' & \"lekker\""
        assert data["ingredienten"] == []


class TestAchtergrondBewerker:
    def test_verzoek(self):
        body = fk.AchtergrondBewerker("key", "model-x", "high").verzoek(b"png", "prompt")
        assert body["model"] == "model-x"
        assert body["prompt"] == "prompt"
        assert (
            body["images"][0]["image_url"]
            == "data:image/png;base64," + base64.b64encode(b"png").decode()
        )


class TestFotoVerbeteraar:
    @pytest.fixture
    def verbeteraar(self) -> fk.FotoVerbeteraar:
        return fk.FotoVerbeteraar(fk.VerbeterInstellingen())

    def test_witbalans_trekt_kleurzweem_bij_maar_beperkt(self, verbeteraar):
        blauw = Image.new("RGB", (10, 10), (100, 110, 140))
        rood, groen, blauwkanaal = verbeteraar.witbalans(blauw).getpixel((0, 0))
        assert blauwkanaal < 140 and rood > 100
        assert blauwkanaal >= round(140 * (1 - 0.08))

    def test_neutraal_blijft_neutraal(self, verbeteraar):
        grijs = Image.new("RGB", (10, 10), (120, 120, 120))
        assert verbeteraar.witbalans(grijs).getpixel((0, 0)) == (120, 120, 120)

    def test_verbeter_is_deterministisch_en_behoudt_formaat(self, verbeteraar, tmp_path):
        bron = tmp_path / "bron.png"
        beeld = Image.new("RGB", (64, 48))
        beeld.putdata([((x * 4) % 256, (x * 7) % 256, 90) for x in range(64 * 48)])
        beeld.save(bron)
        eerste, tweede = tmp_path / "a.png", tmp_path / "b.png"
        verbeteraar.verbeter(bron, eerste)
        verbeteraar.verbeter(bron, tweede)
        assert eerste.read_bytes() == tweede.read_bytes()
        with Image.open(eerste) as resultaat:
            assert resultaat.size == (64, 48)

    def test_instellingen_uit_dict(self):
        s = fk.VerbeterInstellingen.van_dict({"witbalans_sterkte": 0, "scherpte": {"percent": 10}})
        assert s.witbalans_sterkte == 0
        assert s.scherpte_percent == 10
        assert s.helderheid_radius == fk.VerbeterInstellingen().helderheid_radius


class TestWerkstroom:
    def test_ongeldige_slug(self, instellingen):
        with pytest.raises(fk.FotoFout):
            fk.FotoWerkstroom(instellingen, "Mijn Shakshuka")

    def test_naam_met_nummer(self, instellingen):
        werkstroom = fk.FotoWerkstroom(instellingen, "pasta", nummer=2)
        assert werkstroom.sitefoto.name == "pasta-2.png"

    def test_bijsnijden_zonder_werkversie(self, instellingen):
        with pytest.raises(fk.FotoFout):
            fk.FotoWerkstroom(instellingen, "pasta").bijsnijden(lambda b, h: None)

    def test_achtergrond_onbekende_stijl(self, instellingen, tmp_path):
        if not HEEFT_SIPS:
            pytest.skip("sips alleen op macOS")
        werkstroom = fk.FotoWerkstroom(instellingen, "pasta")
        werkstroom.plak(maak_png(tmp_path / "in.png", 40, 40))
        with pytest.raises(fk.FotoFout, match="Onbekende stijl"):
            werkstroom.achtergrond("hout", "key")

    def test_achtergrond_zonder_key(self, instellingen):
        with pytest.raises(fk.FotoFout, match="OPENAI_API_KEY"):
            fk.FotoWerkstroom(instellingen, "pasta").achtergrond("marmer", None)

    @pytest.mark.skipif(not HEEFT_SIPS, reason="sips alleen op macOS")
    def test_volledige_ronde_met_nep_api(self, instellingen, tmp_path, monkeypatch):
        prompts = []

        def nep_bewerk(self, bron, doel, prompt):
            prompts.append(prompt)
            shutil.copyfile(bron, doel)

        monkeypatch.setattr(fk.AchtergrondBewerker, "bewerk", nep_bewerk)
        werkstroom = fk.FotoWerkstroom(instellingen, "pasta")
        origineel = werkstroom.plak(maak_png(tmp_path / "in.png", 120, 160))
        assert origineel.parent == instellingen.originelen

        with pytest.raises(fk.FotoFout):
            werkstroom.plak(tmp_path / "in.png")

        werkstroom.achtergrond("marmer", "key")
        assert prompts == ["marble please"]
        sitefoto = werkstroom.bijsnijden(
            lambda b, h: fk.Uitsnede.van_percentages(b, h, links=25, rechts=25)
        )
        assert fk.Sips().afmetingen(sitefoto) == (60, 160)

        werkstroom.herstel()
        assert fk.Sips().afmetingen(sitefoto) == (120, 160)

        werkstroom.info()

    @pytest.mark.skipif(not HEEFT_SIPS, reason="sips alleen op macOS")
    def test_stijl_geen_gebruikt_geen_api(self, instellingen, tmp_path, monkeypatch):
        def mag_niet(*args, **kwargs):
            raise AssertionError("OpenAI mag niet aangeroepen worden bij stijl 'geen'")

        monkeypatch.setattr(fk.AchtergrondBewerker, "bewerk", mag_niet)
        werkstroom = fk.FotoWerkstroom(instellingen, "pasta")
        werkstroom.plak(maak_png(tmp_path / "in.png", 30, 40))
        werkstroom.achtergrond("geen", None)
        assert fk.Sips().afmetingen(werkstroom.werkversie) == (30, 40)
        assert not list(instellingen.werk.glob("*.bron.png"))
        assert not list(instellingen.werk.glob("*.verbeterd.png"))

    def test_main_recept(self, monkeypatch, instellingen):
        monkeypatch.setattr(fk.Instellingen, "laad", classmethod(lambda cls: instellingen))
        instellingen.recepten.mkdir(parents=True)
        assert fk.main(["recept", "mijn-shakshuka"]) == 0
        assert (instellingen.recepten / "mijn-shakshuka.md").is_file()

    def test_main_fout_geeft_exitcode_1(self, monkeypatch, instellingen):
        monkeypatch.setattr(fk.Instellingen, "laad", classmethod(lambda cls: instellingen))
        assert fk.main(["recept", "Fout Naam"]) == 1
