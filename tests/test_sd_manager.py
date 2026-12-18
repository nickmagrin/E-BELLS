from PyQt6.QtCore import QObject, pyqtSignal

from core.sd_manager import (
    OfflineSdStorage, ebc_to_ebells, ebells_to_ebc, sanitize_8_3_name
)
from core.serial_comm import SerialThread
from ui.dialogs.sd_manager_dialog import SdManagerDialog


def test_sanitize_8_3_name():
    assert sanitize_8_3_name("seconda prova.ebells") == "SECONDAP.EBC"
    assert sanitize_8_3_name("suonate festive", is_dir=True) == "SUONATEF"
    assert sanitize_8_3_name("   ", is_dir=False) == "BRANO01.EBC"


def test_ebells_ebc_roundtrip():
    sample = {
        "num_campane": 6,
        "eventi_comandi": [
            {"tempo": 1.25, "campana": 0, "comando": "P1"},
            {"tempo": 2.5, "campana": 2, "comando": "P2"},
        ],
    }
    ebc_text, suggested = ebells_to_ebc(sample)
    assert suggested == "BRANO01.EBC"
    assert "1250,0,P1" in ebc_text
    assert "2500,2,P2" in ebc_text

    restored = ebc_to_ebells(ebc_text, num_campane=6)
    assert len(restored["eventi_comandi"]) == 2
    assert restored["eventi_comandi"][0] == {"tempo": 1.25, "campana": 0, "comando": "P1"}
    assert restored["eventi_comandi"][1] == {"tempo": 2.5, "campana": 2, "comando": "P2"}


def test_offline_sd_storage_crud(tmp_path):
    sd = OfflineSdStorage(str(tmp_path))
    folder = sd.mkdir("/festa")
    assert folder == "FESTA"
    fname = sd.write_file("/FESTA/prova.ebc", "0,0,P1\n")
    assert fname == "PROVA.EBC"

    entries = sd.list_dir("/FESTA")
    assert len(entries) == 1
    assert entries[0]["name"] == "PROVA.EBC"

    renamed = sd.rename("/FESTA/PROVA.EBC", "campana1")
    assert renamed == "CAMPANA1.EBC"
    assert "0,0,P1" in sd.read_file("/FESTA/CAMPANA1.EBC")

    sd.delete("/FESTA/CAMPANA1.EBC")
    assert sd.list_dir("/FESTA") == []


def test_sd_manager_dialog_offline_smoke(qtbot, tmp_path):
    sd = OfflineSdStorage(str(tmp_path))
    sd.write_file("/TEST01.EBC", "100,0,P1\n")

    dlg = SdManagerDialog(offline_root=str(tmp_path), is_online=False)
    qtbot.addWidget(dlg)

    assert dlg.list_widget.count() == 1
    assert "TEST01.EBC" in dlg.list_widget.item(0).text()

    dlg.list_widget.setCurrentRow(0)
    with qtbot.waitSignal(dlg.offline_play_requested, timeout=500) as sig:
        dlg._play_selected()
    assert sig.args[0] == "TEST01.EBC"
    assert "100,0,P1" in sig.args[1]


def test_serial_sd_response_parsing(qtbot):
    class Holder(QObject):
        sd_response = pyqtSignal(str)

    h = Holder()
    thread = SerialThread.__new__(SerialThread)
    thread._buffer = bytearray(b"SDLIST:/\nSDITEM:F,PROVA.EBC,42\nSDEND\n")
    thread.sd_response = h.sd_response

    lines = []
    thread.sd_response.connect(lambda s: lines.append(s))
    thread._parse_buffer()

    assert lines == ["SDLIST:/", "SDITEM:F,PROVA.EBC,42", "SDEND"]
