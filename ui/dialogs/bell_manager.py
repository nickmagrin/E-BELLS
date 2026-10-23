"""
EBells26 - Dialog Gestione e Configurazione Campane
Contiene:
- DialogModificaNomeCampana: rinomina singola campana
- DialogRiordinaCampane: drag&drop e riordino campane nel quadro comandi
- DialogAggiungiCampana: creazione guidata di una nuova campana con pin e parametri
"""

import copy
from PyQt6.QtCore import Qt, QEvent
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox, QListWidget, QListWidgetItem,
    QAbstractItemView, QGroupBox, QComboBox, QFormLayout,
    QSlider, QWidget, QGridLayout
)

from core import config
from core.locale import tr
from core.config import NOTE_FREQUENZE_DEFAULT, ottieni_pin_proposti_campana
from ui.dialogs.control_panel import PannelloParametriCampanaWidget
from ui.base_dialog import chiedi_salvataggio_modifiche


class DialogModificaNomeCampana(QDialog):
    """Finestra pop-up per modificare il nome di una specifica campana."""
    def __init__(self, parent=None, id_campana=0, nome_attuale=""):
        super().__init__(parent)
        self.id_campana = id_campana
        self.nome_attuale = nome_attuale
        self.nuovo_nome = nome_attuale
        self.setWindowTitle(tr("rinomina_titolo_finestra", id=id_campana + 1))
        self.resize(360, 165)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)
        self.setModal(False)

        t = config.TEMA_ATTUALE
        if t in ("notte", "night"):
            tema_norm = "notte"
        elif t in ("scuro", "dark", "nero", "black"):
            tema_norm = "scuro"
        else:
            tema_norm = "chiaro"

        if tema_norm == "scuro":
            bg_col = "#141414"
            fg_col = "#ffffff"
        elif tema_norm == "notte":
            bg_col = "#1e293b"
            fg_col = "#f8fafc"
        else:
            bg_col = "#ffffff"
            fg_col = "#0f172a"

        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg_col};
                color: {fg_col};
            }}
            QLabel {{
                color: {fg_col};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        self.lbl_titolo = QLabel(f"<b>{tr('rinomina_titolo', id=id_campana + 1)}</b>")
        self.lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if tema_norm == "scuro":
            self.lbl_titolo.setStyleSheet("font-size: 11pt; color: #ffffff;")
        elif tema_norm == "notte":
            self.lbl_titolo.setStyleSheet("font-size: 11pt; color: #3b82f6;")
        else:
            self.lbl_titolo.setStyleSheet("font-size: 11pt; color: #1d4ed8;")
        layout.addWidget(self.lbl_titolo)

        self.lbl_info = QLabel(tr("rinomina_info"))
        col_info = "#a3a3a3" if tema_norm == "scuro" else ("#94a3b8" if tema_norm == "notte" else "#475569")
        self.lbl_info.setStyleSheet(f"color: {col_info}; font-size: 8.5pt;")
        layout.addWidget(self.lbl_info)

        self.edit_nome = QLineEdit(nome_attuale)
        self.edit_nome.setPlaceholderText(tr("rinomina_placeholder"))
        self.edit_nome.setMinimumHeight(32)
        if tema_norm == "scuro":
            self.edit_nome.setStyleSheet("""
                QLineEdit {
                    background-color: #0a0a0a;
                    color: #ffffff;
                    border: 1px solid #333333;
                    border-radius: 5px;
                    padding: 4px 8px;
                    font-size: 9.5pt;
                    font-weight: bold;
                }
                QLineEdit:focus {
                    border: 2px solid #737373;
                }
            """)
        elif tema_norm == "notte":
            self.edit_nome.setStyleSheet("""
                QLineEdit {
                    background-color: #0f172a;
                    color: #f8fafc;
                    border: 1px solid #475569;
                    border-radius: 5px;
                    padding: 4px 8px;
                    font-size: 9.5pt;
                    font-weight: bold;
                }
                QLineEdit:focus {
                    border: 2px solid #3b82f6;
                }
            """)
        else:
            self.edit_nome.setStyleSheet("""
                QLineEdit {
                    background-color: #f8fafc;
                    color: #0f172a;
                    border: 1px solid #94a3b8;
                    border-radius: 5px;
                    padding: 4px 8px;
                    font-size: 9.5pt;
                    font-weight: bold;
                }
                QLineEdit:focus {
                    border: 2px solid #2563eb;
                }
            """)
        self.edit_nome.selectAll()
        self.edit_nome.returnPressed.connect(self.conferma_salvataggio)
        layout.addWidget(self.edit_nome)

        layout_btn = QHBoxLayout()
        layout_btn.setSpacing(8)

        self.btn_annulla = QPushButton(tr("btn_annulla"))
        self.btn_annulla.setMinimumHeight(32)
        self.btn_annulla.clicked.connect(self.close)
        if tema_norm == "scuro":
            self.btn_annulla.setStyleSheet("""
                QPushButton {
                    background-color: #1f1f1f;
                    color: #ffffff;
                    border: 1px solid #383838;
                    border-radius: 4px;
                    font-weight: bold;
                    font-size: 9pt;
                    padding: 4px 14px;
                }
                QPushButton:hover {
                    background-color: #2a2a2a;
                }
            """)
        elif tema_norm == "notte":
            self.btn_annulla.setStyleSheet("""
                QPushButton {
                    background-color: #334155;
                    color: #f8fafc;
                    border: 1px solid #475569;
                    border-radius: 4px;
                    font-weight: bold;
                    font-size: 9pt;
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
                    border: 1px solid #cbd5e1;
                    border-radius: 4px;
                    font-weight: bold;
                    font-size: 9pt;
                    padding: 4px 14px;
                }
                QPushButton:hover {
                    background-color: #cbd5e1;
                }
            """)
        layout_btn.addWidget(self.btn_annulla)

        self.btn_salva = QPushButton(f"💾 {tr('btn_salva')}")
        self.btn_salva.setMinimumHeight(32)
        self.btn_salva.setStyleSheet("""
            QPushButton {
                background-color: #16a34a;
                color: #ffffff;
                border-radius: 4px;
                font-weight: bold;
                font-size: 9pt;
                padding: 4px 18px;
            }
            QPushButton:hover {
                background-color: #15803d;
            }
        """)
        self.btn_salva.clicked.connect(self.conferma_salvataggio)
        layout_btn.addWidget(self.btn_salva)

        layout.addLayout(layout_btn)
        self._forza_chiusura = False

    def ha_modifiche_non_salvate(self):
        """Verifica se il nome inserito è diverso da quello iniziale."""
        if getattr(self, '_forza_chiusura', False):
            return False
        return self.edit_nome.text().strip() != getattr(self, 'nome_attuale', '')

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
            salvato = self.conferma_salvataggio()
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

    def conferma_salvataggio(self):
        nome_ins = self.edit_nome.text().strip()
        if not nome_ins:
            QMessageBox.warning(self, tr("popup_nome_non_valido_titolo"), tr("popup_nome_non_valido_msg"))
            return False
        self.nuovo_nome = nome_ins
        self.nome_attuale = nome_ins
        self._forza_chiusura = True
        self.accept()
        return True

    def ottieni_nuovo_nome(self):
        return self.nuovo_nome

    def retranslate_ui(self):
        """Aggiorna i testi del dialog rinomina a caldo."""
        self.setWindowTitle(tr("rinomina_titolo_finestra", id=self.id_campana + 1))
        if hasattr(self, 'lbl_titolo'):
            self.lbl_titolo.setText(f"<b>{tr('rinomina_titolo', id=self.id_campana + 1)}</b>")
        if hasattr(self, 'lbl_info'):
            self.lbl_info.setText(tr("rinomina_info"))
        if hasattr(self, 'edit_nome'):
            self.edit_nome.setPlaceholderText(tr("rinomina_placeholder"))
        if hasattr(self, 'btn_annulla'):
            self.btn_annulla.setText(tr("btn_annulla"))
        if hasattr(self, 'btn_salva'):
            self.btn_salva.setText(f"💾 {tr('btn_salva')}")


class DialogRiordinaCampane(QDialog):
    """Finestra pop-up per riordinare la disposizione delle campane o scambiare posizioni."""
    def __init__(self, parent=None, campane_config=None, on_salva_callback=None):
        super().__init__(parent)
        self.setWindowTitle(tr("riordina_titolo_finestra"))
        self.resize(930, 660)
        self.setMinimumSize(760, 580)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)
        self.on_salva_callback = on_salva_callback

        # Copia di lavoro indipendente
        self.lista_originale = copy.deepcopy(campane_config if campane_config is not None else config.CAMPANE_CONFIG)
        self.lista_lavoro = copy.deepcopy(self.lista_originale)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header
        self.lbl_titolo = QLabel(f"<b>{tr('riordina_titolo')}</b>")
        self.lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_titolo)

        self.lbl_desc = QLabel(tr("riordina_desc"))
        self.lbl_desc.setWordWrap(True)
        layout.addWidget(self.lbl_desc)

        # Layout centrale: Lista a sinistra, Pannello comandi e scambio a destra
        layout_centro = QHBoxLayout()
        layout_centro.setSpacing(14)

        # 1. Lista interattiva con Drag & Drop
        self.list_widget = QListWidget()
        self.list_widget.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.list_widget.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.list_widget.model().rowsMoved.connect(self._on_rows_moved_drag_drop)
        self.list_widget.currentRowChanged.connect(self._aggiorna_stato_pulsanti_sposta)
        layout_centro.addWidget(self.list_widget, stretch=3)

        # 2. Pannello comandi a destra con contenitore centrato e proporzioni stabili
        self.widget_destro = QWidget()
        self.lay_destro = QVBoxLayout(self.widget_destro)
        self.lay_destro.setContentsMargins(0, 0, 0, 0)
        self.lay_destro.setSpacing(10)

        # Gruppo Sposta selezione
        self.box_sposta = QGroupBox(tr("riordina_box_sposta"))
        self.box_sposta.setMinimumHeight(105)
        lay_sposta = QVBoxLayout(self.box_sposta)
        lay_sposta.setContentsMargins(12, 14, 12, 12)
        lay_sposta.setSpacing(6)

        self.btn_su = QPushButton(f"▲ {tr('riordina_sposta_su')}")
        self.btn_su.setFixedHeight(30)
        self.btn_su.clicked.connect(self.sposta_su)
        lay_sposta.addWidget(self.btn_su)

        self.btn_giu = QPushButton(f"▼ {tr('riordina_sposta_giu')}")
        self.btn_giu.setFixedHeight(30)
        self.btn_giu.clicked.connect(self.sposta_giu)
        lay_sposta.addWidget(self.btn_giu)

        self.lay_destro.addWidget(self.box_sposta)

        # Gruppo Scambia 2 campane
        self.box_scambia = QGroupBox(tr("riordina_box_scambia"))
        self.box_scambia.setMinimumHeight(220)
        lay_scambia = QVBoxLayout(self.box_scambia)
        lay_scambia.setContentsMargins(12, 14, 12, 12)
        lay_scambia.setSpacing(5)

        self.lbl_prima = QLabel(tr("riordina_prima_campana"))
        self.combo_campana_a = QComboBox()
        self.combo_campana_a.setFixedHeight(28)
        self.combo_campana_a.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)

        self.lbl_seconda = QLabel(tr("riordina_seconda_campana"))
        self.combo_campana_b = QComboBox()
        self.combo_campana_b.setFixedHeight(28)
        self.combo_campana_b.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)

        lay_scambia.addWidget(self.lbl_prima)
        lay_scambia.addWidget(self.combo_campana_a)
        lay_scambia.addWidget(self.lbl_seconda)
        lay_scambia.addWidget(self.combo_campana_b)

        self.btn_scambia = QPushButton(f"⇄ {tr('riordina_scambia_posizioni')}")
        self.btn_scambia.setFixedHeight(32)
        self.btn_scambia.clicked.connect(self.scambia_campane)
        lay_scambia.addWidget(self.btn_scambia)

        self.lay_destro.addWidget(self.box_scambia)

        # Ordinamento rapido per frequenza (crescente / decrescente)
        self.box_rapido = QGroupBox(tr("riordina_box_rapido"))
        self.box_rapido.setMinimumHeight(105)
        lay_rapido = QVBoxLayout(self.box_rapido)
        lay_rapido.setContentsMargins(12, 14, 12, 12)
        lay_rapido.setSpacing(6)

        self.btn_ordina_freq_asc = QPushButton(tr("riordina_freq_asc"))
        self.btn_ordina_freq_asc.setFixedHeight(26)
        self.btn_ordina_freq_asc.clicked.connect(lambda: self.ordina_per_frequenza(crescente=True))
        lay_rapido.addWidget(self.btn_ordina_freq_asc)

        self.btn_ordina_freq_desc = QPushButton(tr("riordina_freq_desc"))
        self.btn_ordina_freq_desc.setFixedHeight(26)
        self.btn_ordina_freq_desc.clicked.connect(lambda: self.ordina_per_frequenza(crescente=False))
        lay_rapido.addWidget(self.btn_ordina_freq_desc)

        self.lay_destro.addWidget(self.box_rapido)
        self.lay_destro.addStretch(1)

        layout_colonna_destra = QHBoxLayout()
        layout_colonna_destra.setContentsMargins(0, 0, 0, 0)
        layout_colonna_destra.addStretch(1)
        layout_colonna_destra.addWidget(self.widget_destro)
        layout_colonna_destra.addStretch(1)

        layout_centro.addLayout(layout_colonna_destra, stretch=2)
        layout.addLayout(layout_centro, stretch=1)

        # Footer con pulsanti azione e slider zoom
        layout_footer = QHBoxLayout()
        self.btn_reset = QPushButton(f"↺ {tr('riordina_ripristina_originale')}")
        self.btn_reset.setFixedHeight(34)
        self.btn_reset.clicked.connect(self.ripristina_originale)
        layout_footer.addWidget(self.btn_reset)

        layout_footer.addStretch(1)

        # Sezione Zoom (50% - 150%) con slider e reset, coordinata con MainWindow e DocViewer
        self.lbl_zoom_icona = QLabel("🔍 Zoom:")
        self.lbl_zoom_icona.setObjectName("lbl_zoom_icona")
        self.lbl_zoom_icona.setToolTip("Regola lo zoom dei comandi e dell'elenco campane (50% - 150%) — Ctrl + Rotella per regolare")
        layout_footer.addWidget(self.lbl_zoom_icona)

        self.slider_zoom = QSlider(Qt.Orientation.Horizontal)
        self.slider_zoom.setObjectName("slider_zoom")
        self.slider_zoom.setRange(50, 150)
        self.slider_zoom.setValue(100)
        self.slider_zoom.setFixedWidth(130)
        self.slider_zoom.setToolTip("Regola lo zoom dei comandi e dell'elenco campane (50% - 150%) — Ctrl + Rotella per regolare")
        self.slider_zoom.valueChanged.connect(self.on_zoom_cambiato)
        layout_footer.addWidget(self.slider_zoom)

        layout_footer.addSpacing(6)

        self.lbl_zoom_valore = QLabel("100%")
        self.lbl_zoom_valore.setObjectName("lbl_zoom_valore")
        self.lbl_zoom_valore.setFixedWidth(46)
        self.lbl_zoom_valore.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout_footer.addWidget(self.lbl_zoom_valore)

        layout_footer.addSpacing(4)

        self.btn_reset_zoom = QPushButton("100%")
        self.btn_reset_zoom.setObjectName("btn_reset_zoom")
        self.btn_reset_zoom.setToolTip("Ripristina lo zoom al 100%")
        self.btn_reset_zoom.setFixedHeight(24)
        self.btn_reset_zoom.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset_zoom.clicked.connect(lambda: self.slider_zoom.setValue(100))
        layout_footer.addWidget(self.btn_reset_zoom)

        layout_footer.addStretch(1)

        self.btn_annulla = QPushButton(tr("btn_annulla"))
        self.btn_annulla.setFixedSize(90, 34)
        self.btn_annulla.clicked.connect(self.close)
        layout_footer.addWidget(self.btn_annulla)

        self.btn_salva = QPushButton(f"💾 {tr('btn_salva_impostazioni')}")
        self.btn_salva.setFixedHeight(34)
        self.btn_salva.setStyleSheet("""
            QPushButton {
                background-color: #16a34a;
                color: #ffffff;
                font-weight: bold;
                font-size: 9pt;
                border-radius: 4px;
                padding: 4px 18px;
            }
            QPushButton:hover {
                background-color: #15803d;
            }
        """)
        self.btn_salva.clicked.connect(self.salva_modifiche)
        layout_footer.addWidget(self.btn_salva)

        layout.addLayout(layout_footer)
        self._forza_chiusura = False

        self.list_widget.installEventFilter(self)
        self.installEventFilter(self)

        self.imposta_tema()
        self.popola_interfaccia()

    def ha_modifiche_non_salvate(self):
        """Verifica se la disposizione delle campane è diversa da quella iniziale."""
        if getattr(self, '_forza_chiusura', False):
            return False
        return self.lista_lavoro != getattr(self, 'lista_originale', None)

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
            salvato = self.salva_modifiche()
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

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self.applica_zoom()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.applica_zoom()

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
        """Intercetta Ctrl + Rotella anche se il cursore si trova sopra la lista campane."""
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

    def on_zoom_cambiato(self, valore):
        """Regola lo zoom della finestra (lista campane e comandi a destra)."""
        if hasattr(self, 'lbl_zoom_valore'):
            self.lbl_zoom_valore.setText(f"{valore}%")
        self.applica_zoom()

    def applica_zoom(self):
        """Applica la scala grafica alla lista, ai box comandi e ai relativi pulsanti."""
        t = getattr(self, 'tema', config.TEMA_ATTUALE)
        if t in ("notte", "night"):
            tema_norm = "notte"
        elif t in ("scuro", "dark", "nero", "black"):
            tema_norm = "scuro"
        else:
            tema_norm = "chiaro"

        zoom_pct = self.slider_zoom.value() if hasattr(self, 'slider_zoom') else 100
        fattore_zoom = zoom_pct / 100.0

        is_ampio = self.isMaximized() or self.width() >= 1150
        fattore_fs = 1.25 if is_ampio else 1.0
        scala = fattore_zoom * fattore_fs

        if getattr(self, '_ultimo_scala_applicata', None) == (scala, tema_norm):
            return
        self._ultimo_scala_applicata = (scala, tema_norm)

        # 1. Larghezza e dimensioni del contenitore comandi destro
        if hasattr(self, 'widget_destro') and self.widget_destro is not None:
            w_destro = max(260, min(520, int(320 * scala)))
            self.widget_destro.setFixedWidth(w_destro)

        # 2. Aggiornamento stili e dimensioni di box_sposta
        if hasattr(self, 'box_sposta'):
            self.box_sposta.setMinimumHeight(int(105 * scala))
            h_btn_sposta = max(28, int(30 * scala))
            f_btn_sposta = max(8.0, round(8.5 * scala, 1))
            self.btn_su.setFixedHeight(h_btn_sposta)
            self.btn_giu.setFixedHeight(h_btn_sposta)
            if tema_norm == "scuro":
                btn_neutral_style = f"""
                    QPushButton {{
                        background-color: #262626;
                        color: #ffffff;
                        font-weight: bold;
                        font-size: {f_btn_sposta}pt;
                        border: 1px solid #444444;
                        border-radius: {max(3, int(4 * scala))}px;
                        padding: {max(2, int(4 * scala))}px;
                    }}
                    QPushButton:hover {{
                        background-color: #383838;
                    }}
                    QPushButton:disabled {{
                        background-color: #141414;
                        color: #525252;
                        border-color: #262626;
                    }}
                """
            elif tema_norm == "notte":
                btn_neutral_style = f"""
                    QPushButton {{
                        background-color: #334155;
                        color: #f8fafc;
                        font-weight: bold;
                        font-size: {f_btn_sposta}pt;
                        border: 1px solid #475569;
                        border-radius: {max(3, int(4 * scala))}px;
                        padding: {max(2, int(4 * scala))}px;
                    }}
                    QPushButton:hover {{
                        background-color: #475569;
                    }}
                    QPushButton:disabled {{
                        background-color: #1e293b;
                        color: #64748b;
                        border-color: #334155;
                    }}
                """
            else:
                btn_neutral_style = f"""
                    QPushButton {{
                        background-color: #f1f5f9;
                        color: #1e293b;
                        font-weight: bold;
                        font-size: {f_btn_sposta}pt;
                        border: 1px solid #cbd5e1;
                        border-radius: {max(3, int(4 * scala))}px;
                        padding: {max(2, int(4 * scala))}px;
                    }}
                    QPushButton:hover {{
                        background-color: #e2e8f0;
                    }}
                    QPushButton:disabled {{
                        background-color: #f8fafc;
                        color: #94a3b8;
                        border-color: #e2e8f0;
                    }}
                """
            self.btn_su.setStyleSheet(btn_neutral_style)
            self.btn_giu.setStyleSheet(btn_neutral_style)

        # 3. Aggiornamento stili e dimensioni di box_scambia
        if hasattr(self, 'box_scambia'):
            self.box_scambia.setMinimumHeight(int(220 * scala))
            h_combo = max(26, int(28 * scala))
            f_combo = max(8.0, round(8.5 * scala, 1))
            self.combo_campana_a.setFixedHeight(h_combo)
            self.combo_campana_b.setFixedHeight(h_combo)
            if tema_norm == "scuro":
                combo_style = f"""
                    QComboBox {{
                        padding: {max(2, int(4 * scala))}px {max(4, int(8 * scala))}px;
                        font-size: {f_combo}pt;
                        border-radius: {max(3, int(4 * scala))}px;
                        background-color: #141414;
                        color: #ffffff;
                        border: 1px solid #333333;
                    }}
                """
                lbl_style = f"color: #a3a3a3; font-size: {f_combo}pt;"
                btn_scambia_bg = "#262626"
                btn_scambia_hover = "#383838"
                btn_scambia_border = "1px solid #444444"
            elif tema_norm == "notte":
                combo_style = f"""
                    QComboBox {{
                        padding: {max(2, int(4 * scala))}px {max(4, int(8 * scala))}px;
                        font-size: {f_combo}pt;
                        border-radius: {max(3, int(4 * scala))}px;
                        background-color: #334155;
                        color: #f8fafc;
                        border: 1px solid #475569;
                    }}
                """
                lbl_style = f"color: #cbd5e1; font-size: {f_combo}pt;"
                btn_scambia_bg = "#0284c7"
                btn_scambia_hover = "#0369a1"
                btn_scambia_border = "none"
            else:
                combo_style = f"""
                    QComboBox {{
                        padding: {max(2, int(4 * scala))}px {max(4, int(8 * scala))}px;
                        font-size: {f_combo}pt;
                        border-radius: {max(3, int(4 * scala))}px;
                        background-color: #ffffff;
                        color: #0f172a;
                        border: 1px solid #cbd5e1;
                    }}
                """
                lbl_style = f"color: #475569; font-size: {f_combo}pt;"
                btn_scambia_bg = "#0284c7"
                btn_scambia_hover = "#0369a1"
                btn_scambia_border = "none"

            self.combo_campana_a.setStyleSheet(combo_style)
            self.combo_campana_b.setStyleSheet(combo_style)

            if hasattr(self, 'lbl_prima'):
                self.lbl_prima.setStyleSheet(lbl_style)
            if hasattr(self, 'lbl_seconda'):
                self.lbl_seconda.setStyleSheet(lbl_style)

            h_btn_scambia = max(30, int(34 * scala))
            f_btn_scambia = max(8.0, round(9.0 * scala, 1))
            self.btn_scambia.setFixedHeight(h_btn_scambia)
            self.btn_scambia.setStyleSheet(f"""
                QPushButton {{
                    background-color: {btn_scambia_bg};
                    color: #ffffff;
                    font-weight: bold;
                    font-size: {f_btn_scambia}pt;
                    border: {btn_scambia_border};
                    border-radius: {max(3, int(4 * scala))}px;
                    padding: {max(2, int(4 * scala))}px;
                }}
                QPushButton:hover {{
                    background-color: {btn_scambia_hover};
                }}
            """)

        # 4. Aggiornamento stili e dimensioni di box_rapido
        if hasattr(self, 'box_rapido'):
            self.box_rapido.setMinimumHeight(int(105 * scala))
            h_mini = max(24, int(28 * scala))
            f_mini = max(7.5, round(8.0 * scala, 1))
            if tema_norm == "scuro":
                btn_mini_style = f"""
                    QPushButton {{
                        font-size: {f_mini}pt;
                        background: #262626;
                        color: #ffffff;
                        border: 1px solid #444444;
                        border-radius: {max(3, int(4 * scala))}px;
                        padding: {max(1, int(3 * scala))}px;
                    }}
                    QPushButton:hover {{
                        background: #383838;
                    }}
                """
            elif tema_norm == "notte":
                btn_mini_style = f"""
                    QPushButton {{
                        font-size: {f_mini}pt;
                        background: #334155;
                        color: #f8fafc;
                        border: 1px solid #475569;
                        border-radius: {max(3, int(4 * scala))}px;
                        padding: {max(1, int(3 * scala))}px;
                    }}
                    QPushButton:hover {{
                        background: #475569;
                    }}
                """
            else:
                btn_mini_style = f"""
                    QPushButton {{
                        font-size: {f_mini}pt;
                        background: #f8fafc;
                        color: #0f172a;
                        border: 1px solid #cbd5e1;
                        border-radius: {max(3, int(4 * scala))}px;
                        padding: {max(1, int(3 * scala))}px;
                    }}
                    QPushButton:hover {{
                        background: #e2e8f0;
                    }}
                """
            self.btn_ordina_freq_asc.setFixedHeight(h_mini)
            self.btn_ordina_freq_asc.setStyleSheet(btn_mini_style)
            self.btn_ordina_freq_desc.setFixedHeight(h_mini)
            self.btn_ordina_freq_desc.setStyleSheet(btn_mini_style)

        # 5. Aggiornamento QGroupBox titolo
        f_title = max(8.0, round(8.5 * scala, 1))
        if tema_norm == "scuro":
            qbox_style = f"""
                QGroupBox {{
                    font-weight: bold;
                    font-size: {f_title}pt;
                    color: #ffffff;
                    border: 1px solid #2e2e2e;
                    border-radius: {max(4, int(6 * scala))}px;
                    margin-top: {max(4, int(6 * scala))}px;
                    padding-top: {max(6, int(10 * scala))}px;
                    background: #141414;
                }}
                QGroupBox::title {{
                    subcontrol-origin: margin;
                    left: {max(6, int(8 * scala))}px;
                    padding: 0 4px;
                    color: #ffffff;
                }}
            """
        elif tema_norm == "notte":
            qbox_style = f"""
                QGroupBox {{
                    font-weight: bold;
                    font-size: {f_title}pt;
                    color: #f8fafc;
                    border: 1px solid #334155;
                    border-radius: {max(4, int(6 * scala))}px;
                    margin-top: {max(4, int(6 * scala))}px;
                    padding-top: {max(6, int(10 * scala))}px;
                    background: #1e293b;
                }}
                QGroupBox::title {{
                    subcontrol-origin: margin;
                    left: {max(6, int(8 * scala))}px;
                    padding: 0 4px;
                    color: #93c5fd;
                }}
            """
        else:
            qbox_style = f"""
                QGroupBox {{
                    font-weight: bold;
                    font-size: {f_title}pt;
                    color: #0f172a;
                    border: 1px solid #cbd5e1;
                    border-radius: {max(4, int(6 * scala))}px;
                    margin-top: {max(4, int(6 * scala))}px;
                    padding-top: {max(6, int(10 * scala))}px;
                    background: #ffffff;
                }}
                QGroupBox::title {{
                    subcontrol-origin: margin;
                    left: {max(6, int(8 * scala))}px;
                    padding: 0 4px;
                    color: #0f172a;
                }}
            """
        if hasattr(self, 'box_sposta'):
            self.box_sposta.setStyleSheet(qbox_style)
        if hasattr(self, 'box_scambia'):
            self.box_scambia.setStyleSheet(qbox_style)
        if hasattr(self, 'box_rapido'):
            self.box_rapido.setStyleSheet(qbox_style)

        # 6. Aggiornamento scala lista sinistra
        f_list = max(8.0, round(9.5 * scala, 1))
        pad_v = max(5, int(8 * scala))
        pad_h = max(6, int(10 * scala))
        mar_v = max(2, int(3 * scala))
        if tema_norm == "scuro":
            self.list_widget.setStyleSheet(f"""
                QListWidget {{
                    border: 1px solid #262626;
                    border-radius: {max(4, int(6 * scala))}px;
                    background-color: #000000;
                    padding: 4px;
                    font-size: {f_list}pt;
                    color: #ffffff;
                }}
                QListWidget::item {{
                    border: 1px solid #2e2e2e;
                    border-radius: {max(3, int(5 * scala))}px;
                    padding: {pad_v}px {pad_h}px;
                    margin: {mar_v}px 2px;
                    background-color: #141414;
                    color: #ffffff;
                }}
                QListWidget::item:hover {{
                    background-color: #262626;
                    border-color: #404040;
                }}
                QListWidget::item:selected {{
                    background-color: #2e2e2e;
                    border-color: #525252;
                    color: #ffffff;
                    font-weight: bold;
                }}
            """)
        elif tema_norm == "notte":
            self.list_widget.setStyleSheet(f"""
                QListWidget {{
                    border: 1px solid #334155;
                    border-radius: {max(4, int(6 * scala))}px;
                    background-color: #1e293b;
                    padding: 4px;
                    font-size: {f_list}pt;
                    color: #f8fafc;
                }}
                QListWidget::item {{
                    border: 1px solid #334155;
                    border-radius: {max(3, int(5 * scala))}px;
                    padding: {pad_v}px {pad_h}px;
                    margin: {mar_v}px 2px;
                    background-color: #0f172a;
                    color: #f8fafc;
                }}
                QListWidget::item:hover {{
                    background-color: #334155;
                    border-color: #475569;
                }}
                QListWidget::item:selected {{
                    background-color: #1e3a8a;
                    border-color: #3b82f6;
                    color: #ffffff;
                    font-weight: bold;
                }}
            """)
        else:
            self.list_widget.setStyleSheet(f"""
                QListWidget {{
                    border: 1px solid #cbd5e1;
                    border-radius: {max(4, int(6 * scala))}px;
                    background-color: #ffffff;
                    padding: 4px;
                    font-size: {f_list}pt;
                }}
                QListWidget::item {{
                    border: 1px solid #e2e8f0;
                    border-radius: {max(3, int(5 * scala))}px;
                    padding: {pad_v}px {pad_h}px;
                    margin: {mar_v}px 2px;
                    background-color: #f8fafc;
                    color: #0f172a;
                }}
                QListWidget::item:hover {{
                    background-color: #f1f5f9;
                    border-color: #94a3b8;
                }}
                QListWidget::item:selected {{
                    background-color: #eff6ff;
                    border-color: #3b82f6;
                    color: #1d4ed8;
                    font-weight: bold;
                }}
            """)

    def imposta_tema(self, tema=None):
        """Aggiorna lo stile del dialog di riordino campane in base al tema chiaro, notte o scuro."""
        t = str(tema).strip().lower() if tema else config.TEMA_ATTUALE
        if t in ("notte", "night"):
            self.tema = "notte"
        elif t in ("scuro", "dark", "nero", "black"):
            self.tema = "scuro"
        else:
            self.tema = "chiaro"

        self._ultimo_scala_applicata = None
        self.applica_zoom()

        col_tit = "#ffffff" if self.tema == "scuro" else ("#f8fafc" if self.tema == "notte" else "#0f172a")
        col_desc = "#a3a3a3" if self.tema == "scuro" else ("#94a3b8" if self.tema == "notte" else "#475569")
        if hasattr(self, 'lbl_titolo'):
            self.lbl_titolo.setStyleSheet(f"font-size: 11.5pt; color: {col_tit};")
        if hasattr(self, 'lbl_desc'):
            self.lbl_desc.setStyleSheet(f"color: {col_desc}; font-size: 8.5pt;")

        if hasattr(self, 'btn_reset'):
            if self.tema == "scuro":
                self.btn_reset.setStyleSheet("""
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
            elif self.tema == "notte":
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
            else:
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

        if hasattr(self, 'btn_annulla'):
            if self.tema == "scuro":
                self.btn_annulla.setStyleSheet("""
                    QPushButton {
                        background-color: #1f1f1f;
                        color: #ffffff;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #383838;
                        border-radius: 4px;
                    }
                    QPushButton:hover {
                        background-color: #303030;
                    }
                """)
            elif self.tema == "notte":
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

        if hasattr(self, 'lbl_zoom_icona'):
            col_zi = "#ffffff" if self.tema == "scuro" else ("#e2e8f0" if self.tema == "notte" else "#334155")
            self.lbl_zoom_icona.setStyleSheet(f"color: {col_zi}; font-size: 8.5pt; font-weight: bold;")
        if hasattr(self, 'lbl_zoom_valore'):
            col_zv = "#ffffff" if self.tema == "scuro" else ("#93c5fd" if self.tema == "notte" else "#2563eb")
            self.lbl_zoom_valore.setStyleSheet(f"color: {col_zv}; font-size: 8.5pt; font-weight: bold; padding: 0px 2px;")
        if hasattr(self, 'btn_reset_zoom'):
            if self.tema == "scuro":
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
            elif self.tema == "notte":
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

    def popola_interfaccia(self, riga_selezionata=0):
        """Ricarica la lista degli elementi e i menu a tendina secondo self.lista_lavoro."""
        self.list_widget.blockSignals(True)
        self.list_widget.clear()

        for idx, cfg in enumerate(self.lista_lavoro):
            nome = cfg.get("nome", f"Campana {idx + 1}")
            freq = cfg.get("freq_hz", NOTE_FREQUENZE_DEFAULT[idx] if idx < len(NOTE_FREQUENZE_DEFAULT) else 659)
            rid = int(cfg.get("rapportoRiduzione", 4.0))

            testo_item = (
                f"  [{idx + 1}]   {nome}   —   {freq} Hz   "
                f"({tr('riordina_riduzione')} {rid}:1)"
            )
            item = QListWidgetItem(testo_item)
            item.setData(Qt.ItemDataRole.UserRole, cfg)
            self.list_widget.addItem(item)

        if 0 <= riga_selezionata < self.list_widget.count():
            self.list_widget.setCurrentRow(riga_selezionata)

    def retranslate_ui(self):
        """Aggiorna i testi del dialog riordina a caldo."""
        self.setWindowTitle(tr("riordina_titolo_finestra"))
        if hasattr(self, 'lbl_titolo'):
            self.lbl_titolo.setText(f"<b>{tr('riordina_titolo')}</b>")
        if hasattr(self, 'lbl_desc'):
            self.lbl_desc.setText(tr("riordina_desc"))
        if hasattr(self, 'box_sposta'):
            self.box_sposta.setTitle(tr("riordina_box_sposta"))
        if hasattr(self, 'btn_su'):
            self.btn_su.setText(f"▲ {tr('riordina_sposta_su')}")
        if hasattr(self, 'btn_giu'):
            self.btn_giu.setText(f"▼ {tr('riordina_sposta_giu')}")
        if hasattr(self, 'box_scambia'):
            self.box_scambia.setTitle(tr("riordina_box_scambia"))
        if hasattr(self, 'lbl_prima'):
            self.lbl_prima.setText(tr("riordina_prima_campana"))
        if hasattr(self, 'lbl_seconda'):
            self.lbl_seconda.setText(tr("riordina_seconda_campana"))
        if hasattr(self, 'btn_scambia'):
            self.btn_scambia.setText(f"⇄ {tr('riordina_scambia_posizioni')}")
        if hasattr(self, 'box_rapido'):
            self.box_rapido.setTitle(tr("riordina_box_rapido"))
        if hasattr(self, 'btn_ordina_freq_asc'):
            self.btn_ordina_freq_asc.setText(tr("riordina_freq_asc"))
        if hasattr(self, 'btn_ordina_freq_desc'):
            self.btn_ordina_freq_desc.setText(tr("riordina_freq_desc"))
        if hasattr(self, 'btn_reset'):
            self.btn_reset.setText(f"↺ {tr('riordina_ripristina_originale')}")
        if hasattr(self, 'btn_annulla'):
            self.btn_annulla.setText(tr("btn_annulla"))
        if hasattr(self, 'btn_salva'):
            self.btn_salva.setText(f"💾 {tr('btn_salva_impostazioni')}")
        self.popola_interfaccia()

        self.list_widget.blockSignals(False)
        self._aggiorna_combobox_scambio()
        self._aggiorna_stato_pulsanti_sposta()

    def _aggiorna_combobox_scambio(self):
        self.combo_campana_a.blockSignals(True)
        self.combo_campana_b.blockSignals(True)
        self.combo_campana_a.clear()
        self.combo_campana_b.clear()

        for idx, cfg in enumerate(self.lista_lavoro):
            nome = cfg.get("nome", f"Campana {idx + 1}")
            freq = cfg.get("freq_hz", NOTE_FREQUENZE_DEFAULT[idx] if idx < len(NOTE_FREQUENZE_DEFAULT) else 659)
            descr = f"Pos. {idx + 1}: {nome} ({freq} Hz)"
            self.combo_campana_a.addItem(descr, idx)
            self.combo_campana_b.addItem(descr, idx)

        if self.combo_campana_b.count() > 1:
            self.combo_campana_b.setCurrentIndex(1)

        self.combo_campana_a.blockSignals(False)
        self.combo_campana_b.blockSignals(False)

    def _aggiorna_stato_pulsanti_sposta(self):
        row = self.list_widget.currentRow()
        count = self.list_widget.count()
        self.btn_su.setEnabled(row > 0)
        self.btn_giu.setEnabled(row >= 0 and row < count - 1)

    def _on_rows_moved_drag_drop(self):
        """Sincronizza self.lista_lavoro quando l'utente riordina gli elementi tramite drag & drop."""
        nuova_lista = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            cfg = item.data(Qt.ItemDataRole.UserRole)
            nuova_lista.append(cfg)
        self.lista_lavoro = nuova_lista
        self.popola_interfaccia(riga_selezionata=self.list_widget.currentRow())

    def sposta_su(self):
        row = self.list_widget.currentRow()
        if row <= 0:
            return
        self.lista_lavoro[row], self.lista_lavoro[row - 1] = self.lista_lavoro[row - 1], self.lista_lavoro[row]
        self.popola_interfaccia(riga_selezionata=row - 1)

    def sposta_giu(self):
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.lista_lavoro) - 1:
            return
        self.lista_lavoro[row], self.lista_lavoro[row + 1] = self.lista_lavoro[row + 1], self.lista_lavoro[row]
        self.popola_interfaccia(riga_selezionata=row + 1)

    def scambia_campane(self):
        idx_a = self.combo_campana_a.currentIndex()
        idx_b = self.combo_campana_b.currentIndex()
        if idx_a == idx_b or idx_a < 0 or idx_b < 0:
            return
        self.lista_lavoro[idx_a], self.lista_lavoro[idx_b] = self.lista_lavoro[idx_b], self.lista_lavoro[idx_a]
        self.popola_interfaccia(riga_selezionata=idx_b)

    def ordina_per_frequenza(self, crescente=True):
        self.lista_lavoro.sort(
            key=lambda cfg: cfg.get("freq_hz", 659),
            reverse=not crescente
        )
        self.popola_interfaccia(riga_selezionata=0)

    def ripristina_originale(self):
        self.lista_lavoro = copy.deepcopy(self.lista_originale)
        self.popola_interfaccia(riga_selezionata=0)

    def salva_modifiche(self):
        if self.on_salva_callback:
            self.on_salva_callback(self.lista_lavoro)
        self.lista_originale = copy.deepcopy(self.lista_lavoro)
        self._forza_chiusura = True
        self.accept()
        return True


class DialogAggiungiCampana(QDialog):
    """Finestra pop-up per aggiungere una nuova campana con la stessa grafica del pannello di controllo."""
    def __init__(self, parent=None, id_nuova_campana=0, on_salva_callback=None):
        super().__init__(parent)
        self.setWindowTitle(f"EBells26 - {tr('aggiungi_titolo_finestra', id=id_nuova_campana + 1)}")
        self.resize(730, 630)
        self.setMinimumSize(620, 540)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)
        self.id_nuova_campana = id_nuova_campana
        self.on_salva_callback = on_salva_callback

        layout_principale = QVBoxLayout(self)
        layout_principale.setContentsMargins(14, 14, 14, 14)
        layout_principale.setSpacing(10)

        # 1. Riquadro a sinistra: una sola campana con la stessa grafica del pannello di controllo
        note_frequenze = [880, 440, 523, 587, 784, 988]
        def_freq = note_frequenze[id_nuova_campana] if id_nuova_campana < len(note_frequenze) else 659
        default_params = {
            "rintocchi_salita": 10,
            "a_distesa_deg": 70.0,
            "rintocchi_calata": 20,
            "a_bicchiere_deg": 165.0,
            "periodo_t": 1.20,
            "riduzione": 4.0,
            "freq_hz": def_freq,
            "motore": "NEMA 17"
        }
        self.widget_campana = PannelloParametriCampanaWidget(id_nuova_campana, default_params)

        # 2. Riquadro a destra: spiegazione, selezione motore e pin fisici
        self.widget_destro = QWidget()
        layout_destro = QVBoxLayout(self.widget_destro)
        layout_destro.setContentsMargins(0, 0, 0, 0)
        layout_destro.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout_destro.setSpacing(8)

        self.lbl_titolo = QLabel(f"<b>{tr('aggiungi_titolo', id=id_nuova_campana + 1)}</b>")
        self.lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout_destro.addWidget(self.lbl_titolo)

        self.lbl_desc = QLabel(tr("aggiungi_desc"))
        self.lbl_desc.setWordWrap(True)
        self.lbl_desc.setFixedWidth(240)
        layout_destro.addWidget(self.lbl_desc)

        # Gruppo selezione Tipo Motore Stepper
        self.box_motore = QGroupBox(tr("aggiungi_tipo_motore"))
        layout_mot_box = QVBoxLayout(self.box_motore)
        layout_mot_box.setContentsMargins(8, 8, 8, 8)
        layout_mot_box.setSpacing(4)

        self.combo_motore = QComboBox()
        self.combo_motore.addItems(["NEMA 17", "NEMA 23", "Altro"])
        self.combo_motore.setCurrentText("NEMA 17")
        self.combo_motore.setToolTip("Seleziona il modello di motore passo-passo collegato alla campana")
        layout_mot_box.addWidget(self.combo_motore)

        self.edit_motore_altro = QLineEdit()
        self.edit_motore_altro.setPlaceholderText(tr("aggiungi_motore_altro_placeholder"))
        self.edit_motore_altro.setToolTip("Inserisci il modello personalizzato del motore")
        self.edit_motore_altro.setVisible(False)
        layout_mot_box.addWidget(self.edit_motore_altro)

        self.combo_motore.currentTextChanged.connect(self._on_tipo_motore_cambiato)
        layout_destro.addWidget(self.box_motore)

        # Gruppo selezione pin fisici Arduino Mega 2560
        self.pins_proposti = ottieni_pin_proposti_campana(id_nuova_campana)
        self.box_pin = QGroupBox(tr("aggiungi_pin_mega"))
        lay_pin = QVBoxLayout(self.box_pin)
        lay_pin.setContentsMargins(8, 8, 8, 8)
        lay_pin.setSpacing(6)

        # Step, Dir, En motore
        layout_mot = QHBoxLayout()
        layout_mot.setSpacing(4)
        self.lbl_motore_pin = QLabel(tr("aggiungi_lbl_motore"))
        self.lbl_motore_pin.setStyleSheet("font-weight: bold;")
        self.edit_step = QLineEdit(self.pins_proposti["step"])
        self.edit_dir = QLineEdit(self.pins_proposti["dir"])
        self.edit_en = QLineEdit(self.pins_proposti["en"])
        self.edit_step.setToolTip("Pin Arduino Mega per STEP motore")
        self.edit_dir.setToolTip("Pin Arduino Mega per DIR motore")
        self.edit_en.setToolTip("Pin Arduino Mega per ENABLE motore")

        layout_mot.addWidget(self.lbl_motore_pin)
        layout_mot.addWidget(QLabel("ST:"))
        layout_mot.addWidget(self.edit_step)
        layout_mot.addWidget(QLabel("DI:"))
        layout_mot.addWidget(self.edit_dir)
        layout_mot.addWidget(QLabel("EN:"))
        layout_mot.addWidget(self.edit_en)
        lay_pin.addLayout(layout_mot)

        # Pulsanti P1, P2, P3, P4
        grid_pulsanti = QGridLayout()
        grid_pulsanti.setContentsMargins(0, 2, 0, 0)
        grid_pulsanti.setHorizontalSpacing(6)
        grid_pulsanti.setVerticalSpacing(4)

        self.edit_p1 = QLineEdit(self.pins_proposti["p1"])
        self.edit_p2 = QLineEdit(self.pins_proposti["p2"])
        self.edit_p3 = QLineEdit(self.pins_proposti["p3"])
        self.edit_p4 = QLineEdit(self.pins_proposti["p4"])

        self.edit_p1.setToolTip("Pin Arduino Mega per pulsante P1")
        self.edit_p2.setToolTip("Pin Arduino Mega per pulsante P2")
        self.edit_p3.setToolTip("Pin Arduino Mega per pulsante P3")
        self.edit_p4.setToolTip("Pin Arduino Mega per pulsante P4")

        self.lbl_p1 = QLabel("P1:")
        self.lbl_p2 = QLabel("P2:")
        self.lbl_p3 = QLabel("P3:")
        self.lbl_p4 = QLabel("P4:")

        grid_pulsanti.addWidget(self.lbl_p1, 0, 0)
        grid_pulsanti.addWidget(self.edit_p1, 0, 1)
        grid_pulsanti.addWidget(self.lbl_p2, 0, 2)
        grid_pulsanti.addWidget(self.edit_p2, 0, 3)

        grid_pulsanti.addWidget(self.lbl_p3, 1, 0)
        grid_pulsanti.addWidget(self.edit_p3, 1, 1)
        grid_pulsanti.addWidget(self.lbl_p4, 1, 2)
        grid_pulsanti.addWidget(self.edit_p4, 1, 3)

        lay_pin.addLayout(grid_pulsanti)
        layout_destro.addWidget(self.box_pin)
        layout_destro.addStretch(1)

        # Area centrale: campana a sinistra (quasi al centro), controlli a destra con proporzioni coerenti
        layout_centro = QHBoxLayout()
        layout_centro.setSpacing(18)
        layout_centro.addStretch(1)
        layout_centro.addWidget(self.widget_campana, alignment=Qt.AlignmentFlag.AlignCenter)
        layout_centro.addWidget(self.widget_destro, alignment=Qt.AlignmentFlag.AlignCenter)
        layout_centro.addStretch(1)

        layout_principale.addLayout(layout_centro, stretch=1)

        # Footer con slider zoom e pulsanti azione (Annulla, Salva)
        layout_footer = QHBoxLayout()
        layout_footer.setSpacing(8)

        self.lbl_zoom_icona = QLabel("🔍 Zoom:")
        self.lbl_zoom_icona.setObjectName("lbl_zoom_icona")
        self.lbl_zoom_icona.setToolTip("Regola lo zoom della campana e dei parametri (50% - 150%) — Ctrl + Rotella per regolare")
        layout_footer.addWidget(self.lbl_zoom_icona)

        self.slider_zoom = QSlider(Qt.Orientation.Horizontal)
        self.slider_zoom.setObjectName("slider_zoom")
        self.slider_zoom.setRange(50, 150)
        self.slider_zoom.setValue(100)
        self.slider_zoom.setFixedWidth(130)
        self.slider_zoom.setToolTip("Regola lo zoom della campana e dei parametri (50% - 150%) — Ctrl + Rotella per regolare")
        self.slider_zoom.valueChanged.connect(self.on_zoom_cambiato)
        layout_footer.addWidget(self.slider_zoom)

        layout_footer.addSpacing(6)

        self.lbl_zoom_valore = QLabel("100%")
        self.lbl_zoom_valore.setObjectName("lbl_zoom_valore")
        self.lbl_zoom_valore.setFixedWidth(46)
        self.lbl_zoom_valore.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout_footer.addWidget(self.lbl_zoom_valore)

        layout_footer.addSpacing(4)

        self.btn_reset_zoom = QPushButton("100%")
        self.btn_reset_zoom.setObjectName("btn_reset_zoom")
        self.btn_reset_zoom.setToolTip("Ripristina lo zoom al 100%")
        self.btn_reset_zoom.setFixedHeight(24)
        self.btn_reset_zoom.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset_zoom.clicked.connect(lambda: self.slider_zoom.setValue(100))
        layout_footer.addWidget(self.btn_reset_zoom)

        layout_footer.addStretch(1)

        self.btn_annulla = QPushButton(tr("btn_annulla"))
        self.btn_annulla.setFixedSize(90, 34)
        self.btn_annulla.clicked.connect(self.close)
        layout_footer.addWidget(self.btn_annulla)

        self.btn_salva = QPushButton(tr("aggiungi_salva"))
        self.btn_salva.setFixedHeight(34)
        self.btn_salva.setStyleSheet("""
            QPushButton {
                background-color: #16a34a;
                color: white;
                font-weight: bold;
                font-size: 9pt;
                border-radius: 5px;
                padding: 4px 18px;
            }
            QPushButton:hover {
                background-color: #15803d;
            }
        """)
        self.btn_salva.clicked.connect(self.salva_campana)
        layout_footer.addWidget(self.btn_salva)

        layout_principale.addLayout(layout_footer)

        self._params_iniziali = self.widget_campana.ottieni_parametri()
        self._motore_iniziale = self.combo_motore.currentText()
        self._motore_altro_iniziale = self.edit_motore_altro.text()
        self._pins_iniziali = {
            "step": self.edit_step.text().strip().upper(),
            "dir": self.edit_dir.text().strip().upper(),
            "en": self.edit_en.text().strip().upper(),
            "p1": self.edit_p1.text().strip().upper(),
            "p2": self.edit_p2.text().strip().upper(),
            "p3": self.edit_p3.text().strip().upper(),
            "p4": self.edit_p4.text().strip().upper()
        }
        self._forza_chiusura = False
        self._ultimo_scala_applicata = None

        self.installEventFilter(self)
        self.widget_campana.installEventFilter(self)
        for child in self.widget_campana.findChildren(QWidget):
            child.installEventFilter(self)
        self.widget_destro.installEventFilter(self)
        for child in self.widget_destro.findChildren(QWidget):
            child.installEventFilter(self)

        self.imposta_tema()
        self.applica_zoom()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self.applica_zoom()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.applica_zoom()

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
        """Intercetta Ctrl + Rotella su qualunque componente interno per regolare lo zoom."""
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

    def on_zoom_cambiato(self, valore):
        """Regola lo zoom della finestra (campana e riquadro pin)."""
        if hasattr(self, 'lbl_zoom_valore'):
            self.lbl_zoom_valore.setText(f"{valore}%")
        self.applica_zoom()

    def applica_zoom(self):
        """Applica la scala grafica alla campana, al riquadro pin e al contenitore comandi destro."""
        t = getattr(self, 'tema', getattr(config, 'TEMA_ATTUALE', 'chiaro'))
        t = str(t).strip().lower()
        if t in ("notte", "night"):
            tema_norm = "notte"
        elif t in ("scuro", "dark", "nero", "black"):
            tema_norm = "scuro"
        else:
            tema_norm = "chiaro"

        zoom_pct = self.slider_zoom.value() if hasattr(self, 'slider_zoom') else 100
        fattore_zoom = zoom_pct / 100.0

        is_ampio = self.isMaximized() or self.width() >= 1150
        fattore_fs = 1.25 if is_ampio else 1.0
        scala = fattore_zoom * fattore_fs

        if getattr(self, '_ultimo_scala_applicata', None) == (scala, tema_norm):
            return
        self._ultimo_scala_applicata = (scala, tema_norm)

        # 1. Scala sulla scheda campana
        if hasattr(self, 'widget_campana') and hasattr(self.widget_campana, 'imposta_scala'):
            self.widget_campana.imposta_scala(scala)

        # 2. Dimensioni e proporzioni del widget destro
        if hasattr(self, 'widget_destro') and self.widget_destro is not None:
            w_destro = max(240, min(500, int(260 * scala)))
            self.widget_destro.setFixedWidth(w_destro)
            if hasattr(self, 'lbl_desc'):
                self.lbl_desc.setFixedWidth(w_destro - 20)

        # 3. Titolo e descrizione a destra
        f_titolo = max(11.0, round(13.0 * scala, 1))
        f_desc = max(7.5, round(8.0 * scala, 1))
        if hasattr(self, 'lbl_titolo'):
            col_tit = "#ffffff" if tema_norm == "scuro" else ("#38bdf8" if tema_norm == "notte" else "#1e293b")
            self.lbl_titolo.setStyleSheet(f"font-size: {f_titolo}pt; font-weight: bold; color: {col_tit}; padding: 4px;")
        if hasattr(self, 'lbl_desc'):
            col_desc = "#a3a3a3" if tema_norm == "scuro" else ("#94a3b8" if tema_norm == "notte" else "#475569")
            self.lbl_desc.setStyleSheet(f"font-size: {f_desc}pt; color: {col_desc}; padding: 2px;")

        # 4. Box motore
        f_box = max(8.0, round(8.5 * scala, 1))
        h_combo = max(24, int(28 * scala))
        f_input = max(8.0, round(8.5 * scala, 1))

        if tema_norm == "scuro":
            qbox_motore_style = f"""
                QGroupBox {{
                    font-weight: bold;
                    font-size: {f_box}pt;
                    color: #ffffff;
                    border: 1px solid #333333;
                    border-radius: {max(4, int(6 * scala))}px;
                    margin-top: {max(4, int(6 * scala))}px;
                    padding-top: {max(6, int(8 * scala))}px;
                    background: #141414;
                }}
                QGroupBox::title {{
                    subcontrol-origin: margin;
                    left: 8px;
                    padding: 0 4px;
                    color: #ffffff;
                }}
                QComboBox {{
                    background-color: #000000;
                    color: #ffffff;
                    border: 1px solid #383838;
                    border-radius: {max(3, int(4 * scala))}px;
                    padding: 3px 8px;
                    font-weight: bold;
                    font-size: {f_input}pt;
                    min-height: {h_combo}px;
                }}
                QComboBox QAbstractItemView {{
                    background-color: #141414;
                    color: #ffffff;
                    selection-background-color: #333333;
                    selection-color: #ffffff;
                }}
                QLineEdit {{
                    border: 1px solid #383838;
                    border-radius: {max(3, int(4 * scala))}px;
                    padding: 3px 6px;
                    font-weight: bold;
                    font-size: {f_input}pt;
                    color: #ffffff;
                    background: #000000;
                    min-height: {h_combo}px;
                }}
            """
        elif tema_norm == "notte":
            qbox_motore_style = f"""
                QGroupBox {{
                    font-weight: bold;
                    font-size: {f_box}pt;
                    color: #f8fafc;
                    border: 1px solid #333333;
                    border-radius: {max(4, int(6 * scala))}px;
                    margin-top: {max(4, int(6 * scala))}px;
                    padding-top: {max(6, int(8 * scala))}px;
                    background: #1e293b;
                }}
                QGroupBox::title {{
                    subcontrol-origin: margin;
                    left: 8px;
                    padding: 0 4px;
                    color: #93c5fd;
                }}
                QComboBox {{
                    background-color: #0f172a;
                    color: #f8fafc;
                    border: 1px solid #475569;
                    border-radius: {max(3, int(4 * scala))}px;
                    padding: 3px 8px;
                    font-weight: bold;
                    font-size: {f_input}pt;
                    min-height: {h_combo}px;
                }}
                QComboBox QAbstractItemView {{
                    background-color: #1e293b;
                    color: #f8fafc;
                    selection-background-color: #2563eb;
                    selection-color: #ffffff;
                }}
                QLineEdit {{
                    border: 1px solid #475569;
                    border-radius: {max(3, int(4 * scala))}px;
                    padding: 3px 6px;
                    font-weight: bold;
                    font-size: {f_input}pt;
                    color: #f8fafc;
                    background: #0f172a;
                    min-height: {h_combo}px;
                }}
            """
        else:
            qbox_motore_style = f"""
                QGroupBox {{
                    font-weight: bold;
                    font-size: {f_box}pt;
                    color: #0f172a;
                    border: 1px solid #cbd5e1;
                    border-radius: {max(4, int(6 * scala))}px;
                    margin-top: {max(4, int(6 * scala))}px;
                    padding-top: {max(6, int(8 * scala))}px;
                    background: #ffffff;
                }}
                QGroupBox::title {{
                    subcontrol-origin: margin;
                    left: 8px;
                    padding: 0 4px;
                    color: #2563eb;
                }}
                QComboBox {{
                    background-color: #f8fafc;
                    color: #0f172a;
                    border: 1px solid #94a3b8;
                    border-radius: {max(3, int(4 * scala))}px;
                    padding: 3px 8px;
                    font-weight: bold;
                    font-size: {f_input}pt;
                    min-height: {h_combo}px;
                }}
                QComboBox QAbstractItemView {{
                    background-color: #ffffff;
                    color: #0f172a;
                    selection-background-color: #2563eb;
                    selection-color: #ffffff;
                }}
                QLineEdit {{
                    border: 1px solid #94a3b8;
                    border-radius: {max(3, int(4 * scala))}px;
                    padding: 3px 6px;
                    font-weight: bold;
                    font-size: {f_input}pt;
                    color: #1e293b;
                    background: #f8fafc;
                    min-height: {h_combo}px;
                }}
            """
        if hasattr(self, 'box_motore'):
            self.box_motore.setStyleSheet(qbox_motore_style)

        # 5. Box Pin Arduino Mega
        f_lbl_pin = max(7.0, round(7.5 * scala, 1))
        f_edit_pin = max(7.5, round(8.0 * scala, 1))
        w_min_pin = max(34, int(38 * scala))
        w_max_pin = max(44, int(48 * scala))
        h_pin = max(22, int(24 * scala))

        if tema_norm == "scuro":
            qbox_pin_style = f"""
                QGroupBox {{
                    font-weight: bold;
                    font-size: {f_box}pt;
                    color: #ffffff;
                    border: 1px solid #333333;
                    border-radius: {max(4, int(6 * scala))}px;
                    margin-top: {max(4, int(6 * scala))}px;
                    padding-top: {max(6, int(8 * scala))}px;
                    background: #141414;
                }}
                QGroupBox::title {{
                    subcontrol-origin: margin;
                    left: 8px;
                    padding: 0 4px;
                    color: #ffffff;
                }}
                QLabel {{
                    font-size: {f_lbl_pin}pt;
                    color: #a3a3a3;
                }}
                QLineEdit {{
                    border: 1px solid #383838;
                    border-radius: 3px;
                    padding: 1px 3px;
                    font-weight: bold;
                    font-size: {f_edit_pin}pt;
                    color: #ffffff;
                    background: #000000;
                    min-width: {w_min_pin}px;
                    max-width: {w_max_pin}px;
                    min-height: {h_pin}px;
                    text-align: center;
                }}
            """
        elif tema_norm == "notte":
            qbox_pin_style = f"""
                QGroupBox {{
                    font-weight: bold;
                    font-size: {f_box}pt;
                    color: #f8fafc;
                    border: 1px solid #334155;
                    border-radius: {max(4, int(6 * scala))}px;
                    margin-top: {max(4, int(6 * scala))}px;
                    padding-top: {max(6, int(8 * scala))}px;
                    background: #1e293b;
                }}
                QGroupBox::title {{
                    subcontrol-origin: margin;
                    left: 8px;
                    padding: 0 4px;
                    color: #93c5fd;
                }}
                QLabel {{
                    font-size: {f_lbl_pin}pt;
                    color: #cbd5e1;
                }}
                QLineEdit {{
                    border: 1px solid #475569;
                    border-radius: 3px;
                    padding: 1px 3px;
                    font-weight: bold;
                    font-size: {f_edit_pin}pt;
                    color: #f8fafc;
                    background: #0f172a;
                    min-width: {w_min_pin}px;
                    max-width: {w_max_pin}px;
                    min-height: {h_pin}px;
                    text-align: center;
                }}
            """
        else:
            qbox_pin_style = f"""
                QGroupBox {{
                    font-weight: bold;
                    font-size: {f_box}pt;
                    color: #0f172a;
                    border: 1px solid #cbd5e1;
                    border-radius: {max(4, int(6 * scala))}px;
                    margin-top: {max(4, int(6 * scala))}px;
                    padding-top: {max(6, int(8 * scala))}px;
                    background: #ffffff;
                }}
                QGroupBox::title {{
                    subcontrol-origin: margin;
                    left: 8px;
                    padding: 0 4px;
                }}
                QLabel {{
                    font-size: {f_lbl_pin}pt;
                    color: #475569;
                }}
                QLineEdit {{
                    border: 1px solid #94a3b8;
                    border-radius: 3px;
                    padding: 1px 3px;
                    font-weight: bold;
                    font-size: {f_edit_pin}pt;
                    color: #1e293b;
                    background: #f8fafc;
                    min-width: {w_min_pin}px;
                    max-width: {w_max_pin}px;
                    min-height: {h_pin}px;
                    text-align: center;
                }}
            """
        if hasattr(self, 'box_pin'):
            self.box_pin.setStyleSheet(qbox_pin_style)

    def ha_modifiche_non_salvate(self):
        """Verifica se l'utente ha modificato parametri, motore o pin rispetto ai valori proposti."""
        if getattr(self, '_forza_chiusura', False):
            return False
        curr_pins = {
            "step": self.edit_step.text().strip().upper(),
            "dir": self.edit_dir.text().strip().upper(),
            "en": self.edit_en.text().strip().upper(),
            "p1": self.edit_p1.text().strip().upper(),
            "p2": self.edit_p2.text().strip().upper(),
            "p3": self.edit_p3.text().strip().upper(),
            "p4": self.edit_p4.text().strip().upper()
        }
        return (self.widget_campana.ottieni_parametri() != getattr(self, '_params_iniziali', None) or
                self.combo_motore.currentText() != getattr(self, '_motore_iniziale', None) or
                self.edit_motore_altro.text() != getattr(self, '_motore_altro_iniziale', None) or
                curr_pins != getattr(self, '_pins_iniziali', None))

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
            salvato = self.salva_campana()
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

    def salva_campana(self):
        if not self.widget_campana.verifica_rintocchi_calata(mostra_popup=True):
            return False
        nuovi_params = self.widget_campana.ottieni_parametri()
        sel_motore = self.combo_motore.currentText()
        if sel_motore == "Altro":
            custom_txt = self.edit_motore_altro.text().strip()
            nuovi_params["motore"] = custom_txt if custom_txt else "Altro"
        else:
            nuovi_params["motore"] = sel_motore

        nuovi_params["pins"] = {
            "step": self.edit_step.text().strip().upper(),
            "dir": self.edit_dir.text().strip().upper(),
            "en": self.edit_en.text().strip().upper(),
            "p1": self.edit_p1.text().strip().upper(),
            "p2": self.edit_p2.text().strip().upper(),
            "p3": self.edit_p3.text().strip().upper(),
            "p4": self.edit_p4.text().strip().upper()
        }
        if self.on_salva_callback:
            self.on_salva_callback(nuovi_params)
        self._forza_chiusura = True
        self.accept()
        return True

    def _on_tipo_motore_cambiato(self, testo):
        is_altro = (testo == "Altro")
        self.edit_motore_altro.setVisible(is_altro)
        if is_altro:
            self.edit_motore_altro.setFocus()

    def imposta_tema(self, tema=None):
        if tema is None:
            tema = getattr(config, 'TEMA_ATTUALE', 'chiaro')
        tema = str(tema).lower()
        if tema in ('scuro', 'dark', 'nero', 'black'):
            self.tema = 'scuro'
        elif tema in ('notte', 'night'):
            self.tema = 'notte'
        else:
            self.tema = 'chiaro'
        tema_norm = self.tema

        if hasattr(self, 'widget_campana') and hasattr(self.widget_campana, 'imposta_tema'):
            self.widget_campana.imposta_tema(tema_norm)

        self._ultimo_scala_applicata = None
        self.applica_zoom()

        if tema_norm == 'scuro':
            self.setStyleSheet("background-color: #000000; color: #ffffff;")
            if hasattr(self, 'btn_annulla'):
                self.btn_annulla.setStyleSheet("""
                    QPushButton {
                        background-color: #1f1f1f;
                        color: #ffffff;
                        font-weight: bold;
                        font-size: 8.5pt;
                        border: 1px solid #383838;
                        border-radius: 4px;
                    }
                    QPushButton:hover {
                        background-color: #303030;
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
                        border-color: #666666;
                    }
                """)
        elif tema_norm == 'notte':
            self.setStyleSheet("background-color: #0f172a; color: #f8fafc;")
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
            self.setStyleSheet("background-color: #ffffff; color: #0f172a;")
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

    def retranslate_ui(self):
        """Aggiorna i testi dell'interfaccia di aggiunta campana al cambio di lingua."""
        self.setWindowTitle(f"EBells26 - {tr('aggiungi_titolo_finestra', id=self.id_nuova_campana + 1)}")
        if hasattr(self, 'lbl_titolo'):
            self.lbl_titolo.setText(f"<b>{tr('aggiungi_titolo', id=self.id_nuova_campana + 1)}</b>")
        if hasattr(self, 'lbl_desc'):
            self.lbl_desc.setText(tr("aggiungi_desc"))
        if hasattr(self, 'box_motore'):
            self.box_motore.setTitle(tr("aggiungi_tipo_motore"))
        if hasattr(self, 'edit_motore_altro'):
            self.edit_motore_altro.setPlaceholderText(tr("aggiungi_motore_altro_placeholder"))
        if hasattr(self, 'box_pin'):
            self.box_pin.setTitle(tr("aggiungi_pin_mega"))
        if hasattr(self, 'lbl_motore_pin'):
            self.lbl_motore_pin.setText(tr("aggiungi_lbl_motore"))
        if hasattr(self, 'btn_annulla'):
            self.btn_annulla.setText(tr("btn_annulla"))
        if hasattr(self, 'btn_salva'):
            self.btn_salva.setText(tr("aggiungi_salva"))
        if hasattr(self, 'widget_campana') and hasattr(self.widget_campana, 'retranslate_ui'):
            self.widget_campana.retranslate_ui()



