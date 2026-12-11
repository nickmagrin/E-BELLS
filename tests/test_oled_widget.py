import struct
from PyQt6.QtCore import Qt, QObject, pyqtSignal
from core.config import MSG_OLED
from core.serial_comm import SerialThread
from ui.widgets.oled_widget import PannelloOledWidget


def test_oled_widget_offline_softkeys(qtbot):
    w = PannelloOledWidget()
    qtbot.addWidget(w)

    # Schermata HOME iniziale
    assert w.softkeys[0].text() == "BELL"
    assert w.softkeys[1].text() == "DIAG"

    # Premo BELL -> menu controllo campane
    qtbot.mouseClick(w.softkeys[0], Qt.MouseButton.LeftButton)
    assert w.softkeys[0].text() == "UP"
    assert w.softkeys[1].text() == "DOWN"
    assert w.softkeys[2].text() == "P1"
    assert w.softkeys[3].text() == "BACK"

    # Premo P1 -> emette offline_bell_command(0, "P1")
    with qtbot.waitSignal(w.offline_bell_command, timeout=500) as sig:
        qtbot.mouseClick(w.softkeys[2], Qt.MouseButton.LeftButton)
    assert sig.args == [0, "P1"]

    # Torno indietro e apro DIAG -> softkey SKIP / RESTART
    qtbot.mouseClick(w.softkeys[3], Qt.MouseButton.LeftButton)
    qtbot.mouseClick(w.softkeys[1], Qt.MouseButton.LeftButton)
    assert w.softkeys[0].text() == "SKIP"
    assert w.softkeys[1].text() == "RESTART"

    # Verifica scaling con slider zoom
    w_100 = w.width()
    w.imposta_scala(1.4)
    assert w.width() > w_100
    w.imposta_scala(0.6)
    assert w.width() < w_100


def test_serial_msg_oled_decode(qtbot):
    class SignalHolder(QObject):
        oled_received = pyqtSignal(dict)

    sh = SignalHolder()
    thread = SerialThread.__new__(SerialThread)
    thread._buffer = bytearray()
    thread.oled_received = sh.oled_received

    received = []
    thread.oled_received.connect(lambda d: received.append(d))

    text = b"DIAGNOSTICA\nEEPROM: OK\nPulsanti: OK\nMotori: PRONTI\nSKIP|RESTART|OK|BACK"
    payload = struct.pack("<BbB", 2, 1, 0) + text
    thread._handle_payload(MSG_OLED, payload)

    assert len(received) == 1
    d = received[0]
    assert d["screen_id"] == 2
    assert d["cursor"] == 1
    assert d["title"] == "DIAGNOSTICA"
    assert d["lines"] == ["EEPROM: OK", "Pulsanti: OK", "Motori: PRONTI"]
    assert d["buttons"] == ["SKIP", "RESTART", "OK", "BACK"]
