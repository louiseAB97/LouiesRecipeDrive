"""Integratietests voor de receptcontrole met tijdelijke Markdown-bestanden."""

import logging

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
