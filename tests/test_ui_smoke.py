import pytest
from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtCore import Qt

from main_window import MainWindow
from ui.dialogs.bell_manager import DialogModificaNomeCampana, DialogRiordinaCampane, DialogAggiungiCampana
from ui.dialogs.control_panel import FinestraPannelloControllo
from ui.dialogs.led_dialog import DialogColoriLed
from ui.dialogs.wiring_dialog import DialogConfigurazioneCablaggio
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


def test_mainwindow_cambio_lingua(qtbot, tmp_path, monkeypatch):
    """Verifica che il cambio a caldo della lingua (it <-> en) aggiorni immediatamente l'interfaccia (retranslate_ui)."""
    fake_config = tmp_path / "tema_lingua.json"
    monkeypatch.setattr(config, "TEMA_LINGUA_FILE", str(fake_config))
    monkeypatch.setattr(config, "TEMA_FILE", str(fake_config))

    window = MainWindow()
    qtbot.addWidget(window)

    # Impostiamo su inglese
    window.imposta_lingua("en", salva_su_file=True)
    assert config.LINGUA_ATTUALE == "en"
    assert window.btn_impostazioni.text() == "⚙ Settings"
    assert window.btn_registra.text() == "🔴 Record"
    assert window.btn_play_audio.text() == "▶ Play"
    assert window.btn_guida.text() == "❓ Guide"
    assert window.menu_tema.title() == "Theme"
    assert window.azione_estrai_exe.text() == "Extract .exe"

    doc_en = config.cerca_file_documento("Guida.md")
    assert doc_en is not None
    assert "guide_en.md" in doc_en.lower()

    # Reimpostiamo su italiano
    window.imposta_lingua("it", salva_su_file=True)
    assert config.LINGUA_ATTUALE == "it"
    assert window.btn_impostazioni.text() == "⚙ Impostazioni"
    assert window.btn_registra.text() == "🔴 Registra"
    assert window.btn_guida.text() == "❓ Guida"
    assert window.menu_tema.title() == "Tema"
    assert window.azione_estrai_exe.text() == "Estrai .exe"

    doc_it = config.cerca_file_documento("Guida.md")
    assert doc_it is not None
    assert doc_it.lower().endswith("guida.md")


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


def test_tutte_finestre_cambio_lingua(qtbot, tmp_path, monkeypatch):
    """Verifica che tutte le finestre (riordina, aggiungi, rinomina, pannello controllo,
    cablaggio, colori led) e la MainWindow commutino correttamente i testi al cambio lingua."""
    fake_config = tmp_path / "tema_lingua.json"
    monkeypatch.setattr(config, "TEMA_LINGUA_FILE", str(fake_config))
    monkeypatch.setattr(config, "TEMA_FILE", str(fake_config))

    window = MainWindow()
    qtbot.addWidget(window)

    # 1. Imposta e verifica in Italiano
    window.imposta_lingua("it", salva_su_file=False)
    assert window.azione_riordina_campane.text() == "Riordina campane"
    assert window.azione_rimuovi_campana.text() == "Rimuovi campana"
    assert window.azione_aggiungi_campana.text() == "Aggiungi campana"
    assert window.azione_pannello_controllo.text() == "Pannello di controllo"
    assert "RIMOZIONE" in window.lbl_rimozione_titolo.text()
    assert window.btn_salva_rimozione.text() == "Salva modifiche"
    assert window.btn_annulla_rimozione.text() == "Annulla"
    assert "CONTROLLO" in window.label_titolo_destro.text()
    assert window.lbl_sgancio_testo.text() == "Sgancio:"
    assert "Sgancio" in window.btn_sgancio.text() and "Riaggancio" in window.btn_sgancio.text()

    dlg_riordina = DialogRiordinaCampane(parent=window)
    qtbot.addWidget(dlg_riordina)
    window.dialog_riordina_campane = dlg_riordina
    assert "Riordina Campane" in dlg_riordina.windowTitle()
    assert "Sposta Su" in dlg_riordina.btn_su.text()
    assert "Salva impostazioni" in dlg_riordina.btn_salva.text()

    dlg_rinomina = DialogModificaNomeCampana(parent=window, id_campana=0, nome_attuale="Campana 1")
    qtbot.addWidget(dlg_rinomina)
    assert "Rinomina Campana 1" in dlg_rinomina.windowTitle()
    assert dlg_rinomina.btn_annulla.text() == "Annulla"
    assert "Salva" in dlg_rinomina.btn_salva.text()

    dlg_aggiungi = DialogAggiungiCampana(parent=window, id_nuova_campana=5)
    qtbot.addWidget(dlg_aggiungi)
    window.dialog_aggiungi_campana = dlg_aggiungi
    assert "Aggiungi Campana 6" in dlg_aggiungi.windowTitle()
    assert dlg_aggiungi.box_motore.title() == "Tipo Motore"
    assert dlg_aggiungi.box_pin.title() == "Pin Fisici Arduino Mega"
    assert dlg_aggiungi.btn_annulla.text() == "Annulla"
    assert dlg_aggiungi.btn_salva.text() == "💾 Salva ed Aggiungi"

    dlg_ctrl = FinestraPannelloControllo(parent=window)
    qtbot.addWidget(dlg_ctrl)
    window.dialog_pannello_controllo = dlg_ctrl
    assert "Pannello di Controllo" in dlg_ctrl.windowTitle()
    assert "PANNELLO" in dlg_ctrl.lbl_titolo_destro.text()
    assert dlg_ctrl.btn_salva.text() == "💾 Salva ed Applica"
    assert dlg_ctrl.btn_colori_led.text() == "🎨 Colori Led"
    assert dlg_ctrl.btn_chiudi.text() == "Chiudi"
    assert dlg_ctrl.widgets_parametri[0].lbl_rintocchi_salita.text() == "Rintocchi salita:"

    dlg_led = DialogColoriLed(parent=dlg_ctrl)
    qtbot.addWidget(dlg_led)
    dlg_ctrl.dialog_colori_led = dlg_led
    assert "Colori LED" in dlg_led.windowTitle()
    assert dlg_led.btn_annulla.text() == "Annulla"
    assert dlg_led.btn_salva.text() == "💾 Salva ed Applica"

    dlg_cablaggio = DialogConfigurazioneCablaggio(parent=window)
    qtbot.addWidget(dlg_cablaggio)
    window.dialog_cablaggio = dlg_cablaggio
    assert "Configurazione Cablaggio" in dlg_cablaggio.windowTitle()
    assert dlg_cablaggio.btn_annulla.text() == "Annulla"
    assert dlg_cablaggio.btn_salva.text() == "💾 Salva Configurazione Cablaggio"
    assert "Nessun conflitto rilevato" in dlg_cablaggio.lbl_stato_conflitti.text()
    assert "Tutti i pin sono univoci" in dlg_cablaggio.lbl_stato_conflitti.text()
    assert "disponibili su Arduino Mega" in dlg_cablaggio.lbl_conteggio_pin.text()
    assert "Riduzione" in dlg_cablaggio.widgets_cablaggio[0].lbl_sottotitolo.text()
    assert window.btn_muto.toolTip() == "Disattiva audio durante l'esecuzione (Muto)"

    # Verifica stati dinamici audio in Italiano
    window.is_registrazione_audio_attiva = True
    window.is_registrazione_in_pausa = False
    window._aggiorna_stato_pulsanti_audio()
    assert window.btn_registra.text() == "🔴 Registrando..."
    assert window.btn_pausa_audio.text() == "⏸ Pausa"

    window.is_registrazione_in_pausa = True
    window._aggiorna_stato_pulsanti_audio()
    assert window.btn_registra.text() == "🔴 In pausa..."
    assert window.btn_pausa_audio.text() == "▶ Riprendi"

    window.is_registrazione_audio_attiva = False
    window.is_registrazione_in_pausa = False
    window.audio_muto = True
    window._aggiorna_stato_pulsanti_audio()
    assert window.btn_muto.toolTip() == "Suono disattivato (Muto) — Clicca per riattivare il suono"
    window.audio_muto = False
    window._aggiorna_stato_pulsanti_audio()

    # Test pop-up traccia assente in Italiano
    popups_aperti = []
    monkeypatch.setattr(QMessageBox, "information", lambda parent, tit, msg: popups_aperti.append((tit, msg)))
    window.avvia_riproduzione_audio()
    assert len(popups_aperti) == 1
    assert popups_aperti[0][0] == "Nessuna Traccia Registrata"
    assert "Non è presente alcuna traccia audio registrata" in popups_aperti[0][1]
    popups_aperti.clear()

    # 2. Switch dinamico a caldo ad Inglese
    window.imposta_lingua("en", salva_su_file=False)

    # Test pop-up traccia assente in Inglese
    window.avvia_riproduzione_audio()
    assert len(popups_aperti) == 1
    assert popups_aperti[0][0] == "No Track Recorded"
    assert "No audio track has been recorded yet" in popups_aperti[0][1]
    popups_aperti.clear()

    # Verifica MainWindow
    assert window.azione_riordina_campane.text() == "Reorder bells"
    assert window.azione_rimuovi_campana.text() == "Remove bell"
    assert window.azione_aggiungi_campana.text() == "Add bell"
    assert window.azione_pannello_controllo.text() == "Control Panel"
    assert "REMOVE" in window.lbl_rimozione_titolo.text()
    assert window.btn_salva_rimozione.text() == "Save changes"
    assert window.btn_annulla_rimozione.text() == "Cancel"
    assert "GLOBAL" in window.label_titolo_destro.text()
    assert window.lbl_sgancio_testo.text() == "Release:"
    assert "Release" in window.btn_sgancio.text() and "Re-engage" in window.btn_sgancio.text()
    assert window.btn_registra.text() == "🔴 Record"
    assert window.btn_pausa_audio.text() == "⏸ Pause"
    assert window.btn_muto.toolTip() == "Mute audio during execution"

    # Verifica stati dinamici audio in Inglese
    window.is_registrazione_audio_attiva = True
    window.is_registrazione_in_pausa = False
    window._aggiorna_stato_pulsanti_audio()
    assert window.btn_registra.text() == "🔴 Recording..."
    assert window.btn_pausa_audio.text() == "⏸ Pause"

    window.is_registrazione_in_pausa = True
    window._aggiorna_stato_pulsanti_audio()
    assert window.btn_registra.text() == "🔴 Paused..."
    assert window.btn_pausa_audio.text() == "▶ Resume"

    window.is_registrazione_audio_attiva = False
    window.is_registrazione_in_pausa = False
    window.audio_muto = True
    window._aggiorna_stato_pulsanti_audio()
    assert window.btn_muto.toolTip() == "Sound muted — Click to re-enable audio"
    window.audio_muto = False
    window._aggiorna_stato_pulsanti_audio()

    # Verifica DialogRiordinaCampane
    assert "Reorder Bells" in dlg_riordina.windowTitle()
    assert "Move Up" in dlg_riordina.btn_su.text()
    assert "Save settings" in dlg_riordina.btn_salva.text()

    # Verifica DialogModificaNomeCampana
    dlg_rinomina.retranslate_ui()
    assert "Rename Bell 1" in dlg_rinomina.windowTitle()
    assert dlg_rinomina.btn_annulla.text() == "Cancel"
    assert "Save" in dlg_rinomina.btn_salva.text()

    # Verifica DialogAggiungiCampana
    assert "Add Bell 6" in dlg_aggiungi.windowTitle()
    assert dlg_aggiungi.box_motore.title() == "Motor Type"
    assert dlg_aggiungi.box_pin.title() == "Arduino Mega Hardware Pins"
    assert dlg_aggiungi.btn_annulla.text() == "Cancel"
    assert dlg_aggiungi.btn_salva.text() == "💾 Save & Add"

    # Verifica FinestraPannelloControllo
    assert "Control Panel" in dlg_ctrl.windowTitle()
    assert "CONTROL" in dlg_ctrl.lbl_titolo_destro.text()
    assert dlg_ctrl.btn_salva.text() == "💾 Save & Apply"
    assert dlg_ctrl.btn_colori_led.text() == "🎨 LED Colors"
    assert dlg_ctrl.btn_chiudi.text() == "Close"
    assert dlg_ctrl.widgets_parametri[0].lbl_rintocchi_salita.text() == "Raise strikes:"

    # Verifica DialogColoriLed
    assert "LED Color" in dlg_led.windowTitle()
    assert dlg_led.btn_annulla.text() == "Cancel"
    assert dlg_led.btn_salva.text() == "💾 Save & Apply"

    # Verifica DialogConfigurazioneCablaggio
    assert "Wiring" in dlg_cablaggio.windowTitle()
    assert dlg_cablaggio.btn_annulla.text() == "Cancel"
    assert dlg_cablaggio.btn_salva.text() == "💾 Save Wiring Configuration"
    assert "No conflicts detected" in dlg_cablaggio.lbl_stato_conflitti.text()
    assert "All pins are unique" in dlg_cablaggio.lbl_stato_conflitti.text()
    assert "available on Arduino Mega" in dlg_cablaggio.lbl_conteggio_pin.text()
    assert "Reduction" in dlg_cablaggio.widgets_cablaggio[0].lbl_sottotitolo.text()


def test_dialog_caricamento_append_log(qtbot):
    """Verifica che DialogCaricamento gestisca correttamente il flusso di log senza eccezioni."""
    from ui.dialogs.process_dialogs import DialogCaricamento
    dlg = DialogCaricamento(parent=None, tipo_scheda="MEGA")
    qtbot.addWidget(dlg)

    # Invia messaggi multipli di log con caratteri speciali e a capo
    dlg.append_log("Inizializzazione test caricamento...\n")
    dlg.append_log("• Scheda: Arduino MEGA (atmega2560)\n")
    dlg.append_log("Scrittura memoria flash in corso: ################# 100%\n")

    assert "Inizializzazione test caricamento" in dlg.txt_log.toPlainText()
    assert "atmega2560" in dlg.txt_log.toPlainText()

    # Imposta lo stato finale
    dlg.set_finito(True, "Upload completato con successo!")
    assert not dlg.in_corso
    assert dlg.progress_bar.value() == 100


def test_avvia_caricamento_codice_senza_name_error(qtbot, monkeypatch):
    """Verifica che avvia_caricamento_codice non sollevi NameError (es. sys is not defined) in modalità frozen."""
    from main_window import MainWindow

    # Simula ambiente frozen (.exe compilato)
    monkeypatch.setattr("sys.frozen", True, raising=False)

    win = MainWindow()
    qtbot.addWidget(win)

    # Simula rilevamento scheda riuscito
    monkeypatch.setattr("main_window.rileva_scheda_selezionata", lambda tipo: (True, "COM99", [], "Rilevata"))

    # Evita l'avvio reale del thread di upload
    started = []
    monkeypatch.setattr("core.process_runners.UploadThread.start", lambda self: started.append(True))

    # Esegui avvia_caricamento_codice senza eccezioni
    win.avvia_caricamento_codice("MEGA")
    assert len(started) == 1
    assert win.dialog_upload is not None
    win.dialog_upload.in_corso = False
    win.dialog_upload.close()
    win.close()


def test_invia_configurazione_pin_eeprom():
    """Verifica che invia_configurazione_pin formatti e invii correttamente i comandi SETPIN e SAVEPINS."""
    from core.serial_comm import SerialThread
    from unittest.mock import MagicMock

    thread = SerialThread.__new__(SerialThread)
    thread.ser = MagicMock()
    thread.ser.is_open = True

    pins_test = [
        {"step": "D10", "dir": "D12", "en": "D11", "p1": "A6", "p2": "A7", "p3": "A8", "p4": "A9"},
        {"step": "D2", "dir": "D5", "en": "D8", "p1": "A0", "p2": "A1", "p3": "A2", "p4": "A3"}
    ]

    ok = thread.invia_configurazione_pin(pins_test)
    assert ok is True

    # Verifica i comandi scritti sulla seriale
    calls = [call[0][0].decode("utf-8") for call in thread.ser.write.call_args_list]
    assert "SETPIN:0,D10,D12,D11,A6,A7,A8,A9\n" in calls
    assert "SETPIN:1,D2,D5,D8,A0,A1,A2,A3\n" in calls
    assert "SAVEPINS\n" in calls


def test_invia_parametri_campane_eeprom():
    """Verifica che invia_parametri_campane formatti e invii correttamente i comandi SETPARAM e SAVEPARAMS."""
    from core.serial_comm import SerialThread
    from unittest.mock import MagicMock

    thread = SerialThread.__new__(SerialThread)
    thread.ser = MagicMock()
    thread.ser.is_open = True

    params_test = [
        {
            "rintocchi_salita": 10,
            "rintocchi_calata": 20,
            "a_distesa_deg": 75.0,
            "a_bicchiere_deg": 160.0,
            "periodo_t": 1.50,
            "riduzione": 4.0,
            "freq_hz": 880
        },
        {
            "rintocchi_salita": 25,
            "rintocchi_calata": 70,
            "a_distesa_deg": 150.0,
            "a_bicchiere_deg": 170.0,
            "periodo_t": 2.10,
            "riduzione": 2.0,
            "freq_hz": 440
        }
    ]

    ok = thread.invia_parametri_campane(params_test)
    assert ok is True

    calls = [call[0][0].decode("utf-8") for call in thread.ser.write.call_args_list]
    assert "SETPARAM:0,10,20,75.0,160.0,1.50,4.0,880\n" in calls
    assert "SETPARAM:1,25,70,150.0,170.0,2.10,2.0,440\n" in calls
    assert "SAVEPARAMS\n" in calls




