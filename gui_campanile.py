"""
EBells26 - Simulatore e Quadro di Comando per Campanile Elettronico
Punto di ingresso principale dell'applicazione.
"""

import sys
from PyQt6.QtWidgets import QApplication

from core import config
from core.config import (
    carica_tema_salvato,
    CAMPANE_CONFIG,
    TEMA_ATTUALE
)
from ui.styles import genera_foglio_stile_globale
from main_window import MainWindow


def main():
    app = QApplication(sys.argv)

    # Carica il tema persistito ('chiaro' o 'scuro') e applica lo stile globale
    tema = carica_tema_salvato()
    app.setStyleSheet(genera_foglio_stile_globale(tema))

    # Inizializza e mostra la finestra principale
    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
