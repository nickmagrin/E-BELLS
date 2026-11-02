import math
import pytest
from core.physics import CampanaSimulata, RIPOSO, DISTESA_SALITA, SALITA, REGIME
from main_window import MainWindow


def test_campana_oscillazione_continua_senza_salti():
    """Verifica che all'avvio (P1 o P2) l'angolo parta da 0 e non abbia mai salti discontinui."""
    c = CampanaSimulata(0)
    assert c.theta == 0.0
    assert c.fase_angolare == 0.0

    # Avvio con P1
    c.elabora_comando("P1")
    assert c.stato == DISTESA_SALITA

    # Eseguiamo 100 step fisici a 50Hz (dt = 0.02s)
    angoli = [c.theta]
    for _ in range(100):
        c.aggiorna(dt=0.02)
        angoli.append(c.theta)

    # Il primo angolo dopo il riposo deve essere vicinissimo a 0.0
    assert abs(angoli[1]) < 0.02, f"Salto anomalo al primo step: {angoli[1]}"

    # Ogni incremento tra step consecutivi deve essere continuo e limitato (nessun teletrasporto o salto artificiale)
    for i in range(1, len(angoli)):
        delta = abs(angoli[i] - angoli[i - 1])
        assert delta < 0.1, f"Discontinuita' rilevata tra step {i-1} e {i}: {delta} rad"


def test_notifica_tocco_non_altera_angolo(qtbot):
    """Verifica che i rintocchi acustici non modifichino l'angolo fisico della campana."""
    win = MainWindow()
    win.attiva_modalita_offline()
    c = win.campane_simulate[0]

    # Avvia la campana 0
    win.dispatch_comando(0, "P1")
    for _ in range(25):
        c.aggiorna(dt=0.02)

    theta_prima = c.theta
    fase_prima = c.fase_angolare
    ampiezza_prima = c.A

    # Notifica tocco visivo
    win.notifica_tocco_visivo(0)

    # L'angolo fisico, fase e ampiezza devono essere rigorosamente intatti
    assert c.theta == theta_prima
    assert c.fase_angolare == fase_prima
    assert c.A == ampiezza_prima
