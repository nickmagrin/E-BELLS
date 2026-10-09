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
    QFileDialog, QApplication
)

from core import config
from core.config import (
    BASE_DIR, PI, PARAMETRI_JSON_FILE, NOTE_FREQUENZE_DEFAULT,
    salva_tema_salvato, carica_parametri_salvati, carica_colori_led,
    calcola_parametri_campana, salva_file_parametri_json,
    applica_parametri_campana, crea_config_base_campana,
    cerca_file_documento, ottieni_pin_proposti_campana,
    suono_battacchio, SPINTA, RIPOSO
)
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
    verifica_compatibilita_scheda, rileva_scheda_selezionata
)

from ui.styles import genera_foglio_stile_globale
from ui.widgets.bell_panel import PannelloCampanaWidget
from ui.dialogs.process_dialogs import DialogCaricamento, DialogEstraiExe
from ui.dialogs.control_panel import FinestraPannelloControllo
from ui.dialogs.bell_manager import DialogAggiungiCampana, DialogRiordinaCampane
from ui.dialogs.wiring_dialog import DialogConfigurazioneCablaggio
from ui.dialogs.doc_viewer import DialogVisualizzaMarkdown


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

        carica_parametri_salvati()
        carica_colori_led()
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

        # Sottomenu "Tema" con selezione "Chiaro" o "Scuro"
        self.menu_tema = self.menu_impostazioni.addMenu("Tema")
        self.menu_tema.setStyleSheet(self.menu_impostazioni.styleSheet())
        self.menu_tema.setToolTip("Seleziona il tema visivo dell'applicazione (Chiaro o Scuro)")

        self.gruppo_azioni_tema = QActionGroup(self)
        self.gruppo_azioni_tema.setExclusive(True)

        self.azione_tema_chiaro = self.menu_tema.addAction("Chiaro")
        self.azione_tema_chiaro.setCheckable(True)
        self.gruppo_azioni_tema.addAction(self.azione_tema_chiaro)
        self.azione_tema_chiaro.triggered.connect(lambda: self.imposta_tema("chiaro"))

        self.azione_tema_scuro = self.menu_tema.addAction("Scuro")
        self.azione_tema_scuro.setCheckable(True)
        self.gruppo_azioni_tema.addAction(self.azione_tema_scuro)
        self.azione_tema_scuro.triggered.connect(lambda: self.imposta_tema("scuro"))

        self.btn_impostazioni.setMenu(self.menu_impostazioni)
        layout_top.addWidget(self.btn_impostazioni)

        # Pulsante Info con menu a tendina
        self.btn_info = QPushButton("ℹ Info")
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

        self.azione_info_intro = self.menu_info.addAction("Introduzione")
        self.azione_info_intro.triggered.connect(lambda: self.mostra_documento_md("README.md", "Introduzione"))

        self.azione_info_cablaggio = self.menu_info.addAction("Materiali e Cablaggio")
        self.azione_info_cablaggio.triggered.connect(lambda: self.mostra_documento_md("CABLAGGIO.md", "Cablaggio"))

        self.azione_info_codice = self.menu_info.addAction("Codice")
        self.azione_info_codice.triggered.connect(lambda: self.mostra_documento_md("Upgrade_Codice.md", "Codice"))

        self.menu_info.addSeparator()
        self.azione_info_altro = self.menu_info.addAction("Altro...")
        self.azione_info_altro.triggered.connect(self.apri_file_documento_personalizzato)

        self.btn_info.setMenu(self.menu_info)
        layout_top.addWidget(self.btn_info)

        layout_top.addStretch()
        layout_root.addLayout(layout_top)

        # Layout orizzontale principale per affiancare campane e pannello destro
        layout_master = QHBoxLayout()

        # 1. Zona sinistra: Area scrollabile per le campane (disposte su 1 o 2 file centrate)
        self.campane_box_layout = QVBoxLayout()
        self.campane_box_layout.setSpacing(10)
        self.campane_box_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.fila_sopra_layout = QHBoxLayout()
        self.fila_sopra_layout.setSpacing(8)
        self.fila_sopra_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.fila_sotto_layout = QHBoxLayout()
        self.fila_sotto_layout.setSpacing(8)
        self.fila_sotto_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.campane_box_layout.addLayout(self.fila_sopra_layout)
        self.campane_box_layout.addLayout(self.fila_sotto_layout)

        self.campane_layout = self.fila_sopra_layout

        self.campane_container = QWidget()
        self.campane_container.setLayout(self.campane_box_layout)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.campane_container)
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout_master.addWidget(self.scroll, stretch=1)

        # 2. Zona destra: Pannello Globale
        layout_destro = QVBoxLayout()
        layout_destro.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.label_titolo_destro = QLabel("<b>CONTROLLO<br>GLOBALE</b>")
        self.label_titolo_destro.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout_destro.addWidget(self.label_titolo_destro)

        # LED Sgancio
        self.led_sgancio = QLabel()
        self.led_sgancio.setFixedSize(20, 20)
        self.stato_sgancio_simulato = False
        
        layout_led = QHBoxLayout()
        self.lbl_sgancio_testo = QLabel("Sgancio:")
        layout_led.addWidget(self.lbl_sgancio_testo)
        layout_led.addWidget(self.led_sgancio)
        layout_led.addStretch()
        layout_destro.addLayout(layout_led)

        # Pulsante Sgancio
        self.btn_sgancio = QPushButton("Sgancio /\nRiaggancio")
        self.btn_sgancio.setMinimumHeight(45)
        self.btn_sgancio.setStyleSheet("background-color: #ffcc00; color: #000000; font-weight: bold;")
        self.btn_sgancio.clicked.connect(self.premi_pulsante_sgancio)
        layout_destro.addWidget(self.btn_sgancio)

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

        lbl_rimozione_titolo = QLabel("<b>RIMOZIONE<br>CAMPANE</b>")
        lbl_rimozione_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_rimozione_titolo.setStyleSheet("color: #dc2626; font-size: 8.5pt;")
        layout_rimozione.addWidget(lbl_rimozione_titolo)

        self.lbl_rimozione_conteggio = QLabel("Clicca sulla ✕\ndi una campana")
        self.lbl_rimozione_conteggio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_rimozione_conteggio.setStyleSheet("color: #7f1d1d; font-size: 8pt;")
        layout_rimozione.addWidget(self.lbl_rimozione_conteggio)

        self.btn_salva_rimozione = QPushButton("Salva modifiche")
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

        self.btn_annulla_rimozione = QPushButton("Annulla")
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
        layout_root.addLayout(layout_master, stretch=1)
        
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
        self.slider_zoom.setToolTip("Regola lo zoom dei riquadri delle campane (50% - 150%)")
        self.slider_zoom.valueChanged.connect(self.on_zoom_cambiato)
        layout_barra_inf.addWidget(self.slider_zoom)

        self.lbl_zoom_valore = QLabel("100%")
        self.lbl_zoom_valore.setObjectName("lbl_zoom_valore")
        self.lbl_zoom_valore.setFixedWidth(40)
        self.lbl_zoom_valore.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout_barra_inf.addWidget(self.lbl_zoom_valore)

        self.btn_reset_zoom = QPushButton("100%")
        self.btn_reset_zoom.setObjectName("btn_reset_zoom")
        self.btn_reset_zoom.setToolTip("Ripristina lo zoom dei riquadri al 100%")
        self.btn_reset_zoom.setFixedHeight(22)
        self.btn_reset_zoom.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset_zoom.clicked.connect(lambda: self.slider_zoom.setValue(100))
        layout_barra_inf.addWidget(self.btn_reset_zoom)

        layout_root.addWidget(self.barra_inferiore)

        self.setCentralWidget(widget_centrale)
        self.aggiorna_led_sgancio(False)

        self.resize(860, 580)
        self.imposta_tema(config.TEMA_ATTUALE)

        port = self.trova_arduino_port()
        connesso = False
        if port:
            connesso = self.connetti_seriale(port)

        if not connesso:
            self.attiva_modalita_offline()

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

    def imposta_tema(self, tema="chiaro"):
        """Imposta il tema 'chiaro' o 'scuro' per l'intera interfaccia grafica."""
        tema_norm = "scuro" if str(tema).strip().lower() == "scuro" else "chiaro"
        config.TEMA_ATTUALE = tema_norm
        salva_tema_salvato(tema_norm)

        if hasattr(self, 'azione_tema_chiaro'):
            self.azione_tema_chiaro.setChecked(tema_norm == "chiaro")
        if hasattr(self, 'azione_tema_scuro'):
            self.azione_tema_scuro.setChecked(tema_norm == "scuro")

        app_inst = QApplication.instance()
        if app_inst:
            app_inst.setStyleSheet(genera_foglio_stile_globale(tema_norm))

        if hasattr(self, 'btn_impostazioni') and hasattr(self, 'btn_info'):
            if tema_norm == "scuro":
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
            self.btn_impostazioni.setStyleSheet(stile_btn_top)
            self.btn_info.setStyleSheet(stile_btn_top)
            self.menu_impostazioni.setStyleSheet(stile_menu)
            self.menu_info.setStyleSheet(stile_menu)
            if hasattr(self, 'menu_carica_codice'):
                self.menu_carica_codice.setStyleSheet(stile_menu)
            if hasattr(self, 'menu_tema'):
                self.menu_tema.setStyleSheet(stile_menu)

        if hasattr(self, 'label_titolo_destro'):
            self.label_titolo_destro.setStyleSheet("font-size: 11pt; color: #f8fafc;" if tema_norm == "scuro" else "font-size: 11pt; color: #0f172a;")

        if hasattr(self, 'lbl_sgancio_testo'):
            self.lbl_sgancio_testo.setStyleSheet("color: #e2e8f0;" if tema_norm == "scuro" else "color: #0f172a;")

        if hasattr(self, 'scroll') and hasattr(self, 'campane_container'):
            bg_scroll = "#0f172a" if tema_norm == "scuro" else "#f8fafc"
            self.scroll.setStyleSheet(f"background-color: {bg_scroll}; border: none;")
            self.campane_container.setStyleSheet(f"background-color: {bg_scroll};")

        if hasattr(self, 'frame_rimozione'):
            if tema_norm == "scuro":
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

        if hasattr(self, 'barra_inferiore'):
            if tema_norm == "scuro":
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
                    self.lbl_zoom_valore.setStyleSheet("color: #93c5fd; font-size: 8.5pt; font-weight: bold;")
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
                    self.lbl_zoom_valore.setStyleSheet("color: #2563eb; font-size: 8.5pt; font-weight: bold;")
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

    def aggiungi_pulsante_barra_inferiore(self, pulsante):
        """Aggiunge un pulsante nell'area sinistra della barra inferiore."""
        if hasattr(self, 'layout_pulsanti_inferiori'):
            self.layout_pulsanti_inferiori.addWidget(pulsante)

    def on_zoom_cambiato(self, valore):
        """Aggiorna la percentuale di zoom e applica la scala a tutti i riquadri delle campane."""
        if hasattr(self, 'lbl_zoom_valore'):
            self.lbl_zoom_valore.setText(f"{valore}%")

        scala_base = getattr(self, 'scala_base_campane', 0.72)
        scala_effettiva = scala_base * (valore / 100.0)

        for pw in self.campane_widgets.values():
            if hasattr(pw, 'imposta_scala'):
                pw.imposta_scala(scala_effettiva)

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
            pw = PannelloCampanaWidget(i, self.dispatch_comando, scala=scala_effettiva, nome_campana=nome_i, freq_hz=freq_i, on_rinomina_callback=self.rinomina_campana)
            self.campane_widgets[i] = pw
            
            if self.is_offline:
                cfg_idx = min(i, len(config.CAMPANE_CONFIG) - 1)
                self.campane_simulate[i] = CampanaSimulata(cfg_idx)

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
        usa_due_file = (num_campane >= 4) and (self.isMaximized() or (self.height() >= 650 and self.width() >= 650))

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

    def dispatch_comando(self, ig, cmd):
        """Inoltra la pressione di un pulsante alla campana simulata o via seriale."""
        if self.is_offline:
            if self.stato_sgancio_simulato:
                return
            if ig in self.campane_simulate:
                self.campane_simulate[ig].elabora_comando(cmd)
        else:
            if self.serial_thread:
                self.serial_thread.send_cmd(ig, cmd)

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
            if campana.suona_tocco and suono_battacchio:
                suono_battacchio.play()
                
        sganciato_int = 1 if self.stato_sgancio_simulato else 0
        self.aggiorna_stato_generale(stati_dict, sganciato_int)

    def aggiorna_stato_generale(self, stati_dict, sganciato):
        """Aggiorna lo stato di sgancio e inoltra le coordinate angolari a ciascun pannello."""
        self.aggiorna_led_sgancio(bool(sganciato))
        for ic, dati in stati_dict.items():
            if ic in self.campane_widgets:
                self.campane_widgets[ic].aggiorna_dati(
                    dati['theta'], 
                    dati['theta_reale'], 
                    dati['ampiezza'], 
                    dati['stato']
                )

    def aggiorna_led_sgancio(self, attivo):
        """Imposta lo stile grafico per il LED di sgancio globale."""
        if attivo:
            self.led_sgancio.setStyleSheet("background-color: red; border-radius: 10px; border: 2px solid darkred;")
        else:
            self.led_sgancio.setStyleSheet("background-color: lightgray; border-radius: 10px; border: 1px solid gray;")

    def premi_pulsante_sgancio(self):
        """Gestisce il click sul pulsante di sgancio/riaggancio."""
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
                    campana.fase_angolare = -math.pi / 2.0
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

    def connetti_seriale(self, port):
        """Tenta di aprire la connessione seriale con Arduino sulla porta indicata."""
        for tentativo in range(3):
            try:
                self.serial_thread = SerialThread(port)
                self.serial_thread.data_received.connect(self.aggiorna_stato_generale)
                self.serial_thread.num_campanes_received.connect(self.crea_campane_dinamicamente)
                self.serial_thread.connection_lost.connect(self.attiva_modalita_offline)
                self.serial_thread.start()
                self.setWindowTitle(f"EBells26 - Connesso ({port})")
                self.is_offline = False
                if hasattr(self, 'timer_fisica') and self.timer_fisica and self.timer_fisica.isActive():
                    self.timer_fisica.stop()
                self.campane_simulate.clear()
                return True
            except Exception:
                time.sleep(0.5)
        return False

    def attiva_modalita_offline(self):
        """Attiva la modalità offline con fisica simulata (metronomo interno a 50Hz)."""
        print("Nessun hardware rilevato (o disconnesso). Avvio motore fisico simulato (Offline).")
        self.setWindowTitle("EBells26 - SIMULAZIONE OFFLINE")
        self.is_offline = True
        if not self.campane_widgets:
            self.crea_campane_dinamicamente(len(config.CAMPANE_CONFIG))
        if self.timer_fisica is None:
            self.timer_fisica = QTimer(self)
            self.timer_fisica.timeout.connect(self.tick_fisica_simulata)
        if not self.timer_fisica.isActive():
            self.timer_fisica.start(20)

    def avvia_caricamento_codice(self, tipo_scheda="MEGA"):
        """Avvia la procedura di compilazione e caricamento del firmware per la scheda specificata."""
        if hasattr(self, 'upload_thread') and self.upload_thread is not None and self.upload_thread.isRunning():
            QMessageBox.warning(self, "Operazione in corso", "Un caricamento firmware è già in corso.")
            return

        is_compatibile, titolo_err, msg_err = verifica_compatibilita_scheda(tipo_scheda, config.CAMPANE_CONFIG)
        if not is_compatibile:
            QMessageBox.critical(self, titolo_err, msg_err)
            return

        trovata, porta_scheda, tutte_porte, msg_non_trovata = rileva_scheda_selezionata(tipo_scheda)
        if not trovata:
            QMessageBox.critical(
                self,
                f"Scheda Non Trovata - Arduino {tipo_scheda}",
                f"🔌 SCHEDA NON TROVATA: Arduino {tipo_scheda}\n\n"
                f"La scheda selezionata (Arduino {tipo_scheda}) non è stata rilevata su nessuna porta USB o seriale del computer.\n\n"
                f"{msg_non_trovata}\n\n"
                f"VERIFICHE SUGGERITE:\n"
                f"1. Verifica che il cavo USB di Arduino {tipo_scheda} sia collegato saldamente al PC.\n"
                f"2. Assicurati che la scheda sia accesa (LED di alimentazione ON acceso).\n"
                f"3. Verifica che i driver USB corretti siano installati (es. driver CH340 per cloni).\n"
                f"4. Assicurati che la porta COM non sia bloccata da un'altra applicazione (es. monitor seriale o terminale)."
            )
            return

        pio_exe = trova_eseguibile_pio()
        if not pio_exe:
            risp = QMessageBox.question(
                self,
                "PlatformIO Non Trovato",
                "Impossibile individuare automaticamente l'eseguibile di PlatformIO ('pio.exe').\n\n"
                "Vuoi selezionare manualmente il percorso del file eseguibile?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if risp == QMessageBox.StandardButton.Yes:
                file_scelto, _ = QFileDialog.getOpenFileName(
                    self,
                    "Seleziona pio.exe",
                    os.path.expanduser("~"),
                    "Eseguibile (*pio*.exe pio);;Tutti i file (*.*)"
                )
                if file_scelto and os.path.isfile(file_scelto):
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

        project_dir = BASE_DIR
        mappa_env = {
            "MEGA": "ebells26_mega",
            "UNO": "ebells26",
            "DUE": "ebells26_due"
        }
        pio_env = mappa_env.get(tipo_scheda, "ebells26_mega")

        self.upload_thread = UploadThread(pio_exe, project_dir, pio_env=pio_env, upload_port=porta_scheda)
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

    def tenta_riconnessione_dopo_upload(self):
        """Cerca la porta seriale della scheda dopo l'upload e stabilisce la comunicazione."""
        port = self.trova_arduino_port()
        if port and self.connetti_seriale(port):
            print(f"Scheda riconnessa con successo su {port}.")
            if hasattr(self, 'dialog_upload') and self.dialog_upload and self.dialog_upload.isVisible():
                self.dialog_upload.append_log(f">>> Connessione seriale stabilita con successo su {port}!\n")
        else:
            print("Scheda non rilevata dopo il caricamento. Rimanendo in offline.")
            if hasattr(self, 'dialog_upload') and self.dialog_upload and self.dialog_upload.isVisible():
                self.dialog_upload.append_log(">>> ATTENZIONE: Porta seriale Arduino non rilevata o occupata.\n>>> La GUI rimane in modalità offline (sarà possibile ritentare o ricaricare).\n")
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
            "Campana Aggiunta",
            f"Campana {nuovo_id + 1} aggiunta con successo!\n\n"
            f"• Motore: {mot_scelto}\n"
            "• Parametri salvati in parametri_campane.json\n"
            "• File include/campane.h aggiornato\n"
            f"• File CABLAGGIO.md aggiornato con motore e pin assegnati:\n"
            f"  - STEP: {pins.get('step', '-')}, DIR: {pins.get('dir', '-')}, EN: {pins.get('en', '-')}\n"
            f"  - Pulsanti: P1={pins.get('p1', '-')}, P2={pins.get('p2', '-')}, P3={pins.get('p3', '-')}, P4={pins.get('p4', '-')}\n"
            f"• Bilancio potenza aggiornato: ~{tot_w:.0f} W (~{tot_a:.2f} A @ 24V)\n"
            "• Nuova campana integrata nel quadro di comando e nella simulazione fisica.\n\n"
            "Puoi ora controllarla direttamente dalla finestra principale\n"
            "o caricare il nuovo firmware sulla scheda tramite 'Carica codice'."
        )

        if supera_singolo:
            eccedenza = tot_w - 240.0
            QMessageBox.warning(
                self,
                "Alimentatore Aggiuntivo Richiesto!",
                f"⚠️ ATTENZIONE: POTENZA ECCESSIVA PER UN SINGOLO ALIMENTATORE!\n\n"
                f"Con l'aggiunta di Campana {nuovo_id + 1}, la potenza complessiva richiesta a pieno regime è salita a ~{tot_w:.0f} W (~{tot_a:.2f} A a 24V).\n"
                f"Un singolo alimentatore da 24V 10A (240 W) non è più sufficiente (+{eccedenza:.0f} W oltre la potenza nominale).\n\n"
                "⚡ AZIONE RICHIESTA:\n"
                "1. È necessario aggiungere un SECONDO ALIMENTATORE da 24V 10A.\n"
                "2. Consulta il file CABLAGGIO.md (dal pulsante 'Info ➔ Cablaggio') per visionare il nuovo:\n"
                "   'Schema di Cablaggio con 2 Alimentatori 24V 10A (GND Comune a Stella)'\n\n"
                "⚠️ AVVERTENZA: Non collegare mai le linee positive +24V in parallelo tra loro! Mantenere i rami positivi separati e unire unicamente i riferimenti GND verso Arduino Mega."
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
            "Campana Rinominata",
            f"Campana {id_campana + 1} rinominata con successo in:\n<b>'{nuovo_nome}'</b>\n\n"
            "Le modifiche sono state salvate in tutti i file di progetto:\n"
            "• parametri_campane.json\n"
            "• include/campane.h\n"
            "• CABLAGGIO.md"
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
            self.lbl_rimozione_conteggio.setText("Clicca sulla ✕\ndi una campana")
            self.btn_salva_rimozione.setText("Salva modifiche")
        elif n == 1:
            self.lbl_rimozione_conteggio.setText("<b>1</b> campana\nselezionata")
            self.btn_salva_rimozione.setText("Salva modifiche (1)")
        else:
            self.lbl_rimozione_conteggio.setText(f"<b>{n}</b> campane\nselezionate")
            self.btn_salva_rimozione.setText(f"Salva modifiche ({n})")

    def conferma_e_rimuovi_campane_selezionate(self):
        """Verifica la selezione e richiede conferma all'utente prima dell'eliminazione."""
        selezionati = [i for i, w in self.campane_widgets.items() if w.is_selezionata_per_rimozione()]
        if not selezionati:
            QMessageBox.information(
                self,
                "Nessuna selezione",
                "Non hai selezionato alcuna campana da rimuovere.\n"
                "Clicca sulla '✕' in alto a destra nel riquadro delle campane che desideri eliminare."
            )
            return

        if len(selezionati) >= len(config.CAMPANE_CONFIG):
            QMessageBox.warning(
                self,
                "Operazione non consentita",
                "Non puoi rimuovere tutte le campane.\n"
                "Il campanile deve contenere almeno una campana configurata."
            )
            return

        nomi_campane = [f"Campana {i + 1}" for i in sorted(selezionati)]
        elenco = "\n".join([f"• {nome}" for nome in nomi_campane])

        risp = QMessageBox.question(
            self,
            "Conferma Rimozione Campane",
            f"Sei sicuro di voler rimuovere le seguenti campane?\n\n{elenco}\n\n"
            "Questa operazione rimuoverà definitivamente i parametri, aggiornerà il codice sorgente "
            "(include/campane.h) e rimuoverà le relative voci da CABLAGGIO.md.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if risp != QMessageBox.StandardButton.Yes:
            return

        self.esegui_rimozione_campane(selezionati)

    def esegui_rimozione_campane(self, indici_da_rimuovere):
        """Rimuove le campane selezionate da memoria, JSON, include/campane.h e CABLAGGIO.md."""
        indici_ordinati = sorted(indici_da_rimuovere, reverse=True)
        nomi_campane = [f"Campana {i + 1}" for i in sorted(indici_da_rimuovere)]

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
            "Campane Rimosse",
            f"Campane rimosse con successo: {', '.join(nomi_campane)}\n\n"
            "• File parametri_campane.json aggiornato\n"
            "• File include/campane.h aggiornato\n"
            f"• File CABLAGGIO.md aggiornato (nuovo bilancio di potenza: ~{tot_w:.0f} W / {tot_a:.2f} A)\n"
            "• Quadro di comando aggiornato\n\n"
            "Puoi caricare il nuovo firmware sulla scheda tramite 'Carica codice'."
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
            "Campane Riordinate",
            "Disposizione delle campane salvata con successo!\n\n"
            f"Nuova disposizione nel quadro comandi:\n{elenco_str}\n\n"
            "• Le campane sono state rinominate sequenzialmente (Campana 1, Campana 2, ...)\n"
            "• Parametri fisici e frequenze associati alla nuova sequenza\n"
            "• File parametri_campane.json e include/campane.h aggiornati\n"
            f"• Bilancio potenza verificato: ~{tot_w:.0f} W (~{tot_a:.2f} A @ 24V)\n"
            "• Finestra principale e simulazione fisica aggiornate."
        )

    def avvia_estrazione_exe(self):
        """Avvia la procedura di compilazione ed estrazione del file eseguibile .exe con PyInstaller."""
        if hasattr(self, 'build_exe_thread') and self.build_exe_thread is not None and self.build_exe_thread.isRunning():
            QMessageBox.warning(self, "Operazione in corso", "La creazione dell'eseguibile è già in corso.")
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

    def mostra_documento_md(self, nome_file, titolo, percorso_diretto=None):
        """Apre una finestra pop-up per leggere il file specificato in formato Markdown."""
        if percorso_diretto and os.path.isfile(percorso_diretto):
            percorso = percorso_diretto
        else:
            percorso = cerca_file_documento(nome_file)

        if not percorso or not os.path.isfile(percorso):
            QMessageBox.warning(
                self,
                "File non trovato",
                f"Il file di documentazione '{nome_file}' non è stato trovato nella cartella dell'applicazione.\n\n"
                f"Percorso di ricerca principale:\n{os.path.join(BASE_DIR, nome_file)}"
            )
            return

        try:
            with open(percorso, "r", encoding="utf-8", errors="replace") as f:
                contenuto = f.read()
        except Exception as e:
            QMessageBox.warning(
                self,
                "Errore lettura file",
                f"Impossibile leggere il file '{nome_file}':\n{e}"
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

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.riorganizza_griglia_campane()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self.riorganizza_griglia_campane()

    def closeEvent(self, event):
        """Intercetta la chiusura della finestra per arrestare in sicurezza tutti i thread."""
        if hasattr(self, 'dialog_pannello_controllo') and self.dialog_pannello_controllo:
            self.dialog_pannello_controllo.close()
        if hasattr(self, 'dialog_cablaggio') and self.dialog_cablaggio:
            self.dialog_cablaggio.close()
        if hasattr(self, 'dialog_aggiungi_campana') and self.dialog_aggiungi_campana:
            self.dialog_aggiungi_campana.close()
        if hasattr(self, 'dialog_riordina_campane') and self.dialog_riordina_campane:
            self.dialog_riordina_campane.close()
        if hasattr(self, 'dialogs_documentazione'):
            for d in self.dialogs_documentazione.values():
                if d:
                    d.close()
        if hasattr(self, 'build_exe_thread') and self.build_exe_thread is not None and self.build_exe_thread.isRunning():
            self.build_exe_thread.annulla()
            self.build_exe_thread.wait(1000)
        if hasattr(self, 'upload_thread') and self.upload_thread is not None and self.upload_thread.isRunning():
            self.upload_thread.annulla()
            self.upload_thread.wait(1000)
        if hasattr(self, 'serial_thread') and self.serial_thread is not None and self.serial_thread.isRunning():
            self.serial_thread.stop()
        event.accept()
