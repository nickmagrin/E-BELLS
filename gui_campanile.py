"""
EBells26 - Simulatore e Quadro di Comando per Campanile Elettronico
Punto di ingresso principale dell'applicazione.
"""

import sys
import os

import traceback

# Inizializzazione trasparente layer bivalente PyQt6 / PyQt5 (Windows 7 / 8 / 10 / 11)
import core.qt_compat

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QIcon

from core.config import (
    carica_tema_salvato,
    trova_file_risorsa,
    BASE_DIR
)
from ui.styles import genera_foglio_stile_globale
from main_window import MainWindow


def _global_exception_handler(exc_type, exc_value, exc_traceback):
    """Intercetta eccezioni non catturate per impedire chiusure silenziose del processo .exe."""
    msg = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    print(msg, file=sys.stderr)
    try:
        log_path = os.path.join(BASE_DIR, "crash_log.txt")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"\n--- CRASH REPORT ---\n{msg}\n")
    except Exception:
        pass
    try:
        if QApplication.instance():
            QMessageBox.critical(
                None,
                "Errore Imprevisto - EBells26",
                f"Si è verificato un errore imprevisto:\n\n{exc_value}\n\nI dettagli sono stati salvati in crash_log.txt"
            )
    except Exception:
        pass


def main():
    sys.excepthook = _global_exception_handler
    # Su Windows, registra l'identificatore esplicito dell'applicazione per la barra delle applicazioni
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ebells26.campanile.simulator.1.0")
        except Exception:
            pass

    app = QApplication(sys.argv)

    # Imposta l'icona dell'applicazione se presente nella cartella del progetto o nel bundle
    for nome_icona in ["app_icon.ico", "app_icon.png", "icon.ico", "ebells.ico", "campana.ico"]:
        p_icona = trova_file_risorsa(nome_icona)
        if os.path.isfile(p_icona):
            app.setWindowIcon(QIcon(p_icona))
            break

    # Carica il tema persistito ('chiaro', 'notte' o 'scuro') e applica lo stile globale
    tema = carica_tema_salvato()
    app.setStyleSheet(genera_foglio_stile_globale(tema))

    # Inizializza e mostra la finestra principale
    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
