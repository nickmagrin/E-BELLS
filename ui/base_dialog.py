from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar, QTextEdit,
    QPushButton, QMessageBox
)
from PyQt6.QtCore import Qt
from core import config
from core.locale import tr

def chiedi_salvataggio_modifiche(parent=None):
    """
    Mostra un pop-up con la domanda 'Salvare le modifiche?' e tre scelte:
    - 'Sì': attiva il salvataggio e chiude la finestra.
    - 'No': chiude la finestra senza salvare.
    - 'Annulla' o clic sulla croce 'X' del pop up: chiude il popup ma mantiene aperta la finestra/scheda.

    Restituisce:
        'si' | 'no' | 'annulla'
    """
    box = QMessageBox(parent)
    box.setWindowTitle(tr("btn_salva_modifiche_domanda"))
    box.setText(tr("btn_salva_modifiche_corpo"))
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowFlags(
        Qt.WindowType.Dialog |
        Qt.WindowType.WindowTitleHint |
        Qt.WindowType.WindowCloseButtonHint
    )

    btn_si = box.addButton(tr("btn_si"), QMessageBox.ButtonRole.YesRole)
    btn_no = box.addButton(tr("btn_no"), QMessageBox.ButtonRole.NoRole)
    btn_annulla = box.addButton(tr("btn_annulla"), QMessageBox.ButtonRole.RejectRole)

    box.setDefaultButton(btn_si)
    box.setEscapeButton(btn_annulla)

    tema = getattr(config, 'TEMA_ATTUALE', 'chiaro')
    if tema == "scuro":
        box.setStyleSheet("""
            QMessageBox {
                background-color: #0d0d0d;
                color: #ffffff;
            }
            QLabel {
                color: #ffffff;
                font-size: 10pt;
            }
            QPushButton {
                background-color: #262626;
                color: #ffffff;
                border: 1px solid #444444;
                border-radius: 4px;
                padding: 6px 16px;
                font-weight: bold;
                font-size: 9pt;
                min-width: 65px;
            }
            QPushButton:hover {
                background-color: #383838;
                border-color: #666666;
            }
        """)
    elif tema == "notte":
        box.setStyleSheet("""
            QMessageBox {
                background-color: #1e293b;
                color: #f8fafc;
            }
            QLabel {
                color: #f8fafc;
                font-size: 10pt;
            }
            QPushButton {
                background-color: #334155;
                color: #f8fafc;
                border: 1px solid #475569;
                border-radius: 4px;
                padding: 6px 16px;
                font-weight: bold;
                font-size: 9pt;
                min-width: 65px;
            }
            QPushButton:hover {
                background-color: #475569;
            }
        """)
    else:
        box.setStyleSheet("""
            QMessageBox {
                background-color: #ffffff;
                color: #0f172a;
            }
            QLabel {
                color: #0f172a;
                font-size: 10pt;
            }
            QPushButton {
                background-color: #f1f5f9;
                color: #1e293b;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 6px 16px;
                font-weight: bold;
                font-size: 9pt;
                min-width: 65px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
            }
        """)

    box.exec()
    clicked = box.clickedButton()
    if clicked == btn_si:
        return 'si'
    elif clicked == btn_no:
        return 'no'
    else:
        return 'annulla'


class BaseProcessDialog(QDialog):
    """Finestra di dialogo base riutilizzabile per task in background con console di log e avanzamento."""
    def __init__(self, parent=None, titolo="Operazione in corso", testo_iniziale="Operazione in corso..."):
        super().__init__(parent)
        self.setWindowTitle(titolo)
        self.resize(650, 430)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)
        self.in_corso = True
        self.annulla_callback = None

        self.layout_principale = QVBoxLayout(self)

        self.lbl_stato = QLabel(f"<b>{testo_iniziale}</b>")
        self.lbl_stato.setStyleSheet("font-size: 11pt;")
        self.layout_principale.addWidget(self.lbl_stato)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setStyleSheet("QProgressBar { height: 16px; border-radius: 4px; text-align: center; }")
        self.layout_principale.addWidget(self.progress_bar)

        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setStyleSheet(
            "background-color: #1e1e1e; color: #f0f0f0; font-family: Consolas, 'Courier New', monospace; "
            "font-size: 9pt; border-radius: 4px; padding: 6px;"
        )
        self.layout_principale.addWidget(self.txt_log)

        self.btn_layout = QHBoxLayout()
        self.btn_layout.addStretch()
        self.btn_azione = QPushButton(tr("btn_annulla"))
        self.btn_azione.clicked.connect(self.azione_cliccata)
        self.btn_layout.addWidget(self.btn_azione)
        self.layout_principale.addLayout(self.btn_layout)

        self.imposta_tema()

    def imposta_tema(self, tema=None):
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
            self.lbl_stato.setStyleSheet("font-size: 11pt; color: #ffffff;")
            self.txt_log.setStyleSheet(
                "background-color: #141414; color: #f0f0f0; font-family: Consolas, 'Courier New', monospace; "
                "font-size: 9pt; border: 1px solid #333333; border-radius: 4px; padding: 6px;"
            )
            self.btn_azione.setStyleSheet("""
                QPushButton {
                    background-color: #262626;
                    color: #ffffff;
                    border: 1px solid #383838;
                    border-radius: 4px;
                    font-weight: bold;
                    padding: 5px 15px;
                }
                QPushButton:hover {
                    background-color: #333333;
                }
            """)
        elif tema_norm == 'notte':
            self.setStyleSheet("background-color: #0f172a; color: #f8fafc;")
            self.lbl_stato.setStyleSheet("font-size: 11pt; color: #38bdf8;")
            self.txt_log.setStyleSheet(
                "background-color: #1e293b; color: #f8fafc; font-family: Consolas, 'Courier New', monospace; "
                "font-size: 9pt; border: 1px solid #334155; border-radius: 4px; padding: 6px;"
            )
            self.btn_azione.setStyleSheet("""
                QPushButton {
                    background-color: #334155;
                    color: #f8fafc;
                    border: 1px solid #475569;
                    border-radius: 4px;
                    font-weight: bold;
                    padding: 5px 15px;
                }
                QPushButton:hover {
                    background-color: #475569;
                }
            """)
        else:
            self.setStyleSheet("background-color: #ffffff; color: #0f172a;")
            self.lbl_stato.setStyleSheet("font-size: 11pt; color: #0f172a;")
            self.txt_log.setStyleSheet(
                "background-color: #1e1e1e; color: #f0f0f0; font-family: Consolas, 'Courier New', monospace; "
                "font-size: 9pt; border: 1px solid #cbd5e1; border-radius: 4px; padding: 6px;"
            )
            self.btn_azione.setStyleSheet("""
                QPushButton {
                    background-color: #e2e8f0;
                    color: #1e293b;
                    border: 1px solid #cbd5e1;
                    border-radius: 4px;
                    font-weight: bold;
                    padding: 5px 15px;
                }
                QPushButton:hover {
                    background-color: #cbd5e1;
                }
            """)

    def append_log(self, text):
        """Aggiunge una riga di testo al log con autoscroll alla fine compatibile con PyQt6 e PyQt5."""
        try:
            from PyQt6.QtGui import QTextCursor
            op_end = getattr(getattr(QTextCursor, 'MoveOperation', QTextCursor), 'End', 11)
            self.txt_log.moveCursor(op_end)
            self.txt_log.insertPlainText(text)
            self.txt_log.moveCursor(op_end)
            self.txt_log.ensureCursorVisible()
        except Exception:
            try:
                self.txt_log.insertPlainText(text)
            except Exception:
                pass

    def imposta_terminato(self, successo, messaggio):
        """Aggiorna la grafica allo stato di completamento del task."""
        self.in_corso = False
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100 if successo else 0)
        colore = "#16a34a" if successo else "#dc2626"
        icona = "✔" if successo else "✖"
        self.lbl_stato.setText(f"<b style='color: {colore};'>{icona} {messaggio}</b>")
        self.btn_azione.setText(tr("btn_chiudi"))
        self.btn_azione.setEnabled(True)

    def azione_cliccata(self):
        """Gestisce il click su Annulla o Chiudi."""
        if self.in_corso:
            if self.annulla_callback:
                self.annulla_callback()
            self.lbl_stato.setText(f"<b style='color: #ea580c;'>{tr('annullamento_in_corso')}</b>")
            self.btn_azione.setEnabled(False)
        else:
            self.accept()

    def closeEvent(self, event):
        """Intercetta la chiusura per annullare il processo sottostante."""
        if self.in_corso and self.annulla_callback:
            self.annulla_callback()
        event.accept()
