import struct
from PyQt6.QtCore import Qt, QObject, pyqtSignal
from core.config import MSG_OLED
from core.serial_comm import SerialThread
from ui.widgets.oled_widget import PannelloOledWidget


def test_oled_widget_offline_softkeys(qtbot):
    w = PannelloOledWidget()
    qtbot.addWidget(w)

    # 1) Schermata iniziale BOOT AUTO-CHECK con campane bloccate -> Scelta 1: DEEP / SKIP / RETRY
    w.aggiorna_stati_offline([0, 0, 0, 0, 0, 0], sganciato=False)
    assert [b.text() for b in w.softkeys] == ["DEEP", "SKIP", "RETRY", "---"]
    assert w._bells_locked is True

    # Premo DEEP -> avvia TEST MOTORI e mostra nota visiva; confermo OK sul primo e SKIP sul resto -> va a SELEZIONA MODO
    qtbot.mouseClick(w.softkeys[0], Qt.MouseButton.LeftButton)
    assert not w.lbl_nota.isHidden()
    assert "SIM" in w.lbl_nota.text()
    assert [b.text() for b in w.softkeys] == ["SKIP", "RETRY", "OK", "BACK"]
    qtbot.mouseClick(w.softkeys[2], Qt.MouseButton.LeftButton)  # OK motore 1
    for _ in range(w._num_campane - 1):
        qtbot.mouseClick(w.softkeys[0], Qt.MouseButton.LeftButton)  # SKIP
    assert "Test completato!" in w.canvas._lines[0]
    qtbot.mouseClick(w.softkeys[2], Qt.MouseButton.LeftButton)  # OK -> SELEZIONA MODO
    assert w.lbl_nota.isHidden()

    # 2) Scelta 2: LIBERA / BRANI / --- / BACK
    assert [b.text() for b in w.softkeys] == ["LIBERA", "BRANI", "---", "BACK"]
    assert w._bells_locked is True

    # Premo BACK -> torna a BOOT AUTO-CHECK, poi SKIP per tornare a SELEZIONA MODO
    qtbot.mouseClick(w.softkeys[3], Qt.MouseButton.LeftButton)
    assert [b.text() for b in w.softkeys] == ["DEEP", "SKIP", "RETRY", "---"]
    qtbot.mouseClick(w.softkeys[1], Qt.MouseButton.LeftButton)
    assert [b.text() for b in w.softkeys] == ["LIBERA", "BRANI", "---", "BACK"]

    # Provo BRANI -> apre ARCHIVIO SD e torna a SELEZIONA MODO
    qtbot.mouseClick(w.softkeys[1], Qt.MouseButton.LeftButton)
    assert w.canvas._title == "ARCHIVIO SD"
    qtbot.mouseClick(w.softkeys[3], Qt.MouseButton.LeftButton)
    assert [b.text() for b in w.softkeys] == ["LIBERA", "BRANI", "---", "BACK"]

    # Scelgo LIBERA -> sblocca campane e apre HOME (Musica Libera)
    qtbot.mouseClick(w.softkeys[0], Qt.MouseButton.LeftButton)
    assert w._bells_locked is False
    assert [b.text() for b in w.softkeys] == ["BELL", "DIAG", "MODE", "SYS"]
    w.aggiorna_stati_offline(["DISTESA_REGIME", "RIPOSO", "SALITA", "RIPOSO", "RIPOSO", "RIPOSO"])
    assert "1:DIS 2:RIP 3:SAL" in w.canvas._lines[0]

    # Premo BELL -> menu controllo campane (selezione campana + comando P1..P4)
    qtbot.mouseClick(w.softkeys[0], Qt.MouseButton.LeftButton)
    assert [b.text() for b in w.softkeys] == ["BELL+", "CMD+", "INVIA", "BACK"]

    # Cambio comando a P2 e invio su Campana 1
    qtbot.mouseClick(w.softkeys[1], Qt.MouseButton.LeftButton)
    with qtbot.waitSignal(w.offline_bell_command, timeout=500) as sig:
        qtbot.mouseClick(w.softkeys[2], Qt.MouseButton.LeftButton)
    assert sig.args == [0, "P2"]

    # Torno a HOME -> apro SYS -> SAVE
    qtbot.mouseClick(w.softkeys[3], Qt.MouseButton.LeftButton)
    qtbot.mouseClick(w.softkeys[3], Qt.MouseButton.LeftButton)
    assert [b.text() for b in w.softkeys] == ["SAVE", "RST_P", "BOOT", "BACK"]
    qtbot.mouseClick(w.softkeys[0], Qt.MouseButton.LeftButton)
    assert "Salvata" in w.canvas._lines[2]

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
