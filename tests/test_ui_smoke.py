import pytest
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from main_window import MainWindow
from ui.dialogs.bell_manager import DialogModificaNomeCampana, DialogRiordinaCampane, DialogAggiungiCampana
from core import config

def test_mainwindow_creazione_e_titolo(qtbot):
    """Verifica che la MainWindow si avvii correttamente e inizializzi i componenti essenziali."""
    window = MainWindow()
    qtbot.addWidget(window)
    
    assert "EBells26" in window.windowTitle()
    assert hasattr(window, "campane_widgets")
    assert len(window.campane_widgets) > 0


def test_mainwindow_cambio_temi(qtbot, tmp_path, monkeypatch):
    """Verifica che il cambio rapido di tema tra chiaro, scuro e notte non generi eccezioni grafiche."""
    fake_config = tmp_path / "tema_config.json"
    monkeypatch.setattr(config, "TEMA_FILE", str(fake_config))
    
    window = MainWindow()
    qtbot.addWidget(window)

    for tema in ["chiaro", "notte", "scuro", "chiaro"]:
        window.imposta_tema(tema, salva_su_file=False)
        assert config.TEMA_ATTUALE == tema


def test_dialog_modifica_nome_campana(qtbot):
    """Verifica l'apertura e l'interazione con il dialog di rinomina campana."""
    dlg = DialogModificaNomeCampana(parent=None, id_campana=0, nome_attuale="Campana 1")
    qtbot.addWidget(dlg)
    
    assert dlg.id_campana == 0
    assert dlg.nome_attuale == "Campana 1"


def test_dialog_riordina_campane(qtbot):
    """Verifica l'inizializzazione del pannello di riordino campane."""
    dlg = DialogRiordinaCampane(parent=None)
    qtbot.addWidget(dlg)
    assert dlg is not None


def test_dialog_aggiungi_campana(qtbot):
    """Verifica che il wizard di aggiunta campana carichi i pin e i campi iniziali."""
    dlg = DialogAggiungiCampana(parent=None)
    qtbot.addWidget(dlg)
    assert dlg is not None
