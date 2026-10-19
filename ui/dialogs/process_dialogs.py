import os
import subprocess
from PyQt6.QtWidgets import QLabel, QPushButton, QMessageBox
from ui.base_dialog import BaseProcessDialog

class DialogCaricamento(BaseProcessDialog):
    """Finestra di avanzamento e log per il flashing del firmware su Arduino."""
    def __init__(self, parent=None, tipo_scheda="MEGA"):
        self.tipo_scheda = tipo_scheda
        super().__init__(
            parent=parent,
            titolo=f"Caricamento Codice su Arduino {tipo_scheda}",
            testo_iniziale=f"Compilazione e caricamento in corso su Arduino {tipo_scheda}..."
        )

    def set_finito(self, successo, messaggio):
        self.imposta_terminato(successo, messaggio)

    def closeEvent(self, event):
        if self.in_corso:
            risp = QMessageBox.question(
                self,
                "Conferma interruzione",
                "Il caricamento del firmware è ancora in corso.\nVuoi interromperlo?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if risp == QMessageBox.StandardButton.Yes:
                if self.annulla_callback:
                    self.annulla_callback()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()

class DialogEstraiExe(BaseProcessDialog):
    """Finestra di avanzamento e log per la creazione del pacchetto PyInstaller .exe standalone."""
    def __init__(self, parent=None):
        super().__init__(
            parent=parent,
            titolo="Estrai Eseguibile (.exe)",
            testo_iniziale="Creazione del pacchetto eseguibile (.exe) in corso..."
        )
        self.resize(650, 450)
        self.dist_dir = ""

        self.lbl_avviso = QLabel(
            "📌 <b>IMPORTANTE:</b> Per eseguire l'applicazione su qualsiasi computer, "
            "i file di configurazione <code>.json</code> (es. <code>parametri_campane.json</code>), "
            "la guida pratica (<code>Guida.md</code>) e <code>bell_sound.mp3</code> devono trovarsi <b>nella stessa cartella del file .exe</b>.<br>"
            "<i>(I file sono stati copiati automaticamente nella cartella 'dist' insieme all'eseguibile).</i>"
        )
        self.lbl_avviso.setWordWrap(True)
        self.lbl_avviso.setStyleSheet(
            "background-color: #eff6ff; border: 1px solid #bfdbfe; border-radius: 6px; padding: 8px; color: #1e3a8a; font-size: 8.5pt;"
        )
        self.layout_principale.insertWidget(3, self.lbl_avviso)

        self.btn_apri_cartella = QPushButton("📁 Apri cartella con .exe")
        self.btn_apri_cartella.setStyleSheet("font-weight: bold; padding: 6px 14px; background-color: #2563eb; color: white; border-radius: 4px;")
        self.btn_apri_cartella.setEnabled(False)
        self.btn_apri_cartella.clicked.connect(self.apri_cartella_destinazione)
        self.btn_layout.insertWidget(0, self.btn_apri_cartella)

    def set_finito(self, successo, messaggio, dist_dir=""):
        self.dist_dir = dist_dir
        self.imposta_terminato(successo, messaggio)
        self.btn_apri_cartella.setEnabled(bool(dist_dir and os.path.isdir(dist_dir)))

    def apri_cartella_destinazione(self):
        if self.dist_dir and os.path.isdir(self.dist_dir):
            if hasattr(os, 'startfile'):
                os.startfile(self.dist_dir)
            else:
                subprocess.Popen(["explorer", self.dist_dir])

    def closeEvent(self, event):
        if self.in_corso:
            risp = QMessageBox.question(
                self,
                "Conferma interruzione",
                "L'estrazione dell'eseguibile è ancora in corso.\nVuoi interromperla?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if risp == QMessageBox.StandardButton.Yes:
                if self.annulla_callback:
                    self.annulla_callback()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()
