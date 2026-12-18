"""
EBells26 - Widget Display OLED 0.96" (128x64) e 4 Softkey Contestuali
Riproduce graficamente lo schermo OLED fisico e i 4 pulsanti di comando:
- In modalita' online: mostra lo stato ricevuto da Arduino via MSG_OLED e invia OLEDBTN:<0..3>.
- In modalita' offline/simulata: esegue localmente la stessa macchina a stati dei menu.
"""

import os

from PyQt6.QtCore import Qt, QRectF, QTimer, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont
from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QWidget, QSizePolicy
)

from core import config
from core.sd_manager import OfflineSdStorage


class OledCanvasWidget(QWidget):
    """Canvas 128x64 scalato (2:1) che simula un display OLED 0.96\" SSD1306."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(224, 112)
        self.setMaximumHeight(136)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._scala = 1.0
        self._title = "EBells26"
        self._lines = ["Campane pronte", "Modalita' locale", "Stato: OK"]
        self._buttons = ["BELL", "DIAG", "SD", "INFO"]
        self._cursor = -1
        self._flags = 0

    def imposta_scala(self, scala):
        """Scala le dimensioni del canvas OLED in base allo zoom (0.5 - 1.5)."""
        self._scala = max(0.5, min(1.8, float(scala)))
        w = max(120, int(224 * self._scala))
        h = max(64, int(116 * self._scala))
        self.setMinimumSize(w, h)
        self.setMaximumHeight(int(136 * self._scala))
        self.updateGeometry()
        self.update()

    def set_state(self, title, lines, buttons, cursor=-1, flags=0):
        """Aggiorna il contenuto testuale del display OLED e ridisegna."""
        self._title = str(title or "")[:21]
        norm_lines = [str(x or "")[:21] for x in (lines or [])[:3]]
        while len(norm_lines) < 3:
            norm_lines.append("")
        self._lines = norm_lines

        norm_btns = [str(x or "")[:7] for x in (buttons or [])[:4]]
        while len(norm_btns) < 4:
            norm_btns.append("")
        self._buttons = norm_btns
        self._cursor = int(cursor) if cursor is not None else -1
        self._flags = int(flags or 0)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())

        # Cornice PCB modulo OLED 0.96"
        painter.setPen(QPen(QColor("#334155"), 2))
        painter.setBrush(QBrush(QColor("#020617")))
        painter.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 6, 6)

        pad = 6.0
        sx, sy = pad, pad
        sw, sh = w - 2 * pad, h - 2 * pad

        # Area attiva OLED 128x64
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#05080f")))
        painter.drawRect(QRectF(sx, sy, sw, sh))

        # Fascia superiore (gialla su SSD1306 dual-color, o rossa in emergenza)
        top_h = sh * 0.25
        emergenza = bool(self._flags & 0x01)
        col_top = QColor("#ef4444") if emergenza else QColor("#facc15")
        col_body = QColor("#fca5a5") if emergenza else QColor("#38bdf8")

        painter.setPen(col_top)
        s = getattr(self, '_scala', 1.0)
        painter.setFont(QFont("Consolas", max(6, round(9 * s)), QFont.Weight.Bold))
        painter.drawText(
            QRectF(sx + 3, sy, sw - 6, top_h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._title,
        )

        # Linea separatrice tra intestazione e corpo
        painter.setPen(QPen(QColor("#1e293b"), 1))
        painter.drawLine(int(sx + 2), int(sy + top_h), int(sx + sw - 2), int(sy + top_h))

        # Corpo (3 righe)
        footer_h = sh * 0.22
        body_y = sy + top_h + 2
        body_h = sh - top_h - footer_h - 4
        row_h = body_h / 3.0

        painter.setFont(QFont("Consolas", max(5, round(8 * s))))
        for i, line in enumerate(self._lines):
            ry = body_y + i * row_h
            if i == self._cursor and line:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(col_body))
                painter.drawRect(QRectF(sx + 2, ry + 1, sw - 4, row_h - 1))
                painter.setPen(QColor("#05080f"))
            else:
                painter.setPen(col_body)
            painter.drawText(
                QRectF(sx + 4, ry, sw - 8, row_h),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                line,
            )

        # Barra inferiore softkey (4 etichette contestuali)
        fy = sy + sh - footer_h
        slot_w = sw / 4.0
        painter.setFont(QFont("Consolas", max(5, round(7 * s)), QFont.Weight.Bold))
        for idx, lbl in enumerate(self._buttons):
            bx = sx + idx * slot_w + 1
            bw = slot_w - 2
            if lbl and lbl != "---":
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor("#1e293b")))
                painter.drawRoundedRect(QRectF(bx, fy + 1, bw, footer_h - 2), 2, 2)
                painter.setPen(col_body)
                painter.drawText(
                    QRectF(bx, fy + 1, bw, footer_h - 2),
                    Qt.AlignmentFlag.AlignCenter,
                    lbl,
                )


class PannelloOledWidget(QFrame):
    """Pannello completo con display OLED 0.96\" e 4 pulsanti fisici/virtuali contestuali."""

    softkey_pressed = pyqtSignal(int)
    offline_bell_command = pyqtSignal(int, str)
    offline_sd_play_requested = pyqtSignal(str, str)
    offline_sd_stop_requested = pyqtSignal()

    OLED_HOME = 0
    OLED_BELLS = 1
    OLED_DIAG = 2
    OLED_SD = 3
    OLED_MOTOR_TEST = 4
    OLED_BOOT_CHECK = 5
    OLED_SYS = 6
    OLED_MODE_SELECT = 7

    _BELL_CMDS = ("P1", "P2", "P3", "P4")
    _BELL_CMD_NAMES = ("P1:Distesa", "P2:Salita", "P3:Concerto", "P4:Calata")

    _STATO_MAP = {
        config.RIPOSO: "RIP",
        config.SALITA: "SAL",
        config.BICCHIERE: "BIC",
        config.CONCERTO: "CON",
        config.CALATA: "CAL",
        config.DISTESA_SALITA: "DIS",
        config.DISTESA_DISCESA: "DIS",
        config.DISTESA_REGIME: "DIS",
    }

    @classmethod
    def _stato_sigla(cls, stato):
        if isinstance(stato, int) and stato in cls._STATO_MAP:
            return cls._STATO_MAP[stato]
        s = str(stato).upper()
        if s.isdigit() and int(s) in cls._STATO_MAP:
            return cls._STATO_MAP[int(s)]
        if "RIPOS" in s:
            return "RIP"
        if "SALIT" in s and "DISTESA" not in s:
            return "SAL"
        if "BICCH" in s:
            return "BIC"
        if "CONCE" in s:
            return "CON"
        if "CALAT" in s:
            return "CAL"
        if "DISTE" in s:
            return "DIS"
        return s[:3] if s else "RIP"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setObjectName("pannello_oled")

        self._online_mode = False
        self._screen_id = self.OLED_BOOT_CHECK
        self._cursor = 0
        self._bell_cmd = 0
        self._sganciato = False
        self._bells_locked = True
        self._num_campane = len(getattr(config, "CAMPANE_CONFIG", [])) or 6
        self._bell_states = ["RIP"] * self._num_campane
        self._microstepping = getattr(config, "MICROSTEPPING", 8)
        self._sys_status_msg = "EEPROM: Pronta (sim)"

        # Stato test guidato motori (simulazione offline)
        self._motor_test_bell = 0
        self._motor_test_phase = 0  # 1=nudge, 4=confirm, 5=done
        self._motor_test_passed = 0
        self._motor_test_skipped = 0
        self._motor_timer = QTimer(self)
        self._motor_timer.setSingleShot(True)
        self._motor_timer.timeout.connect(self._on_motor_nudge_done)

        # Stato SD simulata offline
        self._sd_storage = OfflineSdStorage(os.path.join(os.getcwd(), "Registrazioni", "SD_Sim"))
        self._sd_dir = "/"
        self._sd_entries = []
        self._sd_playing = False
        self._sd_active_file = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(5)

        header = QHBoxLayout()
        header.setSpacing(4)
        self.lbl_titolo = QLabel("<b>OLED 0.96\"</b>")
        self.lbl_modo = QLabel("SIM")
        self.lbl_modo.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        header.addWidget(self.lbl_titolo)
        header.addStretch()
        header.addWidget(self.lbl_modo)
        layout.addLayout(header)

        self.canvas = OledCanvasWidget(self)
        layout.addWidget(self.canvas)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(4)
        self.softkeys = []
        for idx in range(4):
            btn = QPushButton(f"B{idx + 1}")
            btn.setMinimumHeight(26)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, i=idx: self._on_softkey_clicked(i))
            btn_row.addWidget(btn)
            self.softkeys.append(btn)
        layout.addLayout(btn_row)

        self.lbl_nota = QLabel("")
        self.lbl_nota.setWordWrap(True)
        self.lbl_nota.setVisible(False)
        layout.addWidget(self.lbl_nota)

        self._scala = 1.0
        self.setFixedWidth(245)

        self._render_offline()
        self.imposta_tema()

    def imposta_scala(self, scala):
        """Scala il pannello OLED e i suoi 4 softkey in sincronia con lo slider zoom."""
        self._scala = max(0.5, min(1.8, float(scala)))
        self.setFixedWidth(max(140, int(245 * self._scala)))
        self.canvas.imposta_scala(self._scala)
        btn_h = max(18, int(26 * self._scala))
        for btn in self.softkeys:
            btn.setMinimumHeight(btn_h)
        self.imposta_tema()
        self.updateGeometry()

    def imposta_modalita_online(self, online, num_campane=None):
        """Commuta tra modalita' mirror seriale (Arduino) e simulazione offline."""
        self._online_mode = bool(online)
        if num_campane is not None:
            self._num_campane = max(1, int(num_campane))
        self.lbl_modo.setText("MEGA" if self._online_mode else "SIM")
        if not self._online_mode:
            self._render_offline()

    def imposta_num_campane(self, n):
        self._num_campane = max(1, int(n))
        self._bell_states = ["RIP"] * self._num_campane
        if not self._online_mode:
            self._render_offline()

    def imposta_sgancio(self, sganciato):
        self._sganciato = bool(sganciato)
        if not self._online_mode:
            self._render_offline()

    def aggiorna_stati_offline(self, stati_list, sganciato=None):
        """Aggiorna gli stati live delle campane nella simulazione OLED offline."""
        sigle = [self._stato_sigla(s) for s in stati_list]
        changed = (sigle != self._bell_states)
        if sganciato is not None and bool(sganciato) != self._sganciato:
            self._sganciato = bool(sganciato)
            changed = True
        if changed:
            self._bell_states = sigle
            if not self._online_mode and self._screen_id in (self.OLED_HOME, self.OLED_BELLS, self.OLED_BOOT_CHECK, self.OLED_DIAG):
                self._render_offline()

    def _tutte_campane_a_riposo(self):
        return all(st == "RIP" for st in self._bell_states)

    def _sd_scansiona_dir(self):
        entries = []
        if self._sd_dir != "/":
            entries.append({"name": "..", "is_dir": True, "type": "parent"})
        for e in self._sd_storage.list_dir(self._sd_dir):
            entries.append({
                "name": e["name"],
                "is_dir": e["is_dir"],
                "type": "dir" if e["is_dir"] else "file",
            })
        self._sd_entries = entries

    def _avvia_test_motore_bell(self, bell_idx):
        self._motor_timer.stop()
        if bell_idx >= self._num_campane:
            self._motor_test_phase = 5
            return
        self._motor_test_bell = bell_idx
        st = self._bell_states[bell_idx] if bell_idx < len(self._bell_states) else "RIP"
        if self._sganciato or st != "RIP":
            self._motor_test_phase = 4
            return
        self._motor_test_phase = 1
        self._motor_timer.start(500)

    def _on_motor_nudge_done(self):
        if not self._online_mode and self._screen_id == self.OLED_MOTOR_TEST and self._motor_test_phase == 1:
            self._motor_test_phase = 4
            self._render_offline()

    def aggiorna_da_seriale(self, data):
        """Aggiorna il display virtuale dai pacchetti MSG_OLED ricevuti da Arduino."""
        if not isinstance(data, dict):
            return
        screen_id = data.get("screen_id", 0)
        title = data.get("title", "")
        lines = data.get("lines", ["", "", ""])
        buttons = data.get("buttons", ["", "", "", ""])
        cursor = data.get("cursor", -1)
        flags = data.get("flags", 0)
        self._screen_id = screen_id
        if screen_id != self.OLED_MOTOR_TEST:
            self.lbl_nota.setVisible(False)
        self.canvas.set_state(title, lines, buttons, cursor=cursor, flags=flags)
        self._aggiorna_etichette_softkey(buttons)

    def _aggiorna_etichette_softkey(self, buttons):
        for i, btn in enumerate(self.softkeys):
            lbl = buttons[i] if i < len(buttons) else ""
            attivo = bool(lbl and lbl != "---")
            btn.setText(lbl if lbl else "---")
            btn.setEnabled(attivo)

    def _on_softkey_clicked(self, idx):
        is_deep_btn = (
            (self._screen_id == self.OLED_BOOT_CHECK and idx == 0)
            or (self._screen_id == self.OLED_DIAG and idx == 1)
        )
        self.softkey_pressed.emit(idx)
        if self._online_mode:
            if is_deep_btn:
                self.lbl_nota.setText(
                    "Nota (MEGA): l'impulso +/-16 step muove solo i motori fisici "
                    "(richiede firmware aggiornato)."
                )
                self.lbl_nota.setVisible(True)
            return

        # Simulazione offline identica alla macchina a stati del firmware
        self.lbl_nota.setVisible(False)
        if self._sganciato and self._screen_id not in (self.OLED_BOOT_CHECK, self.OLED_DIAG):
            if idx == 2:
                self._screen_id = self.OLED_DIAG
            elif idx == 3:
                self._screen_id = self.OLED_HOME
            self._render_offline()
            return

        if self._screen_id == self.OLED_BOOT_CHECK:
            if idx == 0:
                if not self._sganciato and self._tutte_campane_a_riposo():
                    self._motor_test_passed = 0
                    self._motor_test_skipped = 0
                    self._screen_id = self.OLED_MOTOR_TEST
                    self._avvia_test_motore_bell(0)
                    self.lbl_nota.setText(
                        "Nota (SIM): in simulazione il test motori e' solo dimostrativo "
                        "(nessun movimento fisico)."
                    )
                    self.lbl_nota.setVisible(True)
                else:
                    self.lbl_nota.setText("Nota: riaggancia E-Stop e ferma le campane prima di DEEP.")
                    self.lbl_nota.setVisible(True)
            elif idx == 1:
                self._bells_locked = True
                self._screen_id = self.OLED_MODE_SELECT
                self._cursor = 0
        elif self._screen_id == self.OLED_MODE_SELECT:
            if idx == 0:
                self._bells_locked = False
                self._screen_id = self.OLED_HOME
                self._cursor = 0
            elif idx == 1:
                self._bells_locked = True
                self._sd_scansiona_dir()
                self._screen_id = self.OLED_SD
                self._cursor = 0
            elif idx == 3:
                self._bells_locked = True
                self._screen_id = self.OLED_BOOT_CHECK
                self._cursor = 0
        elif self._screen_id == self.OLED_HOME:
            if idx == 0:
                self._screen_id = self.OLED_BELLS
                self._cursor = 0
            elif idx == 1:
                self._screen_id = self.OLED_DIAG
                self._cursor = 0
            elif idx == 2:
                if self._tutte_campane_a_riposo():
                    self._bells_locked = True
                    self._screen_id = self.OLED_MODE_SELECT
                    self._cursor = 0
            elif idx == 3:
                self._screen_id = self.OLED_SYS
                self._cursor = 0
        elif self._screen_id == self.OLED_BELLS:
            max_target = self._num_campane + 1
            if idx == 0:
                self._cursor = (self._cursor + 1) % max_target
            elif idx == 1:
                self._bell_cmd = (self._bell_cmd + 1) % 4
            elif idx == 2:
                sel = self._cursor % max_target
                cmd_str = self._BELL_CMDS[self._bell_cmd % 4]
                if sel < self._num_campane:
                    self.offline_bell_command.emit(sel, cmd_str)
                else:
                    for i in range(self._num_campane):
                        self.offline_bell_command.emit(i, cmd_str)
            elif idx == 3:
                self._screen_id = self.OLED_HOME
                self._cursor = 0
        elif self._screen_id == self.OLED_DIAG:
            if idx == 1:
                if not self._sganciato and self._tutte_campane_a_riposo():
                    self._motor_test_passed = 0
                    self._motor_test_skipped = 0
                    self._screen_id = self.OLED_MOTOR_TEST
                    self._avvia_test_motore_bell(0)
                    self.lbl_nota.setText(
                        "Nota (SIM): in simulazione il test motori e' solo dimostrativo "
                        "(nessun movimento fisico)."
                    )
                    self.lbl_nota.setVisible(True)
                else:
                    self.lbl_nota.setText("Nota: riaggancia E-Stop e ferma le campane prima di DEEP.")
                    self.lbl_nota.setVisible(True)
            elif idx == 2:
                self._screen_id = self.OLED_BOOT_CHECK
            elif idx == 3:
                self._screen_id = self.OLED_HOME
                self._cursor = 0
        elif self._screen_id == self.OLED_MOTOR_TEST:
            if self._motor_test_phase == 5:
                if idx == 1:
                    self._motor_test_passed = 0
                    self._motor_test_skipped = 0
                    self._avvia_test_motore_bell(0)
                elif idx in (2, 3):
                    self._bells_locked = True
                    self._screen_id = self.OLED_MODE_SELECT
            else:
                if idx == 0:
                    self._motor_test_skipped += 1
                    self._avvia_test_motore_bell(self._motor_test_bell + 1)
                elif idx == 1:
                    self._avvia_test_motore_bell(self._motor_test_bell)
                elif idx == 2:
                    self._motor_test_passed += 1
                    self._avvia_test_motore_bell(self._motor_test_bell + 1)
                elif idx == 3:
                    self._motor_timer.stop()
                    self._screen_id = self.OLED_MODE_SELECT
        elif self._screen_id == self.OLED_SYS:
            if idx == 0:
                self._sys_status_msg = "EEPROM: Salvata!"
            elif idx == 1:
                self._sys_status_msg = "Param: Default!"
            elif idx == 2:
                self._screen_id = self.OLED_BOOT_CHECK
            elif idx == 3:
                self._screen_id = self.OLED_HOME
                self._cursor = 0
        else:
            if self._sd_playing:
                if idx == 2:
                    self._sd_playing = False
                    self._sd_active_file = ""
                    self.offline_sd_stop_requested.emit()
                elif idx == 3:
                    self._sd_playing = False
                    self._sd_active_file = ""
                    self.offline_sd_stop_requested.emit()
                    self._bells_locked = True
                    self._screen_id = self.OLED_MODE_SELECT
                    self._cursor = 0
            elif not self._sd_entries:
                if idx == 1:
                    self._sd_scansiona_dir()
                elif idx == 3:
                    self._bells_locked = True
                    self._screen_id = self.OLED_MODE_SELECT
                    self._cursor = 0
            else:
                n = len(self._sd_entries)
                if idx == 0:
                    self._cursor = (self._cursor - 1) % n
                elif idx == 1:
                    self._cursor = (self._cursor + 1) % n
                elif idx == 2:
                    entry = self._sd_entries[self._cursor % n]
                    if entry["type"] == "parent":
                        parent = os.path.dirname(self._sd_dir.rstrip("/")) or "/"
                        self._sd_dir = parent
                        self._cursor = 0
                        self._sd_scansiona_dir()
                    elif entry["type"] == "dir":
                        self._sd_dir = f"{self._sd_dir.rstrip('/')}/{entry['name']}"
                        self._cursor = 0
                        self._sd_scansiona_dir()
                    else:
                        sd_path = f"{self._sd_dir.rstrip('/')}/{entry['name']}"
                        ebc_text = self._sd_storage.read_file(sd_path)
                        self._sd_playing = True
                        self._sd_active_file = entry["name"]
                        self.offline_sd_play_requested.emit(entry["name"], ebc_text)
                elif idx == 3:
                    self._bells_locked = True
                    self._screen_id = self.OLED_MODE_SELECT
                    self._cursor = 0

        self._render_offline()

    def _render_offline(self):
        if self._sganciato and self._screen_id not in (self.OLED_BOOT_CHECK, self.OLED_DIAG):
            title = "EMERGENZA"
            lines = ["Motori sganciati", "Premi switch A4", "per riaggancio"]
            buttons = ["---", "---", "DIAG", "HOME"]
            cursor = -1
            flags = 1
        elif self._screen_id == self.OLED_BOOT_CHECK:
            title = "BOOT AUTO-CHECK"
            lines = [
                "EEP:OK(sim) T1:OK",
                "Pulsanti: OK",
                f"E-Stop:{'SGANC' if self._sganciato else 'OK'} (Blocc.)",
            ]
            buttons = ["DEEP", "SKIP", "RETRY", "---"]
            cursor = -1
            flags = 0
        elif self._screen_id == self.OLED_MODE_SELECT:
            title = "SELEZIONA MODO"
            lines = [
                "1: Musica Libera",
                "2: Brani SD (Fase5)",
                "Campane bloccate",
            ]
            buttons = ["LIBERA", "BRANI", "---", "BACK"]
            cursor = -1
            flags = 0
        elif self._screen_id == self.OLED_HOME:
            e_str = "SGAN" if self._sganciato else "OK"
            title = f"EBells26 [{self._num_campane}] {e_str}"
            stati = self._bell_states + ["RIP"] * max(0, self._num_campane - len(self._bell_states))
            line0 = " ".join(f"{i+1}:{stati[i]}" for i in range(min(3, self._num_campane)))
            line1 = " ".join(f"{i+1}:{stati[i]}" for i in range(3, min(6, self._num_campane)))
            if not line1:
                line1 = "Musica Libera"
            lines = [line0, line1, f"uStep:1/{self._microstepping}  E:{e_str}"]
            buttons = ["BELL", "DIAG", "MODE", "SYS"]
            cursor = -1
            flags = 0
        elif self._screen_id == self.OLED_BELLS:
            max_target = self._num_campane + 1
            sel = self._cursor % max_target
            title = "CONTROLLO CAMPANE"
            if sel < self._num_campane:
                st = self._bell_states[sel] if sel < len(self._bell_states) else "RIP"
                line0 = f"> Campana {sel + 1} [{st}]"
            else:
                line0 = f"> TUTTE ({self._num_campane} camp.)"
            lines = [
                line0,
                f"Cmd: {self._BELL_CMD_NAMES[self._bell_cmd % 4]}",
                "INVIA per eseguire",
            ]
            buttons = ["BELL+", "CMD+", "INVIA", "BACK"]
            cursor = 0
            flags = 0
        elif self._screen_id == self.OLED_DIAG:
            title = "DIAGNOSTICA"
            lines = [
                "EEP:OK(sim) T1:OK",
                "Pulsanti: OK",
                f"E-Stop: {'SGANC' if self._sganciato else 'OK'}",
            ]
            buttons = ["SCAN", "MOTORI", "BOOT", "BACK"]
            cursor = -1
            flags = 0
        elif self._screen_id == self.OLED_MOTOR_TEST:
            title = "TEST MOTORI"
            if self._motor_test_phase == 5:
                lines = [
                    "Test completato!",
                    f"OK:{self._motor_test_passed}  Saltati:{self._motor_test_skipped}",
                    f"Totale: {self._num_campane} motori",
                ]
                buttons = ["---", "RETRY", "OK", "BACK"]
            else:
                st = self._bell_states[self._motor_test_bell] if self._motor_test_bell < len(self._bell_states) else "RIP"
                if self._sganciato:
                    l1, l2 = "Motori sganciati!", "Riaggancia o SKIP"
                elif st != "RIP":
                    l1, l2 = "Campana in moto", "Attendi o SKIP"
                elif self._motor_test_phase < 4:
                    l1, l2 = "Impulso +/-16 step", "Verifica movimento"
                else:
                    l1, l2 = f"Motore {self._motor_test_bell + 1} si muove?", "Conferma OK o SKIP"
                lines = [f"Motore {self._motor_test_bell + 1} / {self._num_campane}", l1, l2]
                buttons = ["SKIP", "RETRY", "OK", "BACK"]
            cursor = -1
            flags = 0
        elif self._screen_id == self.OLED_SYS:
            title = "SISTEMA & CONFIG"
            lines = [
                "FW: EBells26 v2.0",
                f"uStep:1/{self._microstepping} Camp:{self._num_campane}",
                self._sys_status_msg,
            ]
            buttons = ["SAVE", "RST_P", "BOOT", "BACK"]
            cursor = -1
            flags = 0
        else:
            title = "ARCHIVIO SD"
            if self._sd_playing:
                lines = ["Riproduzione:", f"> {self._sd_active_file}", "Premi STOP per ferm."]
                buttons = ["---", "---", "STOP", "BACK"]
                cursor = -1
            elif not self._sd_entries:
                lines = [f"Dir: {self._sd_dir}", "Nessun file .EBC", "Usa Gestione SD"]
                buttons = ["---", "RETRY", "---", "BACK"]
                cursor = -1
            else:
                idx = self._cursor % len(self._sd_entries)
                entry = self._sd_entries[idx]
                line0 = f"> [{entry['name']}]" if entry["is_dir"] else f"> {entry['name']}"
                lines = [line0, f"Dir: {self._sd_dir}", f"Elemento {idx + 1}/{len(self._sd_entries)}"]
                act = "OPEN" if entry["is_dir"] else "PLAY"
                buttons = ["UP", "DOWN", act, "BACK"]
                cursor = 0
            flags = 0

        self.canvas.set_state(title, lines, buttons, cursor=cursor, flags=flags)
        self._aggiorna_etichette_softkey(buttons)

    def imposta_tema(self, tema=None):
        if tema is None:
            tema = getattr(config, "TEMA_ATTUALE", "chiaro")
        t = str(tema).lower()
        if t in ("notte", "night", "scuro", "dark", "nero", "black"):
            bg = "#0f172a" if "notte" in t or "night" in t else "#171717"
            bd = "#334155"
            fg = "#e2e8f0"
            btn_bg = "#1e293b"
            btn_hv = "#334155"
        else:
            bg = "#f8fafc"
            bd = "#cbd5e1"
            fg = "#0f172a"
            btn_bg = "#e2e8f0"
            btn_hv = "#cbd5e1"

        font_lbl = max(6.5, round(8.5 * getattr(self, '_scala', 1.0), 1))
        font_btn = max(6.0, round(7.5 * getattr(self, '_scala', 1.0), 1))
        self.setStyleSheet(f"""
            QFrame#pannello_oled {{
                background-color: {bg};
                border: 1px solid {bd};
                border-radius: 6px;
            }}
            QFrame#pannello_oled QLabel {{
                color: {fg};
                font-size: {font_lbl}pt;
            }}
            QFrame#pannello_oled QPushButton {{
                background-color: {btn_bg};
                color: {fg};
                border: 1px solid {bd};
                border-radius: 4px;
                font-size: {font_btn}pt;
                font-weight: bold;
                padding: 2px 4px;
            }}
            QFrame#pannello_oled QPushButton:hover:enabled {{
                background-color: {btn_hv};
            }}
            QFrame#pannello_oled QPushButton:disabled {{
                opacity: 0.45;
            }}
        """)
