import os
import json
import math
import pytest
from core import config

def test_default_campane_config():
    """Verifica che la configurazione di default contenga le campane previste con valori fisici validi."""
    assert len(config.CAMPANE_CONFIG) >= 6
    for i, cfg in enumerate(config.CAMPANE_CONFIG):
        assert "nome" in cfg
        assert "omega0" in cfg and cfg["omega0"] > 0
        assert "aMax" in cfg and cfg["aMax"] > 0
        assert "freq_hz" in cfg and cfg["freq_hz"] > 0
        assert cfg["aMinBicchiere"] > cfg["aMaxDistesa"]


@pytest.mark.parametrize("pin_in, pin_out", [
    ("2", "D2"),
    ("13", "D13"),
    ("d4", "D4"),
    ("D5", "D5"),
    ("a0", "A0"),
    ("A3", "A3"),
    ("D53", "D53")
])
def test_formatta_pin_standard(pin_in, pin_out):
    """Verifica che la normalizzazione dei nomi dei pin sia corretta per tutte le varianti."""
    assert config.formatta_pin_standard(pin_in) == pin_out


@pytest.mark.parametrize("id_campana", [0, 1, 2, 5, 8])
def test_crea_config_base_campana(id_campana):
    """Verifica che la creazione di una nuova campana generi tutti i campi obbligatori."""
    cfg = config.crea_config_base_campana(id_campana)
    assert cfg["nome"] == f"Campana {id_campana + 1}"
    assert cfg["omega0"] > 0
    assert cfg["passiGiroMotore"] == 200.0
    assert cfg["freq_hz"] > 0
    assert cfg["motore"] in ["NEMA 17", "NEMA 23"]


@pytest.mark.parametrize("r_salita, r_calata, periodo, riduzione", [
    (1, 1, 0.2, 1.0),      # Valori minimi estremi
    (5, 5, 1.5, 4.0),      # Valori tipici
    (50, 50, 5.0, 10.0),   # Valori elevati
    (20, 15, 2.0, 2.0),    # Rapporto standard NEMA 23
])
def test_applica_parametri_campana_combinazioni(r_salita, r_calata, periodo, riduzione):
    """Verifica che combinazioni estreme di parametri fisici non causino divisioni per zero o valori non validi."""
    base_cfg = config.crea_config_base_campana(0)
    params = {
        "a_bicchiere_deg": 165.0,
        "a_distesa_deg": 70.0,
        "rintocchi_salita": r_salita,
        "rintocchi_calata": r_calata,
        "periodo_t": periodo,
        "riduzione": riduzione,
        "nome": "Campana Test",
        "freq_hz": 440,
        "motore": "NEMA 17"
    }
    config.applica_parametri_campana(base_cfg, params)
    
    assert base_cfg["nome"] == "Campana Test"
    assert base_cfg["incrementoA"] > 0
    assert base_cfg["kSmorzamentoForzato"] > 0
    assert base_cfg["omega0"] > 0
    assert not math.isnan(base_cfg["incrementoA"])
    assert not math.isinf(base_cfg["kSmorzamentoForzato"])


def test_salva_e_carica_tema(tmp_path, monkeypatch):
    """Verifica salvataggio e ripristino dei temi dell'interfaccia (chiaro, notte, scuro)."""
    fake_config_dir = tmp_path / "config"
    fake_config_dir.mkdir()
    monkeypatch.setattr(config, "CONFIG_DIR", str(fake_config_dir))
    monkeypatch.setattr(config, "TEMA_FILE", str(fake_config_dir / "tema_config.json"))

    for tema in ["chiaro", "notte", "scuro", "dark", "night"]:
        config.salva_tema_salvato(tema)
        letto = config.carica_tema_salvato()
        atteso = "scuro" if tema == "dark" else ("notte" if tema == "night" else tema)
        assert letto == atteso


def test_salva_e_carica_colori_led(tmp_path, monkeypatch):
    """Verifica che la personalizzazione dei colori LED venga memorizzata correttamente."""
    fake_config_dir = tmp_path / "config"
    fake_config_dir.mkdir()
    monkeypatch.setattr(config, "CONFIG_DIR", str(fake_config_dir))
    monkeypatch.setattr(config, "COLORI_LED_FILE", str(fake_config_dir / "colori_led.json"))

    nuovi_colori = {
        "salita": "yellow",
        "distesa": "cyan",
        "concerto": "magenta",
        "calata": "blue",
        "applica_a_pulsanti": False
    }
    config.salva_colori_led(nuovi_colori)
    config.carica_colori_led()
    assert config.COLORI_LED_ATTUALI["salita"] == "yellow"
    assert config.COLORI_LED_ATTUALI["distesa"] == "cyan"
    assert config.COLORI_LED_ATTUALI["applica_a_pulsanti"] is False


def test_salva_e_carica_lingua(tmp_path, monkeypatch):
    """Verifica salvataggio e ripristino della lingua dell'interfaccia in tema_lingua.json."""
    fake_config_dir = tmp_path / "config"
    fake_config_dir.mkdir()
    monkeypatch.setattr(config, "CONFIG_DIR", str(fake_config_dir))
    monkeypatch.setattr(config, "TEMA_LINGUA_FILE", str(fake_config_dir / "tema_lingua.json"))
    monkeypatch.setattr(config, "TEMA_FILE", str(fake_config_dir / "tema_lingua.json"))

    config.salva_lingua_salvata("en")
    assert config.carica_lingua_salvata() == "en"

    config.salva_tema_salvato("scuro")
    # Verifichiamo che salvare il tema non resetti la lingua
    tema, lingua = config.carica_tema_lingua_salvati()
    assert tema == "scuro"
    assert lingua == "en"

    config.salva_lingua_salvata("it")
    tema, lingua = config.carica_tema_lingua_salvati()
    assert tema == "scuro"
    assert lingua == "it"


def test_locale_tr_funzionamento():
    """Verifica le traduzioni base e il fallback di core.locale."""
    from core import locale as loc
    loc.imposta_lingua("it")
    assert loc.tr("btn_salva") == "Salva"
    assert loc.tr("btn_chiudi") == "Chiudi"
    assert loc.tr("chiave_inesistente_xyz") == "chiave_inesistente_xyz"

    loc.imposta_lingua("en")
    assert loc.tr("btn_salva") == "Save"
    assert loc.tr("btn_chiudi") == "Close"
    # Fallback se una chiave manca in en
    loc.STRINGS["it"]["chiave_solo_it"] = "Solo Italiano"
    assert loc.tr("chiave_solo_it") == "Solo Italiano"

    # Reset in italiano
    loc.imposta_lingua("it")


def test_locale_chiavi_provvisoria():
    """Verifica la corretta presenza e formattazione delle chiavi di traduzione per la configurazione provvisoria."""
    from core import locale as loc

    loc.imposta_lingua("en")
    assert "Parameters (4 bells) from:" in loc.tr("cfg_provvisoria_parametri_desc", n=4, file="campane.json")
    assert "Bell parameters from 'campane.json' have been saved as default" in loc.tr("popup_config_salvata_parametri_msg", file="campane.json")
    assert "LED colors loaded from:" in loc.tr("cfg_provvisoria_led_desc", file="led.json")
    assert "LED colors from 'led.json' have been saved as default" in loc.tr("popup_config_salvata_led_msg", file="led.json")
    assert "Theme Dark loaded from:" in loc.tr("cfg_provvisoria_tema_desc", tema="Dark", file="tema.json")
    assert "Theme 'dark' from 'tema.json' has been saved as default" in loc.tr("popup_config_salvata_tema_msg", tema="dark", file="tema.json")
    assert loc.tr("popup_config_salvata_titolo") == "Configuration Saved"

    loc.imposta_lingua("it")
    assert "Parametri (4 campane) da:" in loc.tr("cfg_provvisoria_parametri_desc", n=4, file="campane.json")
    assert "I parametri campane da 'campane.json' sono stati salvati come predefiniti" in loc.tr("popup_config_salvata_parametri_msg", file="campane.json")
    assert loc.tr("popup_config_salvata_titolo") == "Configurazione Salvata"
