import pytest
from core import codegen

@pytest.mark.parametrize("pin_in, pin_cpp", [
    ("D2", "2"),
    ("D13", "13"),
    ("D53", "53"),
    ("A0", "A0"),
    ("A15", "A15"),
    ("2", "2"),
])
def test_formatta_pin_per_cpp(pin_in, pin_cpp):
    """Verifica che la formattazione pin per C++ generi costanti compatibili Arduino."""
    assert codegen.formatta_pin_per_cpp(pin_in) == pin_cpp


def test_aggiorna_file_campane_h_dry_run(tmp_path, monkeypatch):
    """Verifica la generazione dei blocchi C++ per include/campane.h con vari set di parametri."""
    fake_base = tmp_path
    fake_include = fake_base / "include"
    fake_include.mkdir()
    monkeypatch.setattr(codegen, "BASE_DIR", str(fake_base))

    tutti_params = [
        {
            "nome": "Campana 1 (Test)",
            "freq_hz": 880,
            "riduzione": 4.0,
            "periodo_t": 1.4,
            "a_distesa_deg": 70.0,
            "a_bicchiere_deg": 165.0,
            "rintocchi_salita": 8,
            "rintocchi_calata": 10,
            "motore": "NEMA 17"
        },
        {
            "nome": "Campana 2 (Test)",
            "freq_hz": 440,
            "riduzione": 2.0,
            "periodo_t": 2.0,
            "a_distesa_deg": 150.0,
            "a_bicchiere_deg": 170.0,
            "rintocchi_salita": 20,
            "rintocchi_calata": 15,
            "motore": "NEMA 23"
        }
    ]

    codegen.aggiorna_file_campane_h(tutti_params)
    file_campane = fake_include / "campane.h"
    assert file_campane.exists()
    
    contenuto = file_campane.read_text(encoding="utf-8")
    assert "static const ConfigCampana campane_default[]" in contenuto
    assert "Campana 1 (Test)" in contenuto
    assert "Campana 2 (Test)" in contenuto
    assert "passiGiroMotore" in contenuto
