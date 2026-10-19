"""
EBells26 - Simulatore e Quadro di Comando per Campanile Elettronico
Punto di ingresso principale dell'applicazione.
"""

import sys
import os

# Inizializzazione trasparente layer bivalente PyQt6 / PyQt5 (Windows 7 / 8 / 10 / 11)
import core.qt_compat

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon

from core import config
from core.config import (
    carica_tema_salvato,
    CAMPANE_CONFIG,
    TEMA_ATTUALE,
    trova_file_risorsa
)
from ui.styles import genera_foglio_stile_globale
from main_window import MainWindow


def main():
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

    # Carica il tema persistito ('chiaro' o 'scuro') e applica lo stile globale
    tema = carica_tema_salvato()
    app.setStyleSheet(genera_foglio_stile_globale(tema))

    # Inizializza e mostra la finestra principale
    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
