from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar, QTextEdit, QPushButton
from PyQt6.QtCore import Qt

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
        self.btn_azione = QPushButton("Annulla")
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
        self.btn_azione.clicked.connect(self.azione_cliccata)
        self.btn_layout.addWidget(self.btn_azione)
        self.layout_principale.addLayout(self.btn_layout)

    def append_log(self, text):
        """Aggiunge una riga di testo al log con autoscroll alla fine."""
        self.txt_log.moveCursor(self.txt_log.textCursor().MoveOperation.End)
        self.txt_log.insertPlainText(text)
        self.txt_log.moveCursor(self.txt_log.textCursor().MoveOperation.End)

    def imposta_terminato(self, successo, messaggio):
        """Aggiorna la grafica allo stato di completamento del task."""
        self.in_corso = False
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100 if successo else 0)
        colore = "#16a34a" if successo else "#dc2626"
        icona = "✔" if successo else "✖"
        self.lbl_stato.setText(f"<b style='color: {colore};'>{icona} {messaggio}</b>")
        self.btn_azione.setText("Chiudi")
        self.btn_azione.setEnabled(True)

    def azione_cliccata(self):
        """Gestisce il click su Annulla o Chiudi."""
        if self.in_corso:
            if self.annulla_callback:
                self.annulla_callback()
            self.lbl_stato.setText("<b style='color: #ea580c;'>Annullamento in corso...</b>")
            self.btn_azione.setEnabled(False)
        else:
            self.accept()

    def closeEvent(self, event):
        """Intercetta la chiusura per annullare il processo sottostante."""
        if self.in_corso and self.annulla_callback:
            self.annulla_callback()
        event.accept()
