import math
from PyQt6.QtWidgets import QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from PyQt6.QtGui import QColor
from PyQt6.QtCore import Qt, QTimer
from core import config
from core.locale import tr
from ui.widgets.led_widget import LedWidget
from ui.widgets.bell_canvas import WidgetCampana

class PannelloCampanaWidget(QFrame):
    """Riquadro modulare per la visualizzazione e il controllo di una singola campana nel quadro principale."""
    def __init__(self, id_gruppo, dispatch_comando_callback, scala=1.0, nome_campana=None, freq_hz=None, on_rinomina_callback=None, on_suona_tocco_callback=None):
        super().__init__()
        self.id_gruppo = id_gruppo
        self.scala = scala
        self.tema = config.TEMA_ATTUALE
        self.nome_campana = nome_campana if nome_campana else f"{tr('campana')} {id_gruppo + 1}"
        self.on_rinomina_callback = on_rinomina_callback
        self.on_suona_tocco_callback = on_suona_tocco_callback
        self.on_selezione_rimozione_callback = None
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setObjectName("riquadro_campana")

        padding_btn = max(2, int(5 * scala))
        font_size_btn = max(8, int(10 * scala))
        font_size_info = max(7, int(9 * scala))
        font_size_titolo = max(9, int(11 * scala))
        self.font_size_titolo = font_size_titolo
        self.font_size_info = font_size_info
        led_diam = max(11, int(16 * scala))
        dim_grafico = max(90, int(170 * scala))
        dim_grafico_max = max(120, int(240 * scala))
        margin_layout = max(3, int(8 * scala))
        spacing_layout = max(2, int(4 * scala))

        largh_min = max(110, int(140 * max(0.50, min(1.6, scala))))
        largh_max = max(largh_min + 20, int(250 * max(0.50, min(1.6, scala))))
        alt_max = max(280, int(480 * max(0.50, min(1.6, scala))))
        self.setMinimumWidth(largh_min)
        self.setMaximumWidth(largh_max)
        self.setMaximumHeight(alt_max)

        layout = QVBoxLayout()
        layout.setContentsMargins(margin_layout, margin_layout, margin_layout, margin_layout)
        layout.setSpacing(spacing_layout)
        self.main_layout = layout

        # Barra superiore del riquadro: titolo e frequenza centrati, pulsante modifica nome ed eventuale 'x'
        layout_top_header = QHBoxLayout()
        layout_top_header.setContentsMargins(0, 0, 0, 0)
        layout_top_header.setSpacing(2)

        self.dummy_spacer_left = QWidget()
        self.dummy_spacer_left.setFixedSize(22, 22)
        layout_top_header.addWidget(self.dummy_spacer_left)

        layout_titolo_v = QVBoxLayout()
        layout_titolo_v.setContentsMargins(0, 0, 0, 0)
        layout_titolo_v.setSpacing(1)
        layout_titolo_v.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_titolo = QLabel(f"<b>{self.nome_campana}</b>")
        self.lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout_titolo_v.addWidget(self.lbl_titolo)

        freq_val = f"{freq_hz} Hz" if freq_hz else "--- Hz"
        self.lbl_frequenza = QLabel(freq_val)
        self.lbl_frequenza.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_frequenza.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lbl_frequenza.setToolTip(f"Frequenza {freq_val} — Clicca per ascoltare il tocco di prova")
        self.lbl_frequenza.mousePressEvent = lambda ev: self._suona_prova()
        layout_titolo_v.addWidget(self.lbl_frequenza, alignment=Qt.AlignmentFlag.AlignCenter)

        layout_top_header.addLayout(layout_titolo_v, stretch=1)

        layout_top_right = QHBoxLayout()
        layout_top_right.setContentsMargins(0, 0, 0, 0)
        layout_top_right.setSpacing(2)

        self.btn_modifica_nome = QPushButton("✎")
        self.btn_modifica_nome.setFixedSize(22, 22)
        self.btn_modifica_nome.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_modifica_nome.setToolTip(f"Modifica il nome di {self.nome_campana}")
        self.btn_modifica_nome.clicked.connect(self.apri_dialog_rinomina)
        layout_top_right.addWidget(self.btn_modifica_nome)

        self.btn_rimuovi = QPushButton("✕")
        self.btn_rimuovi.setFixedSize(22, 22)
        self.btn_rimuovi.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_rimuovi.setCheckable(True)
        self.btn_rimuovi.setToolTip("Seleziona per rimuovere questa campana")
        self.btn_rimuovi.setVisible(False)
        self.btn_rimuovi.setStyleSheet("""
            QPushButton {
                background-color: #fee2e2;
                color: #ef4444;
                font-weight: bold;
                font-size: 10pt;
                border: 1px solid #f87171;
                border-radius: 11px;
                padding: 0px;
            }
            QPushButton:hover {
                background-color: #fca5a5;
                color: #991b1b;
            }
            QPushButton:checked {
                background-color: #dc2626;
                color: #ffffff;
                border: 1px solid #991b1b;
            }
        """)
        self.btn_rimuovi.toggled.connect(self._on_toggled_rimuovi)
        layout_top_right.addWidget(self.btn_rimuovi)

        layout_top_header.addLayout(layout_top_right)
        layout.addLayout(layout_top_header)

        center_layout = QHBoxLayout()
        center_layout.setSpacing(spacing_layout)
        self.center_layout = center_layout

        led_layout = QVBoxLayout()
        led_layout.setSpacing(max(1, int(3 * scala)))
        self.led_layout = led_layout
        
        col_distesa = config.COLORI_LED_ATTUALI.get("distesa", "green")
        col_salita = config.COLORI_LED_ATTUALI.get("salita", "orange")
        col_concerto = config.COLORI_LED_ATTUALI.get("concerto", "lightblue")
        col_calata = config.COLORI_LED_ATTUALI.get("calata", "red")

        self.led_distesa  = LedWidget(col_distesa, led_diam)
        self.led_salita   = LedWidget(col_salita, led_diam)
        self.led_concerto = LedWidget(col_concerto, led_diam)
        self.led_calata   = LedWidget(col_calata, led_diam)

        for w in (self.led_distesa, self.led_salita, self.led_concerto, self.led_calata):
            led_layout.addWidget(w)

        center_layout.addLayout(led_layout)
        self.widget_grafico = WidgetCampana(dim_min=dim_grafico, dim_max=dim_grafico_max)
        center_layout.addWidget(self.widget_grafico, stretch=1)
        layout.addLayout(center_layout)

        self.lbl_info = QLabel("Stato: RIPOSO")
        self.lbl_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_info)

        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(max(2, int(3 * scala)))
        self.btn_layout = btn_layout
        self.padding_btn = padding_btn
        self.font_size_btn = font_size_btn
        self.bottoni_comando = {}

        bottoni = [(f"P1 - {tr('stato_distesa').upper()}", "distesa", "green", "white", "P1"), 
                   (f"P2 - {tr('stato_salita').upper()}", "salita", "orange", "black", "P2"),
                   (f"P3 - {tr('stato_concerto').upper()}", "concerto", "lightblue", "black", "P3"), 
                   (f"P4 - {tr('stato_calata').upper()}", "calata", "red", "white", "P4")]

        sync_btn = config.COLORI_LED_ATTUALI.get("applica_a_pulsanti", True)
        for testo, chiave, def_bg, def_fg, cmd in bottoni:
            bg_col = config.COLORI_LED_ATTUALI.get(chiave, def_bg) if sync_btn else def_bg
            if sync_btn and bg_col != def_bg:
                qc = QColor(bg_col)
                lum = qc.red() * 0.299 + qc.green() * 0.587 + qc.blue() * 0.114
                fg_col = "white" if lum < 140 else "black"
            else:
                fg_col = def_fg

            btn = QPushButton(testo)
            btn.setStyleSheet(f"background-color: {bg_col}; color: {fg_col}; font-weight: bold; padding: {padding_btn}px; font-size: {font_size_btn}pt;")
            btn.clicked.connect(lambda checked, i=id_gruppo, c=cmd: dispatch_comando_callback(i, c))
            btn_layout.addWidget(btn)
            self.bottoni_comando[cmd] = (btn, def_bg, def_fg)

        layout.addLayout(btn_layout)
        self.setLayout(layout)
        self.imposta_tema(config.TEMA_ATTUALE)

    def imposta_scala(self, scala):
        """Aggiorna dinamicamente la scala e le dimensioni di tutti i componenti del riquadro campana."""
        self.scala = scala
        padding_btn = max(2, int(5 * scala))
        font_size_btn = max(7, int(10 * scala))
        font_size_info = max(6, int(9 * scala))
        font_size_titolo = max(8, int(11 * scala))
        self.font_size_titolo = font_size_titolo
        self.font_size_info = font_size_info
        led_diam = max(9, int(16 * scala))
        dim_grafico = max(60, int(170 * scala))
        dim_grafico_max = max(90, int(240 * scala))
        margin_layout = max(2, int(8 * scala))
        spacing_layout = max(2, int(4 * scala))

        largh_min = max(110, int(140 * max(0.50, min(1.6, scala))))
        largh_max = max(largh_min + 20, int(250 * max(0.50, min(1.6, scala))))
        alt_max = max(280, int(480 * max(0.50, min(1.6, scala))))
        self.setMinimumWidth(largh_min)
        self.setMaximumWidth(largh_max)
        self.setMaximumHeight(alt_max)

        if hasattr(self, 'main_layout'):
            self.main_layout.setContentsMargins(margin_layout, margin_layout, margin_layout, margin_layout)
            self.main_layout.setSpacing(spacing_layout)

        if hasattr(self, 'led_layout'):
            self.led_layout.setSpacing(max(1, int(3 * scala)))

        for led in (getattr(self, 'led_distesa', None), getattr(self, 'led_salita', None),
                    getattr(self, 'led_concerto', None), getattr(self, 'led_calata', None)):
            if led is not None and hasattr(led, 'set_diametro'):
                led.set_diametro(led_diam)

        if hasattr(self, 'widget_grafico'):
            self.widget_grafico.setMinimumSize(dim_grafico, dim_grafico)
            self.widget_grafico.setMaximumSize(dim_grafico_max, dim_grafico_max)
            self.widget_grafico.update()

        if hasattr(self, 'btn_layout'):
            self.btn_layout.setSpacing(max(2, int(3 * scala)))

        self.padding_btn = padding_btn
        self.font_size_btn = font_size_btn
        self.aggiorna_colori_led(config.COLORI_LED_ATTUALI)
        self.imposta_tema(self.tema)

    def imposta_tema(self, tema="chiaro"):
        """Aggiorna lo stile del riquadro campana, titolo ed etichette in base al tema selezionato (chiaro, notte, scuro)."""
        t = str(tema).strip().lower() if tema else "chiaro"
        if t in ("notte", "night"):
            self.tema = "notte"
        elif t in ("scuro", "dark", "nero", "black"):
            self.tema = "scuro"
        else:
            self.tema = "chiaro"

        if self.is_selezionata_per_rimozione():
            self.imposta_evidenziazione_rimozione(True)
        else:
            if self.tema == "scuro":
                self.setStyleSheet("PannelloCampanaWidget#riquadro_campana { border: 2px solid #2e2e2e; border-radius: 8px; background: #141414; }")
            elif self.tema == "notte":
                self.setStyleSheet("PannelloCampanaWidget#riquadro_campana { border: 2px solid #334155; border-radius: 8px; background: #1e293b; }")
            else:
                self.setStyleSheet("PannelloCampanaWidget#riquadro_campana { border: 2px solid #a0a0a0; border-radius: 8px; background: #f8f9fa; }")

        font_size_titolo = getattr(self, 'font_size_titolo', 10)
        font_size_info = getattr(self, 'font_size_info', 8)
        font_size_freq = max(7, font_size_titolo - 2)

        if self.tema == "scuro":
            self.lbl_titolo.setStyleSheet(f"font-size: {font_size_titolo}pt; color: #ffffff;")
            self.lbl_frequenza.setStyleSheet(f"""
                QLabel {{
                    font-size: {font_size_freq}pt;
                    color: #ffffff;
                    font-weight: bold;
                    background-color: #262626;
                    border: 1px solid #444444;
                    border-radius: 4px;
                    padding: 1px 6px;
                }}
            """)
            self.lbl_info.setStyleSheet(f"font-size: {font_size_info}pt; color: #a3a3a3;")
        elif self.tema == "notte":
            self.lbl_titolo.setStyleSheet(f"font-size: {font_size_titolo}pt; color: #f8fafc;")
            self.lbl_frequenza.setStyleSheet(f"""
                QLabel {{
                    font-size: {font_size_freq}pt;
                    color: #93c5fd;
                    font-weight: bold;
                    background-color: #1e3a5f;
                    border: 1px solid #2563eb;
                    border-radius: 4px;
                    padding: 1px 6px;
                }}
            """)
            self.lbl_info.setStyleSheet(f"font-size: {font_size_info}pt; color: #cbd5e1;")
        else:
            self.lbl_titolo.setStyleSheet(f"font-size: {font_size_titolo}pt; color: #0f172a;")
            self.lbl_frequenza.setStyleSheet(f"""
                QLabel {{
                    font-size: {font_size_freq}pt;
                    color: #2563eb;
                    font-weight: bold;
                    background-color: #eff6ff;
                    border: 1px solid #bfdbfe;
                    border-radius: 4px;
                    padding: 1px 6px;
                }}
            """)
            self.lbl_info.setStyleSheet(f"font-size: {font_size_info}pt; color: #1e293b;")

        if hasattr(self, 'btn_modifica_nome'):
            if self.tema == "scuro":
                self.btn_modifica_nome.setStyleSheet("""
                    QPushButton {
                        background-color: #262626;
                        color: #ffffff;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #444444;
                        border-radius: 4px;
                        padding: 0px;
                    }
                    QPushButton:hover {
                        background-color: #383838;
                        color: #ffffff;
                        border-color: #666666;
                    }
                """)
            elif self.tema == "notte":
                self.btn_modifica_nome.setStyleSheet("""
                    QPushButton {
                        background-color: #334155;
                        color: #93c5fd;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #475569;
                        border-radius: 4px;
                        padding: 0px;
                    }
                    QPushButton:hover {
                        background-color: #2563eb;
                        color: #ffffff;
                        border-color: #3b82f6;
                    }
                """)
            else:
                self.btn_modifica_nome.setStyleSheet("""
                    QPushButton {
                        background-color: #eff6ff;
                        color: #2563eb;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #bfdbfe;
                        border-radius: 4px;
                        padding: 0px;
                    }
                    QPushButton:hover {
                        background-color: #2563eb;
                        color: #ffffff;
                        border-color: #1d4ed8;
                    }
                """)

        if hasattr(self, 'widget_grafico'):
            self.widget_grafico.update()

    def aggiorna_colori_led(self, colori):
        """Aggiorna i colori dei LED di stato (e pulsanti di comando se abilitato) in tempo reale."""
        if "distesa" in colori:
            self.led_distesa.set_color(colori["distesa"])
        if "salita" in colori:
            self.led_salita.set_color(colori["salita"])
        if "concerto" in colori:
            self.led_concerto.set_color(colori["concerto"])
        if "calata" in colori:
            self.led_calata.set_color(colori["calata"])

        sync_btn = colori.get("applica_a_pulsanti", True)
        mappa = {
            "P1": ("distesa", "green", "white"),
            "P2": ("salita", "orange", "black"),
            "P3": ("concerto", "lightblue", "black"),
            "P4": ("calata", "red", "white")
        }
        for cmd, (chiave, def_bg, def_fg) in mappa.items():
            if cmd in self.bottoni_comando:
                btn, _, _ = self.bottoni_comando[cmd]
                bg_col = colori.get(chiave, def_bg) if sync_btn else def_bg
                if sync_btn and bg_col != def_bg:
                    qc = QColor(bg_col)
                    lum = qc.red() * 0.299 + qc.green() * 0.587 + qc.blue() * 0.114
                    fg_col = "white" if lum < 140 else "black"
                else:
                    fg_col = def_fg
                btn.setStyleSheet(f"background-color: {bg_col}; color: {fg_col}; font-weight: bold; padding: {self.padding_btn}px; font-size: {self.font_size_btn}pt;")

    def set_modalita_rimozione(self, attiva):
        """Attiva o disattiva la modalità rimozione mostrando/nascondendo il pulsante 'x'."""
        self.btn_rimuovi.setVisible(attiva)
        if hasattr(self, 'btn_modifica_nome'):
            self.btn_modifica_nome.setVisible(not attiva)
        if not attiva:
            self.btn_rimuovi.setChecked(False)
            self.imposta_evidenziazione_rimozione(False)

    def _on_toggled_rimuovi(self, checked):
        self.imposta_evidenziazione_rimozione(checked)
        if self.on_selezione_rimozione_callback:
            self.on_selezione_rimozione_callback(self.id_gruppo, checked)

    def imposta_evidenziazione_rimozione(self, evidenzia):
        """Evidenzia il riquadro della campana in rosso se selezionata per la rimozione."""
        tema = getattr(self, 'tema', config.TEMA_ATTUALE)
        if evidenzia:
            bg_col = "#260505" if tema == "scuro" else ("#450a0a" if tema == "notte" else "#fef2f2")
            self.setStyleSheet(f"PannelloCampanaWidget#riquadro_campana {{ border: 3px solid #dc2626; border-radius: 8px; background: {bg_col}; }}")
        else:
            if tema == "scuro":
                self.setStyleSheet("PannelloCampanaWidget#riquadro_campana { border: 2px solid #2e2e2e; border-radius: 8px; background: #141414; }")
            elif tema == "notte":
                self.setStyleSheet("PannelloCampanaWidget#riquadro_campana { border: 2px solid #334155; border-radius: 8px; background: #1e293b; }")
            else:
                self.setStyleSheet("PannelloCampanaWidget#riquadro_campana { border: 2px solid #a0a0a0; border-radius: 8px; background: #f8f9fa; }")

    def is_selezionata_per_rimozione(self):
        return self.btn_rimuovi.isChecked()

    def imposta_nome(self, nome):
        """Aggiorna il nome visualizzato per questa campana."""
        self.nome_campana = nome
        self.lbl_titolo.setText(f"<b>{nome}</b>")
        if hasattr(self, 'btn_modifica_nome'):
            self.btn_modifica_nome.setToolTip(f"Modifica il nome di {nome}")

    def imposta_identita(self, nome, freq_hz):
        """Aggiorna il nome e l'etichetta di frequenza visualizzata per questa campana."""
        self.nome_campana = nome
        self.lbl_titolo.setText(f"<b>{nome}</b>")
        self.lbl_frequenza.setText(f"{freq_hz} Hz" if freq_hz else "--- Hz")
        if hasattr(self, 'btn_modifica_nome'):
            self.btn_modifica_nome.setToolTip(f"Modifica il nome di {nome}")

    def apri_dialog_rinomina(self):
        """Apre la finestra pop-up per modificare il nome di questa campana."""
        from ui.dialogs.bell_manager import DialogModificaNomeCampana
        if hasattr(self, 'dialog_rinomina') and self.dialog_rinomina is not None and self.dialog_rinomina.isVisible():
            self.dialog_rinomina.showNormal()
            self.dialog_rinomina.raise_()
            self.dialog_rinomina.activateWindow()
            return

        self.dialog_rinomina = DialogModificaNomeCampana(
            parent=self.window(),
            id_campana=self.id_gruppo,
            nome_attuale=self.nome_campana
        )
        def on_accettato():
            nuovo_nome = self.dialog_rinomina.ottieni_nuovo_nome()
            if nuovo_nome and nuovo_nome != self.nome_campana:
                if self.on_rinomina_callback:
                    self.on_rinomina_callback(self.id_gruppo, nuovo_nome)
                else:
                    self.imposta_nome(nuovo_nome)

        self.dialog_rinomina.accepted.connect(on_accettato)
        self.dialog_rinomina.show()

    def aggiorna_dati(self, theta, theta_reale, ampiezza, stato):
        """Aggiorna gli angoli visualizzati, il testo di stato e l'accensione dei LED."""
        self.widget_grafico.set_theta(theta, theta_reale)
        stati_chiavi = ["stato_riposo", "stato_salita", "stato_bicchiere", "stato_concerto", "stato_calata", "stato_distesa_salita", "stato_distesa_discesa", "stato_distesa_regime"]
        nome = tr(stati_chiavi[stato]).upper() if stato < len(stati_chiavi) else "SCONOSCIUTO"
        self.lbl_info.setText(f"Id: {math.degrees(theta):.1f}° | Re: {math.degrees(theta_reale):.1f}°\nStato: {nome}")
        self.led_salita.set_state(stato == 1)
        self.led_concerto.set_state(stato == 3)
        self.led_calata.set_state(stato == 4)
        self.led_distesa.set_state(stato in [5, 6, 7])

    def segnala_tocco_acustico(self, direzione=1):
        """Attiva il feedback visivo dell'impatto sonoro del battacchio sul canvas grafico."""
        if hasattr(self, 'widget_grafico') and self.widget_grafico:
            self.widget_grafico.attiva_impulso_visivo(direzione)

    def simula_pressione_pulsante(self, cmd):
        """Evidenzia brevemente il pulsante di comando (P1..P4) per riflettere l'azionamento durante la riproduzione."""
        if not hasattr(self, 'bottoni_comando') or cmd not in self.bottoni_comando:
            return
        entry = self.bottoni_comando[cmd]
        btn = entry[0] if isinstance(entry, tuple) else entry
        def_bg = entry[1] if isinstance(entry, tuple) and len(entry) > 1 else "#3b82f6"
        def_fg = entry[2] if isinstance(entry, tuple) and len(entry) > 2 else "white"

        # Stile di pressione attiva ad alto contrasto
        btn.setStyleSheet(f"background-color: #f59e0b; color: #000000; font-weight: bold; border: 2px solid #ffffff; padding: {self.padding_btn}px; font-size: {self.font_size_btn}pt;")

        def ripristina():
            try:
                btn.setStyleSheet(f"background-color: {def_bg}; color: {def_fg}; font-weight: bold; padding: {self.padding_btn}px; font-size: {self.font_size_btn}pt;")
            except Exception:
                pass

        QTimer.singleShot(180, ripristina)

    def retranslate_ui(self):
        """Aggiorna le etichette dei pulsanti di comando al cambio lingua."""
        mappa = {
            "P1": f"P1 - {tr('stato_distesa').upper()}",
            "P2": f"P2 - {tr('stato_salita').upper()}",
            "P3": f"P3 - {tr('stato_concerto').upper()}",
            "P4": f"P4 - {tr('stato_calata').upper()}"
        }
        for cmd, info in getattr(self, 'bottoni_comando', {}).items():
            btn = info[0] if isinstance(info, tuple) else info
            if cmd in mappa:
                btn.setText(mappa[cmd])

    def _suona_prova(self):
        """Riproduce il suono del tocco della campana (per prova/collaudo audio immediato)."""
        if hasattr(self, 'on_suona_tocco_callback') and self.on_suona_tocco_callback:
            self.on_suona_tocco_callback(self.id_gruppo)
