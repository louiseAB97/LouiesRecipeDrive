"""Integratietests voor de receptcontrole met tijdelijke Markdown-bestanden."""

import logging
from types import SimpleNamespace

import pytest

import check_recepten as controle


def schrijf_recept(map_pad, naam, velden, bereiding="Bereid het gerecht."):
    """Schrijf een recept in een tijdelijke collectie."""
    map_pad.mkdir(exist_ok=True)
    pad = map_pad / f"{naam}.md"
    pad.write_text(f"---\n{velden}\n---\n\n{bereiding}\n", encoding="utf-8")
    return pad


def test_geldig_paar_slaagt_en_ongematchte_recepten_zijn_waarschuwingen(
    tmp_path, monkeypatch, caplog
):
    """Een ontbrekende vertaling is toegestaan; gekoppelde slugs mogen spaties bevatten."""
    nl = tmp_path / "recepten"
    en = tmp_path / "recipes"
    schrijf_recept(
        nl,
        "pasta carciofi",
        "titel: Pasta carciofi\npersonen: 4\ntijd: 40\ningredienten:\n  - 1/2 citroen",
    )
    schrijf_recept(nl, "soep", "titel: Soep\ningredienten:\n  - water")
    schrijf_recept(
        en,
        "pasta-carciofi",
        "titel: Pasta carciofi\npersonen: 4\ntijd: 40\n"
        "ingredienten:\n  - 1/2 lemon\nnl: pasta-carciofi",
    )
    monkeypatch.setattr(controle, "MAPPEN", {"nl": nl, "en": en})
    monkeypatch.setattr(controle, "staged_recepten", lambda: (set(), set()))

    with caplog.at_level(logging.INFO, logger="check_recepten"):
        assert controle.main() == 0

    assert "soep.md: geen Engelse tegenhanger" in caplog.text


def test_afwijkende_porties_en_decimalen_blokkeren_commit(tmp_path, monkeypatch, caplog):
    """Een inhoudelijk verschil en een decimaal leveren afzonderlijke fouten op."""
    nl = tmp_path / "recepten"
    en = tmp_path / "recipes"
    schrijf_recept(nl, "soep", "titel: Soep\npersonen: 2\ningredienten:\n  - 1/2 ui")
    schrijf_recept(
        en,
        "soup",
        "titel: Soup\npersonen: 4\ningredienten:\n  - 0.5 onion\nnl: soep",
    )
    monkeypatch.setattr(controle, "MAPPEN", {"nl": nl, "en": en})
    monkeypatch.setattr(controle, "staged_recepten", lambda: (set(), set()))

    with caplog.at_level(logging.ERROR, logger="check_recepten"):
        assert controle.main() == 1

    assert "decimaal getal gevonden" in caplog.text
    assert "'personen' (4) verschilt" in caplog.text


def test_ongeldige_frontmatter_en_ontbrekende_tegenhanger(tmp_path):
    """Een YAML-fout wordt gemeld en een verbroken taalverwijzing wordt afgekeurd."""
    nl = tmp_path / "recepten"
    en = tmp_path / "recipes"
    schrijf_recept(nl, "fout", "titel: [")
    schrijf_recept(en, "soup", "titel: Soup\ningredienten:\n  - water\nnl: soep")

    recepten, fouten = controle.lees_recepten(nl)
    assert not recepten
    assert "geen geldige YAML" in fouten[0]

    engels, en_fouten = controle.lees_recepten(en)
    assert not en_fouten
    checker = controle.ReceptenChecker(recepten, engels)
    checker.controleer()
    assert "bestand dat niet bestaat" in checker.fouten[0]


def test_gewijzigd_nl_recept_vergt_gewijzigde_engelse_tegenhanger(tmp_path, monkeypatch, caplog):
    """Een commit met alleen NL mag geen verouderde vertaling achterlaten."""
    nl = tmp_path / "recepten"
    en = tmp_path / "recipes"
    schrijf_recept(nl, "soep", "titel: Soep\ningredienten:\n  - water")
    schrijf_recept(en, "soup", "titel: Soup\ningredienten:\n  - water\nnl: soep")
    monkeypatch.setattr(controle, "MAPPEN", {"nl": nl, "en": en})
    monkeypatch.setattr(controle, "staged_recepten", lambda: ({"soep"}, set()))

    with caplog.at_level(logging.ERROR, logger="check_recepten"):
        assert controle.main() == 1
    assert "wijzig en stage ook src/content/recipes/soup.md" in caplog.text


@pytest.mark.parametrize("staged_nl,staged_en", [({"soep"}, {"soup"}), (set(), {"soup"})])
def test_gewijzigd_paar_vergt_gelijke_tags_en_ingredienten(
    tmp_path, monkeypatch, caplog, staged_nl, staged_en
):
    """Ook als beide bestanden zijn gestaged blijven tags en aantallen gelijk."""
    nl = tmp_path / "recepten"
    en = tmp_path / "recipes"
    schrijf_recept(
        nl, "soep", "titel: Soep\ntags: [snel, soep]\ningredienten:\n  - water\n  - prei"
    )
    schrijf_recept(en, "soup", "titel: Soup\ntags: [soep]\ningredienten:\n  - water\nnl: soep")
    monkeypatch.setattr(controle, "MAPPEN", {"nl": nl, "en": en})
    monkeypatch.setattr(controle, "staged_recepten", lambda: (staged_nl, staged_en))

    with caplog.at_level(logging.ERROR, logger="check_recepten"):
        assert controle.main() == 1
    assert "ontbreken in EN: ['snel']" in caplog.text
    assert "aantal ingrediënten verschilt" in caplog.text


def test_nieuw_gepubliceerd_recept_heeft_engelse_tegenhanger_nodig(tmp_path):
    """Concepten mogen wachten, gepubliceerde NL-recepten niet."""
    nl = tmp_path / "recepten"
    schrijf_recept(nl, "soep", "titel: Soep\ningredienten:\n  - water")
    recepten, _ = controle.lees_recepten(nl)
    checker = controle.ReceptenChecker(recepten, {}, staged_nl={"soep"})
    checker.controleer()
    assert "gewijzigd zonder Engelse tegenhanger" in checker.fouten[0]

    recepten["soep"].data["concept"] = True
    checker = controle.ReceptenChecker(recepten, {}, staged_nl={"soep"})
    checker.controleer()
    assert not checker.fouten


def test_gewijzigd_paar_controleert_concept_en_aanwezigheid_intro(tmp_path):
    """Een gepubliceerde wijziging vereist ook de Engelse intro en publicatiestatus."""
    nl = tmp_path / "recepten"
    en = tmp_path / "recipes"
    schrijf_recept(
        nl, "soep", "titel: Soep\nconcept: false\nintro: Lekker\ningredienten:\n  - water"
    )
    schrijf_recept(
        en, "soup", "titel: Soup\nconcept: true\nintro: null\ningredienten:\n  - water\nnl: soep"
    )
    nl_recepten, _ = controle.lees_recepten(nl)
    en_recepten, _ = controle.lees_recepten(en)
    checker = controle.ReceptenChecker(
        nl_recepten, en_recepten, staged_nl={"soep"}, staged_en={"soup"}
    )
    checker.controleer()
    assert any("'concept' verschilt" in fout for fout in checker.fouten)
    assert any("'intro' moet in beide talen" in fout for fout in checker.fouten)


def test_staged_recepten_leest_alleen_recepten_uit_de_index(monkeypatch):
    """Staged slugs komen uit de Git-index, niet uit losse werkbestanden."""

    def fake_run(command, **kwargs):
        assert "--cached" in command
        assert kwargs["cwd"] == controle.ROOT
        return SimpleNamespace(
            stdout=(
                b"src/content/recepten/soep.md\0"
                b"src/content/recipes/soup.md\0"
                b"src/content/recepten/foto.jpg\0"
            )
        )

    monkeypatch.setattr(controle.subprocess, "run", fake_run)
    assert controle.staged_recepten() == ({"soep"}, {"soup"})
