from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
    QGroupBox, QCheckBox, QColorDialog
)
from PyQt6.QtGui import QColor
from PyQt6.QtCore import Qt
from core import config
from core.locale import tr
from ui.widgets.led_widget import LedWidget
from ui.base_dialog import chiedi_salvataggio_modifiche

class DialogColoriLed(QDialog):
    """Finestra pop-up per personalizzare i colori dei LED di stato delle campane."""
    def __init__(self, parent=None, on_salva_callback=None):
        super().__init__(parent)
        self.setWindowTitle(tr("led_titolo_finestra"))
        self.resize(520, 520)
        self.setMinimumSize(480, 480)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)
        self.on_salva_callback = on_salva_callback

        self.colori_temp = dict(config.COLORI_LED_ATTUALI)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        self.lbl_titolo = QLabel(f"<b>{tr('led_titolo_banner')}</b>")
        self.lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_titolo)

        self.lbl_desc = QLabel(tr("led_descrizione"))
        self.lbl_desc.setWordWrap(True)
        layout.addWidget(self.lbl_desc)

        self.group = QGroupBox(tr("led_gruppo_stati"))
        grid = QGridLayout(self.group)
        grid.setContentsMargins(14, 14, 14, 14)
        grid.setSpacing(10)

        lbl_h_stato = QLabel(f"<b>{tr('led_hdr_modalita')}</b>")
        lbl_h_led   = QLabel(f"<b>{tr('led_hdr_acceso')}</b>")
        lbl_h_col   = QLabel(f"<b>{tr('led_hdr_colore')}</b>")
        lbl_h_act   = QLabel(f"<b>{tr('led_hdr_azione')}</b>")
        self.headers = [lbl_h_stato, lbl_h_led, lbl_h_col, lbl_h_act]
        for h, c in [(lbl_h_stato, 0), (lbl_h_led, 1), (lbl_h_col, 2), (lbl_h_act, 3)]:
            grid.addWidget(h, 0, c)

        self.stati_config = [
            ("salita", "Salita (P2)", "Rintocchi verso la posizione a bicchiere"),
            ("distesa", "Distesa (P1)", "Suono a distesa a pieno regime"),
            ("concerto", "Concerto (P3)", "Suono a concerto / bicchiere"),
            ("calata", "Calata (P4)", "Smorzamento e frenata della campana")
        ]

        self.swatches = {}
        self.led_previews = {}
        self.labels_nomi = []
        self.buttons_scegli = []

        for row_idx, (chiave, nome_visibile, tooltip) in enumerate(self.stati_config, start=1):
            lbl_nome = QLabel(f"<b>{nome_visibile}</b>")
            lbl_nome.setToolTip(tooltip)
            self.labels_nomi.append(lbl_nome)
            grid.addWidget(lbl_nome, row_idx, 0)

            led_prev = LedWidget(self.colori_temp.get(chiave, "gray"), diametro=22)
            led_prev.set_state(True)
            self.led_previews[chiave] = led_prev
            grid.addWidget(led_prev, row_idx, 1, alignment=Qt.AlignmentFlag.AlignCenter)

            btn_swatch = QPushButton()
            btn_swatch.setFixedSize(120, 28)
            btn_swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_swatch.setToolTip("Clicca per selezionare un nuovo colore per questo stato")
            btn_swatch.clicked.connect(lambda checked, k=chiave: self.scegli_colore(k))
            self.swatches[chiave] = btn_swatch
            grid.addWidget(btn_swatch, row_idx, 2)

            btn_scegli = QPushButton(tr("led_btn_scegli"))
            btn_scegli.setFixedHeight(28)
            btn_scegli.clicked.connect(lambda checked, k=chiave: self.scegli_colore(k))
            self.buttons_scegli.append(btn_scegli)
            grid.addWidget(btn_scegli, row_idx, 3)

        layout.addWidget(self.group)

        box_palette = QHBoxLayout()
        box_palette.setSpacing(6)
        self.lbl_pal = QLabel(f"<b>{tr('led_lbl_temi')}</b>")
        box_palette.addWidget(self.lbl_pal)

        temi = [
            ("Predefiniti", {"salita": "orange", "distesa": "green", "concerto": "lightblue", "calata": "red"}),
            ("Brillante", {"salita": "#f59e0b", "distesa": "#10b981", "concerto": "#06b6d4", "calata": "#ef4444"}),
            ("Neon", {"salita": "#ffb703", "distesa": "#00f5d4", "concerto": "#7b2cbf", "calata": "#f72585"}),
            ("Pastello", {"salita": "#fdba74", "distesa": "#86efac", "concerto": "#93c5fd", "calata": "#fca5a5"})
        ]
        self.buttons_temi = []
        for nome_tema, dict_tema in temi:
            btn_t = QPushButton(nome_tema)
            btn_t.setFixedHeight(24)
            btn_t.clicked.connect(lambda checked, t=dict_tema: self.applica_tema_rapido(t))
            self.buttons_temi.append(btn_t)
            box_palette.addWidget(btn_t)

        box_palette.addStretch()
        layout.addLayout(box_palette)

        self.chk_pulsanti = QCheckBox(tr("led_chk_pulsanti"))
        self.chk_pulsanti.setChecked(self.colori_temp.get("applica_a_pulsanti", True))
        layout.addWidget(self.chk_pulsanti)

        layout_footer = QHBoxLayout()
        self.btn_reset = QPushButton(tr("led_btn_reset"))
        self.btn_reset.setFixedHeight(32)
        self.btn_reset.setStyleSheet("""
            QPushButton {
                background-color: #64748b;
                color: #ffffff;
                font-weight: bold;
                font-size: 8.5pt;
                border-radius: 4px;
                padding: 4px 12px;
            }
            QPushButton:hover {
                background-color: #475569;
            }
        """)
        self.btn_reset.clicked.connect(self.ripristina_default)
        layout_footer.addWidget(self.btn_reset)

        layout_footer.addStretch()

        self.btn_annulla = QPushButton(tr("btn_annulla"))
        self.btn_annulla.setFixedSize(85, 32)
        self.btn_annulla.clicked.connect(self.close)
        layout_footer.addWidget(self.btn_annulla)

        self.btn_salva = QPushButton(tr("led_btn_salva"))
        self.btn_salva.setFixedHeight(32)
        self.btn_salva.setStyleSheet("""
            QPushButton {
                background-color: #16a34a;
                color: #ffffff;
                font-weight: bold;
                font-size: 8.5pt;
                border-radius: 4px;
                padding: 4px 16px;
            }
            QPushButton:hover {
                background-color: #15803d;
            }
        """)
        self.btn_salva.clicked.connect(self.salva_colori)
        layout_footer.addWidget(self.btn_salva)

        layout.addLayout(layout_footer)
        self.imposta_tema()
        self.aggiorna_anteprime()

        self._colori_iniziali = dict(self.colori_temp)
        self._chk_iniziale = self.chk_pulsanti.isChecked()
        self._forza_chiusura = False

    def imposta_tema(self, tema=None):
        """Applica il tema selezionato (chiaro, notte o scuro) all'interfaccia di configurazione colori LED."""
        if tema is None:
            tema = getattr(config, 'TEMA_ATTUALE', 'chiaro')
        t = str(tema).strip().lower()
        if t in ('scuro', 'dark', 'nero', 'black'):
            tema_norm = 'scuro'
        elif t in ('notte', 'night'):
            tema_norm = 'notte'
        else:
            tema_norm = 'chiaro'

        if tema_norm == 'scuro':
            self.setStyleSheet("background-color: #000000; color: #ffffff;")
            if hasattr(self, 'lbl_titolo'):
                self.lbl_titolo.setStyleSheet("font-size: 11.5pt; color: #ffffff;")
            if hasattr(self, 'lbl_desc'):
                self.lbl_desc.setStyleSheet("color: #a3a3a3; font-size: 8.5pt;")
            if hasattr(self, 'group'):
                self.group.setStyleSheet("""
                    QGroupBox {
                        font-weight: bold;
                        font-size: 9pt;
                        color: #ffffff;
                        border: 1px solid #333333;
                        border-radius: 6px;
                        margin-top: 8px;
                        padding-top: 12px;
                        background: #141414;
                    }
                    QGroupBox::title {
                        subcontrol-origin: margin;
                        left: 10px;
                        padding: 0 4px;
                        color: #ffffff;
                    }
                """)
            if hasattr(self, 'headers'):
                for h in self.headers:
                    h.setStyleSheet("color: #a3a3a3; font-size: 8pt;")
            if hasattr(self, 'labels_nomi'):
                for lbl in self.labels_nomi:
                    lbl.setStyleSheet("font-size: 9pt; color: #ffffff;")
            if hasattr(self, 'buttons_scegli'):
                for btn in self.buttons_scegli:
                    btn.setStyleSheet("""
                        QPushButton {
                            background-color: #262626;
                            color: #ffffff;
                            font-size: 8.5pt;
                            font-weight: bold;
                            border: 1px solid #383838;
                            border-radius: 4px;
                            padding: 2px 10px;
                        }
                        QPushButton:hover {
                            background-color: #333333;
                        }
                    """)
            if hasattr(self, 'lbl_pal'):
                self.lbl_pal.setStyleSheet("color: #a3a3a3; font-size: 8.5pt;")
            if hasattr(self, 'buttons_temi'):
                for btn in self.buttons_temi:
                    btn.setStyleSheet("""
                        QPushButton {
                            background-color: #262626;
                            color: #ffffff;
                            font-size: 8pt;
                            border: 1px solid #383838;
                            border-radius: 4px;
                            padding: 2px 8px;
                        }
                        QPushButton:hover {
                            background-color: #333333;
                        }
                    """)
            if hasattr(self, 'chk_pulsanti'):
                self.chk_pulsanti.setStyleSheet("font-size: 8.5pt; color: #ffffff;")
            if hasattr(self, 'btn_annulla'):
                self.btn_annulla.setStyleSheet("""
                    QPushButton {
                        background-color: #262626;
                        color: #ffffff;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #383838;
                        border-radius: 4px;
                    }
                    QPushButton:hover {
                        background-color: #333333;
                    }
                """)
        elif tema_norm == 'notte':
            self.setStyleSheet("background-color: #0f172a; color: #f8fafc;")
            if hasattr(self, 'lbl_titolo'):
                self.lbl_titolo.setStyleSheet("font-size: 11.5pt; color: #38bdf8;")
            if hasattr(self, 'lbl_desc'):
                self.lbl_desc.setStyleSheet("color: #94a3b8; font-size: 8.5pt;")
            if hasattr(self, 'group'):
                self.group.setStyleSheet("""
                    QGroupBox {
                        font-weight: bold;
                        font-size: 9pt;
                        color: #f8fafc;
                        border: 1px solid #334155;
                        border-radius: 6px;
                        margin-top: 8px;
                        padding-top: 12px;
                        background: #1e293b;
                    }
                    QGroupBox::title {
                        subcontrol-origin: margin;
                        left: 10px;
                        padding: 0 4px;
                        color: #93c5fd;
                    }
                """)
            if hasattr(self, 'headers'):
                for h in self.headers:
                    h.setStyleSheet("color: #64748b; font-size: 8pt;")
            if hasattr(self, 'labels_nomi'):
                for lbl in self.labels_nomi:
                    lbl.setStyleSheet("font-size: 9pt; color: #f8fafc;")
            if hasattr(self, 'buttons_scegli'):
                for btn in self.buttons_scegli:
                    btn.setStyleSheet("""
                        QPushButton {
                            background-color: #334155;
                            color: #f8fafc;
                            font-size: 8.5pt;
                            font-weight: bold;
                            border: 1px solid #475569;
                            border-radius: 4px;
                            padding: 2px 10px;
                        }
                        QPushButton:hover {
                            background-color: #475569;
                        }
                    """)
            if hasattr(self, 'lbl_pal'):
                self.lbl_pal.setStyleSheet("color: #94a3b8; font-size: 8.5pt;")
            if hasattr(self, 'buttons_temi'):
                for btn in self.buttons_temi:
                    btn.setStyleSheet("""
                        QPushButton {
                            background-color: #1e293b;
                            color: #93c5fd;
                            font-size: 8pt;
                            border: 1px solid #334155;
                            border-radius: 4px;
                            padding: 2px 8px;
                        }
                        QPushButton:hover {
                            background-color: #2563eb;
                            color: #ffffff;
                        }
                    """)
            if hasattr(self, 'chk_pulsanti'):
                self.chk_pulsanti.setStyleSheet("font-size: 8.5pt; color: #f8fafc;")
            if hasattr(self, 'btn_annulla'):
                self.btn_annulla.setStyleSheet("""
                    QPushButton {
                        background-color: #334155;
                        color: #f8fafc;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border-radius: 4px;
                    }
                    QPushButton:hover {
                        background-color: #475569;
                    }
                """)
        else:
            self.setStyleSheet("background-color: #ffffff; color: #0f172a;")
            if hasattr(self, 'lbl_titolo'):
                self.lbl_titolo.setStyleSheet("font-size: 11.5pt; color: #0f172a;")
            if hasattr(self, 'lbl_desc'):
                self.lbl_desc.setStyleSheet("color: #475569; font-size: 8.5pt;")
            if hasattr(self, 'group'):
                self.group.setStyleSheet("""
                    QGroupBox {
                        font-weight: bold;
                        font-size: 9pt;
                        color: #0f172a;
                        border: 1px solid #cbd5e1;
                        border-radius: 6px;
                        margin-top: 8px;
                        padding-top: 12px;
                        background: #ffffff;
                    }
                    QGroupBox::title {
                        subcontrol-origin: margin;
                        left: 10px;
                        padding: 0 4px;
                        color: #2563eb;
                    }
                """)
            if hasattr(self, 'headers'):
                for h in self.headers:
                    h.setStyleSheet("color: #64748b; font-size: 8pt;")
            if hasattr(self, 'labels_nomi'):
                for lbl in self.labels_nomi:
                    lbl.setStyleSheet("font-size: 9pt; color: #1e293b;")
            if hasattr(self, 'buttons_scegli'):
                for btn in self.buttons_scegli:
                    btn.setStyleSheet("""
                        QPushButton {
                            background-color: #f1f5f9;
                            color: #1e293b;
                            font-size: 8.5pt;
                            font-weight: bold;
                            border: 1px solid #cbd5e1;
                            border-radius: 4px;
                            padding: 2px 10px;
                        }
                        QPushButton:hover {
                            background-color: #e2e8f0;
                        }
                    """)
            if hasattr(self, 'lbl_pal'):
                self.lbl_pal.setStyleSheet("color: #475569; font-size: 8.5pt;")
            if hasattr(self, 'buttons_temi'):
                for btn in self.buttons_temi:
                    btn.setStyleSheet("""
                        QPushButton {
                            background-color: #f8fafc;
                            color: #334155;
                            font-size: 8pt;
                            border: 1px solid #cbd5e1;
                            border-radius: 4px;
                            padding: 2px 8px;
                        }
                        QPushButton:hover {
                            background-color: #e2e8f0;
                            color: #0f172a;
                        }
                    """)
            if hasattr(self, 'chk_pulsanti'):
                self.chk_pulsanti.setStyleSheet("font-size: 8.5pt; color: #334155;")
            if hasattr(self, 'btn_annulla'):
                self.btn_annulla.setStyleSheet("""
                    QPushButton {
                        background-color: #e2e8f0;
                        color: #1e293b;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border-radius: 4px;
                    }
                    QPushButton:hover {
                        background-color: #cbd5e1;
                    }
                """)


    def ha_modifiche_non_salvate(self):
        """Verifica se l'utente ha modificato i colori o la spunta rispetto all'inizio o all'ultimo salvataggio."""
        if getattr(self, '_forza_chiusura', False):
            return False
        return (self.colori_temp != getattr(self, '_colori_iniziali', None) or
                self.chk_pulsanti.isChecked() != getattr(self, '_chk_iniziale', None))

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
            salvato = self.salva_colori()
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

    def scegli_colore(self, chiave):
        col_attuale = QColor(self.colori_temp.get(chiave, "gray"))
        col_scelto = QColorDialog.getColor(col_attuale, self, tr("led_dialog_colore", chiave=chiave.upper()))
        if col_scelto.isValid():
            self.colori_temp[chiave] = col_scelto.name()
            self.aggiorna_anteprime()

    def applica_tema_rapido(self, tema_dict):
        self.colori_temp.update(tema_dict)
        self.aggiorna_anteprime()

    def ripristina_default(self):
        self.colori_temp.update(config.COLORI_LED_DEFAULT)
        self.chk_pulsanti.setChecked(True)
        self.aggiorna_anteprime()

    def aggiorna_anteprime(self):
        for chiave, _, _ in self.stati_config:
            col_str = self.colori_temp.get(chiave, "gray")
            qc = QColor(col_str)
            lum = qc.red() * 0.299 + qc.green() * 0.587 + qc.blue() * 0.114
            fg = "#ffffff" if lum < 140 else "#000000"

            if chiave in self.led_previews:
                self.led_previews[chiave].set_color(col_str)

            if chiave in self.swatches:
                hex_str = qc.name().upper()
                self.swatches[chiave].setText(f"{col_str.capitalize()} ({hex_str})")
                self.swatches[chiave].setStyleSheet(f"""
                    QPushButton {{
                        background-color: {col_str};
                        color: {fg};
                        font-weight: bold;
                        font-size: 8pt;
                        border: 1.5px solid #94a3b8;
                        border-radius: 4px;
                    }}
                """)

    def salva_colori(self):
        self.colori_temp["applica_a_pulsanti"] = self.chk_pulsanti.isChecked()
        if self.on_salva_callback:
            self.on_salva_callback(self.colori_temp)
        self._colori_iniziali = dict(self.colori_temp)
        self._chk_iniziale = self.chk_pulsanti.isChecked()
        self._forza_chiusura = True
        self.accept()
        return True

    def retranslate_ui(self):
        """Aggiorna le etichette della finestra colori LED al cambio di lingua."""
        self.setWindowTitle(tr("led_titolo_finestra"))
        if hasattr(self, 'lbl_titolo'):
            self.lbl_titolo.setText(f"<b>{tr('led_titolo_banner')}</b>")
        if hasattr(self, 'lbl_desc'):
            self.lbl_desc.setText(tr("led_descrizione"))
        if hasattr(self, 'group'):
            self.group.setTitle(tr("led_gruppo_stati"))
        if hasattr(self, 'headers') and len(self.headers) >= 4:
            self.headers[0].setText(f"<b>{tr('led_hdr_modalita')}</b>")
            self.headers[1].setText(f"<b>{tr('led_hdr_acceso')}</b>")
            self.headers[2].setText(f"<b>{tr('led_hdr_colore')}</b>")
            self.headers[3].setText(f"<b>{tr('led_hdr_azione')}</b>")
        if hasattr(self, 'buttons_scegli'):
            for btn in self.buttons_scegli:
                btn.setText(tr("led_btn_scegli"))
        if hasattr(self, 'lbl_pal'):
            self.lbl_pal.setText(f"<b>{tr('led_lbl_temi')}</b>")
        if hasattr(self, 'chk_pulsanti'):
            self.chk_pulsanti.setText(tr("led_chk_pulsanti"))
        if hasattr(self, 'btn_reset'):
            self.btn_reset.setText(tr("led_btn_reset"))
        if hasattr(self, 'btn_annulla'):
            self.btn_annulla.setText(tr("btn_annulla"))
        if hasattr(self, 'btn_salva'):
            self.btn_salva.setText(tr("led_btn_salva"))

