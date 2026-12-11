"""
EBells26 - Dialog e Riquadri di Configurazione Cablaggio Arduino Mega
Contiene:
- PannelloCablaggioCampanaWidget: Riquadro compatto per visualizzare e configurare i pin di una singola campana
- DialogConfigurazioneCablaggio: Finestra per configurare interattivamente tutti i pin con layout Arduino Mega
"""

from PyQt6.QtCore import Qt, QEvent, QSize
from PyQt6.QtWidgets import (
    QDialog, QFrame, QVBoxLayout, QHBoxLayout, QLabel,
    QGroupBox, QFormLayout, QComboBox, QWidget, QScrollArea,
    QPushButton, QMessageBox, QSizePolicy
)

from core import config
from core.locale import tr
from core.config import (
    NOTE_FREQUENZE_DEFAULT, CAMPANE_CONFIG, PIN_DEFAULT_BASE_CAMPANE,
    PIN_MEGA_TUTTI, formatta_pin_standard, ottieni_pin_proposti_campana,
    calcola_parametri_campana, salva_file_parametri_json,
    PIN_OLED_FIXED, PIN_SD_FIXED, PIN_OLED_BTN_DEFAULT, salva_oled_pins_json
)
from core.codegen import (
    aggiorna_tutti_pin_in_cablaggio_md,
    aggiorna_pin_in_main_cpp
)
from ui.widgets.arduino_mega_view import SchedaArduinoMegaWidget
from ui.base_dialog import chiedi_salvataggio_modifiche


class PannelloCablaggioCampanaWidget(QFrame):
    """Riquadro compatto per visualizzare e configurare i pin di una singola campana."""
    def __init__(self, idx, cfg, on_pin_changed_callback, parent_dialog, parent=None):
        super().__init__(parent)
        self.idx = idx
        self.cfg = cfg
        self.parent_dialog = parent_dialog
        self.nome_base = cfg.get("nome", f"{tr('campana')} {idx + 1}")
        self.freq = cfg.get("freq_hz", NOTE_FREQUENZE_DEFAULT[idx] if idx < len(NOTE_FREQUENZE_DEFAULT) else 659)
        self.rid = int(cfg.get("rapportoRiduzione", 4.0))

        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setObjectName("riquadro_cablaggio")
        self.setMinimumWidth(180)
        self.setMaximumWidth(360)
        self.setMaximumHeight(420)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.ha_conflitto = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        # Intestazione Campana
        self.lbl_titolo = QLabel(f"<b>{self.nome_base}</b>")
        self.lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_titolo)

        self.lbl_sottotitolo = QLabel(f"{self.freq} Hz | {tr('riordina_riduzione')} {self.rid}:1")
        self.lbl_sottotitolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_sottotitolo)

        # Ottieni i pin attuali
        pins_attuali = self.parent_dialog.ottieni_pin_iniziali_campana(idx, cfg)

        # Gruppo Driver Motore Stepper
        self.grp_motore = QGroupBox(tr("cablaggio_driver_stepper"))
        lay_motore = QFormLayout(self.grp_motore)
        lay_motore.setContentsMargins(6, 10, 6, 6)
        lay_motore.setSpacing(4)

        self.combo_step = self.parent_dialog._crea_combo_pin(pins_attuali.get("step", "D2"))
        self.combo_dir  = self.parent_dialog._crea_combo_pin(pins_attuali.get("dir", "D5"))
        self.combo_en   = self.parent_dialog._crea_combo_pin(pins_attuali.get("en", "D8"))

        lay_motore.addRow("STEP:", self.combo_step)
        lay_motore.addRow("DIR:", self.combo_dir)
        lay_motore.addRow("EN:", self.combo_en)
        layout.addWidget(self.grp_motore)

        # Gruppo Pulsanti di Comando
        self.grp_pulsanti = QGroupBox(tr("cablaggio_pulsanti"))
        lay_pulsanti = QFormLayout(self.grp_pulsanti)
        lay_pulsanti.setContentsMargins(6, 10, 6, 6)
        lay_pulsanti.setSpacing(4)

        self.combo_p1 = self.parent_dialog._crea_combo_pin(pins_attuali.get("p1", "A0"))
        self.combo_p2 = self.parent_dialog._crea_combo_pin(pins_attuali.get("p2", "A1"))
        self.combo_p3 = self.parent_dialog._crea_combo_pin(pins_attuali.get("p3", "A2"))
        self.combo_p4 = self.parent_dialog._crea_combo_pin(pins_attuali.get("p4", "A3"))

        self.lbl_p1 = QLabel(f"P1 ({tr('stato_distesa').upper()}):")
        self.lbl_p2 = QLabel(f"P2 ({tr('stato_salita').upper()}):")
        self.lbl_p3 = QLabel(f"P3 ({tr('stato_concerto').upper()}):")
        self.lbl_p4 = QLabel(f"P4 ({tr('stato_calata').upper()}):")
        lay_pulsanti.addRow(self.lbl_p1, self.combo_p1)
        lay_pulsanti.addRow(self.lbl_p2, self.combo_p2)
        lay_pulsanti.addRow(self.lbl_p3, self.combo_p3)
        lay_pulsanti.addRow(self.lbl_p4, self.combo_p4)
        layout.addWidget(self.grp_pulsanti)

        self.ha_conflitto = False
        self.imposta_tema()

    def sizeHint(self):
        return QSize(260, 390)

    def ottieni_dict_combos(self):
        return {
            "step": self.combo_step,
            "dir": self.combo_dir,
            "en": self.combo_en,
            "p1": self.combo_p1,
            "p2": self.combo_p2,
            "p3": self.combo_p3,
            "p4": self.combo_p4,
        }

    def imposta_stile_base(self, conflitto=False):
        self.ha_conflitto = conflitto
        self.imposta_tema(getattr(self, 'tema', config.TEMA_ATTUALE))

    def set_conflitto(self, ha_conflitto):
        self.ha_conflitto = ha_conflitto
        self.imposta_tema(getattr(self, 'tema', config.TEMA_ATTUALE))

    def imposta_tema(self, tema=None):
        """Aggiorna lo stile del riquadro cablaggio in base al tema chiaro, notte o scuro."""
        t = str(tema).strip().lower() if tema else config.TEMA_ATTUALE
        if t in ("notte", "night"):
            self.tema = "notte"
        elif t in ("scuro", "dark", "nero", "black"):
            self.tema = "scuro"
        else:
            self.tema = "chiaro"

        if getattr(self, 'ha_conflitto', False):
            if self.tema == "scuro":
                bg_col = "#2a0808"
                lbl_col = "#ffffff"
                col_tit = "#ef4444"
            elif self.tema == "notte":
                bg_col = "#450a0a"
                lbl_col = "#f8fafc"
                col_tit = "#ef4444"
            else:
                bg_col = "#fef2f2"
                lbl_col = "#0f172a"
                col_tit = "#b91c1c"

            self.setStyleSheet(f"""
                QFrame#riquadro_cablaggio {{
                    border: 2px solid #ef4444;
                    border-radius: 8px;
                    background-color: {bg_col};
                }}
                QLabel {{ color: {lbl_col}; }}
            """)
            if hasattr(self, 'lbl_titolo'):
                self.lbl_titolo.setText(f"<b>⚠️ {self.nome_base}</b>")
                self.lbl_titolo.setStyleSheet(f"font-size: 10pt; color: {col_tit};")
        else:
            if self.tema == "scuro":
                bg_col = "#141414"
                bordo_col = "#2e2e2e"
                lbl_col = "#ffffff"
                col_tit = "#ffffff"
            elif self.tema == "notte":
                bg_col = "#1e293b"
                bordo_col = "#334155"
                lbl_col = "#f8fafc"
                col_tit = "#60a5fa"
            else:
                bg_col = "#f8fafc"
                bordo_col = "#cbd5e1"
                lbl_col = "#0f172a"
                col_tit = "#1e40af"

            self.setStyleSheet(f"""
                QFrame#riquadro_cablaggio {{
                    border: 2px solid {bordo_col};
                    border-radius: 8px;
                    background-color: {bg_col};
                }}
                QLabel {{ color: {lbl_col}; }}
            """)
            if hasattr(self, 'lbl_titolo'):
                self.lbl_titolo.setText(f"<b>{self.nome_base}</b>")
                self.lbl_titolo.setStyleSheet(f"font-size: 10pt; color: {col_tit};")

        col_sub = "#a3a3a3" if self.tema == "scuro" else ("#94a3b8" if self.tema == "notte" else "#64748b")
        if hasattr(self, 'lbl_sottotitolo'):
            self.lbl_sottotitolo.setStyleSheet(f"color: {col_sub}; font-size: 7.5pt; font-weight: bold;")

        col_grp = "#ffffff" if self.tema == "scuro" else ("#f8fafc" if self.tema == "notte" else "#0f172a")
        if hasattr(self, 'grp_motore'):
            self.grp_motore.setStyleSheet(f"QGroupBox {{ font-weight: bold; font-size: 8pt; color: {col_grp}; }}")
        if hasattr(self, 'grp_pulsanti'):
            self.grp_pulsanti.setStyleSheet(f"QGroupBox {{ font-weight: bold; font-size: 8pt; color: {col_grp}; }}")

    def retranslate_ui(self):
        """Aggiorna i testi del riquadro cablaggio al cambio lingua."""
        if hasattr(self, 'lbl_sottotitolo'):
            self.lbl_sottotitolo.setText(f"{self.freq} Hz | {tr('riordina_riduzione')} {self.rid}:1")
        if hasattr(self, 'grp_motore'):
            self.grp_motore.setTitle(tr("cablaggio_driver_stepper"))
        if hasattr(self, 'grp_pulsanti'):
            self.grp_pulsanti.setTitle(tr("cablaggio_pulsanti"))
        if hasattr(self, 'lbl_p1'):
            self.lbl_p1.setText(f"P1 ({tr('stato_distesa').upper()}):")
        if hasattr(self, 'lbl_p2'):
            self.lbl_p2.setText(f"P2 ({tr('stato_salita').upper()}):")
        if hasattr(self, 'lbl_p3'):
            self.lbl_p3.setText(f"P3 ({tr('stato_concerto').upper()}):")
        if hasattr(self, 'lbl_p4'):
            self.lbl_p4.setText(f"P4 ({tr('stato_calata').upper()}):")


class DialogConfigurazioneCablaggio(QDialog):
    """Finestra pop-up per configurare interattivamente i pin di tutte le campane su Arduino Mega."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("cablaggio_titolo_finestra"))
        self.resize(1180, 700)
        self.setMinimumSize(1000, 600)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)

        self.combos_campane = []  # Lista di dict per ciascuna campana con i relativi QComboBox
        self.combo_servizi = {}
        self.widgets_cablaggio = []
        self._stato_iniziale = None
        self._forza_chiusura = False

        layout_principale = QHBoxLayout(self)
        layout_principale.setContentsMargins(14, 14, 14, 14)
        layout_principale.setSpacing(16)

        # 1. ZONA SINISTRA: Rappresentazione grafica interattiva della scheda Arduino Mega
        box_scheda = QVBoxLayout()
        box_scheda.setSpacing(8)

        is_scuro = (config.TEMA_ATTUALE in ("scuro", "notte"))
        self.lbl_titolo_scheda = QLabel(f"<b>{tr('cablaggio_titolo_scheda')}</b>")
        self.lbl_titolo_scheda.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box_scheda.addWidget(self.lbl_titolo_scheda)

        self.scheda_widget = SchedaArduinoMegaWidget(self)
        box_scheda.addWidget(self.scheda_widget, stretch=1)

        layout_principale.addLayout(box_scheda, stretch=1)

        # 2. ZONA DESTRA: Pannello configurazione pin, legenda, status, campane e pulsante Salva
        box_destro = QVBoxLayout()
        box_destro.setSpacing(8)

        self.lbl_titolo_conf = QLabel(f"<b>{tr('cablaggio_titolo_conf')}</b>")
        box_destro.addWidget(self.lbl_titolo_conf)

        self.lbl_info = QLabel(tr("cablaggio_info"))
        self.lbl_info.setWordWrap(True)
        box_destro.addWidget(self.lbl_info)

        # Box Legenda colori e status
        layout_leg_status = QHBoxLayout()
        layout_leg_status.setSpacing(8)

        self.box_legenda = QFrame()
        layout_leg = QHBoxLayout(self.box_legenda)
        layout_leg.setContentsMargins(6, 3, 6, 3)

        lbl_leg_blu = QLabel(f"🔵 <b>{tr('cablaggio_occupato')}</b>")
        lbl_leg_blu.setStyleSheet("color: #1d4ed8; font-size: 8pt;")
        layout_leg.addWidget(lbl_leg_blu)

        lbl_leg_rosso = QLabel(f"🔴 <b>{tr('cablaggio_conflitto')}</b>")
        lbl_leg_rosso.setStyleSheet("color: #b91c1c; font-size: 8pt;")
        layout_leg.addWidget(lbl_leg_rosso)

        self.lbl_leg_grigio = QLabel(f"⚪ <b>{tr('cablaggio_libero')}</b>")
        layout_leg.addWidget(self.lbl_leg_grigio)

        layout_leg_status.addWidget(self.box_legenda)

        self.lbl_conteggio_pin = QLabel(tr("cablaggio_pin_usati", usati=0, totali=70))
        layout_leg_status.addWidget(self.lbl_conteggio_pin, alignment=Qt.AlignmentFlag.AlignRight)

        box_destro.addLayout(layout_leg_status)

        # Banner di stato conflitti
        self.lbl_stato_conflitti = QLabel(tr("cablaggio_nessun_conflitto"))
        box_destro.addWidget(self.lbl_stato_conflitti)

        # Barra Servizi Comuni (Buzzer, Sgancio, OLED I2C, SD SPI, 4 Pulsanti OLED)
        self.box_servizi = QFrame()
        lay_serv_outer = QVBoxLayout(self.box_servizi)
        lay_serv_outer.setContentsMargins(8, 6, 8, 6)
        lay_serv_outer.setSpacing(4)

        lay_serv = QHBoxLayout()
        lay_serv.setSpacing(8)

        self.lbl_titolo_serv = QLabel(f"<b>{tr('cablaggio_servizi')}</b>")
        lay_serv.addWidget(self.lbl_titolo_serv)

        combo_buzzer = self._crea_combo_pin("D9")
        lay_serv.addWidget(QLabel("Buzzer:"))
        lay_serv.addWidget(combo_buzzer)

        combo_sgancio = self._crea_combo_pin("A5")
        lay_serv.addWidget(QLabel("LED Sgancio:"))
        lay_serv.addWidget(combo_sgancio)

        lbl_oled_hw = QLabel(f"OLED I2C: <b>{PIN_OLED_FIXED['sda']}/{PIN_OLED_FIXED['scl']}</b>")
        lay_serv.addWidget(lbl_oled_hw)
        lbl_sd_hw = QLabel(f"SD SPI: <b>{PIN_SD_FIXED['miso']}–{PIN_SD_FIXED['cs']}</b>")
        lay_serv.addWidget(lbl_sd_hw)
        lay_serv.addStretch()

        lay_oled_btns = QHBoxLayout()
        lay_oled_btns.setSpacing(6)
        lay_oled_btns.addWidget(QLabel("<b>OLED Buttons:</b>"))
        oled_defaults = getattr(config, "OLED_BTN_PINS", PIN_OLED_BTN_DEFAULT)
        combo_oled = []
        for idx_ob in range(4):
            cb_ob = self._crea_combo_pin(oled_defaults[idx_ob] if idx_ob < len(oled_defaults) else PIN_OLED_BTN_DEFAULT[idx_ob])
            lay_oled_btns.addWidget(QLabel(f"B{idx_ob + 1}:"))
            lay_oled_btns.addWidget(cb_ob)
            combo_oled.append(cb_ob)
        lay_oled_btns.addStretch()

        lay_serv_outer.addLayout(lay_serv)
        lay_serv_outer.addLayout(lay_oled_btns)

        self.combo_servizi = {
            "buzzer": combo_buzzer,
            "sgancio": combo_sgancio,
            "oled_b1": combo_oled[0],
            "oled_b2": combo_oled[1],
            "oled_b3": combo_oled[2],
            "oled_b4": combo_oled[3],
        }
        box_destro.addWidget(self.box_servizi)

        # Area scrollabile con i riquadri delle campane (disposte su 1 o 2 file)
        self.campane_box_layout = QVBoxLayout()
        self.campane_box_layout.setSpacing(10)
        self.campane_box_layout.setContentsMargins(4, 4, 4, 4)

        self.fila_sopra_layout = QHBoxLayout()
        self.fila_sopra_layout.setSpacing(10)

        self.fila_sotto_layout = QHBoxLayout()
        self.fila_sotto_layout.setSpacing(10)

        self.campane_box_layout.addLayout(self.fila_sopra_layout)
        self.campane_box_layout.addLayout(self.fila_sotto_layout)

        self.campane_container = QWidget()
        self.campane_container.setLayout(self.campane_box_layout)

        self.scroll_campane = QScrollArea()
        self.scroll_campane.setWidget(self.campane_container)
        self.scroll_campane.setWidgetResizable(True)
        self.scroll_campane.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box_destro.addWidget(self.scroll_campane, stretch=1)

        # Genera i riquadri per ciascuna campana configurata
        for idx, cfg in enumerate(config.CAMPANE_CONFIG):
            w = PannelloCablaggioCampanaWidget(idx, cfg, self.aggiorna_stato_conflitti, self)
            self.widgets_cablaggio.append(w)
            self.combos_campane.append(w.ottieni_dict_combos())

        self.riorganizza_griglia_campane(forza=True)

        # Barra pulsanti inferiore destra
        layout_bot = QHBoxLayout()
        layout_bot.setSpacing(10)

        self.btn_default = QPushButton(tr("ctrl_default"))
        self.btn_default.setFixedHeight(34)
        self.btn_default.clicked.connect(self.ripristina_default)
        layout_bot.addWidget(self.btn_default)

        layout_bot.addStretch()

        self.btn_annulla = QPushButton(tr("btn_annulla"))
        self.btn_annulla.setFixedHeight(34)
        self.btn_annulla.clicked.connect(self.close)
        layout_bot.addWidget(self.btn_annulla)

        self.btn_salva = QPushButton(tr("cablaggio_salva"))
        self.btn_salva.setFixedHeight(34)
        self.btn_salva.setStyleSheet("""
            QPushButton {
                background-color: #16a34a;
                color: #ffffff;
                font-weight: bold;
                font-size: 9pt;
                border-radius: 4px;
                padding: 4px 20px;
            }
            QPushButton:hover {
                background-color: #15803d;
            }
        """)
        self.btn_salva.clicked.connect(self.salva_configurazione)
        layout_bot.addWidget(self.btn_salva)

        box_destro.addLayout(layout_bot)
        layout_principale.addLayout(box_destro, stretch=1)

        self.imposta_tema()

        # Aggiorna lo stato iniziale della scheda e dei pin
        self.aggiorna_stato_conflitti()
        self._stato_iniziale = self.ottieni_stato_cablaggio()
        self._forza_chiusura = False

    def ottieni_stato_cablaggio(self):
        """Cattura lo stato corrente di tutti i combobox pin campane e servizi comuni."""
        campane = []
        for dict_cb in self.combos_campane:
            campane.append({ruolo: cb.currentText() for ruolo, cb in dict_cb.items()})
        servizi = {k: cb.currentText() for k, cb in self.combo_servizi.items()}
        return (campane, servizi)

    def ha_modifiche_non_salvate(self):
        """Verifica se l'utente ha modificato qualche pin rispetto all'inizio o all'ultimo salvataggio."""
        if getattr(self, '_forza_chiusura', False):
            return False
        return self.ottieni_stato_cablaggio() != getattr(self, '_stato_iniziale', None)

    def reject(self):
        """Intercetta la chiusura tramite tasto ESC o reject indirizzandola al closeEvent."""
        self.close()

    def closeEvent(self, event):
        """Intercetta la chiusura della finestra mostrando un pop-up se sono presenti modifiche non salvate."""
        if getattr(self, '_forza_chiusura', False):
            event.accept()
            return

        if not self.ha_modifiche_non_salvate():
            event.accept()
            return

        scelta = chiedi_salvataggio_modifiche(self)
        if scelta == 'si':
            # Attiva il pulsante Salva e chiude la finestra
            salvato = self.salva_configurazione()
            if salvato:
                self._forza_chiusura = True
                event.accept()
            else:
                self._forza_chiusura = False
                event.ignore()
        elif scelta == 'no':
            # Chiude la finestra senza salvare
            self._forza_chiusura = True
            event.accept()
            super().reject()
        else:
            # Annulla o croce del pop-up: chiude il popup ma non la scheda
            event.ignore()

    def riorganizza_griglia_campane(self, forza=False):
        """Dispone le campane su 1 fila o 2 file (es. 3 sopra e 3 sotto) in base all'ingrandimento della finestra."""
        if not hasattr(self, 'widgets_cablaggio') or not self.widgets_cablaggio:
            return

        num_campane = len(self.widgets_cablaggio)
        usa_due_file = (num_campane >= 4) and (self.isMaximized() or (self.height() >= 720 and self.width() >= 900))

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
            n_sotto = num_campane - n_sopra
            for i, pw in enumerate(self.widgets_cablaggio):
                if i < n_sopra:
                    self.fila_sopra_layout.addWidget(pw, stretch=1)
                else:
                    self.fila_sotto_layout.addWidget(pw, stretch=1)
            if n_sotto > 0 and n_sotto < n_sopra:
                self.fila_sotto_layout.addStretch(n_sopra - n_sotto)
        else:
            for pw in self.widgets_cablaggio:
                self.fila_sopra_layout.addWidget(pw)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.riorganizza_griglia_campane()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self.riorganizza_griglia_campane()

    def _crea_combo_pin(self, pin_default):
        cb = QComboBox()
        cb.setFixedHeight(26)
        cb.addItems(PIN_MEGA_TUTTI)
        norm = formatta_pin_standard(pin_default)
        idx = cb.findText(norm)
        if idx >= 0:
            cb.setCurrentIndex(idx)
        else:
            cb.addItem(norm)
            cb.setCurrentText(norm)
        cb.currentIndexChanged.connect(self.aggiorna_stato_conflitti)
        return cb

    def ottieni_pin_iniziali_campana(self, idx, cfg):
        if "pins" in cfg and isinstance(cfg["pins"], dict):
            return dict(cfg["pins"])
        if idx < len(PIN_DEFAULT_BASE_CAMPANE):
            return dict(PIN_DEFAULT_BASE_CAMPANE[idx])
        return ottieni_pin_proposti_campana(idx)

    def raccogli_mappa_occupati(self):
        """Scansiona tutti i combobox e restituisce la mappa pin -> lista usi."""
        mappa = {}

        # 1. Raccoglie i pin di tutte le campane
        for idx, dict_cb in enumerate(self.combos_campane):
            num = idx + 1
            for ruolo, cb in dict_cb.items():
                pin = formatta_pin_standard(cb.currentText())
                if pin not in mappa:
                    mappa[pin] = []
                mappa[pin].append(f"Campana {num} ({ruolo.upper()})")

        # 2. Raccoglie i pin dei servizi comuni
        if self.combo_servizi:
            p_buzz = formatta_pin_standard(self.combo_servizi["buzzer"].currentText())
            if p_buzz not in mappa:
                mappa[p_buzz] = []
            mappa[p_buzz].append("Servizio (Buzzer)")

            p_sganc = formatta_pin_standard(self.combo_servizi["sgancio"].currentText())
            if p_sganc not in mappa:
                mappa[p_sganc] = []
            mappa[p_sganc].append("Servizio (LED Sgancio)")

            for idx_ob in range(4):
                key_ob = f"oled_b{idx_ob + 1}"
                if key_ob in self.combo_servizi:
                    p_ob = formatta_pin_standard(self.combo_servizi[key_ob].currentText())
                    mappa.setdefault(p_ob, []).append(f"OLED (Pulsante B{idx_ob + 1})")

        # 3. Pin hardware fissi OLED I2C (D20/D21 + alias SDA/SCL) e SD SPI
        mappa.setdefault(PIN_OLED_FIXED["sda"], []).append("OLED I2C (SDA)")
        mappa.setdefault(PIN_OLED_FIXED["scl"], []).append("OLED I2C (SCL)")
        mappa.setdefault("SDA", []).append("OLED I2C (SDA - alias D20)")
        mappa.setdefault("SCL", []).append("OLED I2C (SCL - alias D21)")
        mappa.setdefault(PIN_SD_FIXED["miso"], []).append("SD SPI (MISO)")
        mappa.setdefault(PIN_SD_FIXED["mosi"], []).append("SD SPI (MOSI)")
        mappa.setdefault(PIN_SD_FIXED["sck"], []).append("SD SPI (SCK)")
        mappa.setdefault(PIN_SD_FIXED["cs"], []).append("SD SPI (CS)")

        return mappa

    def aggiorna_stato_conflitti(self):
        """Ricalcola la mappa dei pin, aggiorna la scheda grafica e colora i combobox."""
        mappa = self.raccogli_mappa_occupati()
        self.scheda_widget.imposta_pin_occupati(mappa)

        conflitti = {p: usi for p, usi in mappa.items() if len(usi) >= 2}
        n_conflitti = len(conflitti)
        n_usati = len(mappa)

        t = config.TEMA_ATTUALE
        if t in ("notte", "night"):
            tema_norm = "notte"
        elif t in ("scuro", "dark", "nero", "black"):
            tema_norm = "scuro"
        else:
            tema_norm = "chiaro"

        if tema_norm == "scuro":
            style_norm = "QComboBox { border: 1px solid #333333; background-color: #141414; color: #ffffff; padding: 2px 4px; }"
            style_err = "QComboBox { border: 2px solid #ef4444; background-color: #2a0808; color: #fca5a5; font-weight: bold; padding: 2px 4px; }"
        elif tema_norm == "notte":
            style_norm = "QComboBox { border: 1px solid #475569; background-color: #1e293b; color: #f8fafc; padding: 2px 4px; }"
            style_err = "QComboBox { border: 2px solid #ef4444; background-color: #450a0a; color: #fca5a5; font-weight: bold; padding: 2px 4px; }"
        else:
            style_norm = "QComboBox { border: 1px solid #cbd5e1; background-color: #ffffff; color: #0f172a; padding: 2px 4px; }"
            style_err = "QComboBox { border: 2px solid #ef4444; background-color: #fee2e2; color: #991b1b; font-weight: bold; padding: 2px 4px; }"

        # Aggiorna lo stile dei combobox (bordo rosso se in conflitto)
        for idx, dict_cb in enumerate(self.combos_campane):
            tab_ha_conflitto = False
            for ruolo, cb in dict_cb.items():
                pin = formatta_pin_standard(cb.currentText())
                if pin in conflitti:
                    cb.setStyleSheet(style_err)
                    tab_ha_conflitto = True
                else:
                    cb.setStyleSheet(style_norm)

            if idx < len(self.widgets_cablaggio):
                self.widgets_cablaggio[idx].set_conflitto(tab_ha_conflitto)

        # Servizi comuni
        for ruolo, cb in self.combo_servizi.items():
            pin = formatta_pin_standard(cb.currentText())
            if pin in conflitti:
                cb.setStyleSheet(style_err)
            else:
                cb.setStyleSheet(style_norm)

        # Banner di stato
        if n_conflitti > 0:
            self.lbl_stato_conflitti.setText(tr("cablaggio_conflitti_rilevati", num=n_conflitti))
            if tema_norm == "scuro":
                self.lbl_stato_conflitti.setStyleSheet(
                    "background-color: #2a0808; color: #fca5a5; font-weight: bold; "
                    "border-radius: 6px; padding: 6px 12px; font-size: 9pt; border: 1px solid #ef4444;"
                )
            elif tema_norm == "notte":
                self.lbl_stato_conflitti.setStyleSheet(
                    "background-color: #450a0a; color: #f87171; font-weight: bold; "
                    "border-radius: 6px; padding: 6px 12px; font-size: 9pt; border: 1px solid #ef4444;"
                )
            else:
                self.lbl_stato_conflitti.setStyleSheet(
                    "background-color: #fee2e2; color: #b91c1c; font-weight: bold; "
                    "border-radius: 6px; padding: 6px 12px; font-size: 9pt; border: 1px solid #f87171;"
                )
        else:
            self.lbl_stato_conflitti.setText(tr("cablaggio_nessun_conflitto"))
            if tema_norm == "scuro":
                self.lbl_stato_conflitti.setStyleSheet(
                    "background-color: #052e16; color: #4ade80; font-weight: bold; "
                    "border-radius: 6px; padding: 6px 12px; font-size: 9pt; border: 1px solid #16a34a;"
                )
            elif tema_norm == "notte":
                self.lbl_stato_conflitti.setStyleSheet(
                    "background-color: #064e3b; color: #6ee7b7; font-weight: bold; "
                    "border-radius: 6px; padding: 6px 12px; font-size: 9pt; border: 1px solid #059669;"
                )
            else:
                self.lbl_stato_conflitti.setStyleSheet(
                    "background-color: #ecfdf5; color: #047857; font-weight: bold; "
                    "border-radius: 6px; padding: 6px 12px; font-size: 9pt; border: 1px solid #a7f3d0;"
                )

        self.lbl_conteggio_pin.setText(tr("cablaggio_pin_usati", usati=n_usati, totali=70))

    def imposta_tema(self, tema=None):
        """Aggiorna lo stile del dialog di configurazione cablaggio in base al tema chiaro, notte o scuro."""
        t = str(tema).strip().lower() if tema else config.TEMA_ATTUALE
        if t in ("notte", "night"):
            tema_norm = "notte"
        elif t in ("scuro", "dark", "nero", "black"):
            tema_norm = "scuro"
        else:
            tema_norm = "chiaro"

        col_tit = "#ffffff" if tema_norm == "scuro" else ("#f8fafc" if tema_norm == "notte" else "#0f172a")
        col_sub = "#a3a3a3" if tema_norm == "scuro" else ("#94a3b8" if tema_norm == "notte" else "#475569")
        bg_scroll = "#000000" if tema_norm == "scuro" else ("#0f172a" if tema_norm == "notte" else "#f8fafc")

        if hasattr(self, 'lbl_titolo_scheda'):
            self.lbl_titolo_scheda.setStyleSheet(f"font-size: 9.5pt; color: {col_tit};")
        if hasattr(self, 'lbl_titolo_conf'):
            self.lbl_titolo_conf.setStyleSheet(f"font-size: 11pt; color: {col_tit};")
        if hasattr(self, 'lbl_info'):
            self.lbl_info.setStyleSheet(f"color: {col_sub}; font-size: 8.5pt;")

        if hasattr(self, 'box_legenda'):
            if tema_norm == "scuro":
                self.box_legenda.setStyleSheet("background-color: #141414; border: 1px solid #2e2e2e; border-radius: 6px; padding: 2px;")
            elif tema_norm == "notte":
                self.box_legenda.setStyleSheet("background-color: #1e293b; border: 1px solid #334155; border-radius: 6px; padding: 2px;")
            else:
                self.box_legenda.setStyleSheet("background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 2px;")

        if hasattr(self, 'lbl_leg_grigio'):
            self.lbl_leg_grigio.setStyleSheet(f"color: {col_sub}; font-size: 8pt;")
        if hasattr(self, 'lbl_conteggio_pin'):
            col_cnt = "#ffffff" if tema_norm == "scuro" else ("#f8fafc" if tema_norm == "notte" else "#334155")
            self.lbl_conteggio_pin.setStyleSheet(f"color: {col_cnt}; font-size: 8.5pt; font-weight: bold;")

        if hasattr(self, 'box_servizi'):
            if tema_norm == "scuro":
                self.box_servizi.setStyleSheet("background-color: #141414; border: 1px solid #2e2e2e; border-radius: 6px;")
            elif tema_norm == "notte":
                self.box_servizi.setStyleSheet("background-color: #1e293b; border: 1px solid #334155; border-radius: 6px;")
            else:
                self.box_servizi.setStyleSheet("background-color: #f1f5f9; border: 1px solid #cbd5e1; border-radius: 6px;")

        if hasattr(self, 'lbl_titolo_serv'):
            self.lbl_titolo_serv.setStyleSheet(f"font-size: 8.5pt; color: {col_tit};")

        if hasattr(self, 'scroll_campane'):
            self.scroll_campane.setStyleSheet(f"background-color: {bg_scroll}; border: none;")
        if hasattr(self, 'campane_container'):
            self.campane_container.setStyleSheet(f"background-color: {bg_scroll};")

        if hasattr(self, 'btn_default'):
            if tema_norm == "scuro":
                self.btn_default.setStyleSheet("""
                    QPushButton {
                        background-color: #262626;
                        color: #ffffff;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #444444;
                        border-radius: 4px;
                        padding: 4px 12px;
                    }
                    QPushButton:hover {
                        background-color: #383838;
                    }
                """)
            elif tema_norm == "notte":
                self.btn_default.setStyleSheet("""
                    QPushButton {
                        background-color: #334155;
                        color: #f8fafc;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #475569;
                        border-radius: 4px;
                        padding: 4px 12px;
                    }
                    QPushButton:hover {
                        background-color: #475569;
                    }
                """)
            else:
                self.btn_default.setStyleSheet("""
                    QPushButton {
                        background-color: #f1f5f9;
                        color: #334155;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #cbd5e1;
                        border-radius: 4px;
                        padding: 4px 12px;
                    }
                    QPushButton:hover {
                        background-color: #e2e8f0;
                    }
                """)

        if hasattr(self, 'btn_annulla'):
            if tema_norm == "scuro":
                self.btn_annulla.setStyleSheet("""
                    QPushButton {
                        background-color: #1f1f1f;
                        color: #ffffff;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #383838;
                        border-radius: 4px;
                        padding: 4px 14px;
                    }
                    QPushButton:hover {
                        background-color: #303030;
                    }
                """)
            elif tema_norm == "notte":
                self.btn_annulla.setStyleSheet("""
                    QPushButton {
                        background-color: #334155;
                        color: #f8fafc;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border-radius: 4px;
                        padding: 4px 14px;
                    }
                    QPushButton:hover {
                        background-color: #475569;
                    }
                """)
            else:
                self.btn_annulla.setStyleSheet("""
                    QPushButton {
                        background-color: #e2e8f0;
                        color: #1e293b;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border-radius: 4px;
                        padding: 4px 14px;
                    }
                    QPushButton:hover {
                        background-color: #cbd5e1;
                    }
                """)

        if hasattr(self, 'widgets_cablaggio'):
            for w in self.widgets_cablaggio:
                if hasattr(w, 'imposta_tema'):
                    w.imposta_tema(tema_norm)

    def ripristina_default(self):
        """Ripristina i pin predefiniti per tutte le campane."""
        for idx, dict_cb in enumerate(self.combos_campane):
            p_def = self.ottieni_pin_iniziali_campana(idx, {})
            for ruolo, cb in dict_cb.items():
                val = formatta_pin_standard(p_def.get(ruolo, "D2"))
                idx_combo = cb.findText(val)
                if idx_combo >= 0:
                    cb.setCurrentIndex(idx_combo)

        if self.combo_servizi:
            idx_b = self.combo_servizi["buzzer"].findText("D9")
            if idx_b >= 0:
                self.combo_servizi["buzzer"].setCurrentIndex(idx_b)
            idx_s = self.combo_servizi["sgancio"].findText("A5")
            if idx_s >= 0:
                self.combo_servizi["sgancio"].setCurrentIndex(idx_s)
            for idx_ob, def_pin in enumerate(PIN_OLED_BTN_DEFAULT):
                key_ob = f"oled_b{idx_ob + 1}"
                if key_ob in self.combo_servizi:
                    idx_cb = self.combo_servizi[key_ob].findText(def_pin)
                    if idx_cb >= 0:
                        self.combo_servizi[key_ob].setCurrentIndex(idx_cb)

        self.aggiorna_stato_conflitti()

    def salva_configurazione(self):
        """Verifica l'assenza di conflitti e salva la mappatura su memoria, JSON, C++ e CABLAGGIO.md."""
        mappa = self.raccogli_mappa_occupati()
        conflitti = {p: usi for p, usi in mappa.items() if len(usi) >= 2}

        if conflitti:
            elenco = []
            for p, usi in conflitti.items():
                elenco.append(f"• Pin {p}: usato contemporaneamente da {', '.join(usi)}")
            QMessageBox.warning(
                self,
                tr("popup_conflitto_pin_titolo"),
                tr("popup_conflitto_pin_msg", elenco="\n".join(elenco))
            )
            return False

        # 1. Aggiorna CAMPANE_CONFIG in memoria
        lista_nuovi_pins = []
        for idx, dict_cb in enumerate(self.combos_campane):
            pins_c = {ruolo: formatta_pin_standard(cb.currentText()) for ruolo, cb in dict_cb.items()}
            if idx < len(config.CAMPANE_CONFIG):
                config.CAMPANE_CONFIG[idx]["pins"] = pins_c
            lista_nuovi_pins.append(pins_c)

        # 2. Salva nei file JSON (parametri_campane.json, oled_pins.json e dist/ se presente)
        tutti_params = [calcola_parametri_campana(cfg) for cfg in config.CAMPANE_CONFIG]
        salva_file_parametri_json(tutti_params)
        oled_pins = [
            formatta_pin_standard(self.combo_servizi[f"oled_b{i + 1}"].currentText())
            for i in range(4)
        ] if self.combo_servizi else list(PIN_OLED_BTN_DEFAULT)
        salva_oled_pins_json(oled_pins)

        # 3. Aggiorna documentazione CABLAGGIO.md
        aggiorna_tutti_pin_in_cablaggio_md(lista_nuovi_pins)

        # 4. Aggiorna codice sorgente C++ in src/main.cpp
        aggiorna_pin_in_main_cpp(lista_nuovi_pins)

        # 5. Sincronizzazione dinamica EEPROM su Arduino via seriale (se connesso)
        sincronizzato_arduino = False
        main_win = self.parent() or getattr(self, 'parent_dialog', None)
        if main_win and hasattr(main_win, 'serial_thread') and main_win.serial_thread and main_win.serial_thread.isRunning():
            sincronizzato_arduino = main_win.serial_thread.invia_configurazione_pin(lista_nuovi_pins)
            if sincronizzato_arduino:
                main_win.serial_thread.invia_configurazione_oled_pin(oled_pins)

        self._stato_iniziale = self.ottieni_stato_cablaggio()
        self._forza_chiusura = True

        msg_chiave = "popup_cablaggio_salvato_eeprom_msg" if sincronizzato_arduino else "popup_cablaggio_salvato_msg"
        QMessageBox.information(
            self,
            tr("popup_cablaggio_salvato_titolo"),
            tr(msg_chiave)
        )
        self.accept()
        return True

    def retranslate_ui(self):
        """Aggiorna le etichette della finestra di cablaggio al cambio lingua."""
        self.setWindowTitle(tr("cablaggio_titolo_finestra"))
        if hasattr(self, 'lbl_titolo_scheda'):
            self.lbl_titolo_scheda.setText(f"<b>{tr('cablaggio_titolo_scheda')}</b>")
        if hasattr(self, 'lbl_titolo_conf'):
            self.lbl_titolo_conf.setText(f"<b>{tr('cablaggio_titolo_conf')}</b>")
        if hasattr(self, 'lbl_info'):
            self.lbl_info.setText(tr("cablaggio_info"))
        if hasattr(self, 'lbl_titolo_serv'):
            self.lbl_titolo_serv.setText(f"<b>{tr('cablaggio_servizi')}</b>")
        if hasattr(self, 'lbl_leg_grigio'):
            self.lbl_leg_grigio.setText(f"⚪ <b>{tr('cablaggio_libero')}</b>")
        if hasattr(self, 'btn_default'):
            self.btn_default.setText(tr("ctrl_default"))
        if hasattr(self, 'btn_annulla'):
            self.btn_annulla.setText(tr("btn_annulla"))
        if hasattr(self, 'btn_salva'):
            self.btn_salva.setText(tr("cablaggio_salva"))
        self.aggiorna_stato_conflitti()
        if hasattr(self, 'widgets_cablaggio'):
            for w in self.widgets_cablaggio:
                if hasattr(w, 'retranslate_ui'):
                    w.retranslate_ui()

