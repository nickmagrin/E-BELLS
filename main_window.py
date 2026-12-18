"""
EBells26 - Finestra Principale e Quadro di Comando
Contiene la classe MainWindow: interfaccia principale per controllo campane,
telemetria seriale, simulazione offline, gestione impostazioni e documentazione.
"""

import os
import sys
import time
import json
import math
import serial.tools.list_ports

from PyQt6.QtCore import Qt, QTimer, QEvent
from PyQt6.QtGui import QActionGroup
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QMenu, QScrollArea, QLabel, QFrame, QSlider, QMessageBox,
    QFileDialog, QApplication, QSplitter, QTabWidget
)

from core import config
from core.config import (
    BASE_DIR, PI, PARAMETRI_JSON_FILE, NOTE_FREQUENZE_DEFAULT,
    salva_tema_salvato, carica_tema_salvato, salva_lingua_salvata, carica_lingua_salvata,
    carica_parametri_salvati, carica_colori_led,
    calcola_parametri_campana, salva_file_parametri_json,
    applica_parametri_campana, crea_config_base_campana,
    cerca_file_documento, ottieni_pin_proposti_campana,
    ottieni_cartella_registrazioni,
    SPINTA, RIPOSO
)
from core.locale import tr, imposta_lingua as locale_imposta_lingua, ottieni_lingua_corrente
from core.physics import CampanaSimulata
from core.serial_comm import SerialThread
from core.codegen import (
    aggiorna_analisi_potenza_cablaggio,
    aggiorna_file_campane_h,
    aggiorna_file_cablaggio_md,
    aggiorna_nome_campana_in_cablaggio_md,
    rimuovi_campane_da_cablaggio_md
)
from core.process_runners import (
    UploadThread, BuildExeThread,
    trova_eseguibile_pio, salva_percorso_pio,
    trova_strumento_avrdude, trova_firmware_hex,
    verifica_compatibilita_scheda, rileva_scheda_selezionata
)
from core.audio_export import (
    esporta_traccia_audio,
    esporta_file_sequenza,
    crea_suono_pygame_per_frequenza
)
from datetime import datetime

from ui.styles import genera_foglio_stile_globale
from ui.widgets.bell_panel import PannelloCampanaWidget
from ui.widgets.oled_widget import PannelloOledWidget
from ui.dialogs.process_dialogs import DialogCaricamento, DialogEstraiExe
from ui.dialogs.control_panel import FinestraPannelloControllo
from ui.dialogs.bell_manager import DialogAggiungiCampana, DialogRiordinaCampane
from ui.dialogs.wiring_dialog import DialogConfigurazioneCablaggio
from ui.dialogs.doc_viewer import DialogVisualizzaMarkdown, WidgetVisualizzatoreMarkdown
from ui.dialogs.player_dialog import DialogPlayerRegistrazione


class MainWindow(QMainWindow):
    """Finestra principale con quadro di comando e gestione completa di EBells26."""
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EBells26 - Quadro di Comando (Auto-Detect)")
        
        self.campane_widgets = {}
        self.campane_simulate = {}
        self.is_offline = False
        self.serial_thread = None
        self.timer_fisica = None
        self.upload_thread = None
        self.dialog_upload = None

        # Stato per registrazione e riproduzione audio campane
        self.is_registrazione_audio_attiva = False
        self.is_registrazione_in_pausa = False
        self.registrazione_non_salvata = False
        self.tempo_registrazione_accumulato = 0.0
        self.tempo_ultimo_avvio_rec = 0.0
        self.tempo_inizio_registrazione = 0.0
        self.durata_traccia_registrata = 0.0
        self.eventi_audio_registrati = []
        self.traccia_audio_registrata = []
        self.timer_riproduzione_audio = None
        self.tempo_inizio_riproduzione = 0.0
        self.indice_prossimo_evento_play = 0
        self.audio_muto = False

        # Stato per registrazione sequenza comandi
        self.sequenza_comandi_registrati = []
        self.traccia_sequenza_registrata = []
        self.configurazione_provvisoria = None

        carica_parametri_salvati()
        carica_colori_led()
        self.suoni_campane = {}
        self._aggiorna_tutti_suoni_campane()
        try:
            aggiorna_analisi_potenza_cablaggio([calcola_parametri_campana(c) for c in config.CAMPANE_CONFIG])
        except Exception:
            pass

        # --- SETUP LAYOUT MASTER ---
        widget_centrale = QWidget()
        layout_root = QVBoxLayout(widget_centrale)
        layout_root.setContentsMargins(8, 6, 8, 8)
        layout_root.setSpacing(6)

        # Barra superiore (posizionata in alto a sinistra sotto al titolo della finestra)
        layout_top = QHBoxLayout()
        layout_top.setContentsMargins(0, 0, 0, 0)
        layout_top.setSpacing(6)

        # Pulsante Impostazioni con menu a tendina
        self.btn_impostazioni = QPushButton("⚙ Impostazioni")
        self.btn_impostazioni.setFixedHeight(26)
        self.btn_impostazioni.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #334155;
                font-weight: bold;
                font-size: 8.5pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 2px 10px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
                border-color: #94a3b8;
            }
        """)

        # Menu a tendina per le impostazioni
        self.menu_impostazioni = QMenu(self)
        self.menu_impostazioni.setStyleSheet("""
            QMenu {
                background-color: #ffffff;
                color: #1e293b;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 4px;
                font-size: 9pt;
            }
            QMenu::item {
                padding: 6px 20px 6px 10px;
                border-radius: 3px;
            }
            QMenu::item:selected {
                background-color: #2563eb;
                color: #ffffff;
            }
        """)

        # Sottomenu "Carica codice" con freccia a destra
        self.menu_carica_codice = self.menu_impostazioni.addMenu("Carica codice ")
        self.menu_carica_codice.setStyleSheet(self.menu_impostazioni.styleSheet())
        self.menu_carica_codice.setToolTip("Seleziona il modello di scheda Arduino su cui caricare il firmware")

        self.azione_carica_uno = self.menu_carica_codice.addAction("UNO")
        self.azione_carica_uno.setToolTip("Carica il firmware su Arduino UNO")
        self.azione_carica_uno.triggered.connect(lambda: self.avvia_caricamento_codice("UNO"))

        self.azione_carica_mega = self.menu_carica_codice.addAction("MEGA")
        self.azione_carica_mega.setToolTip("Carica il firmware su Arduino MEGA 2560")
        self.azione_carica_mega.triggered.connect(lambda: self.avvia_caricamento_codice("MEGA"))

        self.azione_carica_due = self.menu_carica_codice.addAction("DUE")
        self.azione_carica_due.setToolTip("Carica il firmware su Arduino DUE")
        self.azione_carica_due.triggered.connect(lambda: self.avvia_caricamento_codice("DUE"))

        self.azione_pannello_controllo = self.menu_impostazioni.addAction("Pannello di controllo")
        self.azione_pannello_controllo.triggered.connect(self.apri_pannello_controllo)

        self.azione_cablaggio = self.menu_impostazioni.addAction("Materiali e Cablaggio")
        self.azione_cablaggio.triggered.connect(self.apri_dialog_cablaggio)

        self.azione_aggiungi_campana = self.menu_impostazioni.addAction("Aggiungi campana")
        self.azione_aggiungi_campana.triggered.connect(self.apri_dialog_aggiungi_campana)

        self.azione_rimuovi_campana = self.menu_impostazioni.addAction("Rimuovi campana")
        self.azione_rimuovi_campana.triggered.connect(lambda: self.attiva_modalita_rimozione(True))

        self.azione_riordina_campane = self.menu_impostazioni.addAction("Riordina campane")
        self.azione_riordina_campane.triggered.connect(self.apri_dialog_riordina_campane)

        self.azione_estrai_exe = self.menu_impostazioni.addAction("Estrai .exe")
        self.azione_estrai_exe.triggered.connect(self.avvia_estrazione_exe)

        # Sottomenu "Tema" con selezione "Chiaro", "Notte" o "Scuro"
        self.menu_tema = self.menu_impostazioni.addMenu("Tema")
        self.menu_tema.setStyleSheet(self.menu_impostazioni.styleSheet())
        self.menu_tema.setToolTip("Seleziona il tema visivo dell'applicazione (Chiaro, Notte o Scuro)")

        self.gruppo_azioni_tema = QActionGroup(self)
        self.gruppo_azioni_tema.setExclusive(True)

        self.azione_tema_chiaro = self.menu_tema.addAction("Chiaro")
        self.azione_tema_chiaro.setCheckable(True)
        self.gruppo_azioni_tema.addAction(self.azione_tema_chiaro)
        self.azione_tema_chiaro.triggered.connect(lambda: self.imposta_tema("chiaro"))

        self.azione_tema_notte = self.menu_tema.addAction("Notte")
        self.azione_tema_notte.setCheckable(True)
        self.gruppo_azioni_tema.addAction(self.azione_tema_notte)
        self.azione_tema_notte.triggered.connect(lambda: self.imposta_tema("notte"))

        self.azione_tema_scuro = self.menu_tema.addAction("Scuro")
        self.azione_tema_scuro.setCheckable(True)
        self.gruppo_azioni_tema.addAction(self.azione_tema_scuro)
        self.azione_tema_scuro.triggered.connect(lambda: self.imposta_tema("scuro"))

        # Sottomenu "Lingua" con selezione "Italiano" o "English"
        self.menu_lingua = self.menu_impostazioni.addMenu("🌐 " + tr("label_lingua"))
        self.menu_lingua.setStyleSheet(self.menu_impostazioni.styleSheet())
        self.menu_lingua.setToolTip(tr("label_lingua_menu"))

        self.gruppo_azioni_lingua = QActionGroup(self)
        self.gruppo_azioni_lingua.setExclusive(True)

        self.azione_lingua_it = self.menu_lingua.addAction("Italiano")
        self.azione_lingua_it.setCheckable(True)
        self.gruppo_azioni_lingua.addAction(self.azione_lingua_it)
        self.azione_lingua_it.triggered.connect(lambda: self.imposta_lingua("it"))

        self.azione_lingua_en = self.menu_lingua.addAction("English")
        self.azione_lingua_en.setCheckable(True)
        self.gruppo_azioni_lingua.addAction(self.azione_lingua_en)
        self.azione_lingua_en.triggered.connect(lambda: self.imposta_lingua("en"))

        lingua_att = ottieni_lingua_corrente()
        self.azione_lingua_it.setChecked(lingua_att == "it")
        self.azione_lingua_en.setChecked(lingua_att == "en")

        # Pulsante File con menu a tendina (posizionato a sinistra di Impostazioni)
        self.btn_file = QPushButton("📁 File")
        self.btn_file.setFixedHeight(26)
        self.btn_file.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #334155;
                font-weight: bold;
                font-size: 8.5pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 2px 10px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
                border-color: #94a3b8;
            }
        """)

        self.menu_file = QMenu(self)
        self.menu_file.setStyleSheet("""
            QMenu {
                background-color: #ffffff;
                color: #1e293b;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 4px;
                font-size: 9pt;
            }
            QMenu::item {
                padding: 6px 20px 6px 10px;
                border-radius: 3px;
            }
            QMenu::item:selected {
                background-color: #2563eb;
                color: #ffffff;
            }
        """)

        # Sottomenu "Apri" con opzioni "Audio", "Sonata", "Parametri"
        self.menu_file_apri = self.menu_file.addMenu("Apri")
        self.menu_file_apri.setStyleSheet(self.menu_file.styleSheet())
        self.menu_file_apri.setToolTip("Apri una registrazione audio, una sonata o i parametri di configurazione")
        self.azione_file_apri = self.menu_file_apri.menuAction()

        self.azione_apri_audio = self.menu_file_apri.addAction("Audio")
        self.azione_apri_audio.setToolTip("Apri una registrazione audio (.mp3, .wav, .mp4, ecc.)")
        self.azione_apri_audio.triggered.connect(self.apri_file_audio)

        self.azione_apri_sonata = self.menu_file_apri.addAction("Sonata")
        self.azione_apri_sonata.setToolTip("Apri una sonata con sequenza di comandi campane (.ebells)")
        self.azione_apri_sonata.triggered.connect(self.apri_file_sonata)

        self.azione_apri_parametri = self.menu_file_apri.addAction("Parametri")
        self.azione_apri_parametri.setToolTip("Apri configurazione parametri")
        self.azione_apri_parametri.triggered.connect(self.apri_file_parametri)

        # Sottomenu "Esporta" sotto al sottomenu "Apri"
        self.menu_file_esporta = self.menu_file.addMenu("Esporta")
        self.menu_file_esporta.setStyleSheet(self.menu_file.styleSheet())
        self.menu_file_esporta.setToolTip("Esporta la configurazione corrente in file .json")
        self.azione_file_esporta = self.menu_file_esporta.menuAction()

        self.azione_esporta_luci_led = self.menu_file_esporta.addAction("Luci Led")
        self.azione_esporta_luci_led.setToolTip("Esporta la configurazione dei colori LED (colori_led.json)")
        self.azione_esporta_luci_led.triggered.connect(self.esporta_config_luci_led)

        self.azione_esporta_campane = self.menu_file_esporta.addAction("Campane")
        self.azione_esporta_campane.setToolTip("Esporta i parametri correnti delle campane (parametri_campane.json)")
        self.azione_esporta_campane.triggered.connect(self.esporta_config_campane)

        self.azione_esporta_tema = self.menu_file_esporta.addAction("Tema")
        self.azione_esporta_tema.setToolTip("Esporta la configurazione del tema (tema_config.json)")
        self.azione_esporta_tema.triggered.connect(self.esporta_config_tema)

        self.menu_file_esporta.addSeparator()

        self.azione_esporta_completa = self.menu_file_esporta.addAction("Configurazione completa")
        self.azione_esporta_completa.setToolTip("Esporta tutti e 3 i file .json (Luci LED, Parametri Campane, Tema) in una cartella a scelta")
        self.azione_esporta_completa.triggered.connect(self.esporta_configurazione_completa)

        self.menu_file.addSeparator()
        self.azione_gestione_sd = self.menu_file.addAction("Gestione SD Card (.ebc)")
        self.azione_gestione_sd.setToolTip("Gestisci cartelle/file .ebc su SD (online o offline) ed esporta .ebells")
        self.azione_gestione_sd.triggered.connect(self.apri_gestione_sd)

        self.btn_file.setMenu(self.menu_file)
        layout_top.addWidget(self.btn_file)

        self.btn_impostazioni.setMenu(self.menu_impostazioni)
        layout_top.addWidget(self.btn_impostazioni)

        # Pulsante Info con menu a tendina
        self.btn_info = QPushButton("Info")
        self.btn_info.setFixedHeight(26)
        self.btn_info.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #334155;
                font-weight: bold;
                font-size: 8.5pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 2px 10px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
                border-color: #94a3b8;
            }
        """)

        # Menu a tendina per Info
        self.menu_info = QMenu(self)
        self.menu_info.setStyleSheet("""
            QMenu {
                background-color: #ffffff;
                color: #1e293b;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 4px;
                font-size: 9pt;
            }
            QMenu::item {
                padding: 6px 20px 6px 10px;
                border-radius: 3px;
            }
            QMenu::item:selected {
                background-color: #2563eb;
                color: #ffffff;
            }
        """)

        self.azione_info_guida = self.menu_info.addAction(tr("menu_info_guida"))
        self.azione_info_guida.triggered.connect(self.apri_guida)

        self.azione_info_intro = self.menu_info.addAction(tr("menu_info_intro"))
        self.azione_info_intro.triggered.connect(lambda: self.mostra_documento_md("README.md", tr("doc_intro_titolo")))

        self.azione_info_cablaggio = self.menu_info.addAction(tr("menu_info_cablaggio"))
        self.azione_info_cablaggio.triggered.connect(lambda: self.mostra_documento_md("CABLAGGIO.md", tr("doc_cablaggio_titolo")))

        self.azione_info_codice = self.menu_info.addAction(tr("menu_info_codice"))
        self.azione_info_codice.triggered.connect(lambda: self.mostra_documento_md("Upgrade_Codice.md", tr("doc_codice_titolo")))

        self.menu_info.addSeparator()
        self.azione_info_altro = self.menu_info.addAction("Altro...")
        self.azione_info_altro.triggered.connect(self.apri_file_documento_personalizzato)

        self.btn_info.setMenu(self.menu_info)
        layout_top.addWidget(self.btn_info)

        # Pulsanti Registrazione e Riproduzione Audio Campane
        self.btn_registra = QPushButton(tr("btn_top_registra"))
        self.btn_registra.setFixedHeight(26)
        self.btn_registra.setToolTip(tr("tooltip_registra"))
        self.btn_registra.clicked.connect(self.avvia_registrazione_audio)
        layout_top.addWidget(self.btn_registra)

        self.btn_pausa_audio = QPushButton(tr("btn_top_pausa"))
        self.btn_pausa_audio.setFixedHeight(26)
        self.btn_pausa_audio.setEnabled(False)
        self.btn_pausa_audio.setToolTip(tr("tooltip_pausa"))
        self.btn_pausa_audio.clicked.connect(self.toggle_pausa_registrazione_audio)
        layout_top.addWidget(self.btn_pausa_audio)

        self.btn_stop_audio = QPushButton("■")
        self.btn_stop_audio.setFixedHeight(26)
        self.btn_stop_audio.setFixedWidth(28)
        self.btn_stop_audio.setToolTip(tr("tooltip_stop_audio"))
        self.btn_stop_audio.clicked.connect(self.ferma_audio)
        layout_top.addWidget(self.btn_stop_audio)

        self.btn_play_audio = QPushButton(tr("btn_top_play"))
        self.btn_play_audio.setFixedHeight(26)
        self.btn_play_audio.setToolTip(tr("tooltip_play_audio"))
        self.btn_play_audio.clicked.connect(self.avvia_riproduzione_audio)
        layout_top.addWidget(self.btn_play_audio)

        # Pulsante Muto (Icona nota musicale) posizionato tra Play e Salva
        self.btn_muto = QPushButton(tr("btn_top_muto"))
        self.btn_muto.setFixedHeight(26)
        self.btn_muto.setFixedWidth(32)
        self.btn_muto.setToolTip(tr("tooltip_muto"))
        self.btn_muto.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_muto.clicked.connect(self.toggle_audio_muto)
        layout_top.addWidget(self.btn_muto)

        # Pulsante Salva con menu a tendina (disabilitato e sbiadito se non ci sono registrazioni)
        self.btn_salva = QPushButton(tr("btn_top_salva"))
        self.btn_salva.setFixedHeight(26)
        self.btn_salva.setToolTip(tr("tooltip_salva"))
        self.btn_salva.setEnabled(False)

        self.menu_salva = QMenu(self)

        # Sottomenu Solo audio con selezione formati
        self.menu_audio = self.menu_salva.addMenu(tr("menu_salva_audio"))
        self.menu_audio.setToolTip(tr("tooltip_salva_audio"))

        self.azione_audio_dialog = self.menu_audio.addAction(tr("azione_audio_dialog"))
        self.azione_audio_dialog.triggered.connect(lambda: self.salva_solo_audio(None))
        self.menu_audio.addSeparator()

        self.azione_audio_mp3 = self.menu_audio.addAction(tr("azione_audio_mp3"))
        self.azione_audio_mp3.triggered.connect(lambda: self.salva_solo_audio(".mp3"))

        self.azione_audio_mp4 = self.menu_audio.addAction(tr("azione_audio_mp4"))
        self.azione_audio_mp4.triggered.connect(lambda: self.salva_solo_audio(".mp4"))

        self.azione_audio_wav = self.menu_audio.addAction(tr("azione_audio_wav"))
        self.azione_audio_wav.triggered.connect(lambda: self.salva_solo_audio(".wav"))

        self.azione_audio_ogg = self.menu_audio.addAction(tr("azione_audio_ogg"))
        self.azione_audio_ogg.triggered.connect(lambda: self.salva_solo_audio(".ogg"))

        self.azione_audio_flac = self.menu_audio.addAction(tr("azione_audio_flac"))
        self.azione_audio_flac.triggered.connect(lambda: self.salva_solo_audio(".flac"))

        self.azione_salva_sequenza = self.menu_salva.addAction(tr("menu_salva_sequenza"))
        self.azione_salva_sequenza.setToolTip(tr("tooltip_salva_sequenza"))
        self.azione_salva_sequenza.triggered.connect(self.salva_solo_sequenza)

        self.azione_salva_entrambi = self.menu_salva.addAction(tr("menu_salva_entrambi"))
        self.azione_salva_entrambi.setToolTip(tr("tooltip_salva_entrambi"))
        self.azione_salva_entrambi.triggered.connect(self.salva_entrambi)

        self.btn_salva.setMenu(self.menu_salva)
        layout_top.addWidget(self.btn_salva)

        # Pulsante Guida a fianco del pulsante Salva
        self.btn_guida = QPushButton(tr("btn_top_guida"))
        self.btn_guida.setFixedHeight(26)
        self.btn_guida.setToolTip(tr("tooltip_guida"))
        self.btn_guida.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_guida.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #334155;
                font-weight: bold;
                font-size: 8.5pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 2px 10px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
                border-color: #94a3b8;
            }
        """)
        self.btn_guida.clicked.connect(self.apri_guida)
        layout_top.addWidget(self.btn_guida)

        layout_top.addStretch()
        layout_root.addLayout(layout_top)

        # Layout del campanile: zona centrale superiore + barra inferiore con zoom
        self.widget_campanile = QWidget()
        self.layout_campanile_vert = QVBoxLayout(self.widget_campanile)
        self.layout_campanile_vert.setContentsMargins(0, 0, 0, 0)
        self.layout_campanile_vert.setSpacing(4)

        layout_master = QHBoxLayout()
        layout_master.setContentsMargins(0, 0, 0, 0)
        layout_master.setSpacing(6)

        # 1. Zona sinistra: Area scrollabile per le campane (disposte su 1 o 2 file centrate)
        self.campane_box_layout = QVBoxLayout()
        self.campane_box_layout.setSpacing(10)
        self.campane_box_layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self.fila_sopra_layout = QHBoxLayout()
        self.fila_sopra_layout.setSpacing(8)
        self.fila_sopra_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.fila_sotto_layout = QHBoxLayout()
        self.fila_sotto_layout.setSpacing(8)
        self.fila_sotto_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.campane_box_layout.addLayout(self.fila_sopra_layout)
        self.campane_box_layout.addLayout(self.fila_sotto_layout)

        self.campane_layout = self.fila_sopra_layout

        # Display OLED virtuale 0.96" + 4 softkey contestuali (subito accanto alle 6 campane)
        self.pannello_oled = PannelloOledWidget(self)
        self.pannello_oled.softkey_pressed.connect(self._on_oled_softkey)
        self.pannello_oled.offline_bell_command.connect(self.dispatch_comando)
        self.pannello_oled.offline_sd_play_requested.connect(self._riproduci_ebc_offline)
        self.pannello_oled.offline_sd_stop_requested.connect(self._ferma_ebc_offline)
        self._sd_play_timers = []
        layout_oled = QVBoxLayout()
        layout_oled.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        layout_oled.addWidget(self.pannello_oled)

        layout_campane_e_oled = QHBoxLayout()
        layout_campane_e_oled.setContentsMargins(0, 0, 0, 0)
        layout_campane_e_oled.setSpacing(12)
        layout_campane_e_oled.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        layout_campane_e_oled.addLayout(self.campane_box_layout)
        layout_campane_e_oled.addLayout(layout_oled)

        self.campane_container = QWidget()
        self.campane_container.setLayout(layout_campane_e_oled)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.campane_container)
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        layout_master.addWidget(self.scroll, stretch=1)

        # 2. Zona destra: Pannello Globale
        layout_destro = QVBoxLayout()
        layout_destro.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.label_titolo_destro = QLabel(tr("controllo_globale_titolo"))
        self.label_titolo_destro.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout_destro.addWidget(self.label_titolo_destro)

        # LED Sgancio
        self.led_sgancio = QLabel()
        self.led_sgancio.setFixedSize(20, 20)
        self.stato_sgancio_simulato = False
        self.stato_sgancio_hardware = False
        
        layout_led = QHBoxLayout()
        self.lbl_sgancio_testo = QLabel(tr("label_sgancio"))
        layout_led.addWidget(self.lbl_sgancio_testo)
        layout_led.addWidget(self.led_sgancio)
        layout_led.addStretch()
        layout_destro.addLayout(layout_led)

        # Pulsante Sgancio
        self.btn_sgancio = QPushButton(tr("btn_sgancio_riaggancio"))
        self.btn_sgancio.setMinimumHeight(45)
        self.btn_sgancio.setStyleSheet("background-color: #ffcc00; color: #000000; font-weight: bold;")
        self.btn_sgancio.clicked.connect(self.premi_pulsante_sgancio)
        layout_destro.addWidget(self.btn_sgancio)

        # Contenitore Avviso Configurazione Provvisoria (sotto Sgancio/Riaggancio)
        self.frame_config_provvisoria = QFrame()
        self.frame_config_provvisoria.setStyleSheet("""
            QFrame {
                border: 2px dashed #f59e0b;
                border-radius: 6px;
                background-color: #fffbeb;
                padding: 6px;
            }
        """)
        layout_provvisoria = QVBoxLayout(self.frame_config_provvisoria)
        layout_provvisoria.setContentsMargins(6, 6, 6, 6)
        layout_provvisoria.setSpacing(6)

        self.lbl_warning_provvisoria = QLabel(f"<b>{tr('cfg_provvisoria_avviso')}</b>")
        self.lbl_warning_provvisoria.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_warning_provvisoria.setWordWrap(True)
        self.lbl_warning_provvisoria.setStyleSheet("color: #b45309; font-size: 8.5pt;")
        layout_provvisoria.addWidget(self.lbl_warning_provvisoria)

        self.lbl_dettaglio_provvisoria = QLabel("")
        self.lbl_dettaglio_provvisoria.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_dettaglio_provvisoria.setWordWrap(True)
        self.lbl_dettaglio_provvisoria.setStyleSheet("color: #92400e; font-size: 7.5pt;")
        layout_provvisoria.addWidget(self.lbl_dettaglio_provvisoria)

        self.btn_salva_predefinita = QPushButton(tr("cfg_provvisoria_salva"))
        self.btn_salva_predefinita.setMinimumHeight(32)
        self.btn_salva_predefinita.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_salva_predefinita.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: #ffffff;
                font-weight: bold;
                font-size: 8.5pt;
                border-radius: 4px;
                padding: 4px;
            }
            QPushButton:hover {
                background-color: #1d4ed8;
            }
        """)
        self.btn_salva_predefinita.clicked.connect(self.conferma_salvataggio_config_predefinita)
        layout_provvisoria.addWidget(self.btn_salva_predefinita)

        self.btn_ripristina_provvisoria = QPushButton(tr("btn_ripristina_originale"))
        self.btn_ripristina_provvisoria.setMinimumHeight(24)
        self.btn_ripristina_provvisoria.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_ripristina_provvisoria.setStyleSheet("""
            QPushButton {
                background-color: #e2e8f0;
                color: #334155;
                font-weight: bold;
                font-size: 8pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #cbd5e1;
            }
        """)
        self.btn_ripristina_provvisoria.clicked.connect(self.ripristina_configurazione_originale)
        layout_provvisoria.addWidget(self.btn_ripristina_provvisoria)

        self.frame_config_provvisoria.setVisible(False)
        layout_destro.addSpacing(6)
        layout_destro.addWidget(self.frame_config_provvisoria)

        # Contenitore per la modalità Rimozione Campane
        self.frame_rimozione = QFrame()
        self.frame_rimozione.setStyleSheet("""
            QFrame {
                border: 2px dashed #dc2626;
                border-radius: 6px;
                background-color: #fef2f2;
                padding: 4px;
            }
        """)
        layout_rimozione = QVBoxLayout(self.frame_rimozione)
        layout_rimozione.setContentsMargins(6, 6, 6, 6)
        layout_rimozione.setSpacing(6)

        self.lbl_rimozione_titolo = QLabel(f"<b>{tr('rimozione_titolo_box')}</b>")
        self.lbl_rimozione_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_rimozione_titolo.setStyleSheet("color: #dc2626; font-size: 8.5pt;")
        layout_rimozione.addWidget(self.lbl_rimozione_titolo)

        self.lbl_rimozione_conteggio = QLabel(tr("rimozione_clicca_croce"))
        self.lbl_rimozione_conteggio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_rimozione_conteggio.setStyleSheet("color: #7f1d1d; font-size: 8pt;")
        layout_rimozione.addWidget(self.lbl_rimozione_conteggio)

        self.btn_salva_rimozione = QPushButton(tr("rimozione_btn_salva"))
        self.btn_salva_rimozione.setMinimumHeight(32)
        self.btn_salva_rimozione.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_salva_rimozione.setStyleSheet("""
            QPushButton {
                background-color: #dc2626;
                color: #ffffff;
                font-weight: bold;
                font-size: 8.5pt;
                border-radius: 4px;
                padding: 4px;
            }
            QPushButton:hover {
                background-color: #b91c1c;
            }
        """)
        self.btn_salva_rimozione.clicked.connect(self.conferma_e_rimuovi_campane_selezionate)
        layout_rimozione.addWidget(self.btn_salva_rimozione)

        self.btn_annulla_rimozione = QPushButton(tr("btn_annulla"))
        self.btn_annulla_rimozione.setMinimumHeight(26)
        self.btn_annulla_rimozione.setStyleSheet("""
            QPushButton {
                background-color: #e2e8f0;
                color: #334155;
                font-weight: bold;
                font-size: 8pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #cbd5e1;
            }
        """)
        self.btn_annulla_rimozione.clicked.connect(lambda: self.attiva_modalita_rimozione(False))
        layout_rimozione.addWidget(self.btn_annulla_rimozione)

        self.frame_rimozione.setVisible(False)
        layout_destro.addSpacing(10)
        layout_destro.addWidget(self.frame_rimozione)

        layout_master.addLayout(layout_destro)
        self.layout_campanile_vert.addLayout(layout_master, stretch=1)

        # Pannello laterale destro per documento affiancato ("Metti a fianco")
        self.widget_doc_fianco = QWidget()
        self.layout_doc_fianco = QVBoxLayout(self.widget_doc_fianco)
        self.layout_doc_fianco.setContentsMargins(4, 0, 0, 0)
        self.layout_doc_fianco.setSpacing(4)

        # Intestazione pannello documento affiancato
        self.header_doc_fianco = QFrame()
        self.header_doc_fianco.setFixedHeight(34)
        layout_header_df = QHBoxLayout(self.header_doc_fianco)
        layout_header_df.setContentsMargins(8, 2, 8, 2)
        layout_header_df.setSpacing(6)

        self.lbl_titolo_doc_fianco = QLabel("📄 Documento")
        self.lbl_titolo_doc_fianco.setStyleSheet("font-weight: bold; font-size: 9pt;")
        layout_header_df.addWidget(self.lbl_titolo_doc_fianco)
        layout_header_df.addStretch()

        self.btn_sgancia_doc_fianco = QPushButton("🗗 Sgancia")
        self.btn_sgancia_doc_fianco.setFixedHeight(24)
        self.btn_sgancia_doc_fianco.setToolTip("Riapri il documento in una finestra pop-up separata")
        self.btn_sgancia_doc_fianco.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_sgancia_doc_fianco.clicked.connect(self.sgancia_documento_a_fianco)
        layout_header_df.addWidget(self.btn_sgancia_doc_fianco)

        self.btn_chiudi_doc_fianco = QPushButton("✕")
        self.btn_chiudi_doc_fianco.setFixedSize(24, 24)
        self.btn_chiudi_doc_fianco.setToolTip("Chiudi documento affiancato")
        self.btn_chiudi_doc_fianco.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_chiudi_doc_fianco.clicked.connect(self.chiudi_documento_a_fianco)
        layout_header_df.addWidget(self.btn_chiudi_doc_fianco)

        self.layout_doc_fianco.addWidget(self.header_doc_fianco)

        # Contenitore per il viewer nel pannello affiancato
        self.container_viewer_fianco = QWidget()
        self.layout_viewer_fianco = QVBoxLayout(self.container_viewer_fianco)
        self.layout_viewer_fianco.setContentsMargins(0, 0, 0, 0)
        self.layout_doc_fianco.addWidget(self.container_viewer_fianco, stretch=1)

        self.doc_fianco_info = None
        self.viewer_doc_fianco = None

        # Splitter centrale: sinistra = campanile, destra = documento affiancato
        self.widget_campanile.setMinimumWidth(220)
        self.widget_doc_fianco.setMinimumWidth(180)
        self.splitter_campanile = QSplitter(Qt.Orientation.Horizontal)
        self.splitter_campanile.addWidget(self.widget_campanile)
        self.splitter_campanile.addWidget(self.widget_doc_fianco)
        self.splitter_campanile.setCollapsible(0, False)
        self.splitter_campanile.setCollapsible(1, False)
        self.splitter_campanile.setStretchFactor(0, 1)
        self.splitter_campanile.setStretchFactor(1, 1)
        self.widget_doc_fianco.setVisible(False)

        # QTabWidget per supportare schede multiple ("Metti in un'altra scheda")
        self.tabs_principali = QTabWidget()
        self.tabs_principali.setTabsClosable(True)
        self.tabs_principali.tabCloseRequested.connect(self.on_tab_close_requested)
        self.tabs_principali.currentChanged.connect(self._on_tab_principale_cambiata)

        # Tab 0: Sempre il Campanile
        self.tabs_principali.addTab(self.splitter_campanile, "🔔 Campanile")
        self.tabs_principali.tabBar().setTabButton(0, self.tabs_principali.tabBar().ButtonPosition.RightSide, None)
        self.tabs_principali.tabBar().setVisible(False)

        self.schede_documenti_aperte = {}

        layout_root.addWidget(self.tabs_principali, stretch=1)
        
        # Barra inferiore per futuri pulsanti e slider zoom dei riquadri
        self.barra_inferiore = QFrame()
        self.barra_inferiore.setObjectName("barra_inferiore")
        self.barra_inferiore.setFixedHeight(36)

        layout_barra_inf = QHBoxLayout(self.barra_inferiore)
        layout_barra_inf.setContentsMargins(10, 2, 10, 2)
        layout_barra_inf.setSpacing(8)

        self.layout_pulsanti_inferiori = QHBoxLayout()
        self.layout_pulsanti_inferiori.setContentsMargins(0, 0, 0, 0)
        self.layout_pulsanti_inferiori.setSpacing(6)
        layout_barra_inf.addLayout(self.layout_pulsanti_inferiori)

        layout_barra_inf.addStretch()

        # Sezione Zoom per i riquadri delle campane
        self.lbl_zoom_icona = QLabel("🔍 Zoom:")
        self.lbl_zoom_icona.setObjectName("lbl_zoom_icona")
        layout_barra_inf.addWidget(self.lbl_zoom_icona)

        self.slider_zoom = QSlider(Qt.Orientation.Horizontal)
        self.slider_zoom.setObjectName("slider_zoom")
        self.slider_zoom.setRange(50, 150)
        self.slider_zoom.setValue(100)
        self.slider_zoom.setFixedWidth(130)
        self.slider_zoom.setToolTip("Regola lo zoom dei riquadri delle campane (50% - 150%) — Ctrl + Rotella per regolare")
        self.slider_zoom.valueChanged.connect(self.on_zoom_cambiato)
        layout_barra_inf.addWidget(self.slider_zoom)

        layout_barra_inf.addSpacing(12)

        self.lbl_zoom_valore = QLabel("100%")
        self.lbl_zoom_valore.setObjectName("lbl_zoom_valore")
        self.lbl_zoom_valore.setFixedWidth(46)
        self.lbl_zoom_valore.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout_barra_inf.addWidget(self.lbl_zoom_valore)

        layout_barra_inf.addSpacing(4)

        self.btn_reset_zoom = QPushButton("100%")
        self.btn_reset_zoom.setObjectName("btn_reset_zoom")
        self.btn_reset_zoom.setToolTip("Ripristina lo zoom dei riquadri al 100%")
        self.btn_reset_zoom.setFixedHeight(22)
        self.btn_reset_zoom.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset_zoom.clicked.connect(lambda: self.slider_zoom.setValue(100))
        layout_barra_inf.addWidget(self.btn_reset_zoom)

        # Inserisce la barra inferiore con lo zoom solo dentro la sezione campanile
        self.layout_campanile_vert.addWidget(self.barra_inferiore)

        self.setCentralWidget(widget_centrale)
        self.aggiorna_led_sgancio(False)

        self.resize(860, 580)
        self.imposta_tema(config.TEMA_ATTUALE)
        self.imposta_lingua(config.LINGUA_ATTUALE, salva_su_file=False)

        port = self.trova_arduino_port()
        connesso = False
        if port:
            connesso = self.connetti_seriale(port)

        if not connesso:
            self.attiva_modalita_offline()

        # Registra il filtro eventi globale per lo zoom con combinazione Ctrl + Rotella del mouse
        app_inst = QApplication.instance()
        if app_inst:
            app_inst.installEventFilter(self)

    def trova_arduino_port(self):
        """Scansiona le porte COM disponibili cercando Arduino o chip seriali compatibili."""
        arduino_vids = {0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4}
        for p in serial.tools.list_ports.comports():
            desc = p.description.upper()
            if any(x in desc for x in ["ARDUINO", "CH340", "CH34"]):
                return p.device
            if hasattr(p, 'vid') and p.vid in arduino_vids:
                return p.device
        return None

    def imposta_tema(self, tema="chiaro", salva_su_file=True):
        """Imposta il tema 'chiaro', 'notte' o 'scuro' per l'intera interfaccia grafica."""
        t = str(tema).strip().lower()
        if t in ("notte", "night"):
            tema_norm = "notte"
        elif t in ("scuro", "dark", "nero", "black"):
            tema_norm = "scuro"
        else:
            tema_norm = "chiaro"

        config.TEMA_ATTUALE = tema_norm
        if salva_su_file:
            salva_tema_salvato(tema_norm)

        if hasattr(self, 'azione_tema_chiaro'):
            self.azione_tema_chiaro.setChecked(tema_norm == "chiaro")
        if hasattr(self, 'azione_tema_notte'):
            self.azione_tema_notte.setChecked(tema_norm == "notte")
        if hasattr(self, 'azione_tema_scuro'):
            self.azione_tema_scuro.setChecked(tema_norm == "scuro")
        if hasattr(self, 'pannello_oled'):
            self.pannello_oled.imposta_tema(tema_norm)
            self.azione_tema_scuro.setChecked(tema_norm == "scuro")

        app_inst = QApplication.instance()
        if app_inst:
            app_inst.setStyleSheet(genera_foglio_stile_globale(tema_norm))

        if hasattr(self, 'btn_impostazioni') and hasattr(self, 'btn_info'):
            if tema_norm == "scuro":
                stile_btn_top = """
                    QPushButton {
                        background-color: #141414;
                        color: #ffffff;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #333333;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #262626;
                        border-color: #555555;
                    }
                """
                stile_menu = """
                    QMenu {
                        background-color: #141414;
                        color: #ffffff;
                        border: 1px solid #2a2a2a;
                        border-radius: 4px;
                        padding: 4px;
                        font-size: 9pt;
                    }
                    QMenu::item {
                        padding: 6px 20px 6px 10px;
                        border-radius: 3px;
                    }
                    QMenu::item:selected {
                        background-color: #2a2a2a;
                        color: #ffffff;
                    }
                    QMenu::separator {
                        height: 1px;
                        background-color: #2a2a2a;
                        margin: 4px 6px;
                    }
                """
            elif tema_norm == "notte":
                stile_btn_top = """
                    QPushButton {
                        background-color: #1e293b;
                        color: #f8fafc;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #475569;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #334155;
                        border-color: #64748b;
                    }
                """
                stile_menu = """
                    QMenu {
                        background-color: #1e293b;
                        color: #f8fafc;
                        border: 1px solid #334155;
                        border-radius: 4px;
                        padding: 4px;
                        font-size: 9pt;
                    }
                    QMenu::item {
                        padding: 6px 20px 6px 10px;
                        border-radius: 3px;
                    }
                    QMenu::item:selected {
                        background-color: #2563eb;
                        color: #ffffff;
                    }
                    QMenu::separator {
                        height: 1px;
                        background-color: #334155;
                        margin: 4px 6px;
                    }
                """
            else:
                stile_btn_top = """
                    QPushButton {
                        background-color: #f1f5f9;
                        color: #334155;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #cbd5e1;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #e2e8f0;
                        border-color: #94a3b8;
                    }
                """
                stile_menu = """
                    QMenu {
                        background-color: #ffffff;
                        color: #1e293b;
                        border: 1px solid #cbd5e1;
                        border-radius: 4px;
                        padding: 4px;
                        font-size: 9pt;
                    }
                    QMenu::item {
                        padding: 6px 20px 6px 10px;
                        border-radius: 3px;
                    }
                    QMenu::item:selected {
                        background-color: #2563eb;
                        color: #ffffff;
                    }
                    QMenu::separator {
                        height: 1px;
                        background-color: #e2e8f0;
                        margin: 4px 6px;
                    }
                """
            if hasattr(self, 'btn_file'):
                self.btn_file.setStyleSheet(stile_btn_top)
            self.btn_impostazioni.setStyleSheet(stile_btn_top)
            self.btn_info.setStyleSheet(stile_btn_top)
            if hasattr(self, 'btn_guida'):
                self.btn_guida.setStyleSheet(stile_btn_top)
            if hasattr(self, 'menu_file'):
                self.menu_file.setStyleSheet(stile_menu)
            if hasattr(self, 'menu_file_apri'):
                self.menu_file_apri.setStyleSheet(stile_menu)
            if hasattr(self, 'menu_file_esporta'):
                self.menu_file_esporta.setStyleSheet(stile_menu)
            self.menu_impostazioni.setStyleSheet(stile_menu)
            self.menu_info.setStyleSheet(stile_menu)
            if hasattr(self, 'menu_carica_codice'):
                self.menu_carica_codice.setStyleSheet(stile_menu)
            if hasattr(self, 'menu_tema'):
                self.menu_tema.setStyleSheet(stile_menu)
            if hasattr(self, 'menu_lingua'):
                self.menu_lingua.setStyleSheet(stile_menu)
            if hasattr(self, 'menu_salva'):
                self.menu_salva.setStyleSheet(stile_menu)
            if hasattr(self, 'menu_audio'):
                self.menu_audio.setStyleSheet(stile_menu)

        self._aggiorna_stato_pulsanti_audio()

        if hasattr(self, 'label_titolo_destro'):
            col_t = "#ffffff" if tema_norm == "scuro" else ("#f8fafc" if tema_norm == "notte" else "#0f172a")
            self.label_titolo_destro.setStyleSheet(f"font-size: 11pt; color: {col_t};")

        if hasattr(self, 'lbl_sgancio_testo'):
            col_sg = "#ffffff" if tema_norm == "scuro" else ("#e2e8f0" if tema_norm == "notte" else "#0f172a")
            self.lbl_sgancio_testo.setStyleSheet(f"color: {col_sg};")

        if hasattr(self, 'scroll') and hasattr(self, 'campane_container'):
            bg_scroll = "#000000" if tema_norm == "scuro" else ("#0f172a" if tema_norm == "notte" else "#f8fafc")
            self.scroll.setStyleSheet(f"background-color: {bg_scroll}; border: none;")
            self.campane_container.setStyleSheet(f"background-color: {bg_scroll};")

        if hasattr(self, 'frame_rimozione'):
            if tema_norm == "scuro":
                self.frame_rimozione.setStyleSheet("""
                    QFrame {
                        border: 2px dashed #ef4444;
                        border-radius: 6px;
                        background-color: #260505;
                        padding: 4px;
                    }
                """)
            elif tema_norm == "notte":
                self.frame_rimozione.setStyleSheet("""
                    QFrame {
                        border: 2px dashed #ef4444;
                        border-radius: 6px;
                        background-color: #450a0a;
                        padding: 4px;
                    }
                """)
            else:
                self.frame_rimozione.setStyleSheet("""
                    QFrame {
                        border: 2px dashed #dc2626;
                        border-radius: 6px;
                        background-color: #fef2f2;
                        padding: 4px;
                    }
                """)

        if hasattr(self, 'frame_config_provvisoria'):
            if tema_norm == "scuro":
                self.frame_config_provvisoria.setStyleSheet("""
                    QFrame {
                        border: 2px dashed #f59e0b;
                        border-radius: 6px;
                        background-color: #221404;
                        padding: 6px;
                    }
                """)
                if hasattr(self, 'lbl_warning_provvisoria'):
                    self.lbl_warning_provvisoria.setStyleSheet("color: #fbbf24; font-size: 8.5pt;")
                if hasattr(self, 'lbl_dettaglio_provvisoria'):
                    self.lbl_dettaglio_provvisoria.setStyleSheet("color: #fde68a; font-size: 7.5pt;")
                if hasattr(self, 'btn_ripristina_provvisoria'):
                    self.btn_ripristina_provvisoria.setStyleSheet("""
                        QPushButton {
                            background-color: #262626;
                            color: #ffffff;
                            font-weight: bold;
                            font-size: 8pt;
                            border: 1px solid #444444;
                            border-radius: 4px;
                        }
                        QPushButton:hover {
                            background-color: #383838;
                        }
                    """)
            elif tema_norm == "notte":
                self.frame_config_provvisoria.setStyleSheet("""
                    QFrame {
                        border: 2px dashed #f59e0b;
                        border-radius: 6px;
                        background-color: #451a03;
                        padding: 6px;
                    }
                """)
                if hasattr(self, 'lbl_warning_provvisoria'):
                    self.lbl_warning_provvisoria.setStyleSheet("color: #fbbf24; font-size: 8.5pt;")
                if hasattr(self, 'lbl_dettaglio_provvisoria'):
                    self.lbl_dettaglio_provvisoria.setStyleSheet("color: #fde68a; font-size: 7.5pt;")
                if hasattr(self, 'btn_ripristina_provvisoria'):
                    self.btn_ripristina_provvisoria.setStyleSheet("""
                        QPushButton {
                            background-color: #334155;
                            color: #f8fafc;
                            font-weight: bold;
                            font-size: 8pt;
                            border: 1px solid #475569;
                            border-radius: 4px;
                        }
                        QPushButton:hover {
                            background-color: #475569;
                        }
                    """)
            else:
                self.frame_config_provvisoria.setStyleSheet("""
                    QFrame {
                        border: 2px dashed #f59e0b;
                        border-radius: 6px;
                        background-color: #fffbeb;
                        padding: 6px;
                    }
                """)
                if hasattr(self, 'lbl_warning_provvisoria'):
                    self.lbl_warning_provvisoria.setStyleSheet("color: #b45309; font-size: 8.5pt;")
                if hasattr(self, 'lbl_dettaglio_provvisoria'):
                    self.lbl_dettaglio_provvisoria.setStyleSheet("color: #92400e; font-size: 7.5pt;")
                if hasattr(self, 'btn_ripristina_provvisoria'):
                    self.btn_ripristina_provvisoria.setStyleSheet("""
                        QPushButton {
                            background-color: #e2e8f0;
                            color: #334155;
                            font-weight: bold;
                            font-size: 8pt;
                            border: 1px solid #cbd5e1;
                            border-radius: 4px;
                        }
                        QPushButton:hover {
                            background-color: #cbd5e1;
                        }
                    """)

        if hasattr(self, 'barra_inferiore'):
            if tema_norm == "scuro":
                self.barra_inferiore.setStyleSheet("""
                    QFrame#barra_inferiore {
                        background-color: #141414;
                        border: 1px solid #2a2a2a;
                        border-radius: 6px;
                    }
                """)
                if hasattr(self, 'lbl_zoom_icona'):
                    self.lbl_zoom_icona.setStyleSheet("color: #ffffff; font-size: 8.5pt; font-weight: bold;")
                if hasattr(self, 'lbl_zoom_valore'):
                    self.lbl_zoom_valore.setStyleSheet("color: #ffffff; font-size: 8.5pt; font-weight: bold; padding: 0px 2px;")
                if hasattr(self, 'btn_reset_zoom'):
                    self.btn_reset_zoom.setStyleSheet("""
                        QPushButton {
                            background-color: #262626;
                            color: #ffffff;
                            font-weight: bold;
                            font-size: 8pt;
                            border: 1px solid #444444;
                            border-radius: 4px;
                            padding: 1px 6px;
                        }
                        QPushButton:hover {
                            background-color: #383838;
                            color: #ffffff;
                            border-color: #666666;
                        }
                    """)
            elif tema_norm == "notte":
                self.barra_inferiore.setStyleSheet("""
                    QFrame#barra_inferiore {
                        background-color: #1e293b;
                        border: 1px solid #334155;
                        border-radius: 6px;
                    }
                """)
                if hasattr(self, 'lbl_zoom_icona'):
                    self.lbl_zoom_icona.setStyleSheet("color: #e2e8f0; font-size: 8.5pt; font-weight: bold;")
                if hasattr(self, 'lbl_zoom_valore'):
                    self.lbl_zoom_valore.setStyleSheet("color: #93c5fd; font-size: 8.5pt; font-weight: bold; padding: 0px 2px;")
                if hasattr(self, 'btn_reset_zoom'):
                    self.btn_reset_zoom.setStyleSheet("""
                        QPushButton {
                            background-color: #334155;
                            color: #93c5fd;
                            font-weight: bold;
                            font-size: 8pt;
                            border: 1px solid #475569;
                            border-radius: 4px;
                            padding: 1px 6px;
                        }
                        QPushButton:hover {
                            background-color: #2563eb;
                            color: #ffffff;
                            border-color: #3b82f6;
                        }
                    """)
            else:
                self.barra_inferiore.setStyleSheet("""
                    QFrame#barra_inferiore {
                        background-color: #f1f5f9;
                        border: 1px solid #cbd5e1;
                        border-radius: 6px;
                    }
                """)
                if hasattr(self, 'lbl_zoom_icona'):
                    self.lbl_zoom_icona.setStyleSheet("color: #334155; font-size: 8.5pt; font-weight: bold;")
                if hasattr(self, 'lbl_zoom_valore'):
                    self.lbl_zoom_valore.setStyleSheet("color: #2563eb; font-size: 8.5pt; font-weight: bold; padding: 0px 2px;")
                if hasattr(self, 'btn_reset_zoom'):
                    self.btn_reset_zoom.setStyleSheet("""
                        QPushButton {
                            background-color: #ffffff;
                            color: #334155;
                            font-weight: bold;
                            font-size: 8pt;
                            border: 1px solid #cbd5e1;
                            border-radius: 4px;
                            padding: 1px 6px;
                        }
                        QPushButton:hover {
                            background-color: #e2e8f0;
                            border-color: #94a3b8;
                        }
                    """)

        if hasattr(self, 'campane_widgets'):
            for pw in self.campane_widgets.values():
                if hasattr(pw, 'imposta_tema'):
                    pw.imposta_tema(tema_norm)

        if hasattr(self, '_aggiorna_stili_fianco_e_schede'):
            self._aggiorna_stili_fianco_e_schede()

        for attr in ['dialog_pannello_controllo', 'dialog_cablaggio', 'dialog_aggiungi_campana', 'dialog_riordina_campane', 'dialog_player']:
            d = getattr(self, attr, None)
            if d and d.isVisible() and hasattr(d, 'imposta_tema'):
                d.imposta_tema(tema_norm)

    def imposta_lingua(self, lingua="it", salva_su_file=True):
        """Imposta la lingua dell'interfaccia grafica ('it' o 'en') e aggiorna tutti i testi a caldo."""
        l = str(lingua).strip().lower()
        lingua_norm = "en" if l in ("en", "english", "inglese") else "it"

        config.LINGUA_ATTUALE = lingua_norm
        locale_imposta_lingua(lingua_norm)
        if salva_su_file:
            salva_lingua_salvata(lingua_norm)

        if hasattr(self, 'azione_lingua_it'):
            self.azione_lingua_it.setChecked(lingua_norm == "it")
        if hasattr(self, 'azione_lingua_en'):
            self.azione_lingua_en.setChecked(lingua_norm == "en")

        self.retranslate_ui()

    def retranslate_ui(self):
        """Aggiorna tutti i testi, etichette, menu, pulsanti e titoli della finestra principale a caldo."""
        # Titolo finestra
        mod_str = tr("modalita_simulazione") if getattr(self, 'is_offline', False) else tr("modalita_autodetect")
        self.setWindowTitle(f"EBells26 - {tr('menu_controllo')} ({mod_str})")

        # Pulsanti top bar
        if hasattr(self, 'btn_file'):
            self.btn_file.setText(tr("btn_top_file"))
        if hasattr(self, 'btn_impostazioni'):
            self.btn_impostazioni.setText(tr("btn_top_impostazioni"))
        if hasattr(self, 'btn_info'):
            self.btn_info.setText(tr("btn_top_info"))
        if hasattr(self, 'btn_registra'):
            self.btn_registra.setText(tr("btn_top_registra"))
            self.btn_registra.setToolTip(tr("tooltip_registra"))
        if hasattr(self, 'btn_pausa_audio'):
            self.btn_pausa_audio.setText(tr("btn_top_pausa"))
            self.btn_pausa_audio.setToolTip(tr("tooltip_pausa"))
        if hasattr(self, 'btn_stop_audio'):
            self.btn_stop_audio.setToolTip(tr("tooltip_stop_audio"))
        if hasattr(self, 'btn_play_audio'):
            self.btn_play_audio.setText(tr("btn_top_play"))
            self.btn_play_audio.setToolTip(tr("tooltip_play_audio"))
        if hasattr(self, 'btn_muto'):
            self.btn_muto.setToolTip(tr("tooltip_muto"))
        if hasattr(self, 'btn_salva'):
            self.btn_salva.setText(tr("btn_top_salva"))
            self.btn_salva.setToolTip(tr("tooltip_salva"))
        if hasattr(self, 'btn_guida'):
            self.btn_guida.setText(tr("btn_top_guida"))
            self.btn_guida.setToolTip(tr("tooltip_guida"))

        # Menu Salva
        if hasattr(self, 'menu_audio'):
            self.menu_audio.setTitle(tr("menu_salva_audio"))
            self.menu_audio.setToolTip(tr("tooltip_salva_audio"))
        if hasattr(self, 'azione_audio_dialog'):
            self.azione_audio_dialog.setText(tr("azione_audio_dialog"))
        if hasattr(self, 'azione_audio_mp3'):
            self.azione_audio_mp3.setText(tr("azione_audio_mp3"))
        if hasattr(self, 'azione_audio_mp4'):
            self.azione_audio_mp4.setText(tr("azione_audio_mp4"))
        if hasattr(self, 'azione_audio_wav'):
            self.azione_audio_wav.setText(tr("azione_audio_wav"))
        if hasattr(self, 'azione_audio_ogg'):
            self.azione_audio_ogg.setText(tr("azione_audio_ogg"))
        if hasattr(self, 'azione_audio_flac'):
            self.azione_audio_flac.setText(tr("azione_audio_flac"))
        if hasattr(self, 'azione_salva_sequenza'):
            self.azione_salva_sequenza.setText(tr("menu_salva_sequenza"))
            self.azione_salva_sequenza.setToolTip(tr("tooltip_salva_sequenza"))
        if hasattr(self, 'azione_salva_entrambi'):
            self.azione_salva_entrambi.setText(tr("menu_salva_entrambi"))
            self.azione_salva_entrambi.setToolTip(tr("tooltip_salva_entrambi"))

        self._aggiorna_stato_pulsanti_audio()

        # Menu Impostazioni
        if hasattr(self, 'menu_carica_codice'):
            self.menu_carica_codice.setTitle(tr("menu_carica_codice"))
            self.menu_carica_codice.setToolTip(tr("tooltip_carica_codice"))
        if hasattr(self, 'azione_carica_uno'):
            self.azione_carica_uno.setText(tr("menu_carica_uno"))
            self.azione_carica_uno.setToolTip(tr("tooltip_carica_uno"))
        if hasattr(self, 'azione_carica_mega'):
            self.azione_carica_mega.setText(tr("menu_carica_mega"))
            self.azione_carica_mega.setToolTip(tr("tooltip_carica_mega"))
        if hasattr(self, 'azione_carica_due'):
            self.azione_carica_due.setText(tr("menu_carica_due"))
            self.azione_carica_due.setToolTip(tr("tooltip_carica_due"))

        if hasattr(self, 'azione_pannello_controllo'):
            self.azione_pannello_controllo.setText(tr("menu_pannello_controllo"))
        if hasattr(self, 'azione_cablaggio'):
            self.azione_cablaggio.setText(tr("menu_cablaggio"))
        if hasattr(self, 'azione_aggiungi_campana'):
            self.azione_aggiungi_campana.setText(tr("menu_aggiungi_campana"))
        if hasattr(self, 'azione_rimuovi_campana'):
            self.azione_rimuovi_campana.setText(tr("menu_rimuovi_campana"))
        if hasattr(self, 'azione_riordina_campane'):
            self.azione_riordina_campane.setText(tr("menu_riordina_campane"))
        if hasattr(self, 'azione_estrai_exe'):
            self.azione_estrai_exe.setText(tr("menu_estrai_exe"))

        if hasattr(self, 'menu_tema'):
            self.menu_tema.setTitle(tr("menu_tema"))
            self.menu_tema.setToolTip(tr("tooltip_tema"))
        if hasattr(self, 'azione_tema_chiaro'):
            self.azione_tema_chiaro.setText(tr("tema_chiaro"))
        if hasattr(self, 'azione_tema_notte'):
            self.azione_tema_notte.setText(tr("tema_notte"))
        if hasattr(self, 'azione_tema_scuro'):
            self.azione_tema_scuro.setText(tr("tema_scuro"))

        if hasattr(self, 'menu_lingua'):
            self.menu_lingua.setTitle("🌐 " + tr("label_lingua"))
            self.menu_lingua.setToolTip(tr("label_lingua_menu"))
        if hasattr(self, 'azione_lingua_it'):
            self.azione_lingua_it.setText(tr("lang_it"))
        if hasattr(self, 'azione_lingua_en'):
            self.azione_lingua_en.setText(tr("lang_en"))

        # Menu File
        if hasattr(self, 'menu_file_apri'):
            self.menu_file_apri.setTitle(tr("menu_file_apri"))
            self.menu_file_apri.setToolTip(tr("tooltip_file_apri"))
        if hasattr(self, 'azione_apri_audio'):
            self.azione_apri_audio.setText(tr("menu_apri_audio"))
            self.azione_apri_audio.setToolTip(tr("tooltip_apri_audio"))
        if hasattr(self, 'azione_apri_sonata'):
            self.azione_apri_sonata.setText(tr("menu_apri_sonata"))
            self.azione_apri_sonata.setToolTip(tr("tooltip_apri_sonata"))
        if hasattr(self, 'azione_apri_parametri'):
            self.azione_apri_parametri.setText(tr("menu_apri_parametri"))
            self.azione_apri_parametri.setToolTip(tr("tooltip_apri_parametri"))

        if hasattr(self, 'menu_file_esporta'):
            self.menu_file_esporta.setTitle(tr("menu_file_esporta"))
            self.menu_file_esporta.setToolTip(tr("tooltip_file_esporta"))
        if hasattr(self, 'azione_esporta_luci_led'):
            self.azione_esporta_luci_led.setText(tr("menu_esporta_luci_led"))
            self.azione_esporta_luci_led.setToolTip(tr("tooltip_esporta_luci_led"))
        if hasattr(self, 'azione_esporta_campane'):
            self.azione_esporta_campane.setText(tr("menu_esporta_campane"))
            self.azione_esporta_campane.setToolTip(tr("tooltip_esporta_campane"))
        if hasattr(self, 'azione_esporta_tema'):
            self.azione_esporta_tema.setText(tr("menu_esporta_tema"))
            self.azione_esporta_tema.setToolTip(tr("tooltip_esporta_tema"))
        if hasattr(self, 'azione_esporta_completa'):
            self.azione_esporta_completa.setText(tr("menu_esporta_completa"))
            self.azione_esporta_completa.setToolTip(tr("tooltip_esporta_completa"))

        # Menu Info
        if hasattr(self, 'azione_info_guida'):
            self.azione_info_guida.setText(tr("menu_info_guida"))
        if hasattr(self, 'azione_info_intro'):
            self.azione_info_intro.setText(tr("menu_info_intro"))
        if hasattr(self, 'azione_info_cablaggio'):
            self.azione_info_cablaggio.setText(tr("menu_info_cablaggio"))
        if hasattr(self, 'azione_info_codice'):
            self.azione_info_codice.setText(tr("menu_info_codice"))
        if hasattr(self, 'azione_info_altro'):
            self.azione_info_altro.setText(tr("menu_info_altro"))

        # Tab principale (Tab 0 Campanile)
        if hasattr(self, 'tabs_principali') and self.tabs_principali.count() > 0:
            self.tabs_principali.setTabText(0, f"🔔 {tr('tab_campane')}")

        # Se ci sono riquadri campane
        if hasattr(self, 'campane_widgets'):
            for p in self.campane_widgets.values():
                if hasattr(p, 'retranslate_ui'):
                    p.retranslate_ui()

        # Document viewer affiancato o pop-up aperti
        if hasattr(self, 'viewer_doc_fianco') and hasattr(self.viewer_doc_fianco, 'retranslate_ui'):
            self.viewer_doc_fianco.retranslate_ui()
        if hasattr(self, 'dialogs_documentazione'):
            for d in self.dialogs_documentazione.values():
                if d and hasattr(d, 'retranslate_ui'):
                    d.retranslate_ui()

        # Riquadro modalità rimozione campane
        if hasattr(self, 'lbl_rimozione_titolo'):
            self.lbl_rimozione_titolo.setText(f"<b>{tr('rimozione_titolo_box')}</b>")
        if hasattr(self, 'btn_annulla_rimozione'):
            self.btn_annulla_rimozione.setText(tr("btn_annulla"))
        self.aggiorna_stato_rimozione()

        # Banner configurazione provvisoria
        if hasattr(self, 'lbl_warning_provvisoria'):
            self.lbl_warning_provvisoria.setText(f"<b>{tr('cfg_provvisoria_avviso')}</b>")
        if hasattr(self, 'btn_salva_predefinita'):
            self.btn_salva_predefinita.setText(tr("cfg_provvisoria_salva"))
        if hasattr(self, 'btn_ripristina_provvisoria'):
            self.btn_ripristina_provvisoria.setText(tr("btn_ripristina_originale"))
        self._aggiorna_testo_dettaglio_provvisoria()

        # Pannello Controllo Globale destro
        if hasattr(self, 'label_titolo_destro'):
            self.label_titolo_destro.setText(tr("controllo_globale_titolo"))
        if hasattr(self, 'lbl_sgancio_testo'):
            self.lbl_sgancio_testo.setText(tr("label_sgancio"))
        if hasattr(self, 'btn_sgancio'):
            self.btn_sgancio.setText(tr("btn_sgancio_riaggancio"))

        # Tutte le finestre di dialogo aperte
        for attr in ['dialog_pannello_controllo', 'dialog_cablaggio', 'dialog_aggiungi_campana', 'dialog_riordina_campane', 'dialog_player']:
            d = getattr(self, attr, None)
            if d and hasattr(d, 'retranslate_ui'):
                d.retranslate_ui()

    def on_zoom_cambiato(self, valore):
        """Aggiorna la percentuale di zoom e applica la scala a tutti i riquadri delle campane."""
        if hasattr(self, 'lbl_zoom_valore'):
            self.lbl_zoom_valore.setText(f"{valore}%")

        scala_base = getattr(self, 'scala_base_campane', 0.72)
        scala_effettiva = scala_base * (valore / 100.0)

        for pw in self.campane_widgets.values():
            if hasattr(pw, 'imposta_scala'):
                pw.imposta_scala(scala_effettiva)
        if hasattr(self, 'pannello_oled'):
            self.pannello_oled.imposta_scala(valore / 100.0)

    def crea_campane_dinamicamente(self, num_campane, forza=False):
        """Crea e dispone i riquadri di controllo per il numero specificato di campane."""
        if not forza and len(self.campane_widgets) == num_campane:
            return

        if hasattr(self, 'fila_sopra_layout'):
            while self.fila_sopra_layout.count():
                item = self.fila_sopra_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
        if hasattr(self, 'fila_sotto_layout'):
            while self.fila_sotto_layout.count():
                item = self.fila_sotto_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
        self.campane_widgets.clear()

        if num_campane <= 2:
            scala = 1.0
        elif num_campane == 3:
            scala = 0.88
        elif num_campane == 4:
            scala = 0.82
        elif num_campane == 5:
            scala = 0.75
        elif num_campane == 6:
            scala = 0.72
        elif num_campane <= 8:
            scala = 0.65
        else:
            scala = max(0.50, 4.5 / num_campane)

        self.scala_base_campane = scala
        valore_zoom = self.slider_zoom.value() if hasattr(self, 'slider_zoom') else 100
        scala_effettiva = scala * (valore_zoom / 100.0)

        for i in range(num_campane):
            cfg_i = config.CAMPANE_CONFIG[i] if i < len(config.CAMPANE_CONFIG) else {}
            nome_i = cfg_i.get("nome", f"Campana {i + 1}")
            freq_i = int(cfg_i.get("freq_hz", NOTE_FREQUENZE_DEFAULT[i] if i < len(NOTE_FREQUENZE_DEFAULT) else 659))
            pw = PannelloCampanaWidget(
                i, self.dispatch_comando,
                scala=scala_effettiva,
                nome_campana=nome_i,
                freq_hz=freq_i,
                on_rinomina_callback=self.rinomina_campana,
                on_suona_tocco_callback=self.suona_tocco_campana
            )
            self.campane_widgets[i] = pw
            
            if self.is_offline:
                cfg_idx = min(i, len(config.CAMPANE_CONFIG) - 1)
                self.campane_simulate[i] = CampanaSimulata(cfg_idx)

        self._aggiorna_tutti_suoni_campane()
        self.riorganizza_griglia_campane(forza=True)

        if not self.isMaximized():
            largh_pannello = int(240 * scala_effettiva)
            w_target = largh_pannello * num_campane + 160
            h_target = int(520 * max(0.72, scala_effettiva)) + 45
            self.resize(min(1440, max(750, w_target)), min(690, max(420, h_target)))

    def riorganizza_griglia_campane(self, forza=False):
        """Dispone le campane su 1 fila o 2 file in base all'ingrandimento della finestra."""
        if not hasattr(self, 'campane_widgets') or not self.campane_widgets:
            return

        num_campane = len(self.campane_widgets)
        usa_due_file = (num_campane >= 4)
        if hasattr(self, 'pannello_oled'):
            self.pannello_oled.imposta_num_campane(num_campane)

        modalita_attuale = getattr(self, '_modalita_due_file_attiva', None)
        if not forza and modalita_attuale == usa_due_file:
            return

        self._modalita_due_file_attiva = usa_due_file

        if hasattr(self, 'fila_sopra_layout'):
            while self.fila_sopra_layout.count():
                self.fila_sopra_layout.takeAt(0)
        if hasattr(self, 'fila_sotto_layout'):
            while self.fila_sotto_layout.count():
                self.fila_sotto_layout.takeAt(0)

        if usa_due_file:
            n_sopra = (num_campane + 1) // 2
            for i in range(num_campane):
                pw = self.campane_widgets.get(i)
                if pw:
                    if i < n_sopra:
                        self.fila_sopra_layout.addWidget(pw)
                    else:
                        self.fila_sotto_layout.addWidget(pw)
        else:
            for i in range(num_campane):
                pw = self.campane_widgets.get(i)
                if pw:
                    self.fila_sopra_layout.addWidget(pw)

    def dispatch_comando(self, ig, cmd, forza_simulazione=False):
        """Inoltra la pressione di un pulsante alla campana simulata o via seriale."""
        if getattr(self, 'is_registrazione_audio_attiva', False) and not getattr(self, 'is_registrazione_in_pausa', False):
            t_rel = self._tempo_registrazione_attuale()
            self.sequenza_comandi_registrati.append({
                "tempo": round(t_rel, 3),
                "campana": ig,
                "comando": cmd
            })
        if self.is_offline or forza_simulazione:
            if self.stato_sgancio_simulato and not forza_simulazione:
                return
            if ig in self.campane_simulate:
                self.campane_simulate[ig].elabora_comando(cmd)
        else:
            if self.serial_thread:
                self.serial_thread.send_cmd(ig, cmd)

        if ig in self.campane_widgets:
            self.campane_widgets[ig].simula_pressione_pulsante(cmd)

    def is_sgancio_attivo(self):
        """Restituisce True se lo sgancio globale (offline simulato o reale hardware) è attualmente attivo."""
        if self.is_offline:
            return bool(getattr(self, 'stato_sgancio_simulato', False))
        return bool(getattr(self, 'stato_sgancio_hardware', False))

    def abilita_simulazione_temporanea_computer(self, attiva=True):
        """Abilita o disabilita la simulazione fisica locale su PC per riproduzione solo software."""
        if not self.is_offline:
            if attiva:
                if not self.campane_simulate:
                    for i in range(len(self.campane_widgets)):
                        self.campane_simulate[i] = CampanaSimulata(i)
                if self.timer_fisica is None:
                    self.timer_fisica = QTimer(self)
                    self.timer_fisica.timeout.connect(self.tick_fisica_simulata)
                if not self.timer_fisica.isActive():
                    self.timer_fisica.start(20)
            else:
                if hasattr(self, 'timer_fisica') and self.timer_fisica and self.timer_fisica.isActive():
                    self.timer_fisica.stop()
                self.campane_simulate.clear()

    def tick_fisica_simulata(self):
        """Timer a 50Hz per la simulazione offline: aggiorna la fisica e rinfresca la GUI."""
        stati_dict = {}
        for ic, campana in self.campane_simulate.items():
            campana.aggiorna()
            stati_dict[ic] = {
                'theta': campana.theta,
                'theta_reale': campana.theta_reale,
                'ampiezza': campana.A,
                'stato': campana.stato
            }
            if campana.suona_tocco:
                self.suona_tocco_campana(ic)
                
        sganciato_int = 1 if self.stato_sgancio_simulato else 0
        self.aggiorna_stato_generale(stati_dict, sganciato_int)

    def aggiorna_stato_generale(self, stati_dict, sganciato):
        """Aggiorna lo stato di sgancio e inoltra le coordinate angolari a ciascun pannello."""
        self.stato_sgancio_hardware = bool(sganciato)
        self.aggiorna_led_sgancio(bool(sganciato))
        for ic, dati in stati_dict.items():
            if ic in self.campane_widgets:
                self.campane_widgets[ic].aggiorna_dati(
                    dati['theta'], 
                    dati['theta_reale'], 
                    dati['ampiezza'], 
                    dati['stato']
                )
        if self.is_offline and hasattr(self, 'pannello_oled'):
            stati_list = [stati_dict[i]['stato'] for i in sorted(stati_dict.keys())]
            self.pannello_oled.aggiorna_stati_offline(stati_list, bool(sganciato))

    def aggiorna_led_sgancio(self, attivo):
        """Imposta lo stile grafico per il LED di sgancio globale."""
        if attivo:
            self.led_sgancio.setStyleSheet("background-color: red; border-radius: 10px; border: 2px solid darkred;")
        else:
            self.led_sgancio.setStyleSheet("background-color: lightgray; border-radius: 10px; border: 1px solid gray;")

    def premi_pulsante_sgancio(self):
        """Gestisce il click sul pulsante di sgancio/riaggancio."""
        if getattr(self, 'is_registrazione_audio_attiva', False) and not getattr(self, 'is_registrazione_in_pausa', False):
            t_rel = self._tempo_registrazione_attuale()
            self.sequenza_comandi_registrati.append({
                "tempo": round(t_rel, 3),
                "campana": 0,
                "comando": "SGANCIOTOGGLE"
            })
        if not self.is_offline:
            if self.serial_thread:
                self.serial_thread.send_cmd(0, "SGANCIOTOGGLE")
        else:
            self.stato_sgancio_simulato = not self.stato_sgancio_simulato
            self.aggiorna_led_sgancio(self.stato_sgancio_simulato)
            
            if self.stato_sgancio_simulato:
                for campana in self.campane_simulate.values():
                    campana.fase_operativa = SPINTA
                    campana.stato = RIPOSO
                    campana.A = campana.cfg["aIniziale"]
                    campana.fase_angolare = 0.0
                    campana.theta = 0.0
                    campana.theta_prec = 0.0
                    campana.vel_theta = 0.0
                    campana.step_attuale = 0.0
                    campana.step_target = 0
                    campana.theta_reale = 0.0
                    campana.lato_bicchiere = 1
                    campana.concerto_passato_zero = False
                    campana.gia_destro = False
                    campana.gia_sinistro = False

    # ------------------------------------------------------------------
    # GESTIONE REGISTRAZIONE E RIPRODUZIONE AUDIO CAMPANE
    # ------------------------------------------------------------------
    def _tempo_registrazione_attuale(self):
        """Restituisce il tempo registrato accumulato fino all'istante corrente escludendo i periodi di pausa."""
        tempo_acc = getattr(self, 'tempo_registrazione_accumulato', 0.0)
        if getattr(self, 'is_registrazione_audio_attiva', False) and not getattr(self, 'is_registrazione_in_pausa', False):
            tempo_acc += max(0.0, time.time() - getattr(self, 'tempo_ultimo_avvio_rec', time.time()))
        return tempo_acc

    def _aggiorna_tutti_suoni_campane(self):
        """Sintetizza e memorizza in cache i suoni per tutte le campane configurate in base alle loro frequenze."""
        self.suoni_campane = {}
        for i, cfg in enumerate(config.CAMPANE_CONFIG):
            def_f = NOTE_FREQUENZE_DEFAULT[i] if i < len(NOTE_FREQUENZE_DEFAULT) else 659
            freq = float(cfg.get("freq_hz", def_f))
            self.suoni_campane[i] = crea_suono_pygame_per_frequenza(freq)

    def ottieni_suono_campana(self, id_campana):
        """Restituisce l'oggetto Sound associato alla specifica campana (o ne calcola uno di fallback al volo)."""
        if id_campana in self.suoni_campane and self.suoni_campane[id_campana] is not None:
            return self.suoni_campane[id_campana]
        freq = 659.0
        if id_campana < len(config.CAMPANE_CONFIG):
            freq = float(config.CAMPANE_CONFIG[id_campana].get("freq_hz", 659.0))
        elif id_campana < len(NOTE_FREQUENZE_DEFAULT):
            freq = float(NOTE_FREQUENZE_DEFAULT[id_campana])
        snd = crea_suono_pygame_per_frequenza(freq)
        self.suoni_campane[id_campana] = snd
        return snd

    def toggle_audio_muto(self):
        """Attiva o disattiva il suono durante l'esecuzione di tutte le funzionalità. Le altre funzionalità rimangono invariate."""
        self.audio_muto = not getattr(self, 'audio_muto', False)
        if self.audio_muto:
            try:
                import pygame
                if pygame.mixer.get_init():
                    pygame.mixer.stop()
            except Exception:
                pass
        self._aggiorna_stato_pulsanti_audio()

    def suona_tocco_campana(self, id_campana=0):
        """Riproduce il suono del tocco sintetizzato sulla base della frequenza della campana specifica e registra l'evento se attivo."""
        if not getattr(self, 'audio_muto', False):
            snd = self.ottieni_suono_campana(id_campana)
            if snd:
                try:
                    snd.set_volume(1.0)
                    ch = snd.play()
                    if ch:
                        ch.set_volume(1.0)
                except Exception as e:
                    print(f"Errore riproduzione tocco campana {id_campana}: {e}")
        if getattr(self, 'is_registrazione_audio_attiva', False) and not getattr(self, 'is_registrazione_in_pausa', False):
            t_rel = self._tempo_registrazione_attuale()
            self.eventi_audio_registrati.append((t_rel, id_campana))

    def _on_tocco_seriale(self, id_campana):
        """Intercetta il tocco inviato da Arduino via seriale: riproduce il suono specifico della campana e registra se attivo."""
        self.suona_tocco_campana(id_campana)
        self.notifica_tocco_visivo(id_campana)

    def _on_pulsante_seriale(self, ig, cmd):
        """Intercetta la pressione di un pulsante fisico su Arduino: registra l'evento ed evidenzia la grafica."""
        if getattr(self, 'is_registrazione_audio_attiva', False) and not getattr(self, 'is_registrazione_in_pausa', False):
            t_rel = self._tempo_registrazione_attuale()
            self.sequenza_comandi_registrati.append({
                "tempo": round(t_rel, 3),
                "campana": ig,
                "comando": cmd
            })
        if ig in self.campane_widgets:
            self.campane_widgets[ig].simula_pressione_pulsante(cmd)

    def notifica_tocco_visivo(self, id_campana):
        """Attiva il feedback visivo del rintocco sulla campana."""
        if id_campana in self.campane_widgets:
            self.campane_widgets[id_campana].segnala_tocco_acustico()

    def avvia_registrazione_audio(self):
        """Avvia una nuova registrazione audio e della sequenza di segnali delle campane."""
        # Se è presente una registrazione precedente non ancora salvata, mostra il pop-up di avviso
        has_reg_precedente = bool(getattr(self, 'traccia_audio_registrata', None) or getattr(self, 'traccia_sequenza_registrata', None))
        if getattr(self, 'registrazione_non_salvata', False) and has_reg_precedente:
            box = QMessageBox(self)
            box.setWindowTitle(tr("popup_reg_non_salvata_titolo"))
            box.setIcon(QMessageBox.Icon.Warning)
            box.setText(tr("popup_reg_non_salvata_testo"))
            box.setInformativeText(tr("popup_reg_non_salvata_info"))
            btn_rec = box.addButton(tr("btn_top_registra"), QMessageBox.ButtonRole.AcceptRole)
            btn_annulla = box.addButton(tr("btn_annulla"), QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(btn_annulla)
            box.exec()

            if box.clickedButton() != btn_rec:
                return  # L'utente ha cliccato "Annulla": non sovrascrivere nulla

        if getattr(self, 'is_riproduzione_audio_attiva', False):
            self.ferma_riproduzione_audio()

        self.is_registrazione_audio_attiva = True
        self.is_registrazione_in_pausa = False
        self.tempo_registrazione_accumulato = 0.0
        self.tempo_ultimo_avvio_rec = time.time()
        self.tempo_inizio_registrazione = self.tempo_ultimo_avvio_rec
        self.eventi_audio_registrati = []
        self.sequenza_comandi_registrati = []
        self.traccia_audio_registrata = []
        self.traccia_sequenza_registrata = []
        self.registrazione_non_salvata = False
        self._aggiorna_stato_pulsanti_audio()

    def toggle_pausa_registrazione_audio(self):
        """Mette in pausa o riprende la registrazione audio in corso."""
        if not getattr(self, 'is_registrazione_audio_attiva', False):
            return

        if not self.is_registrazione_in_pausa:
            # Mette in pausa: accumula il tempo trascorso finora
            self.tempo_registrazione_accumulato += max(0.0, time.time() - self.tempo_ultimo_avvio_rec)
            self.is_registrazione_in_pausa = True
        else:
            # Riprende la registrazione
            self.tempo_ultimo_avvio_rec = time.time()
            self.is_registrazione_in_pausa = False

        self._aggiorna_stato_pulsanti_audio()

    def ferma_audio(self):
        """Ferma la registrazione, la riproduzione audio e la riproduzione sequenza attive."""
        stoppato = False
        if getattr(self, 'is_registrazione_audio_attiva', False):
            self.ferma_registrazione_audio()
            stoppato = True
        if getattr(self, 'is_riproduzione_audio_attiva', False):
            self.ferma_riproduzione_audio()
            stoppato = True

        if not stoppato:
            self._aggiorna_stato_pulsanti_audio()

    def ferma_registrazione_audio(self):
        """Interrompe la registrazione e memorizza la sequenza di rintocchi e comandi con la durata."""
        if not getattr(self, 'is_registrazione_in_pausa', False):
            self.tempo_registrazione_accumulato += max(0.0, time.time() - self.tempo_ultimo_avvio_rec)

        self.is_registrazione_audio_attiva = False
        self.is_registrazione_in_pausa = False
        self.durata_traccia_registrata = max(0.1, self.tempo_registrazione_accumulato)
        self.traccia_audio_registrata = list(self.eventi_audio_registrati)
        self.traccia_sequenza_registrata = list(self.sequenza_comandi_registrati)
        self.registrazione_non_salvata = bool(self.traccia_audio_registrata or self.traccia_sequenza_registrata)
        self._aggiorna_stato_pulsanti_audio()

    def avvia_riproduzione_audio(self):
        """Riproduce la traccia audio e la sequenza comandi precedentemente registrate rispettando gli istanti di tocco e moto."""
        if getattr(self, 'is_registrazione_audio_attiva', False):
            self.ferma_registrazione_audio()

        has_audio = bool(getattr(self, 'traccia_audio_registrata', None))
        has_seq = bool(getattr(self, 'traccia_sequenza_registrata', None))
        if not has_audio and not has_seq:
            QMessageBox.information(
                self,
                tr("popup_nessuna_traccia_titolo"),
                tr("popup_nessuna_traccia_msg")
            )
            return

        self.is_riproduzione_audio_attiva = True
        self.tempo_inizio_riproduzione = time.time()
        self.indice_prossimo_evento_play = 0
        self.indice_prossimo_comando_play = 0

        if self.timer_riproduzione_audio is None:
            self.timer_riproduzione_audio = QTimer(self)
            self.timer_riproduzione_audio.timeout.connect(self._tick_riproduzione_audio)
        self.timer_riproduzione_audio.start(10)
        self._aggiorna_stato_pulsanti_audio()

    def _tick_riproduzione_audio(self):
        """Metronomo ad alta risoluzione (10ms) per riprodurre fedelmente la traccia registrata (suoni e moto)."""
        if not getattr(self, 'is_riproduzione_audio_attiva', False):
            return

        t_trascorso = time.time() - self.tempo_inizio_riproduzione

        # Esecuzione sincronizzata dei comandi registrati
        traccia_seq = getattr(self, 'traccia_sequenza_registrata', [])
        while (getattr(self, 'indice_prossimo_comando_play', 0) < len(traccia_seq) and
               traccia_seq[self.indice_prossimo_comando_play].get("tempo", 0.0) <= t_trascorso):
            ev_cmd = traccia_seq[self.indice_prossimo_comando_play]
            c_id = ev_cmd.get("campana", 0)
            c_val = ev_cmd.get("comando", "P1")
            self.dispatch_comando(c_id, c_val)
            self.indice_prossimo_comando_play += 1

        # Esecuzione sincronizzata dei rintocchi audio con feedback visivo
        traccia_aud = getattr(self, 'traccia_audio_registrata', [])
        while (self.indice_prossimo_evento_play < len(traccia_aud) and
               traccia_aud[self.indice_prossimo_evento_play][0] <= t_trascorso):
            t_ev, id_c = traccia_aud[self.indice_prossimo_evento_play]
            if not getattr(self, 'audio_muto', False):
                snd = self.ottieni_suono_campana(id_c)
                if snd:
                    try:
                        snd.set_volume(1.0)
                        ch = snd.play()
                        if ch:
                            ch.set_volume(1.0)
                    except Exception:
                        pass
            self.notifica_tocco_visivo(id_c)
            self.indice_prossimo_evento_play += 1

        durata_tot = getattr(self, 'durata_traccia_registrata', 0.0)
        fine_audio = self.indice_prossimo_evento_play >= len(traccia_aud)
        fine_comandi = getattr(self, 'indice_prossimo_comando_play', 0) >= len(traccia_seq)

        if t_trascorso >= durata_tot and fine_audio and fine_comandi:
            self.ferma_riproduzione_audio()

    def ferma_riproduzione_audio(self):
        """Interrompe la riproduzione audio in corso."""
        self.is_riproduzione_audio_attiva = False
        if hasattr(self, 'timer_riproduzione_audio') and self.timer_riproduzione_audio is not None:
            self.timer_riproduzione_audio.stop()
        self._aggiorna_stato_pulsanti_audio()

    # ------------------------------------------------------------------
    # SALVATAGGIO REGISTRAZIONI (AUDIO, SEQUENZA, ENTRAMBI)
    # ------------------------------------------------------------------
    def salva_solo_audio(self, formato_desiderato=None):
        """Esporta la traccia audio registrata nel formato selezionato dall'utente (MP3, MP4, WAV, OGG, FLAC)."""
        if not getattr(self, 'traccia_audio_registrata', None) and not getattr(self, 'eventi_audio_registrati', None):
            QMessageBox.warning(self, tr("popup_nessun_audio_titolo"), tr("popup_nessun_audio_msg"))
            return

        eventi = self.traccia_audio_registrata if self.traccia_audio_registrata else self.eventi_audio_registrati
        durata = getattr(self, 'durata_traccia_registrata', 5.0)

        # Mappatura filtri e formati supportati
        filtri_dict = {
            ".mp3": "File Audio MP3 (*.mp3)",
            ".mp4": "File Multimediale MP4 (*.mp4)",
            ".wav": "File Audio WAV (*.wav)",
            ".m4a": "File Audio M4A (*.m4a)",
            ".ogg": "File Audio OGG (*.ogg)",
            ".flac": "File Audio Lossless FLAC (*.flac)"
        }

        lista_filtri = [
            "File Audio MP3 (*.mp3)",
            "File Multimediale MP4 (*.mp4)",
            "File Audio WAV (*.wav)",
            "File Audio M4A (*.m4a)",
            "File Audio OGG (*.ogg)",
            "File Audio Lossless FLAC (*.flac)",
            "Tutti i file (*.*)"
        ]
        stringa_filtri = ";;".join(lista_filtri)

        ext_default = formato_desiderato.lower() if (formato_desiderato and formato_desiderato.startswith(".")) else ".mp3"
        filtro_iniziale = filtri_dict.get(ext_default, lista_filtri[0])

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        nome_default = f"campane_audio_{timestamp}{ext_default}"

        cartella_default = ottieni_cartella_registrazioni()
        percorso, filtro_selezionato = QFileDialog.getSaveFileName(
            self,
            tr("dialog_salva_audio_titolo"),
            os.path.join(cartella_default, nome_default),
            stringa_filtri,
            filtro_iniziale
        )
        if not percorso:
            return

        # Ricava o applica l'estensione scelta
        est_inserita = os.path.splitext(percorso)[1].lower()
        if not est_inserita:
            if "(*.mp3)" in filtro_selezionato:
                percorso += ".mp3"
            elif "(*.mp4)" in filtro_selezionato:
                percorso += ".mp4"
            elif "(*.wav)" in filtro_selezionato:
                percorso += ".wav"
            elif "(*.m4a)" in filtro_selezionato:
                percorso += ".m4a"
            elif "(*.ogg)" in filtro_selezionato:
                percorso += ".ogg"
            elif "(*.flac)" in filtro_selezionato:
                percorso += ".flac"
            else:
                percorso += ext_default

        try:
            esporta_traccia_audio(
                percorso,
                eventi,
                durata,
                config_campane=config.CAMPANE_CONFIG,
                default_freqs=NOTE_FREQUENZE_DEFAULT
            )
            self.registrazione_non_salvata = False
            formato_txt = os.path.splitext(percorso)[1].upper().replace(".", "")
            QMessageBox.information(
                self,
                tr("popup_audio_salvato_titolo"),
                tr(
                    "popup_audio_salvato_msg",
                    fmt=formato_txt,
                    file=os.path.basename(percorso),
                    path=percorso,
                    durata=f"{durata:.1f}",
                    rintocchi=len(eventi)
                )
            )
        except Exception as e:
            QMessageBox.critical(self, tr("popup_errore_salvataggio_titolo"), tr("popup_errore_salvataggio_audio_msg", err=e))

    def salva_solo_sequenza(self):
        """Esporta la sequenza di segnali e comandi per muovere le campane (.ebells / .json)."""
        has_comandi = bool(getattr(self, 'traccia_sequenza_registrata', None))
        has_audio = bool(getattr(self, 'traccia_audio_registrata', None))
        if not has_comandi and not has_audio:
            QMessageBox.warning(self, tr("popup_nessuna_sequenza_titolo"), tr("popup_nessuna_sequenza_msg"))
            return

        comandi = getattr(self, 'traccia_sequenza_registrata', [])
        audio = getattr(self, 'traccia_audio_registrata', [])
        durata = getattr(self, 'durata_traccia_registrata', 5.0)

        nome_default = f"sequenza_campane_{datetime.now().strftime('%Y%m%d_%H%M%S')}.ebells"
        cartella_default = ottieni_cartella_registrazioni()
        percorso, _ = QFileDialog.getSaveFileName(
            self,
            tr("dialog_salva_sequenza_titolo"),
            os.path.join(cartella_default, nome_default),
            "File Sequenza EBells (*.ebells);;File JSON (*.json);;Tutti i file (*.*)"
        )
        if not percorso:
            return

        try:
            esporta_file_sequenza(
                percorso,
                durata,
                eventi_comandi=comandi,
                eventi_audio=audio,
                num_campane=len(config.CAMPANE_CONFIG),
                meta_extra={
                    "nomi_campane": [c.get("nome", f"Campana {i+1}") for i, c in enumerate(config.CAMPANE_CONFIG)],
                    "frequenze_hz": [c.get("freq_hz", 0) for c in config.CAMPANE_CONFIG]
                }
            )
            self.registrazione_non_salvata = False
            QMessageBox.information(
                self,
                tr("popup_sequenza_salvata_titolo"),
                tr(
                    "popup_sequenza_salvata_msg",
                    file=os.path.basename(percorso),
                    path=percorso,
                    durata=f"{durata:.1f}",
                    comandi=len(comandi),
                    rintocchi=len(audio)
                )
            )
        except Exception as e:
            QMessageBox.critical(self, tr("popup_errore_salvataggio_titolo"), tr("popup_errore_salvataggio_seq_msg", err=e))

    def salva_entrambi(self):
        """Esporta sia la traccia audio (nel formato scelto: MP3, MP4, WAV, ecc.) sia il file sequenza comandi (.ebells)."""
        has_comandi = bool(getattr(self, 'traccia_sequenza_registrata', None))
        has_audio = bool(getattr(self, 'traccia_audio_registrata', None))
        if not has_comandi and not has_audio:
            QMessageBox.warning(self, tr("popup_nessun_dato_titolo"), tr("popup_nessun_dato_msg"))
            return

        comandi = getattr(self, 'traccia_sequenza_registrata', [])
        audio = getattr(self, 'traccia_audio_registrata', [])
        durata = getattr(self, 'durata_traccia_registrata', 5.0)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        nome_base = f"campanile_registrazione_{timestamp}"

        filtri_entrambi = (
            "Registrazione Completa con Audio MP3 (*.mp3);;"
            "Registrazione Completa con Audio MP4 (*.mp4);;"
            "Registrazione Completa con Audio WAV (*.wav);;"
            "Registrazione Completa con Audio OGG (*.ogg);;"
            "Registrazione Completa con Audio FLAC (*.flac);;"
            "Tutti i file (*.*)"
        )

        cartella_default = ottieni_cartella_registrazioni()
        percorso_scelto, filtro_sel = QFileDialog.getSaveFileName(
            self,
            tr("dialog_salva_entrambi_titolo"),
            os.path.join(cartella_default, nome_base + ".mp3"),
            filtri_entrambi,
            "Registrazione Completa con Audio MP3 (*.mp3)"
        )
        if not percorso_scelto:
            return

        # Ricava radice ed estensione audio
        radice, est = os.path.splitext(percorso_scelto)
        est_audio = est.lower()
        if not est_audio or est_audio not in [".mp3", ".mp4", ".wav", ".ogg", ".flac", ".m4a"]:
            if "(*.mp3)" in filtro_sel:
                est_audio = ".mp3"
            elif "(*.mp4)" in filtro_sel:
                est_audio = ".mp4"
            elif "(*.wav)" in filtro_sel:
                est_audio = ".wav"
            elif "(*.ogg)" in filtro_sel:
                est_audio = ".ogg"
            elif "(*.flac)" in filtro_sel:
                est_audio = ".flac"
            else:
                est_audio = ".mp3"

        percorso_audio = radice + est_audio
        percorso_seq = radice + ".ebells"

        errori = []
        try:
            esporta_traccia_audio(
                percorso_audio,
                audio,
                durata,
                config_campane=config.CAMPANE_CONFIG,
                default_freqs=NOTE_FREQUENZE_DEFAULT
            )
        except Exception as e:
            errori.append(f"Audio: {e}")

        try:
            esporta_file_sequenza(
                percorso_seq,
                durata,
                eventi_comandi=comandi,
                eventi_audio=audio,
                num_campane=len(config.CAMPANE_CONFIG),
                meta_extra={
                    "nomi_campane": [c.get("nome", f"Campana {i+1}") for i, c in enumerate(config.CAMPANE_CONFIG)],
                    "frequenze_hz": [c.get("freq_hz", 0) for c in config.CAMPANE_CONFIG]
                }
            )
        except Exception as e:
            errori.append(f"Sequenza: {e}")

        if errori:
            QMessageBox.warning(
                self,
                tr("popup_salvataggio_parziale_titolo"),
                tr("popup_salvataggio_parziale_msg", errori="\n".join(errori))
            )
        else:
            self.registrazione_non_salvata = False
            QMessageBox.information(
                self,
                tr("popup_entrambi_salvati_titolo"),
                tr(
                    "popup_entrambi_salvati_msg",
                    fmt=est_audio.upper(),
                    audio_file=os.path.basename(percorso_audio),
                    seq_file=os.path.basename(percorso_seq),
                    cartella=os.path.dirname(percorso_audio),
                    durata=f"{durata:.1f}",
                    rintocchi=len(audio),
                    comandi=len(comandi)
                )
            )


    def arresta_e_sgancia_tutte_campane(self):
        """Arresta immediatamente tutte le campane e azzera il moto a riposo."""
        if self.is_offline:
            stati_azzerati = {}
            for ic, campana in self.campane_simulate.items():
                campana.fase_operativa = SPINTA
                campana.stato = RIPOSO
                campana.A = campana.cfg.get("aIniziale", 0.0)
                campana.fase_angolare = 0.0
                campana.theta = 0.0
                campana.theta_prec = 0.0
                campana.vel_theta = 0.0
                campana.step_attuale = 0.0
                campana.step_target = 0
                campana.theta_reale = 0.0
                campana.lato_bicchiere = 1
                campana.concerto_passato_zero = False
                campana.gia_destro = False
                campana.gia_sinistro = False
                campana.suona_tocco = False
                stati_azzerati[ic] = {
                    'theta': 0.0,
                    'theta_reale': 0.0,
                    'ampiezza': 0.0,
                    'stato': RIPOSO
                }
            self.aggiorna_stato_generale(stati_azzerati, 1 if self.stato_sgancio_simulato else 0)
        else:
            if self.serial_thread:
                # Arresto graduale e controllato di tutte le campane verso riposo, senza disabilitare i driver
                self.serial_thread.send_raw_command("CMD:ALL,P4")

    def _aggiorna_stato_pulsanti_audio(self):
        """Aggiorna testo, stili grafici e stato attivo/disattivo/sbiadito dei pulsanti."""
        if hasattr(self, 'tabs_principali') and self.tabs_principali.currentIndex() != 0:
            self._disattiva_pulsanti_campanile_per_scheda_esterna()
            return

        if not hasattr(self, 'btn_registra') or not hasattr(self, 'btn_stop_audio') or not hasattr(self, 'btn_play_audio'):
            return

        tema_attuale = config.TEMA_ATTUALE
        is_rec = getattr(self, 'is_registrazione_audio_attiva', False)
        is_pausa = getattr(self, 'is_registrazione_in_pausa', False)
        is_play = getattr(self, 'is_riproduzione_audio_attiva', False)
        has_reg = bool(getattr(self, 'traccia_audio_registrata', None) or getattr(self, 'traccia_sequenza_registrata', None))

        # 1. Pulsante Registra
        if is_rec:
            if is_pausa:
                self.btn_registra.setText(tr("btn_registra_in_pausa"))
            else:
                self.btn_registra.setText(tr("btn_registra_registrando"))
            if tema_attuale == "scuro":
                self.btn_registra.setStyleSheet("""
                    QPushButton {
                        background-color: #260505;
                        color: #fca5a5;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1.5px solid #ef4444;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #450a0a;
                        border-color: #f87171;
                    }
                """)
            elif tema_attuale == "notte":
                self.btn_registra.setStyleSheet("""
                    QPushButton {
                        background-color: #450a0a;
                        color: #fca5a5;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1.5px solid #ef4444;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #7f1d1d;
                        border-color: #f87171;
                    }
                """)
            else:
                self.btn_registra.setStyleSheet("""
                    QPushButton {
                        background-color: #fee2e2;
                        color: #b91c1c;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1.5px solid #ef4444;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #fecaca;
                        border-color: #dc2626;
                    }
                """)
        else:
            self.btn_registra.setText(tr("btn_top_registra"))
            if tema_attuale == "scuro":
                self.btn_registra.setStyleSheet("""
                    QPushButton {
                        background-color: #141414;
                        color: #ffffff;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #333333;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #262626;
                        border-color: #555555;
                    }
                """)
            elif tema_attuale == "notte":
                self.btn_registra.setStyleSheet("""
                    QPushButton {
                        background-color: #1e293b;
                        color: #f8fafc;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #475569;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #334155;
                        border-color: #64748b;
                    }
                """)
            else:
                self.btn_registra.setStyleSheet("""
                    QPushButton {
                        background-color: #f1f5f9;
                        color: #334155;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #cbd5e1;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #e2e8f0;
                        border-color: #94a3b8;
                    }
                """)

        # 2. Pulsante Pausa / Riprendi registrazione
        if hasattr(self, 'btn_pausa_audio'):
            if is_rec:
                self.btn_pausa_audio.setEnabled(True)
                if is_pausa:
                    self.btn_pausa_audio.setText(tr("btn_pausa_riprendi"))
                    self.btn_pausa_audio.setToolTip(tr("tooltip_pausa_riprendi"))
                    if tema_attuale == "scuro":
                        self.btn_pausa_audio.setStyleSheet("""
                            QPushButton {
                                background-color: #78350f;
                                color: #ffffff;
                                font-weight: bold;
                                font-size: 8.5pt;
                                border: 1.5px solid #b45309;
                                border-radius: 4px;
                                padding: 2px 10px;
                            }
                            QPushButton:hover {
                                background-color: #92400e;
                            }
                        """)
                    elif tema_attuale == "notte":
                        self.btn_pausa_audio.setStyleSheet("""
                            QPushButton {
                                background-color: #b45309;
                                color: #ffffff;
                                font-weight: bold;
                                font-size: 8.5pt;
                                border: 1.5px solid #d97706;
                                border-radius: 4px;
                                padding: 2px 10px;
                            }
                            QPushButton:hover {
                                background-color: #d97706;
                            }
                        """)
                    else:
                        self.btn_pausa_audio.setStyleSheet("""
                            QPushButton {
                                background-color: #f59e0b;
                                color: #ffffff;
                                font-weight: bold;
                                font-size: 8.5pt;
                                border: 1.5px solid #d97706;
                                border-radius: 4px;
                                padding: 2px 10px;
                            }
                            QPushButton:hover {
                                background-color: #d97706;
                            }
                        """)
                else:
                    self.btn_pausa_audio.setText(tr("btn_pausa_pausa"))
                    self.btn_pausa_audio.setToolTip(tr("tooltip_pausa_pausa"))
                    if tema_attuale == "scuro":
                        self.btn_pausa_audio.setStyleSheet("""
                            QPushButton {
                                background-color: #141414;
                                color: #ffffff;
                                font-weight: bold;
                                font-size: 8.5pt;
                                border: 1px solid #333333;
                                border-radius: 4px;
                                padding: 2px 10px;
                            }
                            QPushButton:hover {
                                background-color: #262626;
                                border-color: #f59e0b;
                                color: #fbbf24;
                            }
                        """)
                    elif tema_attuale == "notte":
                        self.btn_pausa_audio.setStyleSheet("""
                            QPushButton {
                                background-color: #1e293b;
                                color: #f8fafc;
                                font-weight: bold;
                                font-size: 8.5pt;
                                border: 1px solid #475569;
                                border-radius: 4px;
                                padding: 2px 10px;
                            }
                            QPushButton:hover {
                                background-color: #334155;
                                border-color: #f59e0b;
                                color: #fbbf24;
                            }
                        """)
                    else:
                        self.btn_pausa_audio.setStyleSheet("""
                            QPushButton {
                                background-color: #f1f5f9;
                                color: #334155;
                                font-weight: bold;
                                font-size: 8.5pt;
                                border: 1px solid #cbd5e1;
                                border-radius: 4px;
                                padding: 2px 10px;
                            }
                            QPushButton:hover {
                                background-color: #fef3c7;
                                border-color: #f59e0b;
                                color: #b45309;
                            }
                        """)
            else:
                self.btn_pausa_audio.setEnabled(False)
                self.btn_pausa_audio.setText(tr("btn_top_pausa"))
                self.btn_pausa_audio.setToolTip(tr("tooltip_pausa"))
                if tema_attuale == "scuro":
                    self.btn_pausa_audio.setStyleSheet("""
                        QPushButton {
                            background-color: #141414;
                            color: #555555;
                            font-weight: bold;
                            font-size: 8.5pt;
                            border: 1px solid #262626;
                            border-radius: 4px;
                            padding: 2px 10px;
                        }
                    """)
                elif tema_attuale == "notte":
                    self.btn_pausa_audio.setStyleSheet("""
                        QPushButton {
                            background-color: #1e293b;
                            color: #64748b;
                            font-weight: bold;
                            font-size: 8.5pt;
                            border: 1px solid #334155;
                            border-radius: 4px;
                            padding: 2px 10px;
                        }
                    """)
                else:
                    self.btn_pausa_audio.setStyleSheet("""
                        QPushButton {
                            background-color: #f8fafc;
                            color: #94a3b8;
                            font-weight: bold;
                            font-size: 8.5pt;
                            border: 1px solid #e2e8f0;
                            border-radius: 4px;
                            padding: 2px 10px;
                        }
                    """)

        # 3. Pulsante Stop (quadratino rosso)
        if tema_attuale == "scuro":
            self.btn_stop_audio.setStyleSheet("""
                QPushButton {
                    background-color: #141414;
                    color: #ef4444;
                    font-weight: bold;
                    font-size: 11pt;
                    border: 1px solid #333333;
                    border-radius: 4px;
                    padding: 0px;
                }
                QPushButton:hover {
                    background-color: #262626;
                    border-color: #ef4444;
                    color: #f87171;
                }
            """)
        elif tema_attuale == "notte":
            self.btn_stop_audio.setStyleSheet("""
                QPushButton {
                    background-color: #1e293b;
                    color: #ef4444;
                    font-weight: bold;
                    font-size: 11pt;
                    border: 1px solid #475569;
                    border-radius: 4px;
                    padding: 0px;
                }
                QPushButton:hover {
                    background-color: #334155;
                    border-color: #ef4444;
                    color: #f87171;
                }
            """)
        else:
            self.btn_stop_audio.setStyleSheet("""
                QPushButton {
                    background-color: #f1f5f9;
                    color: #dc2626;
                    font-weight: bold;
                    font-size: 11pt;
                    border: 1px solid #cbd5e1;
                    border-radius: 4px;
                    padding: 0px;
                }
                QPushButton:hover {
                    background-color: #fee2e2;
                    border-color: #ef4444;
                    color: #b91c1c;
                }
            """)

        # 3. Pulsante Play (freccia verde con etichetta Play)
        if is_play:
            self.btn_play_audio.setText(tr("btn_play_in_riproduzione"))
            if tema_attuale in ("scuro", "notte"):
                self.btn_play_audio.setStyleSheet("""
                    QPushButton {
                        background-color: #052e16;
                        color: #86efac;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1.5px solid #22c55e;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #14532d;
                    }
                """)
            else:
                self.btn_play_audio.setStyleSheet("""
                    QPushButton {
                        background-color: #dcfce7;
                        color: #15803d;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1.5px solid #22c55e;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #bbf7d0;
                    }
                """)
        else:
            self.btn_play_audio.setText(tr("btn_top_play"))
            if tema_attuale == "scuro":
                self.btn_play_audio.setStyleSheet("""
                    QPushButton {
                        background-color: #141414;
                        color: #4ade80;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #333333;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #262626;
                        border-color: #22c55e;
                        color: #86efac;
                    }
                """)
            elif tema_attuale == "notte":
                self.btn_play_audio.setStyleSheet("""
                    QPushButton {
                        background-color: #1e293b;
                        color: #4ade80;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #475569;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #334155;
                        border-color: #22c55e;
                        color: #86efac;
                    }
                """)
            else:
                self.btn_play_audio.setStyleSheet("""
                    QPushButton {
                        background-color: #f1f5f9;
                        color: #16a34a;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #cbd5e1;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #dcfce7;
                        border-color: #22c55e;
                        color: #15803d;
                    }
                """)

        # 4. Pulsante Salva (inattivo e sbiadito se nessuna registrazione; attivo e nitido se presente)
        if hasattr(self, 'btn_salva'):
            salva_abilitato = (has_reg and not is_rec)
            self.btn_salva.setEnabled(salva_abilitato)

            if not salva_abilitato:
                # Aspetto inattivo e sbiadito
                if tema_attuale == "scuro":
                    self.btn_salva.setStyleSheet("""
                        QPushButton {
                            background-color: #000000;
                            color: #555555;
                            font-weight: bold;
                            font-size: 8.5pt;
                            border: 1px solid #262626;
                            border-radius: 4px;
                            padding: 2px 10px;
                        }
                    """)
                elif tema_attuale == "notte":
                    self.btn_salva.setStyleSheet("""
                        QPushButton {
                            background-color: #0f172a;
                            color: #475569;
                            font-weight: bold;
                            font-size: 8.5pt;
                            border: 1px solid #334155;
                            border-radius: 4px;
                            padding: 2px 10px;
                        }
                    """)
                else:
                    self.btn_salva.setStyleSheet("""
                        QPushButton {
                            background-color: #f8fafc;
                            color: #94a3b8;
                            font-weight: bold;
                            font-size: 8.5pt;
                            border: 1px solid #e2e8f0;
                            border-radius: 4px;
                            padding: 2px 10px;
                        }
                    """)
            else:
                # Aspetto attivo e nitido
                if tema_attuale == "scuro":
                    self.btn_salva.setStyleSheet("""
                        QPushButton {
                            background-color: #141414;
                            color: #ffffff;
                            font-weight: bold;
                            font-size: 8.5pt;
                            border: 1px solid #333333;
                            border-radius: 4px;
                            padding: 2px 10px;
                        }
                        QPushButton:hover {
                            background-color: #262626;
                            border-color: #555555;
                        }
                    """)
                elif tema_attuale == "notte":
                    self.btn_salva.setStyleSheet("""
                        QPushButton {
                            background-color: #1e293b;
                            color: #f8fafc;
                            font-weight: bold;
                            font-size: 8.5pt;
                            border: 1px solid #475569;
                            border-radius: 4px;
                            padding: 2px 10px;
                        }
                        QPushButton:hover {
                            background-color: #334155;
                            border-color: #64748b;
                        }
                    """)
                else:
                    self.btn_salva.setStyleSheet("""
                        QPushButton {
                            background-color: #f1f5f9;
                            color: #0f172a;
                            font-weight: bold;
                            font-size: 8.5pt;
                            border: 1px solid #cbd5e1;
                            border-radius: 4px;
                            padding: 2px 10px;
                        }
                        QPushButton:hover {
                            background-color: #e2e8f0;
                            border-color: #94a3b8;
                        }
                    """)

        # 5. Pulsante Audio / Muto (Nota musicale posizionata tra Play e Salva)
        if hasattr(self, 'btn_muto'):
            self.btn_muto.setEnabled(True)
            is_muto = getattr(self, 'audio_muto', False)
            if is_muto:
                self.btn_muto.setText("🎵 ✕")
                self.btn_muto.setToolTip(tr("tooltip_muto_attivo"))
                if tema_attuale == "scuro":
                    self.btn_muto.setStyleSheet("""
                        QPushButton {
                            background-color: #260505;
                            color: #f87171;
                            font-weight: bold;
                            font-size: 9pt;
                            border: 1.5px solid #ef4444;
                            border-radius: 4px;
                            padding: 0px 4px;
                        }
                        QPushButton:hover {
                            background-color: #450a0a;
                            border-color: #fca5a5;
                            color: #ffffff;
                        }
                    """)
                elif tema_attuale == "notte":
                    self.btn_muto.setStyleSheet("""
                        QPushButton {
                            background-color: #450a0a;
                            color: #f87171;
                            font-weight: bold;
                            font-size: 9pt;
                            border: 1.5px solid #ef4444;
                            border-radius: 4px;
                            padding: 0px 4px;
                        }
                        QPushButton:hover {
                            background-color: #7f1d1d;
                            border-color: #fca5a5;
                            color: #ffffff;
                        }
                    """)
                else:
                    self.btn_muto.setStyleSheet("""
                        QPushButton {
                            background-color: #fee2e2;
                            color: #dc2626;
                            font-weight: bold;
                            font-size: 9pt;
                            border: 1.5px solid #ef4444;
                            border-radius: 4px;
                            padding: 0px 4px;
                        }
                        QPushButton:hover {
                            background-color: #fecaca;
                            border-color: #b91c1c;
                        }
                    """)
            else:
                self.btn_muto.setText("🎵")
                self.btn_muto.setToolTip(tr("tooltip_muto"))
                if tema_attuale == "scuro":
                    self.btn_muto.setStyleSheet("""
                        QPushButton {
                            background-color: #141414;
                            color: #ffffff;
                            font-weight: bold;
                            font-size: 10.5pt;
                            border: 1px solid #333333;
                            border-radius: 4px;
                            padding: 0px 4px;
                        }
                        QPushButton:hover {
                            background-color: #262626;
                            border-color: #666666;
                            color: #ffffff;
                        }
                    """)
                elif tema_attuale == "notte":
                    self.btn_muto.setStyleSheet("""
                        QPushButton {
                            background-color: #1e293b;
                            color: #38bdf8;
                            font-weight: bold;
                            font-size: 10.5pt;
                            border: 1px solid #475569;
                            border-radius: 4px;
                            padding: 0px 4px;
                        }
                        QPushButton:hover {
                            background-color: #334155;
                            border-color: #38bdf8;
                            color: #7dd3fc;
                        }
                    """)
                else:
                    self.btn_muto.setStyleSheet("""
                        QPushButton {
                            background-color: #f1f5f9;
                            color: #0284c7;
                            font-weight: bold;
                            font-size: 10.5pt;
                            border: 1px solid #cbd5e1;
                            border-radius: 4px;
                            padding: 0px 4px;
                        }
                        QPushButton:hover {
                            background-color: #e0f2fe;
                            border-color: #0284c7;
                        }
                    """)

    def connetti_seriale(self, port):
        """Tenta di aprire la connessione seriale con Arduino sulla porta indicata."""
        for tentativo in range(3):
            try:
                self.serial_thread = SerialThread(port)
                self.serial_thread.data_received.connect(self.aggiorna_stato_generale)
                self.serial_thread.num_campanes_received.connect(self.crea_campane_dinamicamente)
                self.serial_thread.connection_lost.connect(self.attiva_modalita_offline)
                self.serial_thread.tocco_received.connect(self._on_tocco_seriale)
                self.serial_thread.pulsante_received.connect(self._on_pulsante_seriale)
                self.serial_thread.oled_received.connect(self.pannello_oled.aggiorna_da_seriale)
                self.serial_thread.start()
                if hasattr(self, 'pannello_oled'):
                    self.pannello_oled.imposta_modalita_online(True)
                self.setWindowTitle(f"EBells26 - Connesso ({port})")
                self.is_offline = False
                if hasattr(self, 'timer_fisica') and self.timer_fisica and self.timer_fisica.isActive():
                    self.timer_fisica.stop()
                self.campane_simulate.clear()
                # Sincronizza la mappatura dei pin e i parametri salvati nella EEPROM della scheda dopo il boot seriale
                QTimer.singleShot(1500, self.sincronizza_configurazione_hardware)
                return True
            except Exception:
                time.sleep(0.5)
        return False

    def sincronizza_configurazione_hardware(self):
        """Invia ad Arduino la configurazione dei pin e dei parametri correnti per salvarli nella EEPROM."""
        if hasattr(self, 'serial_thread') and self.serial_thread and self.serial_thread.isRunning():
            lista_pins = []
            for cfg in config.CAMPANE_CONFIG:
                p = cfg.get("pins")
                if p:
                    lista_pins.append(p)
            if lista_pins:
                self.serial_thread.invia_configurazione_pin(lista_pins)
            oled_pins = getattr(config, "OLED_BTN_PINS", None)
            if oled_pins:
                self.serial_thread.invia_configurazione_oled_pin(oled_pins)
            self.serial_thread.richiedi_stato_oled()

            tutti_params = [config.calcola_parametri_campana(c) for c in config.CAMPANE_CONFIG]
            if tutti_params:
                self.serial_thread.invia_parametri_campane(tutti_params)

    def sincronizza_pin_hardware(self):
        self.sincronizza_configurazione_hardware()

    def _on_oled_softkey(self, btn_idx):
        """Inoltra la pressione di un softkey OLED virtuale ad Arduino se connesso."""
        if hasattr(self, 'serial_thread') and self.serial_thread and self.serial_thread.isRunning():
            self.serial_thread.invia_pulsante_oled(btn_idx)

    def attiva_modalita_offline(self):
        """Attiva la modalità offline con fisica simulata (metronomo interno a 50Hz)."""
        print("Nessun hardware rilevato (o disconnesso). Avvio motore fisico simulato (Offline).")
        self.setWindowTitle("EBells26 - SIMULAZIONE OFFLINE")
        self.is_offline = True
        if hasattr(self, 'pannello_oled'):
            self.pannello_oled.imposta_modalita_online(False)
        if not self.campane_widgets:
            self.crea_campane_dinamicamente(len(config.CAMPANE_CONFIG))
        if self.timer_fisica is None:
            self.timer_fisica = QTimer(self)
            self.timer_fisica.timeout.connect(self.tick_fisica_simulata)
        if not self.timer_fisica.isActive():
            self.timer_fisica.start(20)

    def apri_gestione_sd(self):
        """Apre il gestore file SD (.ebc) in modalita' online o offline."""
        from ui.dialogs.sd_manager_dialog import SdManagerDialog
        dlg = SdManagerDialog(
            self,
            serial_thread=getattr(self, "serial_thread", None),
            is_online=not getattr(self, "is_offline", True),
        )
        dlg.offline_play_requested.connect(self._riproduci_ebc_offline)
        dlg.offline_stop_requested.connect(self._ferma_ebc_offline)
        dlg.exec()

    def _ferma_ebc_offline(self):
        for t in getattr(self, "_sd_play_timers", []):
            t.stop()
        self._sd_play_timers = []
        for i in range(len(getattr(self, "campane_simulate", {}))):
            self.dispatch_comando(i, "P4")

    def _riproduci_ebc_offline(self, _name, ebc_text):
        from core.sd_manager import ebc_to_ebells
        self._ferma_ebc_offline()
        data = ebc_to_ebells(ebc_text, num_campane=len(getattr(self, "campane_simulate", {})) or 6)
        self._sd_play_timers = []
        for ev in data.get("eventi_comandi", []):
            delay_ms = max(0, int(round(float(ev["tempo"]) * 1000.0)))
            ig = int(ev["campana"])
            cmd = str(ev["comando"])
            t = QTimer(self)
            t.setSingleShot(True)
            t.timeout.connect(lambda b=ig, c=cmd: self.dispatch_comando(b, c))
            t.start(delay_ms)
            self._sd_play_timers.append(t)

    def avvia_caricamento_codice(self, tipo_scheda="MEGA"):
        """Avvia la procedura di compilazione e caricamento del firmware per la scheda specificata."""
        if hasattr(self, 'upload_thread') and self.upload_thread is not None and self.upload_thread.isRunning():
            QMessageBox.warning(self, tr("popup_op_in_corso_titolo"), tr("popup_upload_in_corso_msg"))
            return

        is_compatibile, titolo_err, msg_err = verifica_compatibilita_scheda(tipo_scheda, config.CAMPANE_CONFIG)
        if not is_compatibile:
            QMessageBox.critical(self, titolo_err, msg_err)
            return

        trovata, porta_scheda, tutte_porte, msg_non_trovata = rileva_scheda_selezionata(tipo_scheda)
        if not trovata:
            QMessageBox.critical(
                self,
                tr("popup_scheda_non_trovata_titolo", scheda=tipo_scheda),
                tr("popup_scheda_non_trovata_msg", scheda=tipo_scheda, motivo=msg_non_trovata)
            )
            return

        pio_exe = trova_eseguibile_pio()
        avrdude_exe, avrdude_conf = trova_strumento_avrdude()
        firmware_hex = trova_firmware_hex(tipo_scheda)

        project_dir = BASE_DIR
        has_platformio_ini = os.path.isfile(os.path.join(project_dir, "platformio.ini"))

        # Determina la modalità di upload:
        # Se siamo nell'eseguibile compilato (frozen .exe) o se PlatformIO non è presente,
        # utilizziamo il motore autonomo avrdude senza mostrare errori o richieste manuali.
        usa_avrdude = False
        if getattr(sys, 'frozen', False) or not pio_exe or not has_platformio_ini:
            if avrdude_exe and firmware_hex:
                usa_avrdude = True
            elif not pio_exe:
                risp = QMessageBox.question(
                    self,
                    tr("popup_pio_non_trovato_titolo"),
                    tr("popup_pio_non_trovato_msg"),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if risp == QMessageBox.StandardButton.Yes:
                    file_scelto, _ = QFileDialog.getOpenFileName(
                        self,
                        tr("dialog_seleziona_pio_titolo"),
                        os.path.expanduser("~"),
                        "Eseguibile (*pio*.exe *avrdude*.exe);;Tutti i file (*.*)"
                    )
                    if file_scelto and os.path.isfile(file_scelto):
                        if "avrdude" in os.path.basename(file_scelto).lower():
                            avrdude_exe = file_scelto
                            usa_avrdude = True
                        else:
                            salva_percorso_pio(file_scelto)
                            pio_exe = file_scelto
                    else:
                        return
                else:
                    return

        era_connesso = False
        if hasattr(self, 'serial_thread') and self.serial_thread is not None and self.serial_thread.isRunning():
            print("Chiusura porta seriale per consentire il flashing del microcontrollore...")
            self.serial_thread.stop()
            self.serial_thread = None
            era_connesso = True

        mappa_env = {
            "MEGA": "ebells26_mega",
            "UNO": "ebells26",
            "DUE": "ebells26_due"
        }
        pio_env = mappa_env.get(tipo_scheda, "ebells26_mega")

        self.upload_thread = UploadThread(
            pio_path=pio_exe,
            project_dir=project_dir,
            pio_env=pio_env,
            upload_port=porta_scheda,
            tipo_scheda=tipo_scheda,
            usa_avrdude=usa_avrdude,
            avrdude_exe=avrdude_exe,
            avrdude_conf=avrdude_conf,
            firmware_hex=firmware_hex
        )
        self.dialog_upload = DialogCaricamento(self, tipo_scheda=tipo_scheda)
        self.dialog_upload.annulla_callback = self.annulla_caricamento

        self.upload_thread.log_output.connect(self.dialog_upload.append_log)
        self.upload_thread.upload_finished.connect(
            lambda ok, msg: self.gestisci_fine_upload(ok, msg, era_connesso)
        )

        self.upload_thread.start()
        self.dialog_upload.show()

    def annulla_caricamento(self):
        """Richiede l'interruzione del processo di upload attivo."""
        if hasattr(self, 'upload_thread') and self.upload_thread is not None:
            self.upload_thread.annulla()

    def gestisci_fine_upload(self, ok, msg, era_connesso):
        """Gestisce il termine dell'upload e programma la riconnessione alla scheda."""
        self.dialog_upload.set_finito(ok, msg)
        if ok:
            self.dialog_upload.append_log("\n>>> Firmware caricato con successo! Inizializzazione della scheda in corso...\n")
            QTimer.singleShot(1500, self.tenta_riconnessione_dopo_upload)
        else:
            self.dialog_upload.append_log(f"\n>>> {msg}\n")
            if era_connesso:
                self.dialog_upload.append_log(">>> Tentativo di ripristino connessione precedente...\n")
                QTimer.singleShot(500, self.tenta_riconnessione_dopo_upload)

    def tenta_riconnessione_dopo_upload(self, tentativi_rimasti=3):
        """Cerca la porta seriale della scheda dopo l'upload e stabilisce la comunicazione con tentativi multipli."""
        port = self.trova_arduino_port()
        if port and self.connetti_seriale(port):
            print(f"Scheda riconnessa con successo su {port}.")
            if hasattr(self, 'dialog_upload') and self.dialog_upload and self.dialog_upload.isVisible():
                self.dialog_upload.append_log(f">>> Connessione seriale stabilita con successo su {port}!\n")
        elif tentativi_rimasti > 1:
            if hasattr(self, 'dialog_upload') and self.dialog_upload and self.dialog_upload.isVisible():
                self.dialog_upload.append_log(">>> In attesa del riavvio completo della scheda...\n")
            QTimer.singleShot(1000, lambda: self.tenta_riconnessione_dopo_upload(tentativi_rimasti - 1))
        else:
            print("Scheda non rilevata dopo il caricamento. Rimanendo in offline.")
            if hasattr(self, 'dialog_upload') and self.dialog_upload and self.dialog_upload.isVisible():
                self.dialog_upload.append_log(">>> ATTENZIONE: Porta seriale Arduino non rilevata o occupata.\n>>> La GUI rimane in modalità offline (sarà possibile connetterla manualmente dal menu).\n")
            if not self.serial_thread or not self.serial_thread.isRunning():
                self.attiva_modalita_offline()

    def apri_pannello_controllo(self):
        """Apre la finestra pop-up del Pannello di Controllo per le campane."""
        if (not hasattr(self, 'dialog_pannello_controllo') or 
            self.dialog_pannello_controllo is None or 
            not self.dialog_pannello_controllo.isVisible() or
            len(self.dialog_pannello_controllo.widgets_parametri) != len(config.CAMPANE_CONFIG)):
            self.dialog_pannello_controllo = FinestraPannelloControllo(
                self,
                campane_simulate=self.campane_simulate,
                on_salva_callback=self.salva_e_applica_parametri
            )
            self.dialog_pannello_controllo.show()
        else:
            self.dialog_pannello_controllo.showNormal()
            self.dialog_pannello_controllo.raise_()
            self.dialog_pannello_controllo.activateWindow()

    def salva_e_applica_parametri(self, tutti_params):
        """Salva i parametri modificati dal pannello di controllo, aggiorna la simulazione, il JSON e include/campane.h."""
        for i, params in enumerate(tutti_params):
            if i < len(config.CAMPANE_CONFIG):
                applica_parametri_campana(config.CAMPANE_CONFIG[i], params)
                if i in self.campane_simulate:
                    campana = self.campane_simulate[i]
                    campana.cfg = config.CAMPANE_CONFIG[i]
                    campana.passi_per_rad = (campana.cfg["passiGiroMotore"] * campana.microstepping * campana.cfg["rapportoRiduzione"]) / (2.0 * PI)
                    campana.intervallo_min_step_us = max(campana.cfg["intervalloMinStepUs"] / campana.microstepping, 40.0)
                    campana.max_step_rate = min(1e6 / campana.intervallo_min_step_us, 20000.0)

        salva_file_parametri_json(tutti_params)
        aggiorna_file_campane_h(tutti_params)
        aggiorna_analisi_potenza_cablaggio(tutti_params)
        self._aggiorna_tutti_suoni_campane()

        for i, pw in self.campane_widgets.items():
            if i < len(config.CAMPANE_CONFIG):
                f_hz = config.CAMPANE_CONFIG[i].get("freq_hz")
                nome = config.CAMPANE_CONFIG[i].get("nome")
                pw.imposta_identita(nome, f_hz)

        sincronizzato = False
        if hasattr(self, 'serial_thread') and self.serial_thread and self.serial_thread.isRunning():
            sincronizzato = self.serial_thread.invia_parametri_campane(tutti_params)
        return sincronizzato

    def aggiorna_colori_tutte_campane(self, nuovi_colori):
        """Aggiorna i colori dei LED e pulsanti su tutti i riquadri delle campane visibili."""
        for pw in self.campane_widgets.values():
            pw.aggiorna_colori_led(nuovi_colori)

    def apri_dialog_aggiungi_campana(self):
        """Apre la finestra pop-up per aggiungere una nuova campana."""
        id_nuova = len(config.CAMPANE_CONFIG)
        if not hasattr(self, 'dialog_aggiungi_campana') or self.dialog_aggiungi_campana is None or not self.dialog_aggiungi_campana.isVisible():
            self.dialog_aggiungi_campana = DialogAggiungiCampana(
                self,
                id_nuova_campana=id_nuova,
                on_salva_callback=self.aggiungi_nuova_campana
            )
            self.dialog_aggiungi_campana.show()
        else:
            self.dialog_aggiungi_campana.showNormal()
            self.dialog_aggiungi_campana.raise_()
            self.dialog_aggiungi_campana.activateWindow()

    def aggiungi_nuova_campana(self, nuovi_params):
        """Registra la nuova campana in memoria, nei file JSON, C++ e Markdown."""
        nuova_cfg = crea_config_base_campana()
        applica_parametri_campana(nuova_cfg, nuovi_params)
        config.CAMPANE_CONFIG.append(nuova_cfg)

        tutti_params = [calcola_parametri_campana(cfg) for cfg in config.CAMPANE_CONFIG]
        tutti_params[-1] = nuovi_params

        salva_file_parametri_json(tutti_params)
        aggiorna_file_campane_h(tutti_params)

        nuovo_id = len(config.CAMPANE_CONFIG) - 1
        pins = nuovi_params.get("pins", ottieni_pin_proposti_campana(nuovo_id))
        aggiorna_file_cablaggio_md(nuovo_id, nuovi_params, pins)

        supera_singolo, tot_w, tot_a = aggiorna_analisi_potenza_cablaggio(tutti_params)

        if self.is_offline:
            self.campane_simulate[nuovo_id] = CampanaSimulata(nuovo_id)

        self.crea_campane_dinamicamente(len(config.CAMPANE_CONFIG), forza=True)

        mot_scelto = nuovi_params.get("motore", "NEMA 17")
        QMessageBox.information(
            self,
            tr("popup_campana_aggiunta_titolo"),
            tr(
                "popup_campana_aggiunta_msg",
                id=nuovo_id + 1,
                motore=mot_scelto,
                step=pins.get('step', '-'),
                dir=pins.get('dir', '-'),
                en=pins.get('en', '-'),
                p1=pins.get('p1', '-'),
                p2=pins.get('p2', '-'),
                p3=pins.get('p3', '-'),
                p4=pins.get('p4', '-'),
                tot_w=f"{tot_w:.0f}",
                tot_a=f"{tot_a:.2f}"
            )
        )

        if supera_singolo:
            eccedenza = tot_w - 240.0
            QMessageBox.warning(
                self,
                tr("popup_alimentatore_aggiuntivo_titolo"),
                tr(
                    "popup_alimentatore_aggiuntivo_msg",
                    id=nuovo_id + 1,
                    tot_w=f"{tot_w:.0f}",
                    tot_a=f"{tot_a:.2f}",
                    eccedenza=f"{eccedenza:.0f}"
                )
            )

    def rinomina_campana(self, id_campana, nuovo_nome):
        """Rinomina la campana con l'indice specificato e salva le modifiche in memoria e nei file."""
        if id_campana >= len(config.CAMPANE_CONFIG):
            return

        vecchio_nome = config.CAMPANE_CONFIG[id_campana].get("nome", f"Campana {id_campana + 1}")
        if vecchio_nome == nuovo_nome:
            return

        config.CAMPANE_CONFIG[id_campana]["nome"] = nuovo_nome
        if id_campana in self.campane_widgets:
            self.campane_widgets[id_campana].imposta_nome(nuovo_nome)

        tutti_params = [calcola_parametri_campana(cfg) for cfg in config.CAMPANE_CONFIG]
        salva_file_parametri_json(tutti_params)
        aggiorna_file_campane_h(tutti_params)
        aggiorna_nome_campana_in_cablaggio_md(id_campana, vecchio_nome, nuovo_nome)
        aggiorna_analisi_potenza_cablaggio(tutti_params)

        QMessageBox.information(
            self,
            tr("popup_campana_rinominata_titolo"),
            tr("popup_campana_rinominata_msg", id=id_campana + 1, nome=nuovo_nome)
        )

    def attiva_modalita_rimozione(self, attiva=True):
        """Attiva o disattiva la modalità visiva di rimozione campane."""
        self.frame_rimozione.setVisible(attiva)
        for w in self.campane_widgets.values():
            w.set_modalita_rimozione(attiva)
            w.on_selezione_rimozione_callback = self._on_campana_rimozione_selezionata
        self.aggiorna_stato_rimozione()

    def _on_campana_rimozione_selezionata(self, id_campana, selezionata):
        self.aggiorna_stato_rimozione()

    def aggiorna_stato_rimozione(self):
        selezionati = [i for i, w in self.campane_widgets.items() if w.is_selezionata_per_rimozione()]
        n = len(selezionati)
        if n == 0:
            self.lbl_rimozione_conteggio.setText(tr("rimozione_clicca_croce"))
            self.btn_salva_rimozione.setText(tr("rimozione_btn_salva"))
        elif n == 1:
            self.lbl_rimozione_conteggio.setText(tr("rimozione_1_selezionata"))
            self.btn_salva_rimozione.setText(tr("rimozione_btn_salva_n", n=1))
        else:
            self.lbl_rimozione_conteggio.setText(tr("rimozione_n_selezionate", n=n))
            self.btn_salva_rimozione.setText(tr("rimozione_btn_salva_n", n=n))

    def conferma_e_rimuovi_campane_selezionate(self):
        """Verifica la selezione e richiede conferma all'utente prima dell'eliminazione."""
        selezionati = [i for i, w in self.campane_widgets.items() if w.is_selezionata_per_rimozione()]
        if not selezionati:
            QMessageBox.information(
                self,
                tr("rimozione_nessuna_sel_titolo"),
                tr("rimozione_nessuna_sel_msg")
            )
            return

        if len(selezionati) >= len(config.CAMPANE_CONFIG):
            QMessageBox.warning(
                self,
                tr("rimozione_non_consentita_titolo"),
                tr("rimozione_non_consentita_msg")
            )
            return

        nomi_campane = [f"{tr('campana')} {i + 1}" for i in sorted(selezionati)]
        elenco = "\n".join([f"• {nome}" for nome in nomi_campane])

        risp = QMessageBox.question(
            self,
            tr("rimozione_conferma_titolo"),
            tr("rimozione_conferma_msg", elenco=elenco),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if risp != QMessageBox.StandardButton.Yes:
            return

        self.esegui_rimozione_campane(selezionati)

    def esegui_rimozione_campane(self, indici_da_rimuovere):
        """Rimuove le campane selezionate da memoria, JSON, include/campane.h e CABLAGGIO.md."""
        indici_ordinati = sorted(indici_da_rimuovere, reverse=True)
        nomi_campane = [f"{tr('campana')} {i + 1}" for i in sorted(indici_da_rimuovere)]

        for idx in indici_ordinati:
            if 0 <= idx < len(config.CAMPANE_CONFIG):
                del config.CAMPANE_CONFIG[idx]

        try:
            with open(PARAMETRI_JSON_FILE, "r", encoding="utf-8") as f:
                lista_params = json.load(f)
        except Exception:
            lista_params = [calcola_parametri_campana(cfg) for cfg in config.CAMPANE_CONFIG]

        if isinstance(lista_params, list):
            for idx in indici_ordinati:
                if 0 <= idx < len(lista_params):
                    del lista_params[idx]
        else:
            lista_params = [calcola_parametri_campana(cfg) for cfg in config.CAMPANE_CONFIG]

        salva_file_parametri_json(lista_params)
        aggiorna_file_campane_h(lista_params)
        rimuovi_campane_da_cablaggio_md(indici_da_rimuovere)
        supera_singolo, tot_w, tot_a = aggiorna_analisi_potenza_cablaggio(lista_params)

        if self.is_offline:
            self.campane_simulate = {i: CampanaSimulata(i) for i in range(len(config.CAMPANE_CONFIG))}

        self.crea_campane_dinamicamente(len(config.CAMPANE_CONFIG), forza=True)
        self.attiva_modalita_rimozione(False)

        QMessageBox.information(
            self,
            tr("rimozione_completata_titolo"),
            tr("rimozione_completata_msg", nomi=', '.join(nomi_campane), tot_w=tot_w, tot_a=tot_a)
        )

    def apri_dialog_cablaggio(self):
        """Apre la finestra pop-up per configurare il cablaggio e i pin su Arduino Mega."""
        if (not hasattr(self, 'dialog_cablaggio') or 
            self.dialog_cablaggio is None or 
            not self.dialog_cablaggio.isVisible() or
            len(self.dialog_cablaggio.combos_campane) != len(config.CAMPANE_CONFIG)):
            self.dialog_cablaggio = DialogConfigurazioneCablaggio(parent=self)
            self.dialog_cablaggio.show()
        else:
            self.dialog_cablaggio.showNormal()
            self.dialog_cablaggio.raise_()
            self.dialog_cablaggio.activateWindow()

    def apri_dialog_riordina_campane(self):
        """Apre la finestra pop-up per riordinare la sequenza delle campane."""
        if not hasattr(self, 'dialog_riordina_campane') or self.dialog_riordina_campane is None or not self.dialog_riordina_campane.isVisible():
            self.dialog_riordina_campane = DialogRiordinaCampane(
                self,
                campane_config=config.CAMPANE_CONFIG,
                on_salva_callback=self.salva_nuovo_ordine_campane
            )
            self.dialog_riordina_campane.show()
        else:
            self.dialog_riordina_campane.showNormal()
            self.dialog_riordina_campane.raise_()
            self.dialog_riordina_campane.activateWindow()

    def salva_nuovo_ordine_campane(self, nuova_lista_config):
        """Salva il nuovo ordine delle campane in memoria, nei file JSON, C++ e Markdown."""
        config.CAMPANE_CONFIG.clear()

        dettagli_scambio = []
        for idx, cfg in enumerate(nuova_lista_config):
            vecchio_nome = cfg.get("nome", f"Campana {idx + 1}")
            nuovo_nome = f"Campana {idx + 1}"
            cfg["nome"] = nuovo_nome
            config.CAMPANE_CONFIG.append(cfg)
            freq = cfg.get("freq_hz", NOTE_FREQUENZE_DEFAULT[idx] if idx < len(NOTE_FREQUENZE_DEFAULT) else 659)
            if vecchio_nome != nuovo_nome:
                dettagli_scambio.append(f"• {nuovo_nome}: {freq} Hz (ex {vecchio_nome})")
            else:
                dettagli_scambio.append(f"• {nuovo_nome}: {freq} Hz")

        tutti_params = [calcola_parametri_campana(cfg) for cfg in config.CAMPANE_CONFIG]
        salva_file_parametri_json(tutti_params)
        aggiorna_file_campane_h(tutti_params)
        supera_singolo, tot_w, tot_a = aggiorna_analisi_potenza_cablaggio(tutti_params)

        if self.is_offline:
            self.campane_simulate = {i: CampanaSimulata(i) for i in range(len(config.CAMPANE_CONFIG))}

        self.crea_campane_dinamicamente(len(config.CAMPANE_CONFIG), forza=True)

        elenco_str = "\n".join(dettagli_scambio)
        QMessageBox.information(
            self,
            tr("popup_campane_riordinate_titolo"),
            tr("popup_campane_riordinate_msg", elenco=elenco_str, tot_w=f"{tot_w:.0f}", tot_a=f"{tot_a:.2f}")
        )

    def avvia_estrazione_exe(self):
        """Avvia la procedura di compilazione ed estrazione del file eseguibile .exe con PyInstaller."""
        if hasattr(self, 'build_exe_thread') and self.build_exe_thread is not None and self.build_exe_thread.isRunning():
            QMessageBox.warning(self, tr("popup_op_in_corso_titolo"), tr("popup_exe_in_corso_msg"))
            return

        entry_script = os.path.join(BASE_DIR, "gui_campanile.py")
        if not os.path.isfile(entry_script):
            entry_script = os.path.abspath(__file__)
        project_dir = BASE_DIR

        self.build_exe_thread = BuildExeThread(entry_script, project_dir)
        self.dialog_build_exe = DialogEstraiExe(self)
        self.dialog_build_exe.annulla_callback = self.annulla_estrazione_exe

        self.build_exe_thread.log_output.connect(self.dialog_build_exe.append_log)
        self.build_exe_thread.build_finished.connect(
            lambda ok, msg, dist: self.dialog_build_exe.set_finito(ok, msg, dist)
        )

        self.build_exe_thread.start()
        self.dialog_build_exe.show()

    def annulla_estrazione_exe(self):
        """Richiede l'interruzione del processo di estrazione .exe attivo."""
        if hasattr(self, 'build_exe_thread') and self.build_exe_thread is not None:
            self.build_exe_thread.annulla()

    def integra_documento_a_fianco(self, nome_file, titolo, contenuto, percorso):
        """Divide la finestra principale a metà: campanile a sinistra, documento a destra."""
        if hasattr(self, 'viewer_doc_fianco') and self.viewer_doc_fianco is not None:
            self.layout_viewer_fianco.removeWidget(self.viewer_doc_fianco)
            self.viewer_doc_fianco.deleteLater()
            self.viewer_doc_fianco = None

        self.viewer_doc_fianco = WidgetVisualizzatoreMarkdown(titolo, nome_file, contenuto, percorso, self)
        self.layout_viewer_fianco.addWidget(self.viewer_doc_fianco)
        self.lbl_titolo_doc_fianco.setText(f"📄 {nome_file}")
        self.doc_fianco_info = {
            "nome_file": nome_file,
            "titolo": titolo,
            "contenuto": contenuto,
            "percorso": percorso
        }

        self.widget_doc_fianco.setVisible(True)
        self.widget_doc_fianco.setMinimumWidth(180)
        self.widget_campanile.setMinimumWidth(220)
        self.splitter_campanile.setStretchFactor(0, 1)
        self.splitter_campanile.setStretchFactor(1, 1)
        w = max(900, self.width())
        self.splitter_campanile.setSizes([int(w * 0.52), int(w * 0.48)])

        self.tabs_principali.setCurrentIndex(0)
        self._aggiorna_stili_fianco_e_schede()

    def sgancia_documento_a_fianco(self):
        """Chiude il pannello affiancato e riapre il documento in una finestra pop-up separata."""
        info = self.doc_fianco_info
        self.chiudi_documento_a_fianco()
        if info:
            self.mostra_documento_md(info["nome_file"], info["titolo"], percorso_diretto=info["percorso"], da_sgancio=True)

    def chiudi_documento_a_fianco(self):
        """Chiude il pannello affiancato e ripristina la visuale completa del campanile."""
        self.widget_doc_fianco.setVisible(False)
        if hasattr(self, 'viewer_doc_fianco') and self.viewer_doc_fianco is not None:
            self.layout_viewer_fianco.removeWidget(self.viewer_doc_fianco)
            self.viewer_doc_fianco.deleteLater()
            self.viewer_doc_fianco = None
        self.doc_fianco_info = None
        self.splitter_campanile.setSizes([self.width(), 0])

    def integra_documento_in_scheda(self, nome_file, titolo, contenuto, percorso):
        """Inserisce il documento in una nuova scheda all'interno della finestra principale."""
        if nome_file in self.schede_documenti_aperte:
            widget_esistente = self.schede_documenti_aperte[nome_file]["widget"]
            self.tabs_principali.setCurrentWidget(widget_esistente)
            return

        is_scuro = (config.TEMA_ATTUALE == "scuro")

        widget_scheda = QWidget()
        lay_scheda = QVBoxLayout(widget_scheda)
        lay_scheda.setContentsMargins(6, 6, 6, 6)
        lay_scheda.setSpacing(4)

        header_scheda = QFrame()
        header_scheda.setFixedHeight(34)
        lay_h = QHBoxLayout(header_scheda)
        lay_h.setContentsMargins(8, 2, 8, 2)
        lay_h.setSpacing(6)

        col_t = "#ffffff" if config.TEMA_ATTUALE == "scuro" else ("#f8fafc" if config.TEMA_ATTUALE == "notte" else "#0f172a")
        lbl_t = QLabel(f"📄 <b>{titolo}</b> ({nome_file})")
        lbl_t.setStyleSheet(f"font-size: 9pt; font-weight: bold; color: {col_t};")
        lay_h.addWidget(lbl_t)
        lay_h.addStretch()

        btn_sgancia = QPushButton("🗗 Sgancia")
        btn_sgancia.setFixedHeight(24)
        btn_sgancia.setToolTip("Riapri il documento in una finestra pop-up separata")
        btn_sgancia.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_sgancia.clicked.connect(lambda: self.sgancia_documento_da_scheda(nome_file))
        lay_h.addWidget(btn_sgancia)

        btn_chiudi = QPushButton("✕")
        btn_chiudi.setFixedSize(24, 24)
        btn_chiudi.setToolTip("Chiudi scheda documento")
        btn_chiudi.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_chiudi.clicked.connect(lambda: self.chiudi_scheda_documento(nome_file))
        lay_h.addWidget(btn_chiudi)

        lay_scheda.addWidget(header_scheda)

        viewer = WidgetVisualizzatoreMarkdown(titolo, nome_file, contenuto, percorso, widget_scheda)
        lay_scheda.addWidget(viewer, stretch=1)

        new_idx = self.tabs_principali.addTab(widget_scheda, f"📄 {nome_file}")
        self.schede_documenti_aperte[nome_file] = {
            "widget": widget_scheda,
            "viewer": viewer,
            "header": header_scheda,
            "lbl_titolo": lbl_t,
            "btn_sgancia": btn_sgancia,
            "btn_chiudi": btn_chiudi,
            "titolo": titolo,
            "percorso": percorso,
            "contenuto": contenuto
        }

        self.tabs_principali.tabBar().setVisible(True)
        self.tabs_principali.setCurrentIndex(new_idx)
        self._aggiorna_stili_fianco_e_schede()

    def sgancia_documento_da_scheda(self, nome_file):
        """Rimuove la scheda e riapre il documento in una finestra pop-up separata."""
        if nome_file in self.schede_documenti_aperte:
            info = self.schede_documenti_aperte[nome_file]
            self.chiudi_scheda_documento(nome_file)
            self.mostra_documento_md(nome_file, info["titolo"], percorso_diretto=info["percorso"], da_sgancio=True)

    def chiudi_scheda_documento(self, nome_file):
        """Chiude la scheda del documento specificato."""
        if nome_file in self.schede_documenti_aperte:
            widget = self.schede_documenti_aperte[nome_file]["widget"]
            idx = self.tabs_principali.indexOf(widget)
            if idx >= 0:
                self.tabs_principali.removeTab(idx)
            del self.schede_documenti_aperte[nome_file]

            if len(self.schede_documenti_aperte) == 0:
                self.tabs_principali.tabBar().setVisible(False)
                self.tabs_principali.setCurrentIndex(0)

    def on_tab_close_requested(self, index):
        """Gestisce il click sulla ✕ della linguetta scheda."""
        if index == 0:
            return  # La linguetta del Campanile non si chiude
        widget = self.tabs_principali.widget(index)
        for nome_file, data in list(self.schede_documenti_aperte.items()):
            if data["widget"] == widget:
                self.chiudi_scheda_documento(nome_file)
                break

    def _on_tab_principale_cambiata(self, index):
        """Gestisce il cambio di scheda tra Campanile e Documenti disattivando o riattivando i pulsanti operativi."""
        if index != 0:
            self._disattiva_pulsanti_campanile_per_scheda_esterna()
        else:
            self._aggiorna_stato_pulsanti_audio()

    def _disattiva_pulsanti_campanile_per_scheda_esterna(self):
        """Disattiva i pulsanti operativi del campanile quando non si è nella scheda Campanile."""
        tema_attuale = config.TEMA_ATTUALE
        if tema_attuale == "scuro":
            stile_disabilitato = """
                QPushButton {
                    background-color: #000000;
                    color: #555555;
                    font-weight: bold;
                    font-size: 8.5pt;
                    border: 1px solid #222222;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
            """
        elif tema_attuale == "notte":
            stile_disabilitato = """
                QPushButton {
                    background-color: #0f172a;
                    color: #475569;
                    font-weight: bold;
                    font-size: 8.5pt;
                    border: 1px solid #334155;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
            """
        else:
            stile_disabilitato = """
                QPushButton {
                    background-color: #f8fafc;
                    color: #94a3b8;
                    font-weight: bold;
                    font-size: 8.5pt;
                    border: 1px solid #e2e8f0;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
            """
        for attr in ['btn_registra', 'btn_pausa_audio', 'btn_stop_audio', 'btn_play_audio', 'btn_muto', 'btn_salva']:
            btn = getattr(self, attr, None)
            if btn is not None:
                btn.setEnabled(False)
                btn.setStyleSheet(stile_disabilitato)

    def _aggiorna_stili_fianco_e_schede(self):
        """Aggiorna lo stile del pannello affiancato e del QTabWidget per tema chiaro/notte/scuro."""
        tema_attuale = config.TEMA_ATTUALE

        # Stile QSplitter
        if hasattr(self, 'splitter_campanile'):
            col_split = "#262626" if tema_attuale == "scuro" else ("#334155" if tema_attuale == "notte" else "#cbd5e1")
            col_split_h = "#555555" if tema_attuale == "scuro" else "#2563eb"
            self.splitter_campanile.setStyleSheet(f"""
                QSplitter::handle {{
                    background-color: {col_split};
                    width: 4px;
                }}
                QSplitter::handle:hover {{
                    background-color: {col_split_h};
                }}
            """)

        # Stile QTabWidget
        if hasattr(self, 'tabs_principali'):
            if tema_attuale == "scuro":
                self.tabs_principali.setStyleSheet("""
                    QTabWidget::pane {
                        border: 1px solid #2a2a2a;
                        background-color: #000000;
                        border-radius: 4px;
                    }
                    QTabBar::tab {
                        background-color: #141414;
                        color: #888888;
                        padding: 6px 14px;
                        border-top-left-radius: 5px;
                        border-top-right-radius: 5px;
                        font-weight: bold;
                        font-size: 8.5pt;
                        margin-right: 3px;
                    }
                    QTabBar::tab:selected {
                        background-color: #262626;
                        color: #ffffff;
                    }
                    QTabBar::tab:hover:!selected {
                        background-color: #1f1f1f;
                        color: #ffffff;
                    }
                """)
            elif tema_attuale == "notte":
                self.tabs_principali.setStyleSheet("""
                    QTabWidget::pane {
                        border: 1px solid #334155;
                        background-color: #0f172a;
                        border-radius: 4px;
                    }
                    QTabBar::tab {
                        background-color: #1e293b;
                        color: #94a3b8;
                        padding: 6px 14px;
                        border-top-left-radius: 5px;
                        border-top-right-radius: 5px;
                        font-weight: bold;
                        font-size: 8.5pt;
                        margin-right: 3px;
                    }
                    QTabBar::tab:selected {
                        background-color: #2563eb;
                        color: #ffffff;
                    }
                    QTabBar::tab:hover:!selected {
                        background-color: #334155;
                        color: #f8fafc;
                    }
                """)
            else:
                self.tabs_principali.setStyleSheet("""
                    QTabWidget::pane {
                        border: 1px solid #cbd5e1;
                        background-color: #f8fafc;
                        border-radius: 4px;
                    }
                    QTabBar::tab {
                        background-color: #e2e8f0;
                        color: #475569;
                        padding: 6px 14px;
                        border-top-left-radius: 5px;
                        border-top-right-radius: 5px;
                        font-weight: bold;
                        font-size: 8.5pt;
                        margin-right: 3px;
                    }
                    QTabBar::tab:selected {
                        background-color: #2563eb;
                        color: #ffffff;
                    }
                    QTabBar::tab:hover:!selected {
                        background-color: #cbd5e1;
                        color: #0f172a;
                    }
                """)

        if tema_attuale == "scuro":
            btn_header_style = """
                QPushButton {
                    background-color: #262626;
                    color: #ffffff;
                    font-weight: bold;
                    font-size: 8pt;
                    border: 1px solid #444444;
                    border-radius: 4px;
                    padding: 1px 8px;
                }
                QPushButton:hover {
                    background-color: #383838;
                    color: #ffffff;
                }
            """
            btn_close_style = """
                QPushButton {
                    background-color: #262626;
                    color: #888888;
                    font-weight: bold;
                    font-size: 8pt;
                    border: 1px solid #3a3a3a;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: #dc2626;
                    color: #ffffff;
                    border-color: #ef4444;
                }
            """
            header_bg = "#141414"
            header_border = "#2a2a2a"
        elif tema_attuale == "notte":
            btn_header_style = """
                QPushButton {
                    background-color: #1e3a5f;
                    color: #93c5fd;
                    font-weight: bold;
                    font-size: 8pt;
                    border: 1px solid #2563eb;
                    border-radius: 4px;
                    padding: 1px 8px;
                }
                QPushButton:hover {
                    background-color: #2563eb;
                    color: #ffffff;
                }
            """
            btn_close_style = """
                QPushButton {
                    background-color: #334155;
                    color: #94a3b8;
                    font-weight: bold;
                    font-size: 8pt;
                    border: 1px solid #475569;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: #dc2626;
                    color: #ffffff;
                    border-color: #ef4444;
                }
            """
            header_bg = "#1e293b"
            header_border = "#334155"
        else:
            btn_header_style = """
                QPushButton {
                    background-color: #eff6ff;
                    color: #1d4ed8;
                    font-weight: bold;
                    font-size: 8pt;
                    border: 1px solid #bfdbfe;
                    border-radius: 4px;
                    padding: 1px 8px;
                }
                QPushButton:hover {
                    background-color: #dbeafe;
                }
            """
            btn_close_style = """
                QPushButton {
                    background-color: #e2e8f0;
                    color: #64748b;
                    font-weight: bold;
                    font-size: 8pt;
                    border: 1px solid #cbd5e1;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: #dc2626;
                    color: #ffffff;
                    border-color: #ef4444;
                }
            """
            header_bg = "#f1f5f9"
            header_border = "#cbd5e1"

        if hasattr(self, 'header_doc_fianco'):
            self.header_doc_fianco.setStyleSheet(f"""
                QFrame {{
                    background-color: {header_bg};
                    border: 1px solid {header_border};
                    border-radius: 5px;
                }}
            """)
            col_th = "#ffffff" if tema_attuale == "scuro" else ("#f8fafc" if tema_attuale == "notte" else "#0f172a")
            self.lbl_titolo_doc_fianco.setStyleSheet(f"font-weight: bold; font-size: 9pt; color: {col_th};")
            self.btn_sgancia_doc_fianco.setStyleSheet(btn_header_style)
            self.btn_chiudi_doc_fianco.setStyleSheet(btn_close_style)

        if hasattr(self, 'viewer_doc_fianco') and self.viewer_doc_fianco is not None:
            self.viewer_doc_fianco.applica_stile_tema(tema_attuale)

        if hasattr(self, 'schede_documenti_aperte'):
            for data in self.schede_documenti_aperte.values():
                data["header"].setStyleSheet(f"""
                    QFrame {{
                        background-color: {header_bg};
                        border: 1px solid {header_border};
                        border-radius: 5px;
                    }}
                """)
                data["lbl_titolo"].setStyleSheet(f"font-size: 9pt; font-weight: bold; color: {col_th};")
                data["btn_sgancia"].setStyleSheet(btn_header_style)
                data["btn_chiudi"].setStyleSheet(btn_close_style)
                data["viewer"].applica_stile_tema(tema_attuale)

    def apri_guida(self):
        """Apre il file Guida.md nella finestra pop-up di lettura documentazione o focalizza se già aperto."""
        self.mostra_documento_md("Guida.md", tr("doc_guida_titolo"))

    def mostra_documento_md(self, nome_file, titolo, percorso_diretto=None, da_sgancio=False):
        """Apre il documento o lo focalizza se già integrato a fianco o in una scheda."""
        # Se il documento è già aperto nel pannello affiancato
        if hasattr(self, 'doc_fianco_info') and self.doc_fianco_info and self.doc_fianco_info.get("nome_file") == nome_file:
            self.tabs_principali.setCurrentIndex(0)
            self.widget_doc_fianco.setVisible(True)
            return

        # Se il documento è già aperto in una scheda
        if hasattr(self, 'schede_documenti_aperte') and nome_file in self.schede_documenti_aperte:
            widget = self.schede_documenti_aperte[nome_file]["widget"]
            self.tabs_principali.setCurrentWidget(widget)
            return
        if percorso_diretto and os.path.isfile(percorso_diretto):
            percorso = percorso_diretto
        else:
            percorso = cerca_file_documento(nome_file)

        if not percorso or not os.path.isfile(percorso):
            QMessageBox.warning(
                self,
                tr("popup_file_non_trovato_titolo"),
                tr("popup_file_non_trovato_msg", nome=nome_file, percorso=os.path.join(BASE_DIR, 'docs', nome_file))
            )
            return

        try:
            with open(percorso, "r", encoding="utf-8", errors="replace") as f:
                contenuto = f.read()
        except Exception as e:
            QMessageBox.warning(
                self,
                tr("popup_errore_lettura_file_titolo"),
                tr("popup_errore_lettura_file_msg", nome=nome_file, err=e)
            )
            return

        if not hasattr(self, 'dialogs_documentazione'):
            self.dialogs_documentazione = {}

        if nome_file in self.dialogs_documentazione and self.dialogs_documentazione[nome_file] is not None and self.dialogs_documentazione[nome_file].isVisible():
            self.dialogs_documentazione[nome_file].showNormal()
            self.dialogs_documentazione[nome_file].raise_()
            self.dialogs_documentazione[nome_file].activateWindow()
            return

        dialog = DialogVisualizzaMarkdown(titolo, nome_file, contenuto, percorso, parent=self)
        if da_sgancio:
            mw_geom = self.frameGeometry()
            dialog.move(max(10, mw_geom.center().x() - dialog.width() // 2), mw_geom.top() + 90)
            dialog._drag_manuale_iniziato = False
            dialog._popup_snap_attivo = False
            dialog._pos_ultimo_annulla = dialog.pos()

        self.dialogs_documentazione[nome_file] = dialog
        dialog.show()

    def apri_file_documento_personalizzato(self):
        """Apre un file di documentazione personalizzato (.md o .txt) scelto dall'utente."""
        percorso, _ = QFileDialog.getOpenFileName(
            self,
            "Apri Documento (.md o .txt)",
            BASE_DIR,
            "Documenti Markdown e Testo (*.md *.txt);;File Markdown (*.md);;File di Testo (*.txt);;Tutti i file (*.*)"
        )
        if percorso:
            nome_file = os.path.basename(percorso)
            titolo = os.path.splitext(nome_file)[0]
            self.mostra_documento_md(nome_file, titolo, percorso_diretto=percorso)

    def _avvia_dialog_player(self, percorso):
        """Avvia la finestra del Player per il file specificato (audio o sequenza)."""
        if not percorso or not os.path.isfile(percorso):
            return

        if hasattr(self, 'dialog_player') and self.dialog_player is not None and self.dialog_player.isVisible():
            self.dialog_player.close()

        self.dialog_player = DialogPlayerRegistrazione(
            percorso_file=percorso,
            dispatch_comando_callback=self.dispatch_comando,
            suona_tocco_callback=self.suona_tocco_campana,
            arresta_campane_callback=self.arresta_e_sgancia_tutte_campane,
            parent=self
        )
        self.dialog_player.show()

    def apri_file_registrazione(self):
        """Apre un file di registrazione (.wav, .mp3, .ebells, .json) e avvia la finestra di riproduzione/esecuzione."""
        cartella_default = ottieni_cartella_registrazioni()
        percorso, _ = QFileDialog.getOpenFileName(
            self,
            "Apri Registrazione o Sequenza",
            cartella_default,
            "Tutti i file supportati (*.ebells *.json *.wav *.mp3 *.mp4 *.m4a *.ogg *.flac);;File Audio (*.mp3 *.wav *.mp4 *.m4a *.ogg *.flac);;File Sequenza EBells (*.ebells *.json);;Tutti i file (*.*)"
        )
        if percorso:
            self._avvia_dialog_player(percorso)

    def apri_file_audio(self):
        """Apre una registrazione audio (.mp3, .wav, ecc.) dalla cartella Registrazioni e avvia il player."""
        cartella_default = ottieni_cartella_registrazioni()
        filtri = (
            "File Audio (*.mp3 *.wav *.mp4 *.m4a *.ogg *.flac *.aac);;"
            "File MP3 (*.mp3);;"
            "File WAV (*.wav);;"
            "Tutti i file (*.*)"
        )
        percorso, _ = QFileDialog.getOpenFileName(
            self,
            "Apri Registrazione Audio",
            cartella_default,
            filtri,
            "File Audio (*.mp3 *.wav *.mp4 *.m4a *.ogg *.flac *.aac)"
        )
        if percorso:
            self._avvia_dialog_player(percorso)

    def apri_file_sonata(self):
        """Apre una sonata / sequenza comandi campane (.ebells) dalla cartella Registrazioni e avvia il player."""
        cartella_default = ottieni_cartella_registrazioni()
        filtri = "File Sonata EBells (*.ebells);;Tutti i file (*.*)"
        percorso, _ = QFileDialog.getOpenFileName(
            self,
            "Apri Sonata (File .ebells)",
            cartella_default,
            filtri,
            "File Sonata EBells (*.ebells)"
        )
        if not percorso or not os.path.isfile(percorso):
            return

        if not percorso.lower().endswith(".ebells"):
            QMessageBox.warning(
                self,
                tr("popup_formato_non_valido_titolo"),
                tr("popup_formato_non_valido_msg")
            )
            return

        self._avvia_dialog_player(percorso)

    def apri_file_parametri(self):
        """Apre un file di configurazione JSON (.json) e lo applica in modalità provvisoria."""
        cartella_default = config.CONFIG_DIR if os.path.isdir(config.CONFIG_DIR) else ottieni_cartella_registrazioni()
        filtri = "File Configurazione JSON (*.json);;Tutti i file (*.*)"
        percorso, _ = QFileDialog.getOpenFileName(
            self,
            tr("dialog_apri_parametri_titolo"),
            cartella_default,
            filtri,
            "File Configurazione JSON (*.json)"
        )
        if not percorso or not os.path.isfile(percorso):
            return

        self._rileva_e_applica_json_provvisorio(percorso)

    def _rileva_e_applica_json_provvisorio(self, percorso):
        """Rileva automaticamente il tipo di configurazione JSON e la applica in modalità provvisoria."""
        try:
            with open(percorso, "r", encoding="utf-8") as f:
                dati = json.load(f)
        except Exception as e:
            QMessageBox.critical(self, tr("popup_errore_file_titolo"), tr("popup_errore_file_msg", err=e))
            return

        tipo, dettagli = self._analizza_tipo_json(dati)
        if tipo is None:
            QMessageBox.warning(
                self,
                tr("popup_formato_non_riconosciuto_titolo"),
                tr("popup_formato_non_riconosciuto_msg")
            )
            return

        self._applica_configurazione_provvisoria(tipo, dati, percorso, dettagli)

    def _analizza_tipo_json(self, dati):
        """Riconosce la tipologia del JSON in base alla sua struttura interna."""
        # 1. Parametri Campane: lista di dizionari con chiavi fisiche/cinematiche
        chiavi_parametri = {
            "a_distesa_deg", "periodo_t", "rintocchi_salita", "rintocchi_calata",
            "a_bicchiere_deg", "riduzione", "motore", "freq_hz"
        }
        if isinstance(dati, list) and len(dati) > 0 and isinstance(dati[0], dict):
            if any(len(set(item.keys()) & chiavi_parametri) >= 2 for item in dati):
                return "parametri_campane", f"{len(dati)} campane"

        if isinstance(dati, dict):
            # Se ha una chiave campane/parametri che è lista
            for k in ("campane", "parametri", "bells"):
                if k in dati and isinstance(dati[k], list) and len(dati[k]) > 0 and isinstance(dati[k][0], dict):
                    if any(len(set(item.keys()) & chiavi_parametri) >= 2 for item in dati[k]):
                        return "parametri_campane", f"{len(dati[k])} campane"

            # 2. Configurazione Tema
            for k in ("tema", "theme"):
                if k in dati:
                    val = str(dati[k]).strip().lower()
                    if val in ("chiaro", "notte", "scuro", "light", "dark", "night", "nero", "black"):
                        return "tema_config", f"Tema: {val.capitalize()}"

            # 3. Colori LED
            chiavi_led = {"salita", "distesa", "concerto", "calata"}
            presenti = set(dati.keys()) & chiavi_led
            if len(presenti) >= 2 or (len(presenti) >= 1 and "applica_a_pulsanti" in dati):
                return "colori_led", f"Palette LED ({', '.join(presenti)})"

        return None, ""

    def _aggiorna_testo_dettaglio_provvisoria(self):
        """Aggiorna il testo dell'etichetta di dettaglio della configurazione provvisoria in base alla lingua."""
        if not getattr(self, 'configurazione_provvisoria', None) or not hasattr(self, 'lbl_dettaglio_provvisoria'):
            return
        tipo = self.configurazione_provvisoria.get("tipo")
        nome_file = os.path.basename(self.configurazione_provvisoria.get("percorso", "file.json"))
        if tipo == "colori_led":
            desc_testo = tr("cfg_provvisoria_led_desc", file=nome_file)
        elif tipo == "tema_config":
            tema = self.configurazione_provvisoria.get("tema", "chiaro")
            desc_testo = tr("cfg_provvisoria_tema_desc", tema=tema.capitalize(), file=nome_file)
        elif tipo == "parametri_campane":
            n = self.configurazione_provvisoria.get("n_campane", 0)
            desc_testo = tr("cfg_provvisoria_parametri_desc", n=n, file=nome_file)
        else:
            desc_testo = nome_file

        self.lbl_dettaglio_provvisoria.setText(desc_testo)

    def _applica_configurazione_provvisoria(self, tipo, dati, percorso, dettagli):
        """Attiva la configurazione in memoria e mostra il riquadro di Warning sotto a Sgancio."""
        nome_file = os.path.basename(percorso)
        val_tema = "chiaro"
        lista_params = []

        if tipo == "colori_led":
            config.COLORI_LED_ATTUALI.update(dati)
            self.aggiorna_colori_tutte_campane(config.COLORI_LED_ATTUALI)

        elif tipo == "tema_config":
            val_raw = str(dati.get("tema") or dati.get("theme") or "chiaro").strip().lower()
            if val_raw in ("notte", "night"):
                val_tema = "notte"
            elif val_raw in ("scuro", "dark", "nero", "black"):
                val_tema = "scuro"
            else:
                val_tema = "chiaro"
            self.imposta_tema(val_tema, salva_su_file=False)

        elif tipo == "parametri_campane":
            lista_params = dati if isinstance(dati, list) else (dati.get("campane") or dati.get("parametri") or [])
            # Adatta dimensioni CAMPANE_CONFIG in memoria
            while len(config.CAMPANE_CONFIG) < len(lista_params):
                config.CAMPANE_CONFIG.append(crea_config_base_campana(len(config.CAMPANE_CONFIG)))
            while len(config.CAMPANE_CONFIG) > len(lista_params):
                config.CAMPANE_CONFIG.pop()

            for i, p in enumerate(lista_params):
                if i < len(config.CAMPANE_CONFIG):
                    if "nome" not in p:
                        p["nome"] = f"Campana {i + 1}"
                    if "freq_hz" not in p:
                        p["freq_hz"] = NOTE_FREQUENZE_DEFAULT[i] if i < len(NOTE_FREQUENZE_DEFAULT) else 659
                    if "motore" not in p:
                        rid_p = float(p.get("riduzione", 4.0))
                        p["motore"] = "NEMA 17" if rid_p > 3.0 else "NEMA 23"
                    applica_parametri_campana(config.CAMPANE_CONFIG[i], p)
                    if i in self.campane_simulate:
                        campana = self.campane_simulate[i]
                        campana.cfg = config.CAMPANE_CONFIG[i]
                        campana.passi_per_rad = (campana.cfg["passiGiroMotore"] * campana.microstepping * campana.cfg["rapportoRiduzione"]) / (2.0 * PI)
                        campana.intervallo_min_step_us = max(campana.cfg["intervalloMinStepUs"] / campana.microstepping, 40.0)
                        campana.max_step_rate = min(1e6 / campana.intervallo_min_step_us, 20000.0)

            # Ricrea o aggiorna i widget campane se il numero o le identità sono cambiate
            if len(self.campane_widgets) != len(config.CAMPANE_CONFIG):
                self.crea_campane_dinamicamente(len(config.CAMPANE_CONFIG), forza=True)
            else:
                for i, pw in self.campane_widgets.items():
                    if i < len(config.CAMPANE_CONFIG):
                        pw.imposta_identita(config.CAMPANE_CONFIG[i].get("nome"), config.CAMPANE_CONFIG[i].get("freq_hz"))
            self._aggiorna_tutti_suoni_campane()

        self.configurazione_provvisoria = {
            "tipo": tipo,
            "dati": dati,
            "percorso": percorso,
            "dettagli": dettagli,
            "n_campane": len(lista_params) if tipo == "parametri_campane" else 0,
            "tema": val_tema if tipo == "tema_config" else "",
        }

        self._aggiorna_testo_dettaglio_provvisoria()
        self.frame_config_provvisoria.setVisible(True)

    def conferma_salvataggio_config_predefinita(self):
        """Salva definitivamente la configurazione provvisoria attiva sui file originali."""
        if not getattr(self, 'configurazione_provvisoria', None):
            return

        cfg_info = self.configurazione_provvisoria
        tipo = cfg_info.get("tipo")
        dati = cfg_info.get("dati")
        nome_file_orig = os.path.basename(cfg_info.get("percorso", "file.json"))

        try:
            if tipo == "colori_led":
                config.salva_colori_led(dati)
                msg = tr("popup_config_salvata_led_msg", file=nome_file_orig)
            elif tipo == "tema_config":
                val_raw = str(dati.get("tema") or dati.get("theme") or "chiaro").strip().lower()
                if val_raw in ("notte", "night"):
                    val_tema = "notte"
                elif val_raw in ("scuro", "dark", "nero", "black"):
                    val_tema = "scuro"
                else:
                    val_tema = "chiaro"
                salva_tema_salvato(val_tema)
                self.imposta_tema(val_tema, salva_su_file=False)
                msg = tr("popup_config_salvata_tema_msg", tema=val_tema, file=nome_file_orig)
            elif tipo == "parametri_campane":
                tutti_params = [calcola_parametri_campana(cfg) for cfg in config.CAMPANE_CONFIG]
                salva_file_parametri_json(tutti_params)
                aggiorna_file_campane_h(tutti_params)
                aggiorna_analisi_potenza_cablaggio(tutti_params)
                msg = tr("popup_config_salvata_parametri_msg", file=nome_file_orig)
            else:
                return

            self.frame_config_provvisoria.setVisible(False)
            self.configurazione_provvisoria = None
            QMessageBox.information(self, tr("popup_config_salvata_titolo"), msg)
        except Exception as e:
            QMessageBox.critical(self, tr("popup_errore_salvataggio_titolo"), tr("popup_errore_salvataggio_cfg_msg", err=e))

    def ripristina_configurazione_originale(self):
        """Ripristina la configurazione predefinita salvata su disco, annullando lo stato provvisorio."""
        if not getattr(self, 'configurazione_provvisoria', None):
            return

        tipo = self.configurazione_provvisoria.get("tipo")
        try:
            if tipo == "colori_led":
                config.carica_colori_led()
                self.aggiorna_colori_tutte_campane(config.COLORI_LED_ATTUALI)
            elif tipo == "tema_config":
                tema_disco = config.carica_tema_salvato()
                self.imposta_tema(tema_disco, salva_su_file=False)
            elif tipo == "parametri_campane":
                carica_parametri_salvati()
                self.crea_campane_dinamicamente(len(config.CAMPANE_CONFIG), forza=True)
                self._aggiorna_tutti_suoni_campane()

            self.frame_config_provvisoria.setVisible(False)
            self.configurazione_provvisoria = None
            QMessageBox.information(self, tr("popup_ripristino_completato_titolo"), tr("popup_ripristino_completato_msg"))
        except Exception as e:
            QMessageBox.critical(self, tr("popup_errore_ripristino_titolo"), tr("popup_errore_ripristino_msg", err=e))

    def esporta_config_luci_led(self):
        """Esporta la configurazione corrente dei colori LED in un file .json a scelta dell'utente."""
        cartella_default = config.CONFIG_DIR if os.path.isdir(config.CONFIG_DIR) else BASE_DIR
        nome_default = os.path.join(cartella_default, "colori_led.json")
        percorso, _ = QFileDialog.getSaveFileName(
            self,
            tr("dialog_esporta_led_titolo"),
            nome_default,
            "File JSON (*.json);;Tutti i file (*.*)"
        )
        if not percorso:
            return
        if not percorso.lower().endswith(".json"):
            percorso += ".json"

        try:
            with open(percorso, "w", encoding="utf-8") as f:
                json.dump(config.COLORI_LED_ATTUALI, f, indent=2)
            QMessageBox.information(
                self,
                tr("popup_esportazione_completata_titolo"),
                tr("popup_esportazione_led_msg", file=os.path.basename(percorso), percorso=percorso)
            )
        except Exception as e:
            QMessageBox.critical(self, tr("popup_errore_esportazione_titolo"), tr("popup_errore_esportazione_msg", err=e))

    def esporta_config_campane(self):
        """Esporta i parametri correnti delle campane in un file .json a scelta dell'utente."""
        cartella_default = config.CONFIG_DIR if os.path.isdir(config.CONFIG_DIR) else BASE_DIR
        nome_default = os.path.join(cartella_default, "parametri_campane.json")
        percorso, _ = QFileDialog.getSaveFileName(
            self,
            tr("dialog_esporta_campane_titolo"),
            nome_default,
            "File JSON (*.json);;Tutti i file (*.*)"
        )
        if not percorso:
            return
        if not percorso.lower().endswith(".json"):
            percorso += ".json"

        try:
            tutti_params = [calcola_parametri_campana(cfg) for cfg in config.CAMPANE_CONFIG]
            with open(percorso, "w", encoding="utf-8") as f:
                json.dump(tutti_params, f, indent=2)
            QMessageBox.information(
                self,
                tr("popup_esportazione_completata_titolo"),
                tr("popup_esportazione_campane_msg", n=len(tutti_params), file=os.path.basename(percorso), percorso=percorso)
            )
        except Exception as e:
            QMessageBox.critical(self, tr("popup_errore_esportazione_titolo"), tr("popup_errore_esportazione_msg", err=e))

    def esporta_config_tema(self):
        """Esporta la configurazione corrente del tema in un file .json a scelta dell'utente."""
        cartella_default = config.CONFIG_DIR if os.path.isdir(config.CONFIG_DIR) else BASE_DIR
        nome_default = os.path.join(cartella_default, "tema_config.json")
        percorso, _ = QFileDialog.getSaveFileName(
            self,
            tr("dialog_esporta_tema_titolo"),
            nome_default,
            "File JSON (*.json);;Tutti i file (*.*)"
        )
        if not percorso:
            return
        if not percorso.lower().endswith(".json"):
            percorso += ".json"

        try:
            dati = {"tema": config.TEMA_ATTUALE}
            with open(percorso, "w", encoding="utf-8") as f:
                json.dump(dati, f, indent=2)
            QMessageBox.information(
                self,
                tr("popup_esportazione_completata_titolo"),
                tr("popup_esportazione_tema_msg", tema=config.TEMA_ATTUALE, file=os.path.basename(percorso), percorso=percorso)
            )
        except Exception as e:
            QMessageBox.critical(self, tr("popup_errore_esportazione_titolo"), tr("popup_errore_esportazione_msg", err=e))

    def esporta_configurazione_completa(self):
        """Esporta l'intera configurazione corrente (Luci LED, Parametri Campane, Tema) in una cartella a scelta dell'utente."""
        cartella_default = config.CONFIG_DIR if os.path.isdir(config.CONFIG_DIR) else BASE_DIR
        cartella_scelta = QFileDialog.getExistingDirectory(
            self,
            tr("dialog_esporta_completa_titolo"),
            cartella_default
        )
        if not cartella_scelta or not os.path.isdir(cartella_scelta):
            return

        try:
            # 1. Colori LED
            p_led = os.path.join(cartella_scelta, "colori_led.json")
            with open(p_led, "w", encoding="utf-8") as f:
                json.dump(config.COLORI_LED_ATTUALI, f, indent=2)

            # 2. Parametri Campane
            tutti_params = [calcola_parametri_campana(cfg) for cfg in config.CAMPANE_CONFIG]
            p_campane = os.path.join(cartella_scelta, "parametri_campane.json")
            with open(p_campane, "w", encoding="utf-8") as f:
                json.dump(tutti_params, f, indent=2)

            # 3. Tema
            p_tema = os.path.join(cartella_scelta, "tema_config.json")
            with open(p_tema, "w", encoding="utf-8") as f:
                json.dump({"tema": config.TEMA_ATTUALE}, f, indent=2)

            QMessageBox.information(
                self,
                tr("popup_esportazione_completa_titolo"),
                tr("popup_esportazione_completa_msg", cartella=cartella_scelta, n=len(tutti_params), tema=config.TEMA_ATTUALE)
            )
        except Exception as e:
            QMessageBox.critical(self, tr("popup_errore_esportazione_titolo"), tr("popup_errore_esportazione_msg", err=e))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.riorganizza_griglia_campane()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self.riorganizza_griglia_campane()

    def closeEvent(self, event):
        """Intercetta la chiusura della finestra per arrestare in sicurezza tutti i thread."""
        for attr in ['dialog_pannello_controllo', 'dialog_cablaggio', 'dialog_aggiungi_campana', 'dialog_riordina_campane']:
            d = getattr(self, attr, None)
            if d and d.isVisible():
                if not d.close():
                    event.ignore()
                    return
        if hasattr(self, 'dialog_player') and self.dialog_player and self.dialog_player.isVisible():
            self.dialog_player.close()
        if hasattr(self, 'dialogs_documentazione'):
            for d in self.dialogs_documentazione.values():
                if d:
                    d.close()
        if hasattr(self, 'timer_riproduzione_audio') and self.timer_riproduzione_audio is not None and self.timer_riproduzione_audio.isActive():
            self.timer_riproduzione_audio.stop()
        if hasattr(self, 'timer_riproduzione_sequenza') and self.timer_riproduzione_sequenza is not None and self.timer_riproduzione_sequenza.isActive():
            self.timer_riproduzione_sequenza.stop()
        if hasattr(self, 'build_exe_thread') and self.build_exe_thread is not None and self.build_exe_thread.isRunning():
            self.build_exe_thread.annulla()
            self.build_exe_thread.wait(1000)
        if hasattr(self, 'upload_thread') and self.upload_thread is not None and self.upload_thread.isRunning():
            self.upload_thread.annulla()
            self.upload_thread.wait(1000)
        if hasattr(self, 'serial_thread') and self.serial_thread is not None and self.serial_thread.isRunning():
            self.serial_thread.stop()

        app_inst = QApplication.instance()
        if app_inst:
            try:
                app_inst.removeEventFilter(self)
            except Exception:
                pass

        event.accept()

    def eventFilter(self, watched, event):
        """Intercetta Ctrl + Rotella del mouse per regolare lo slider di zoom in qualsiasi punto dell'interfaccia."""
        if event.type() == QEvent.Type.Wheel:
            mods = event.modifiers()
            if mods & Qt.KeyboardModifier.ControlModifier:
                delta = 0
                if hasattr(event, 'angleDelta'):
                    delta = event.angleDelta().y()
                if delta == 0 and hasattr(event, 'delta'):
                    delta = event.delta()

                if delta != 0:
                    # Individua lo slider appropriato (se il mouse si trova sopra un visualizzatore doc o sul campanile)
                    target_slider = None
                    curr = watched
                    while curr is not None:
                        if hasattr(curr, 'slider_zoom') and curr is not self:
                            target_slider = curr.slider_zoom
                            break
                        curr = curr.parentWidget() if hasattr(curr, 'parentWidget') else None

                    if target_slider is None and hasattr(self, 'tabs_principali'):
                        cur_tab = self.tabs_principali.currentWidget()
                        if cur_tab is not getattr(self, 'widget_campanile', None) and hasattr(cur_tab, 'slider_zoom'):
                            target_slider = cur_tab.slider_zoom

                    if target_slider is None:
                        target_slider = getattr(self, 'slider_zoom', None)

                    if target_slider is not None:
                        if callable(target_slider):
                            target_slider = target_slider()
                        step = 5 if delta > 0 else -5
                        nuovo_val = max(target_slider.minimum(), min(target_slider.maximum(), target_slider.value() + step))
                        target_slider.setValue(nuovo_val)
                        return True

        return super().eventFilter(watched, event)

    def wheelEvent(self, event):
        """Gestisce lo zoom con Ctrl + Rotella quando l'evento arriva direttamente a MainWindow."""
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y() if hasattr(event, 'angleDelta') else (event.delta() if hasattr(event, 'delta') else 0)
            if delta != 0 and hasattr(self, 'slider_zoom') and self.slider_zoom is not None:
                step = 5 if delta > 0 else -5
                nuovo_val = max(self.slider_zoom.minimum(), min(self.slider_zoom.maximum(), self.slider_zoom.value() + step))
                self.slider_zoom.setValue(nuovo_val)
                event.accept()
                return
        super().wheelEvent(event)
