"""
EBells26 - Widget Display OLED 0.96" (128x64) e 4 Softkey Contestuali
Riproduce graficamente lo schermo OLED fisico e i 4 pulsanti di comando:
- In modalita' online: mostra lo stato ricevuto da Arduino via MSG_OLED e invia OLEDBTN:<0..3>.
- In modalita' offline/simulata: esegue localmente la stessa macchina a stati dei menu.
"""

from PyQt6.QtCore import Qt, QRectF, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont
from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QWidget, QSizePolicy
)

from core import config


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

    OLED_HOME = 0
    OLED_BELLS = 1
    OLED_DIAG = 2
    OLED_SD = 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setObjectName("pannello_oled")

        self._online_mode = False
        self._screen_id = self.OLED_HOME
        self._cursor = 0
        self._sganciato = False
        self._num_campane = len(getattr(config, "CAMPANE_CONFIG", [])) or 6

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
        if not self._online_mode:
            self._render_offline()

    def imposta_sgancio(self, sganciato):
        self._sganciato = bool(sganciato)
        if not self._online_mode:
            self._render_offline()

    def aggiorna_da_seriale(self, data):
        """Aggiorna il display virtuale dai pacchetti MSG_OLED ricevuti da Arduino."""
        if not isinstance(data, dict):
            return
        title = data.get("title", "")
        lines = data.get("lines", ["", "", ""])
        buttons = data.get("buttons", ["", "", "", ""])
        cursor = data.get("cursor", -1)
        flags = data.get("flags", 0)
        self.canvas.set_state(title, lines, buttons, cursor=cursor, flags=flags)
        self._aggiorna_etichette_softkey(buttons)

    def _aggiorna_etichette_softkey(self, buttons):
        for i, btn in enumerate(self.softkeys):
            lbl = buttons[i] if i < len(buttons) else ""
            attivo = bool(lbl and lbl != "---")
            btn.setText(lbl if lbl else "---")
            btn.setEnabled(attivo)

    def _on_softkey_clicked(self, idx):
        self.softkey_pressed.emit(idx)
        if self._online_mode:
            return

        # Simulazione offline identica alla macchina a stati del firmware
        if self._sganciato:
            return

        if self._screen_id == self.OLED_HOME:
            if idx == 0:
                self._screen_id = self.OLED_BELLS
                self._cursor = 0
            elif idx == 1:
                self._screen_id = self.OLED_DIAG
                self._cursor = 0
            elif idx == 2:
                self._screen_id = self.OLED_SD
                self._cursor = 0
        elif self._screen_id == self.OLED_BELLS:
            if idx == 0:
                self._cursor = (self._cursor - 1) % self._num_campane
            elif idx == 1:
                self._cursor = (self._cursor + 1) % self._num_campane
            elif idx == 2:
                self.offline_bell_command.emit(self._cursor % self._num_campane, "P1")
            elif idx == 3:
                self._screen_id = self.OLED_HOME
                self._cursor = 0
        else:
            if idx in (0, 3):
                self._screen_id = self.OLED_HOME
                self._cursor = 0

        self._render_offline()

    def _render_offline(self):
        if self._sganciato:
            title = "EMERGENZA"
            lines = ["Motori sganciati", "Premi switch A4", "per riaggancio"]
            buttons = ["---", "---", "---", "MENU"]
            cursor = -1
            flags = 1
        elif self._screen_id == self.OLED_HOME:
            title = f"EBells26 [{self._num_campane}]"
            lines = ["Campane attive", "Simulazione offline", "Stato: OK"]
            buttons = ["BELL", "DIAG", "SD", "INFO"]
            cursor = -1
            flags = 0
        elif self._screen_id == self.OLED_BELLS:
            c_idx = (self._cursor % self._num_campane) + 1
            title = "CONTROLLO CAMP."
            lines = [f"> Campana {c_idx}", "Premi P1: Distesa", "UP/DOWN: Seleziona"]
            buttons = ["UP", "DOWN", "P1", "BACK"]
            cursor = 0
            flags = 0
        elif self._screen_id == self.OLED_DIAG:
            title = "DIAGNOSTICA"
            lines = ["EEPROM: OK (sim)", "Pulsanti: OK", "Motori: PRONTI"]
            buttons = ["SKIP", "RESTART", "OK", "BACK"]
            cursor = -1
            flags = 0
        else:
            title = "ARCHIVIO SD"
            lines = ["SPI: D50-D53", "Modalita' offline", "Fase 5 in arrivo"]
            buttons = ["UP", "DOWN", "PLAY", "BACK"]
            cursor = -1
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
