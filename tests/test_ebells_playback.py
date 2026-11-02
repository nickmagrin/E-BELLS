import os
import json
import tempfile
import pytest
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from core.config import SYNC1, SYNC2, MSG_PULSANTE
from core.physics import CampanaSimulata, DISTESA_REGIME, REGIME
from main_window import MainWindow
from ui.dialogs.player_dialog import DialogPlayerRegistrazione


def test_serial_thread_msg_pulsante(qtbot):
    """Verifica che SerialThread decodifichi correttamente MSG_PULSANTE."""
    from core.serial_comm import SerialThread
    # Creiamo un'istanza mock di SerialThread senza aprire la porta reale
    class DummySerialThread(SerialThread):
        def __init__(self):
            super().__init__.__wrapped__(self) if hasattr(super().__init__, '__wrapped__') else None

    # Test diretto di _handle_payload
    thread = DummySerialThread.__new__(DummySerialThread)
    thread._buffer = bytearray()
    from PyQt6.QtCore import pyqtSignal, QObject
    class SignalHolder(QObject):
        pulsante_received = pyqtSignal(int, str)
    sh = SignalHolder()
    thread.pulsante_received = sh.pulsante_received

    ricevuti = []
    thread.pulsante_received.connect(lambda ig, cmd: ricevuti.append((ig, cmd)))

    thread._handle_payload(MSG_PULSANTE, bytes([2, 1]))
    assert len(ricevuti) == 1
    assert ricevuti[0] == (2, "P1")

    thread._handle_payload(MSG_PULSANTE, bytes([0, 2]))
    assert len(ricevuti) == 2
    assert ricevuti[1] == (0, "P2")


def test_campana_simulata_avvio_fluido():
    """Verifica che la campana inizi a oscillare dolcemente da 0 senza salti bruschi di ampiezza o fase."""
    c = CampanaSimulata(0)
    assert c.stato == 0  # RIPOSO
    assert c.theta == 0.0
    assert c.fase_angolare == 0.0

    # Invia comando P1: avvio distesa
    c.elabora_comando("P1")
    assert c.stato != 0

    # Al primo tick (20ms), l'angolo deve iniziare dolcemente vicino a 0.0, senza salti istantanei
    c.aggiorna(dt=0.02)
    assert abs(c.theta) < 0.05  # Parte morbidamente da 0.0 rad
    assert c.A > 0.0


def test_widget_campana_impulso_visivo(qtbot):
    """Verifica l'impulso visivo di tocco su WidgetCampana."""
    from ui.widgets.bell_canvas import WidgetCampana
    w = WidgetCampana()
    assert not w.impulso_attivo
    w.attiva_impulso_visivo(1)
    assert w.impulso_attivo
    assert w.direzione_impulso == 1
    w._reset_impulso()
    assert not w.impulso_attivo


def test_dialog_player_ebells_playback(qtbot):
    """Verifica che la riproduzione di un file .ebells muova la grafica e invii comandi."""
    dati = {
        "applicazione": "EBells26",
        "formato": "sequenza_campane",
        "durata_secondi": 2.0,
        "num_campane": 6,
        "eventi_comandi": [
            {"tempo": 0.1, "campana": 1, "comando": "P2"}
        ],
        "eventi_audio": [
            {"tempo": 0.2, "campana": 1},
            {"tempo": 0.4, "campana": 2}
        ]
    }
    with tempfile.NamedTemporaryFile("w", suffix=".ebells", delete=False) as f:
        json.dump(dati, f)
        percorso = f.name

    try:
        win = MainWindow()
        win.attiva_modalita_offline()
        win._avvia_dialog_player(percorso)
        dlg = win.dialog_player

        assert dlg.is_sequenza
        dlg.avvia_esecuzione()
        assert dlg.is_in_esecuzione

        # Fai avanzare di 0.5 s
        dlg.tempo_virtuale = 0.5
        dlg._tick_avanzamento()

        # Verifica che la campana 1 e 2 si siano mosse
        c1 = win.campane_simulate.get(1)
        c2 = win.campane_simulate.get(2)
        assert c1.stato != 0
        assert c2.stato != 0
        assert c1.A > 0.0
        assert c2.A > 0.0

        dlg.ferma_esecuzione(resetta=True)
        assert not dlg.is_in_esecuzione
    finally:
        if os.path.exists(percorso):
            os.remove(percorso)




def test_dialog_player_sgancio_attivo_opzioni(qtbot, monkeypatch):
    """Verifica la gestione del pop-up quando il pulsante di sgancio è attivo."""
    from PyQt6.QtWidgets import QMessageBox

    dati = {
        "applicazione": "EBells26",
        "formato": "sequenza_campane",
        "durata_secondi": 2.0,
        "num_campane": 6,
        "eventi_comandi": [
            {"tempo": 0.1, "campana": 1, "comando": "P2"}
        ],
        "eventi_audio": [
            {"tempo": 0.2, "campana": 1}
        ]
    }
    with tempfile.NamedTemporaryFile("w", suffix=".ebells", delete=False) as f:
        json.dump(dati, f)
        percorso = f.name

    try:
        win = MainWindow()
        win.attiva_modalita_offline()
        # Attiva il pulsante di sgancio
        win.stato_sgancio_simulato = True
        assert win.is_sgancio_attivo()

        win._avvia_dialog_player(percorso)
        dlg = win.dialog_player

        # 1. Caso Annulla (Opzione 3): togliere lo sgancio e riprovare
        def mock_exec_annulla(self_box):
            assert self_box.sizeHint().width() >= 650, f"Larghezza insufficiente: {self_box.sizeHint().width()}"
            info_txt = self_box.informativeText()
            assert "Opzione 1:" in info_txt
            assert "Opzione 2:" in info_txt
            assert "Opzione 3:" in info_txt
            for b in self_box.buttons():
                if "opzione 3" in b.text().lower() or "option 3" in b.text().lower() or "annulla" in b.text().lower():
                    self_box._clicked = b
                    break

        monkeypatch.setattr(QMessageBox, "exec", mock_exec_annulla)
        monkeypatch.setattr(QMessageBox, "clickedButton", lambda s: getattr(s, '_clicked', None))

        dlg.avvia_esecuzione()
        assert not dlg.is_in_esecuzione

        # 2. Caso Opzione 1: Esegui solo suono da computer
        def mock_exec_solo_suono(self_box):
            for b in self_box.buttons():
                if "opzione 1" in b.text().lower() or "option 1" in b.text().lower() or "solo suono" in b.text().lower():
                    self_box._clicked = b
                    break

        monkeypatch.setattr(QMessageBox, "exec", mock_exec_solo_suono)
        dlg.avvia_esecuzione()
        assert dlg.is_in_esecuzione
        assert dlg.modalita_sgancio_play == "solo_suono"

        dlg.tempo_virtuale = 0.5
        dlg._tick_avanzamento()

        # Campana 1 non deve essersi mossa (RIPOSO)
        c1 = win.campane_simulate[1]
        assert c1.stato == 0
        dlg.ferma_esecuzione(resetta=True)

        # 3. Caso Opzione 2: Esegui suono e movimento solo da computer
        def mock_exec_suono_movimento(self_box):
            for b in self_box.buttons():
                if "opzione 2" in b.text().lower() or "option 2" in b.text().lower() or "suono e movimento" in b.text().lower():
                    self_box._clicked = b
                    break

        monkeypatch.setattr(QMessageBox, "exec", mock_exec_suono_movimento)
        dlg.avvia_esecuzione()
        assert dlg.is_in_esecuzione
        assert dlg.modalita_sgancio_play == "computer_completo"

        dlg.tempo_virtuale = 0.5
        dlg._tick_avanzamento()

        # Campana 1 DEVE essersi mossa anche con sgancio attivo
        assert c1.stato != 0
        assert c1.A > 0.0
        dlg.ferma_esecuzione(resetta=True)
    finally:
        if os.path.exists(percorso):
            os.remove(percorso)




def test_dialog_player_traduzione_inglese(qtbot):
    """Verifica che tutte le scritte nella finestra del player siano tradotte in inglese."""
    from core.locale import imposta_lingua

    dati = {
        "applicazione": "EBells26",
        "formato": "sequenza_campane",
        "durata_secondi": 2.5,
        "num_campane": 6,
        "eventi_comandi": [
            {"tempo": 0.1, "campana": 0, "comando": "P1"}
        ],
        "eventi_audio": [
            {"tempo": 0.3, "campana": 0}
        ]
    }
    with tempfile.NamedTemporaryFile("w", suffix=".ebells", delete=False) as f:
        json.dump(dati, f)
        percorso = f.name

    try:
        win = MainWindow()
        win.imposta_lingua("en", salva_su_file=False)
        win.attiva_modalita_offline()
        win._avvia_dialog_player(percorso)
        dlg = win.dialog_player

        assert "Sequence Playback" in dlg.windowTitle()
        assert dlg.btn_play.text() == "▶ Execute Sequence on Campanile"
        assert dlg.btn_chiudi.text() == "Close"
        assert dlg.btn_stop.text() == "■ Stop"
        assert "EBells26 Command Sequence File" in dlg.lbl_tipo.text()
        assert "Total duration:" in dlg.lbl_durata.text()
        assert "Commands:" in dlg.lbl_durata.text()
        assert "Strikes:" in dlg.lbl_durata.text()
        assert "Path:" in dlg.lbl_percorso.text()
        assert "Signal timeline:" in dlg.lbl_anteprima.text()
        assert dlg.tabella_eventi.horizontalHeaderItem(0).text() == "Time (s)"
        assert dlg.tabella_eventi.horizontalHeaderItem(1).text() == "Bell"
        assert dlg.tabella_eventi.horizontalHeaderItem(2).text() == "Type"
        assert dlg.tabella_eventi.horizontalHeaderItem(3).text() == "Action / Signal"
        assert dlg.tabella_eventi.item(0, 1).text() == "Bell 1"
        assert dlg.tabella_eventi.item(0, 2).text() == "Motion Command"
        assert "FULL SWING" in dlg.tabella_eventi.item(0, 3).text()

        dlg.close()
    finally:
        imposta_lingua("it")
        if os.path.exists(percorso):
            os.remove(percorso)


def test_dialog_player_audio_altezza_e_tooltip(qtbot):
    """Verifica che la finestra di Audio Playback abbia altezza aumentata e tooltip su percorso."""
    # Crea un file audio dummy wav
    with tempfile.NamedTemporaryFile("wb", suffix=".wav", delete=False) as f:
        # Header WAV minimale
        f.write(b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x44\xac\x00\x00\x88\x58\x01\x00\x02\x00\x10\x00data\x00\x00\x00\x00")
        percorso = f.name

    try:
        dlg = DialogPlayerRegistrazione(percorso)
        qtbot.addWidget(dlg)

        assert not dlg.is_sequenza
        assert dlg.is_audio
        assert dlg.height() >= 380
        assert dlg.minimumHeight() >= 340
        assert dlg.lbl_percorso.toolTip() == percorso

        dlg.close()
    finally:
        if os.path.exists(percorso):
            os.remove(percorso)


def test_popup_sgancio_attivo_scritte_it_e_en():
    """Verifica che la finestra di pop-up sgancio attivo mostri le 3 opzioni nel testo e nei pulsanti."""
    from core.locale import imposta_lingua, tr

    # Italiano
    imposta_lingua("it")
    msg_it = tr("popup_sgancio_attivo_msg")
    assert "• <b>Opzione 1:</b> Esegui solo suono da computer" in msg_it
    assert "• <b>Opzione 2:</b> Esegui suono e movimento solo da computer" in msg_it
    assert "• <b>Opzione 3:</b> Annulla: togliere lo sgancio e riprovare" in msg_it
    assert tr("btn_sgancio_opzione_1") == "Opzione 1"
    assert tr("btn_sgancio_opzione_2") == "Opzione 2"
    assert tr("btn_sgancio_opzione_3") == "Opzione 3"

    # English
    imposta_lingua("en")
    msg_en = tr("popup_sgancio_attivo_msg")
    assert "• <b>Option 1:</b> Play sound only from computer" in msg_en
    assert "• <b>Option 2:</b> Play sound and movement only from computer" in msg_en
    assert "• <b>Option 3:</b> Cancel: release disengage and retry" in msg_en
    assert tr("btn_sgancio_opzione_1") == "Option 1"
    assert tr("btn_sgancio_opzione_2") == "Option 2"
    assert tr("btn_sgancio_opzione_3") == "Option 3"

    imposta_lingua("it")
