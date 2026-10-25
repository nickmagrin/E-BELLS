import math
from PyQt6.QtWidgets import (
    QDialog, QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, 
    QScrollArea, QMessageBox, QFormLayout, QSpinBox, QDoubleSpinBox, QComboBox,
    QSlider
)
from PyQt6.QtCore import Qt, QEvent
from core import config
from core.locale import tr
from ui.widgets.bell_canvas import WidgetCampana
from ui.dialogs.led_dialog import DialogColoriLed
from ui.base_dialog import chiedi_salvataggio_modifiche

class PannelloParametriCampanaWidget(QFrame):
    """Riquadro di controllo per una singola campana: visualizza sagoma e parametri modificabili."""
    def __init__(self, id_campana, params):
        super().__init__()
        self.id_campana = id_campana
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.scala = 1.0
        self.setMinimumWidth(235)
        self.setMaximumWidth(285)
        self.setMaximumHeight(470)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        self.main_layout = layout

        self.nome_campana = params.get("nome", f"Campana {id_campana + 1}")
        self.motore = params.get("motore", "NEMA 17")
        self.passi_giro = float(params.get("passiGiroMotore", 200.0))
        self.lbl_titolo = QLabel(f"<b>{self.nome_campana}</b>")
        self.lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_titolo)

        def_freq = config.NOTE_FREQUENZE_DEFAULT[id_campana] if id_campana < len(config.NOTE_FREQUENZE_DEFAULT) else 659
        freq_init = int(params.get("freq_hz", def_freq))
        self.lbl_freq_header = QLabel(f"{freq_init} Hz")
        self.lbl_freq_header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_freq_header, alignment=Qt.AlignmentFlag.AlignCenter)

        self.widget_grafico = WidgetCampana(dim_min=75, dim_max=105)
        layout.addWidget(self.widget_grafico, alignment=Qt.AlignmentFlag.AlignCenter)

        form = QFormLayout()
        form.setContentsMargins(4, 4, 4, 4)
        form.setSpacing(6)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self.layout_form = form

        # 1. Rintocchi Salita
        self.spin_rintocchi_salita = QSpinBox()
        self.spin_rintocchi_salita.setRange(1, 100)
        self.spin_rintocchi_salita.setValue(params.get("rintocchi_salita", 10))
        self.spin_rintocchi_salita.setToolTip("Numero di oscillazioni per raggiungere la posizione a bicchiere")
        self.lbl_rintocchi_salita = QLabel(tr("param_rintocchi_salita"))
        form.addRow(self.lbl_rintocchi_salita, self.spin_rintocchi_salita)

        # 2. Angolo Distesa
        self.spin_angolo_distesa = QDoubleSpinBox()
        self.spin_angolo_distesa.setRange(10.0, 180.0)
        self.spin_angolo_distesa.setDecimals(1)
        self.spin_angolo_distesa.setSingleStep(5.0)
        self.spin_angolo_distesa.setSuffix("°")
        self.spin_angolo_distesa.setValue(params.get("a_distesa_deg", 70.0))
        self.spin_angolo_distesa.setToolTip("Ampiezza massima di oscillazione a regime nella sonata a distesa")
        self.lbl_angolo_distesa = QLabel(tr("param_angolo_distesa"))
        form.addRow(self.lbl_angolo_distesa, self.spin_angolo_distesa)

        # 3. Rintocchi Calata (fino a 999 con controllo risoluzione motore)
        self.spin_rintocchi_calata = QSpinBox()
        self.spin_rintocchi_calata.setRange(1, 999)
        self.spin_rintocchi_calata.setValue(params.get("rintocchi_calata", 15))
        self.lbl_rintocchi_calata = QLabel(tr("param_rintocchi_calata"))
        form.addRow(self.lbl_rintocchi_calata, self.spin_rintocchi_calata)

        # 4. Angolo Bicchiere
        self.spin_angolo_bicchiere = QDoubleSpinBox()
        self.spin_angolo_bicchiere.setRange(90.0, 180.0)
        self.spin_angolo_bicchiere.setDecimals(1)
        self.spin_angolo_bicchiere.setSingleStep(1.0)
        self.spin_angolo_bicchiere.setSuffix("°")
        self.spin_angolo_bicchiere.setValue(params.get("a_bicchiere_deg", 165.0))
        self.spin_angolo_bicchiere.setToolTip("Angolo di blocco al punto morto superiore (a bicchiere)")
        self.lbl_angolo_bicchiere = QLabel(tr("param_angolo_bicchiere"))
        form.addRow(self.lbl_angolo_bicchiere, self.spin_angolo_bicchiere)

        # 5. Periodo T
        self.spin_periodo_t = QDoubleSpinBox()
        self.spin_periodo_t.setRange(0.40, 5.00)
        self.spin_periodo_t.setDecimals(2)
        self.spin_periodo_t.setSingleStep(0.05)
        self.spin_periodo_t.setSuffix(" s")
        self.spin_periodo_t.setValue(params.get("periodo_t", 1.40))
        self.spin_periodo_t.setToolTip("Periodo proprio del pendolo per piccole oscillazioni")
        self.lbl_periodo_t = QLabel(tr("param_periodo_t"))
        form.addRow(self.lbl_periodo_t, self.spin_periodo_t)

        # 6. Riduzione Meccanica
        self.combo_riduzione = QComboBox()
        self.combo_riduzione.addItems(["4:1", "2:1", "1:1"])
        rid_str = f"{int(params.get('riduzione', 4.0))}:1"
        idx = self.combo_riduzione.findText(rid_str)
        if idx >= 0:
            self.combo_riduzione.setCurrentIndex(idx)
        self.lbl_riduzione = QLabel(tr("param_riduzione"))
        form.addRow(self.lbl_riduzione, self.combo_riduzione)

        # 7. Frequenza Tocco
        self.spin_frequenza = QSpinBox()
        self.spin_frequenza.setRange(100, 3000)
        self.spin_frequenza.setSingleStep(10)
        self.spin_frequenza.setSuffix(" Hz")
        self.spin_frequenza.setValue(freq_init)
        self.spin_frequenza.setToolTip("Frequenza audio del rintocco (buzzer/suono) in Hertz")
        self.spin_frequenza.valueChanged.connect(lambda v: self.lbl_freq_header.setText(f"{v} Hz"))
        self.lbl_frequenza = QLabel(tr("param_freq_tocco"))
        form.addRow(self.lbl_frequenza, self.spin_frequenza)

        layout.addLayout(form)

        self.spin_angolo_distesa.valueChanged.connect(self._aggiorna_anteprima)
        self.spin_rintocchi_calata.editingFinished.connect(lambda: self.verifica_rintocchi_calata(mostra_popup=True))
        self.spin_rintocchi_calata.valueChanged.connect(self._on_rintocchi_calata_changed)
        self.spin_angolo_bicchiere.editingFinished.connect(lambda: self.verifica_rintocchi_calata(mostra_popup=True))
        self.combo_riduzione.currentIndexChanged.connect(lambda: self.verifica_rintocchi_calata(mostra_popup=True))
        self._aggiorna_tooltip_calata()
        self._aggiorna_anteprima(self.spin_angolo_distesa.value())
        self.imposta_scala(1.0)

    def imposta_scala(self, scala=1.0):
        """Applica la scala grafica alle dimensioni, ai font e ai controlli del riquadro."""
        self.scala = float(scala)
        min_w = max(170, int(235 * self.scala))
        max_w = max(200, int(285 * self.scala))
        min_h = max(350, int(430 * self.scala))
        max_h = max(420, int(560 * self.scala))
        self.setMinimumWidth(min_w)
        self.setMaximumWidth(max_w)
        self.setMinimumHeight(min_h)
        self.setMaximumHeight(max_h)

        if hasattr(self, 'widget_grafico'):
            dim_min = max(50, int(75 * self.scala))
            dim_max = max(70, int(105 * self.scala))
            self.widget_grafico.setMinimumSize(dim_min, dim_min)
            self.widget_grafico.setMaximumSize(dim_max, dim_max)
            self.widget_grafico.update()

        h_input = max(22, int(26 * self.scala))
        f_input = max(8.0, round(9.0 * self.scala, 1))
        controlli = [
            getattr(self, 'spin_rintocchi_salita', None),
            getattr(self, 'spin_angolo_distesa', None),
            getattr(self, 'spin_rintocchi_calata', None),
            getattr(self, 'spin_angolo_bicchiere', None),
            getattr(self, 'spin_periodo_t', None),
            getattr(self, 'combo_riduzione', None),
            getattr(self, 'spin_frequenza', None)
        ]
        for c in controlli:
            if c:
                c.setFixedHeight(h_input)
                f = c.font()
                f.setPointSizeF(f_input)
                c.setFont(f)

        if hasattr(self, 'layout_form') and self.layout_form:
            self.layout_form.setSpacing(max(3, int(6 * self.scala)))
            m = max(2, int(4 * self.scala))
            self.layout_form.setContentsMargins(m, m, m, m)

        if hasattr(self, 'main_layout') and self.main_layout:
            m_h = max(6, int(10 * self.scala))
            m_v = max(4, int(8 * self.scala))
            self.main_layout.setContentsMargins(m_h, m_v, m_h, m_v)
            self.main_layout.setSpacing(max(3, int(6 * self.scala)))

        self.imposta_tema(getattr(self, 'tema', config.TEMA_ATTUALE))

    def imposta_tema(self, tema="chiaro"):
        """Aggiorna lo stile del riquadro parametri e delle sue etichette in base al tema."""
        t = str(tema).strip().lower() if tema else "chiaro"
        if t in ("notte", "night"):
            self.tema = "notte"
        elif t in ("scuro", "dark", "nero", "black"):
            self.tema = "scuro"
        else:
            self.tema = "chiaro"

        scala = getattr(self, 'scala', 1.0)
        f_label = max(7.5, round(8.5 * scala, 1))
        f_title = max(9.0, round(11.0 * scala, 1))
        f_freq = max(7.0, round(8.0 * scala, 1))
        r_card = max(5, int(8 * scala))
        r_badge = max(3, int(4 * scala))
        pad_badge_v = max(1, int(1 * scala))
        pad_badge_h = max(3, int(6 * scala))

        if self.tema == "scuro":
            self.setStyleSheet(f"""
                QFrame {{
                    border: 2px solid #2e2e2e;
                    border-radius: {r_card}px;
                    background: #141414;
                }}
                QLabel {{
                    color: #ffffff;
                    font-size: {f_label}pt;
                }}
            """)
            self.lbl_titolo.setStyleSheet(f"font-size: {f_title}pt; color: #ffffff;")
            self.lbl_freq_header.setStyleSheet(f"""
                QLabel {{
                    font-size: {f_freq}pt;
                    color: #ffffff;
                    font-weight: bold;
                    background-color: #262626;
                    border: 1px solid #444444;
                    border-radius: {r_badge}px;
                    padding: {pad_badge_v}px {pad_badge_h}px;
                }}
            """)
        elif self.tema == "notte":
            self.setStyleSheet(f"""
                QFrame {{
                    border: 2px solid #334155;
                    border-radius: {r_card}px;
                    background: #1e293b;
                }}
                QLabel {{
                    color: #f8fafc;
                    font-size: {f_label}pt;
                }}
            """)
            self.lbl_titolo.setStyleSheet(f"font-size: {f_title}pt; color: #f8fafc;")
            self.lbl_freq_header.setStyleSheet(f"""
                QLabel {{
                    font-size: {f_freq}pt;
                    color: #93c5fd;
                    font-weight: bold;
                    background-color: #1e3a5f;
                    border: 1px solid #2563eb;
                    border-radius: {r_badge}px;
                    padding: {pad_badge_v}px {pad_badge_h}px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QFrame {{
                    border: 2px solid #a0a0a0;
                    border-radius: {r_card}px;
                    background: #f8f9fa;
                }}
                QLabel {{
                    color: #1e293b;
                    font-size: {f_label}pt;
                }}
            """)
            self.lbl_titolo.setStyleSheet(f"font-size: {f_title}pt; color: #0f172a;")
            self.lbl_freq_header.setStyleSheet(f"""
                QLabel {{
                    font-size: {f_freq}pt;
                    color: #2563eb;
                    font-weight: bold;
                    background-color: #eff6ff;
                    border: 1px solid #bfdbfe;
                    border-radius: {r_badge}px;
                    padding: {pad_badge_v}px {pad_badge_h}px;
                }}
            """)
        if hasattr(self, 'widget_grafico'):
            self.widget_grafico.update()

    def _aggiorna_anteprima(self, gradi):
        rad = math.radians(gradi)
        self.widget_grafico.set_theta(rad, rad)

    def _on_rintocchi_calata_changed(self, val):
        if getattr(self, '_mostrando_warning_calata', False):
            return
        _, _, _, max_consentito = self.calcola_limite_rintocchi_calata()
        if val > max_consentito:
            self.verifica_rintocchi_calata(mostra_popup=True)
        else:
            self._aggiorna_tooltip_calata()

    def calcola_limite_rintocchi_calata(self):
        """
        Calcola la minima risoluzione angolare del motore e il limite massimo di rintocchi consentiti.
        - Risoluzione minima del motore: 360° / (passiGiroMotore * rapportoRiduzione).
        - La differenza media di angolo tra un rintocco e l'altro durante la calata
          (da angolo a bicchiere fino all'arresto a 0°) è: diff_angolo = a_bicchiere / N.
        - Se diff_angolo < risoluzione_motore, il motore non ha la granularità di passo
          necessaria per attuare una variazione d'ampiezza così ridotta tra due rintocchi successivi.
        - Il limite massimo consentito di rintocchi è:
          max_rintocchi = int(a_bicchiere / risoluzione_motore).
        """
        rid_val = 4.0 if "4" in self.combo_riduzione.currentText() else (2.0 if "2" in self.combo_riduzione.currentText() else 1.0)
        passi_giro = float(getattr(self, 'passi_giro', 200.0))
        risoluzione_motore_deg = 360.0 / (passi_giro * rid_val)
        a_bicchiere = self.spin_angolo_bicchiere.value()
        max_consentito = max(1, min(999, int(a_bicchiere / risoluzione_motore_deg)))
        return risoluzione_motore_deg, rid_val, a_bicchiere, max_consentito

    def _aggiorna_tooltip_calata(self):
        risoluzione_motore_deg, rid_val, a_bicchiere, max_consentito = self.calcola_limite_rintocchi_calata()
        self.spin_rintocchi_calata.setToolTip(
            f"Numero di oscillazioni per l'arresto completo durante la calata (fino a 999).\n"
            f"Risoluzione motore: {risoluzione_motore_deg:.2f}° per passo (riduzione {int(rid_val)}:1).\n"
            f"Limite consentito per angolo a bicchiere ({a_bicchiere:.1f}°): {max_consentito} rintocchi."
        )

    def verifica_rintocchi_calata(self, mostra_popup=True):
        """
        Verifica se la differenza di angolo tra un rintocco e l'altro è inferiore alla risoluzione del motore.
        In caso affermativo, mostra un pop-up di warning all'utente e limita il valore al massimo consentito.
        """
        if getattr(self, '_mostrando_warning_calata', False):
            return True

        risoluzione_motore_deg, rid_val, a_bicchiere, max_consentito = self.calcola_limite_rintocchi_calata()
        val_impostato = self.spin_rintocchi_calata.value()
        diff_angolo_deg = (a_bicchiere / float(val_impostato)) if val_impostato > 0 else 0.0

        if val_impostato > max_consentito or (diff_angolo_deg < (risoluzione_motore_deg - 1e-5) and val_impostato > 1):
            self._mostrando_warning_calata = True
            try:
                self.spin_rintocchi_calata.blockSignals(True)
                self.spin_rintocchi_calata.setValue(max_consentito)
                self.spin_rintocchi_calata.blockSignals(False)
                self._aggiorna_tooltip_calata()

                if mostra_popup:
                    QMessageBox.warning(
                        self,
                        tr("popup_limite_risoluzione_titolo"),
                        tr(
                            "popup_limite_risoluzione_msg",
                            nome=self.nome_campana,
                            a_bicchiere=f"{a_bicchiere:.1f}",
                            rid=int(rid_val),
                            res=f"{risoluzione_motore_deg:.2f}",
                            val=val_impostato,
                            diff=f"{diff_angolo_deg:.3f}",
                            max_c=max_consentito
                        )
                    )
            finally:
                self._mostrando_warning_calata = False
            return False

        self._aggiorna_tooltip_calata()
        return True

    def ottieni_parametri(self):
        """Raccoglie i valori correnti impostati nei controlli della campana."""
        self.verifica_rintocchi_calata(mostra_popup=False)
        rid_val = 4.0 if "4" in self.combo_riduzione.currentText() else (2.0 if "2" in self.combo_riduzione.currentText() else 1.0)
        p = {
            "nome": self.nome_campana,
            "rintocchi_salita": self.spin_rintocchi_salita.value(),
            "a_distesa_deg": self.spin_angolo_distesa.value(),
            "rintocchi_calata": self.spin_rintocchi_calata.value(),
            "a_bicchiere_deg": self.spin_angolo_bicchiere.value(),
            "periodo_t": self.spin_periodo_t.value(),
            "riduzione": rid_val
        }
        if hasattr(self, 'spin_frequenza'):
            p["freq_hz"] = self.spin_frequenza.value()
        if hasattr(self, 'motore'):
            p["motore"] = self.motore
        if hasattr(self, 'passi_giro'):
            p["passiGiroMotore"] = self.passi_giro
        return p

    def imposta_parametri(self, params):
        """Carica e visualizza i parametri forniti nei controlli."""
        if "nome" in params:
            self.nome_campana = params["nome"]
            self.lbl_titolo.setText(f"<b>{self.nome_campana}</b>")
        if "motore" in params:
            self.motore = params["motore"]
        if "passiGiroMotore" in params:
            self.passi_giro = float(params["passiGiroMotore"])
        self.spin_rintocchi_salita.setValue(params.get("rintocchi_salita", 10))
        self.spin_angolo_distesa.setValue(params.get("a_distesa_deg", 70.0))
        self.spin_rintocchi_calata.setValue(params.get("rintocchi_calata", 15))
        self.spin_angolo_bicchiere.setValue(params.get("a_bicchiere_deg", 165.0))
        self.spin_periodo_t.setValue(params.get("periodo_t", 1.40))
        rid_str = f"{int(params.get('riduzione', 4.0))}:1"
        idx = self.combo_riduzione.findText(rid_str)
        if idx >= 0:
            self.combo_riduzione.setCurrentIndex(idx)
        if hasattr(self, 'spin_frequenza'):
            def_freq = config.NOTE_FREQUENZE_DEFAULT[self.id_campana] if self.id_campana < len(config.NOTE_FREQUENZE_DEFAULT) else 659
            freq_v = int(params.get("freq_hz", def_freq))
            self.spin_frequenza.setValue(freq_v)
            self.lbl_freq_header.setText(f"{freq_v} Hz")
        self._aggiorna_tooltip_calata()
        self._aggiorna_anteprima(self.spin_angolo_distesa.value())

    def retranslate_ui(self):
        """Aggiorna le etichette dei parametri della campana al cambio di lingua."""
        if hasattr(self, 'lbl_rintocchi_salita'):
            self.lbl_rintocchi_salita.setText(tr("param_rintocchi_salita"))
        if hasattr(self, 'lbl_angolo_distesa'):
            self.lbl_angolo_distesa.setText(tr("param_angolo_distesa"))
        if hasattr(self, 'lbl_rintocchi_calata'):
            self.lbl_rintocchi_calata.setText(tr("param_rintocchi_calata"))
        if hasattr(self, 'lbl_angolo_bicchiere'):
            self.lbl_angolo_bicchiere.setText(tr("param_angolo_bicchiere"))
        if hasattr(self, 'lbl_periodo_t'):
            self.lbl_periodo_t.setText(tr("param_periodo_t"))
        if hasattr(self, 'lbl_riduzione'):
            self.lbl_riduzione.setText(tr("param_riduzione"))
        if hasattr(self, 'lbl_frequenza'):
            self.lbl_frequenza.setText(tr("param_freq_tocco"))
        self._aggiorna_tooltip_calata()

class FinestraPannelloControllo(QDialog):
    """Finestra pop-up contenente i pannelli caratteristiche di tutte le campane e i comandi di salvataggio."""
    def __init__(self, parent=None, campane_simulate=None, on_salva_callback=None):
        super().__init__(parent)
        self.setWindowTitle(tr("ctrl_titolo_finestra"))
        self.resize(1280, 600)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)
        self.campane_simulate = campane_simulate
        self.on_salva_callback = on_salva_callback

        layout_master = QHBoxLayout(self)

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
        bg_scroll = "#0f172a" if config.TEMA_ATTUALE == "scuro" else "#f8fafc"
        self.scroll.setStyleSheet(f"background-color: {bg_scroll}; border: none;")
        self.campane_container.setStyleSheet(f"background-color: {bg_scroll};")

        # Colonna sinistra: area scroll dei parametri + barra inferiore con slider zoom
        layout_sinistro = QVBoxLayout()
        layout_sinistro.setContentsMargins(0, 0, 0, 0)
        layout_sinistro.setSpacing(6)
        layout_sinistro.addWidget(self.scroll, stretch=1)

        # Barra inferiore Zoom (50% - 150%) con reset rapido
        layout_barra_zoom = QHBoxLayout()
        layout_barra_zoom.setContentsMargins(10, 4, 10, 6)
        layout_barra_zoom.setSpacing(6)
        layout_barra_zoom.addStretch(1)

        is_scuro = (config.TEMA_ATTUALE in ("scuro", "notte"))

        self.lbl_zoom_icona = QLabel("🔍 Zoom:")
        self.lbl_zoom_icona.setObjectName("lbl_zoom_icona")
        self.lbl_zoom_icona.setToolTip("Regola lo zoom dei riquadri dei parametri (50% - 150%) — Ctrl + Rotella per regolare")
        self.lbl_zoom_icona.setStyleSheet("color: #e2e8f0; font-size: 8.5pt; font-weight: bold;" if is_scuro else "color: #334155; font-size: 8.5pt; font-weight: bold;")
        layout_barra_zoom.addWidget(self.lbl_zoom_icona)

        self.slider_zoom = QSlider(Qt.Orientation.Horizontal)
        self.slider_zoom.setObjectName("slider_zoom")
        self.slider_zoom.setRange(50, 150)
        self.slider_zoom.setValue(100)
        self.slider_zoom.setFixedWidth(130)
        self.slider_zoom.setToolTip("Regola lo zoom dei riquadri dei parametri (50% - 150%) — Ctrl + Rotella per regolare")
        self.slider_zoom.valueChanged.connect(self.on_zoom_cambiato)
        layout_barra_zoom.addWidget(self.slider_zoom)

        layout_barra_zoom.addSpacing(6)

        self.lbl_zoom_valore = QLabel("100%")
        self.lbl_zoom_valore.setObjectName("lbl_zoom_valore")
        self.lbl_zoom_valore.setFixedWidth(46)
        self.lbl_zoom_valore.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_zoom_valore.setStyleSheet("color: #93c5fd; font-size: 8.5pt; font-weight: bold; padding: 0px 2px;" if is_scuro else "color: #2563eb; font-size: 8.5pt; font-weight: bold; padding: 0px 2px;")
        layout_barra_zoom.addWidget(self.lbl_zoom_valore)

        layout_barra_zoom.addSpacing(4)

        self.btn_reset_zoom = QPushButton("100%")
        self.btn_reset_zoom.setObjectName("btn_reset_zoom")
        self.btn_reset_zoom.setToolTip("Ripristina lo zoom al 100%")
        self.btn_reset_zoom.setFixedHeight(24)
        self.btn_reset_zoom.setCursor(Qt.CursorShape.PointingHandCursor)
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
        """ if is_scuro else """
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
        self.btn_reset_zoom.clicked.connect(lambda: self.slider_zoom.setValue(100))
        layout_barra_zoom.addWidget(self.btn_reset_zoom)

        layout_barra_zoom.addStretch(1)

        layout_sinistro.addLayout(layout_barra_zoom)
        layout_master.addLayout(layout_sinistro, stretch=1)

        self.widgets_parametri = []
        for i in range(len(config.CAMPANE_CONFIG)):
            p = config.calcola_parametri_campana(config.CAMPANE_CONFIG[i])
            w = PannelloParametriCampanaWidget(i, p)
            self.widgets_parametri.append(w)

        self.installEventFilter(self)
        self.scroll.installEventFilter(self)
        self.scroll.viewport().installEventFilter(self)
        self.campane_container.installEventFilter(self)
        for w in self.widgets_parametri:
            w.installEventFilter(self)
            for child in w.findChildren(QWidget):
                child.installEventFilter(self)

        self.riorganizza_griglia_campane(forza=True)
        self.applica_zoom()

        layout_destro = QVBoxLayout()
        layout_destro.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout_destro.setSpacing(10)

        lbl_titolo_destro = QLabel(tr("ctrl_titolo_destro"))
        lbl_titolo_destro.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if config.TEMA_ATTUALE == "scuro":
            lbl_titolo_destro.setStyleSheet("font-size: 11pt; color: #f8fafc;")
        else:
            lbl_titolo_destro.setStyleSheet("font-size: 11pt; color: #0f172a;")
        self.lbl_titolo_destro = lbl_titolo_destro
        layout_destro.addWidget(lbl_titolo_destro)

        lbl_desc = QLabel(tr("ctrl_desc"))
        lbl_desc.setWordWrap(True)
        if config.TEMA_ATTUALE == "scuro":
            lbl_desc.setStyleSheet("color: #94a3b8; font-size: 8.5pt;")
        else:
            lbl_desc.setStyleSheet("color: #475569; font-size: 8.5pt;")
        lbl_desc.setFixedWidth(160)
        self.lbl_desc = lbl_desc
        layout_destro.addWidget(lbl_desc)

        layout_destro.addSpacing(15)

        self.btn_salva = QPushButton(tr("ctrl_salva_applica"))
        self.btn_salva.setMinimumHeight(44)
        self.btn_salva.setStyleSheet("background-color: #16a34a; color: white; font-weight: bold; font-size: 9.5pt; border-radius: 5px;")
        self.btn_salva.clicked.connect(self.salva_ed_applica)
        layout_destro.addWidget(self.btn_salva)

        self.btn_colori_led = QPushButton(tr("ctrl_colori_led"))
        self.btn_colori_led.setMinimumHeight(38)
        self.btn_colori_led.setStyleSheet("""
            QPushButton {
                background-color: #0284c7;
                color: white;
                font-weight: bold;
                font-size: 9pt;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #0369a1;
            }
        """)
        self.btn_colori_led.setToolTip(tr("ctrl_colori_led_tooltip"))
        self.btn_colori_led.clicked.connect(self.apri_dialog_colori_led)
        layout_destro.addWidget(self.btn_colori_led)

        self.btn_default = QPushButton(tr("ctrl_default"))
        self.btn_default.setMinimumHeight(38)
        self.btn_default.setStyleSheet("background-color: #64748b; color: white; font-weight: bold; font-size: 9pt; border-radius: 5px;")
        self.btn_default.clicked.connect(self.ripristina_default)
        layout_destro.addWidget(self.btn_default)

        layout_destro.addSpacing(10)

        self.btn_chiudi = QPushButton(tr("btn_chiudi"))
        self.btn_chiudi.setMinimumHeight(36)
        if config.TEMA_ATTUALE == "scuro":
            self.btn_chiudi.setStyleSheet("background-color: #334155; color: #f8fafc; font-weight: bold; font-size: 9pt; border-radius: 5px;")
        else:
            self.btn_chiudi.setStyleSheet("background-color: #e2e8f0; color: #1e293b; font-weight: bold; font-size: 9pt; border-radius: 5px;")
        self.btn_chiudi.clicked.connect(self.close)
        layout_destro.addWidget(self.btn_chiudi)

        layout_master.addLayout(layout_destro)

        self._parametri_iniziali = self.ottieni_tutti_parametri()
        self._forza_chiusura = False
        self.imposta_tema()

    def ottieni_tutti_parametri(self):
        """Restituisce la lista dei parametri di tutte le campane attualmente impostati nei controlli."""
        return [w.ottieni_parametri() for w in self.widgets_parametri]

    def ha_modifiche_non_salvate(self):
        """Verifica se l'utente ha modificato qualche parametro rispetto all'inizio o all'ultimo salvataggio."""
        if getattr(self, '_forza_chiusura', False):
            return False
        return self.ottieni_tutti_parametri() != getattr(self, '_parametri_iniziali', None)

    def reject(self):
        """Intercetta la chiusura con ESC o reject indirizzandola a closeEvent."""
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
            salvato = self.salva_ed_applica()
            if salvato:
                self._forza_chiusura = True
                event.accept()
                super().accept()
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

    def apri_dialog_colori_led(self):
        """Apre la finestra pop-up per personalizzare i colori dei LED di stato."""
        parent_mw = self.parent()
        def callback_salva(nuovi_colori):
            config.salva_colori_led(nuovi_colori)
            if parent_mw and hasattr(parent_mw, 'aggiorna_colori_tutte_campane'):
                parent_mw.aggiorna_colori_tutte_campane(nuovi_colori)
            QMessageBox.information(
                self,
                tr("popup_led_aggiornati_titolo"),
                tr("popup_led_aggiornati_msg")
            )

        if not hasattr(self, 'dialog_colori_led') or self.dialog_colori_led is None or not self.dialog_colori_led.isVisible():
            self.dialog_colori_led = DialogColoriLed(self, on_salva_callback=callback_salva)
            self.dialog_colori_led.show()
        else:
            self.dialog_colori_led.showNormal()
            self.dialog_colori_led.raise_()
            self.dialog_colori_led.activateWindow()

    def salva_ed_applica(self):
        """Raccoglie i parametri da ciascun riquadro e invoca la callback di salvataggio."""
        for w in self.widgets_parametri:
            if not w.verifica_rintocchi_calata(mostra_popup=True):
                return False
        tutti_params = [w.ottieni_parametri() for w in self.widgets_parametri]
        sincronizzato = False
        if self.on_salva_callback:
            sincronizzato = bool(self.on_salva_callback(tutti_params))
        msg_chiave = "popup_parametri_salvati_eeprom_msg" if sincronizzato else "popup_parametri_salvati_msg"
        QMessageBox.information(
            self,
            tr("popup_parametri_salvati_titolo"),
            tr(msg_chiave)
        )
        self._parametri_iniziali = self.ottieni_tutti_parametri()
        return True

    def ripristina_default(self):
        """Ripristina i valori predefiniti di fabbrica nei controlli di tutte le campane."""
        risp = QMessageBox.question(
            self,
            tr("popup_ripristina_parametri_titolo"),
            tr("popup_ripristina_parametri_msg"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if risp == QMessageBox.StandardButton.Yes:
            for i, w in enumerate(self.widgets_parametri):
                if i < len(config.CAMPANE_DEFAULT_CONFIG):
                    p = config.calcola_parametri_campana(config.CAMPANE_DEFAULT_CONFIG[i])
                    w.imposta_parametri(p)

    def riorganizza_griglia_campane(self, forza=False):
        """Dispone le campane su 1 o 2 file in base alla dimensione della finestra."""
        if not hasattr(self, 'widgets_parametri') or not self.widgets_parametri:
            return

        num_campane = len(self.widgets_parametri)
        zoom_pct = self.slider_zoom.value() if hasattr(self, 'slider_zoom') else 100
        scala = zoom_pct / 100.0
        h_soglia = max(500, int(720 * min(1.0, scala)))
        usa_due_file = (num_campane >= 4) and (self.isMaximized() or (self.height() >= h_soglia and self.width() >= 650))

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
            for i, pw in enumerate(self.widgets_parametri):
                if i < n_sopra:
                    self.fila_sopra_layout.addWidget(pw)
                else:
                    self.fila_sotto_layout.addWidget(pw)
        else:
            for pw in self.widgets_parametri:
                self.fila_sopra_layout.addWidget(pw)

    def on_zoom_cambiato(self, valore):
        """Regola lo zoom dei riquadri parametri delle campane."""
        if hasattr(self, 'lbl_zoom_valore'):
            self.lbl_zoom_valore.setText(f"{valore}%")
        self.applica_zoom()

    def applica_zoom(self):
        """Applica la scala grafica ai riquadri dei parametri campana e riorganizza la griglia."""
        zoom_pct = self.slider_zoom.value() if hasattr(self, 'slider_zoom') else 100
        scala = zoom_pct / 100.0

        for pw in self.widgets_parametri:
            if hasattr(pw, 'imposta_scala'):
                pw.imposta_scala(scala)

        self.riorganizza_griglia_campane(forza=True)

    def wheelEvent(self, event):
        """Gestisce lo zoom con Ctrl + Rotella del mouse quando l'evento arriva direttamente alla finestra."""
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = 0
            if hasattr(event, 'angleDelta'):
                delta = event.angleDelta().y()
            if delta == 0 and hasattr(event, 'delta'):
                delta = event.delta()
            if delta != 0 and hasattr(self, 'slider_zoom'):
                step = 5 if delta > 0 else -5
                nuovo_val = max(self.slider_zoom.minimum(), min(self.slider_zoom.maximum(), self.slider_zoom.value() + step))
                self.slider_zoom.setValue(nuovo_val)
                event.accept()
                return
        super().wheelEvent(event)

    def eventFilter(self, watched, event):
        """Intercetta Ctrl + Rotella su qualunque componente (scroll, contenitore, schede campana) per regolare lo zoom."""
        if event.type() == QEvent.Type.Wheel:
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                delta = 0
                if hasattr(event, 'angleDelta'):
                    delta = event.angleDelta().y()
                if delta == 0 and hasattr(event, 'delta'):
                    delta = event.delta()
                if delta != 0 and hasattr(self, 'slider_zoom'):
                    step = 5 if delta > 0 else -5
                    nuovo_val = max(self.slider_zoom.minimum(), min(self.slider_zoom.maximum(), self.slider_zoom.value() + step))
                    self.slider_zoom.setValue(nuovo_val)
                    return True
        return super().eventFilter(watched, event)

    def imposta_tema(self, tema=None):
        """Aggiorna lo stile del pannello di controllo e dei relativi controlli zoom in base al tema."""
        t = str(tema).strip().lower() if tema else config.TEMA_ATTUALE
        if t in ("notte", "night"):
            tema_norm = "notte"
        elif t in ("scuro", "dark", "nero", "black"):
            tema_norm = "scuro"
        else:
            tema_norm = "chiaro"

        bg_scroll = "#000000" if tema_norm == "scuro" else ("#0f172a" if tema_norm == "notte" else "#f8fafc")

        if hasattr(self, 'scroll'):
            self.scroll.setStyleSheet(f"background-color: {bg_scroll}; border: none;")
        if hasattr(self, 'campane_container'):
            self.campane_container.setStyleSheet(f"background-color: {bg_scroll};")

        if hasattr(self, 'lbl_titolo_destro'):
            col_t = "#ffffff" if tema_norm == "scuro" else ("#f8fafc" if tema_norm == "notte" else "#0f172a")
            self.lbl_titolo_destro.setStyleSheet(f"font-size: 11pt; color: {col_t};")
        if hasattr(self, 'lbl_desc'):
            col_d = "#a3a3a3" if tema_norm == "scuro" else ("#94a3b8" if tema_norm == "notte" else "#475569")
            self.lbl_desc.setStyleSheet(f"color: {col_d}; font-size: 8.5pt;")
        if hasattr(self, 'btn_chiudi'):
            if tema_norm == "scuro":
                self.btn_chiudi.setStyleSheet("background-color: #262626; color: #ffffff; font-weight: bold; font-size: 9pt; border: 1px solid #444444; border-radius: 5px;")
            elif tema_norm == "notte":
                self.btn_chiudi.setStyleSheet("background-color: #334155; color: #f8fafc; font-weight: bold; font-size: 9pt; border-radius: 5px;")
            else:
                self.btn_chiudi.setStyleSheet("background-color: #e2e8f0; color: #1e293b; font-weight: bold; font-size: 9pt; border-radius: 5px;")

        if hasattr(self, 'lbl_zoom_icona'):
            col_zi = "#ffffff" if tema_norm == "scuro" else ("#e2e8f0" if tema_norm == "notte" else "#334155")
            self.lbl_zoom_icona.setStyleSheet(f"color: {col_zi}; font-size: 8.5pt; font-weight: bold;")
        if hasattr(self, 'lbl_zoom_valore'):
            col_zv = "#ffffff" if tema_norm == "scuro" else ("#93c5fd" if tema_norm == "notte" else "#2563eb")
            self.lbl_zoom_valore.setStyleSheet(f"color: {col_zv}; font-size: 8.5pt; font-weight: bold; padding: 0px 2px;")
        if hasattr(self, 'btn_reset_zoom'):
            if tema_norm == "scuro":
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
                        border-color: #666666;
                    }
                """)
            elif tema_norm == "notte":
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

        if hasattr(self, 'widgets_parametri'):
            for pw in self.widgets_parametri:
                if hasattr(pw, 'imposta_tema'):
                    pw.imposta_tema(tema_norm)

        if hasattr(self, 'dialog_colori_led') and self.dialog_colori_led is not None and self.dialog_colori_led.isVisible():
            if hasattr(self.dialog_colori_led, 'imposta_tema'):
                self.dialog_colori_led.imposta_tema(tema_norm)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.riorganizza_griglia_campane()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self.riorganizza_griglia_campane()

    def retranslate_ui(self):
        """Aggiorna le etichette del pannello di controllo e di tutti i parametri campana al cambio lingua."""
        self.setWindowTitle(tr("ctrl_titolo_finestra"))
        if hasattr(self, 'lbl_titolo_destro'):
            self.lbl_titolo_destro.setText(tr("ctrl_titolo_destro"))
        if hasattr(self, 'lbl_desc'):
            self.lbl_desc.setText(tr("ctrl_desc"))
        if hasattr(self, 'btn_salva'):
            self.btn_salva.setText(tr("ctrl_salva_applica"))
        if hasattr(self, 'btn_colori_led'):
            self.btn_colori_led.setText(tr("ctrl_colori_led"))
            self.btn_colori_led.setToolTip(tr("ctrl_colori_led_tooltip"))
        if hasattr(self, 'btn_default'):
            self.btn_default.setText(tr("ctrl_default"))
        if hasattr(self, 'btn_chiudi'):
            self.btn_chiudi.setText(tr("btn_chiudi"))
        if hasattr(self, 'widgets_parametri'):
            for pw in self.widgets_parametri:
                if hasattr(pw, 'retranslate_ui'):
                    pw.retranslate_ui()
        if hasattr(self, 'dialog_colori_led') and self.dialog_colori_led and hasattr(self.dialog_colori_led, 'retranslate_ui'):
            self.dialog_colori_led.retranslate_ui()

