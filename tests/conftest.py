import os
import sys
import pytest

# Inserisce la radice del progetto nel sys.path per importare core, ui e main_window
RADICE_PROGETTO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if RADICE_PROGETTO not in sys.path:
    sys.path.insert(0, RADICE_PROGETTO)

# Inizializza il layer compatibile PyQt6/PyQt5
import core.qt_compat

@pytest.fixture(scope="session")
def qapp_args():
    """Argomenti passati a QApplication per l'esecuzione dei test."""
    return ["--platform", "offscreen"]
