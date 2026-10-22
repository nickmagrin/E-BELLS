from PyQt6.QtWidgets import QWidget, QToolTip, QSizePolicy
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont
from PyQt6.QtCore import Qt, QRectF, QPointF, QSize
from core.codegen import formatta_pin_standard

class SchedaArduinoMegaWidget(QWidget):
    """Rappresentazione grafica e interattiva della scheda Arduino Mega 2560."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(450, 450)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.mappa_pin_occupati = {}
        self.pin_hover = None
        self._inizializza_layout_pin()

    def sizeHint(self):
        return QSize(570, 570)

    def _inizializza_layout_pin(self):
        self.pin_defs = []

        # 1. Header Superiore Digitale (18 pin, cy = 36) - SCL..D10 allargati a 25px, D7..D0 spostati a destra
        top_pins = [
            ("SCL", 86), ("SDA", 111), ("AREF", 136), ("GND", 161),
            ("D13", 186), ("D12", 211), ("D11", 236), ("D10", 261),
            ("D9", 283), ("D8", 304),
            ("D7", 328), ("D6", 348), ("D5", 368), ("D4", 388),
            ("D3", 408), ("D2", 428), ("D1", 448), ("D0", 468)
        ]
        for name, cx in top_pins:
            self.pin_defs.append({
                "name": name, "cx": cx, "cy": 36, "r": 5.0,
                "label": name, "lx": cx, "ly": 20, "align": "center"
            })

        # 2. Header Superiore Comunicazione (D14..D21, cy = 78) - Allargato con passo 22px
        comm_pins = [
            ("D14", 260), ("D15", 282), ("D16", 304), ("D17", 326),
            ("D18", 348), ("D19", 370), ("D20", 392), ("D21", 414)
        ]
        for name, cx in comm_pins:
            self.pin_defs.append({
                "name": name, "cx": cx, "cy": 78, "r": 5.0,
                "label": name, "lx": cx, "ly": 98, "align": "center"
            })

        # 3. Header Inferiore Power (7 pin, cy = 520) - Spostati a sinistra con passo 26px
        power_pins = [
            ("IOREF", 70), ("RESET", 96), ("3.3V", 122), ("5V", 148),
            ("GND", 174), ("GND", 200), ("VIN", 226)
        ]
        for name, cx in power_pins:
            self.pin_defs.append({
                "name": name, "cx": cx, "cy": 520, "r": 5.0,
                "label": name, "lx": cx, "ly": 502, "align": "center"
            })

        # 4. Header Inferiore Analogico (A0..A15, cy = 520) - A8..A15 allargati con passo 19px
        analog_pins = [
            ("A0", 265), ("A1", 279), ("A2", 293), ("A3", 307),
            ("A4", 321), ("A5", 335), ("A6", 349), ("A7", 363),
            ("A8", 381), ("A9", 400), ("A10", 419), ("A11", 438),
            ("A12", 457), ("A13", 476), ("A14", 495), ("A15", 514)
        ]
        for name, cx in analog_pins:
            self.pin_defs.append({
                "name": name, "cx": cx, "cy": 520, "r": 5.0,
                "label": name, "lx": cx, "ly": 502, "align": "center"
            })

        # 5. Header Destro a Doppia Fila (D22..D53 + 5V + GND, 18 righe, cy = 116..465)
        dual_rows = [
            ("5V", "5V"),
            ("D23", "D22"), ("D25", "D24"), ("D27", "D26"), ("D29", "D28"),
            ("D31", "D30"), ("D33", "D32"), ("D35", "D34"), ("D37", "D36"),
            ("D39", "D38"), ("D41", "D40"), ("D43", "D42"), ("D45", "D44"),
            ("D47", "D46"), ("D49", "D48"), ("D51", "D50"), ("D53", "D52"),
            ("GND", "GND")
        ]
        for idx_r, (inner_name, outer_name) in enumerate(dual_rows):
            cy = 116 + (idx_r * 20.5)
            self.pin_defs.append({
                "name": inner_name, "cx": 465, "cy": cy, "r": 5.0,
                "label": inner_name, "lx": 450, "ly": cy + 3.5, "align": "right"
            })
            self.pin_defs.append({
                "name": outer_name, "cx": 485, "cy": cy, "r": 5.0,
                "label": outer_name, "lx": 497, "ly": cy + 3.5, "align": "left"
            })

    def imposta_pin_occupati(self, mappa):
        """Aggiorna il dizionario dei pin occupati e ridisegna la scheda."""
        self.mappa_pin_occupati = {formatta_pin_standard(k): v for k, v in mappa.items()}
        self.update()

    def ottieni_usi_pin(self, nome_pin):
        norm = formatta_pin_standard(nome_pin)
        return self.mappa_pin_occupati.get(norm, [])

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        w = self.width()
        h = self.height()
        scale = min(w / 570.0, h / 570.0)
        if scale <= 0:
            return
        offset_x = (w - 570.0 * scale) / 2.0
        offset_y = (h - 570.0 * scale) / 2.0

        painter.save()
        painter.translate(offset_x, offset_y)
        painter.scale(scale, scale)

        # 1. Sfondo PCB Arduino Mega (Teal scuro #005C5F)
        pcb_rect = QRectF(15, 12, 540, 542)
        painter.setPen(QPen(QColor("#00878F"), 2.5))
        painter.setBrush(QBrush(QColor("#005C5F")))
        painter.drawRoundedRect(pcb_rect, 14, 14)

        # 2. Fori di montaggio dorati negli angoli
        for hx, hy in [(35, 32), (35, 534), (535, 32), (535, 534)]:
            painter.setPen(QPen(QColor("#d97706"), 2))
            painter.setBrush(QBrush(QColor("#0f172a")))
            painter.drawEllipse(QPointF(hx, hy), 7, 7)

        # 3. Porte hardware decorative (USB, Jack di alimentazione)
        painter.setPen(QPen(QColor("#94a3b8"), 1.5))
        painter.setBrush(QBrush(QColor("#cbd5e1")))
        painter.drawRoundedRect(QRectF(10, 70, 42, 38), 3, 3)
        painter.setPen(QPen(QColor("#475569"), 1))
        painter.setFont(QFont("Arial", 7, QFont.Weight.Bold))
        painter.drawText(QRectF(10, 70, 42, 38), Qt.AlignmentFlag.AlignCenter, "USB")

        painter.setPen(QPen(QColor("#0f172a"), 2))
        painter.setBrush(QBrush(QColor("#1e293b")))
        painter.drawRoundedRect(QRectF(10, 395, 52, 46), 4, 4)
        painter.setBrush(QBrush(QColor("#0f172a")))
        painter.drawEllipse(QPointF(36, 418), 8, 8)

        mcu_rect = QRectF(215, 230, 80, 80)
        painter.setPen(QPen(QColor("#334155"), 2))
        painter.setBrush(QBrush(QColor("#1e293b")))
        painter.drawRoundedRect(mcu_rect, 4, 4)
        painter.setPen(QPen(QColor("#94a3b8"), 1))
        painter.setFont(QFont("Consolas", 7, QFont.Weight.Bold))
        painter.drawText(mcu_rect, Qt.AlignmentFlag.AlignCenter, "ATmega\n2560")

        painter.setPen(QPen(QColor("#ca8a04"), 1.5))
        painter.setBrush(QBrush(QColor("#eab308")))
        painter.drawRoundedRect(QRectF(54, 24, 20, 20), 4, 4)

        # 4. Serigrafie bianche sul circuito stampato
        painter.setPen(QColor("#ffffff"))
        painter.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        painter.drawText(QRectF(170, 320, 170, 22), Qt.AlignmentFlag.AlignCenter, "ARDUINO")
        painter.setFont(QFont("Arial", 8, QFont.Weight.Bold))
        painter.drawText(QRectF(170, 338, 170, 18), Qt.AlignmentFlag.AlignCenter, "MEGA 2560")

        painter.setPen(QColor("#99f6e4"))
        painter.setFont(QFont("Arial", 7, QFont.Weight.Bold))
        painter.drawText(QRectF(78, 50, 172, 14), Qt.AlignmentFlag.AlignCenter, "DIGITAL (PWM ~)")
        painter.drawText(QRectF(252, 52, 170, 12), Qt.AlignmentFlag.AlignCenter, "COMMUNICATION")
        painter.drawText(QRectF(62, 478, 172, 12), Qt.AlignmentFlag.AlignCenter, "POWER")
        painter.drawText(QRectF(257, 478, 265, 12), Qt.AlignmentFlag.AlignCenter, "ANALOG IN")

        # 5. Riquadri scuri delle strisce connettori (Header Sockets)
        painter.setPen(QPen(QColor("#000000"), 1))
        painter.setBrush(QBrush(QColor("#111827")))
        painter.drawRoundedRect(QRectF(78, 26, 398, 20), 2, 2)
        painter.drawRoundedRect(QRectF(252, 68, 170, 20), 2, 2)
        painter.drawRoundedRect(QRectF(62, 510, 172, 20), 2, 2)
        painter.drawRoundedRect(QRectF(257, 510, 265, 20), 2, 2)
        painter.drawRoundedRect(QRectF(457, 106, 38, 370), 2, 2)

        # 6. Disegno dei singoli pin con colorazione di stato
        for p in self.pin_defs:
            name = p["name"]
            usi = self.ottieni_usi_pin(name)
            n_usi = len(usi)
            cx, cy, r = p["cx"], p["cy"], p["r"]

            if n_usi >= 2:
                col_bordo = QColor("#b91c1c")
                col_riemp = QColor("#ef4444")
                col_testo = QColor("#ef4444")
                spessore = 2.5
                font_weight = QFont.Weight.Bold
            elif n_usi == 1:
                col_bordo = QColor("#1d4ed8")
                col_riemp = QColor("#2563eb")
                col_testo = QColor("#93c5fd")
                spessore = 2.0
                font_weight = QFont.Weight.Bold
            else:
                col_bordo = QColor("#475569")
                col_riemp = QColor("#0f172a")
                col_testo = QColor("#cbd5e1")
                spessore = 1.0
                font_weight = QFont.Weight.Normal

            is_hover = (self.pin_hover and self.pin_hover["name"] == name and self.pin_hover["cx"] == cx and self.pin_hover["cy"] == cy)
            if is_hover:
                painter.setPen(QPen(QColor("#ffffff"), 2.5))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(cx, cy), r + 3.0, r + 3.0)

            painter.setPen(QPen(col_bordo, spessore))
            painter.setBrush(QBrush(col_riemp))
            painter.drawEllipse(QPointF(cx, cy), r, r)

            dot_color = QColor("#fef2f2") if n_usi >= 2 else (QColor("#dbeafe") if n_usi == 1 else QColor("#334155"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(dot_color))
            painter.drawEllipse(QPointF(cx, cy), 1.8, 1.8)

            painter.setPen(col_testo)
            painter.setFont(QFont("Arial", 6, font_weight))
            lx, ly = p["lx"], p["ly"]
            if p["align"] == "center":
                painter.drawText(QRectF(lx - 16, ly - 6, 32, 12), Qt.AlignmentFlag.AlignCenter, p["label"])
            elif p["align"] == "right":
                painter.drawText(QRectF(lx - 28, ly - 6, 26, 12), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, p["label"])
            elif p["align"] == "left":
                painter.drawText(QRectF(lx + 2, ly - 6, 26, 12), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, p["label"])

        painter.restore()

    def mouseMoveEvent(self, event):
        pos = event.position() if hasattr(event, "position") else event.pos()
        w = self.width()
        h = self.height()
        scale = min(w / 570.0, h / 570.0)
        if scale <= 0:
            return
        offset_x = (w - 570.0 * scale) / 2.0
        offset_y = (h - 570.0 * scale) / 2.0

        vx = (pos.x() - offset_x) / scale
        vy = (pos.y() - offset_y) / scale

        hovered = None
        for p in self.pin_defs:
            dist_sq = (vx - p["cx"])**2 + (vy - p["cy"])**2
            if dist_sq <= (p["r"] + 4.5)**2:
                hovered = p
                break

        if hovered != self.pin_hover:
            self.pin_hover = hovered
            self.update()

        if hovered:
            name = hovered["name"]
            usi = self.ottieni_usi_pin(name)
            if len(usi) >= 2:
                elenco = "\n".join([f"  • {u}" for u in usi])
                txt = f"⚠️ CONFLITTO SUL PIN {name}!\nDue o più funzioni usano questo pin:\n{elenco}"
            elif len(usi) == 1:
                txt = f"📍 Pin {name} (Occupato)\n  • {usi[0]}"
            else:
                txt = f"⚪ Pin {name} (Libero / Disponibile)"

            if hasattr(event, "globalPosition"):
                pos_tt = event.globalPosition().toPoint()
            elif hasattr(event, "globalPos"):
                pos_tt = event.globalPos()
            else:
                pos_tt = self.mapToGlobal(event.pos())
            QToolTip.showText(pos_tt, txt, self)
        else:
            QToolTip.hideText()

    def leaveEvent(self, event):
        self.pin_hover = None
        self.update()
        QToolTip.hideText()
        super().leaveEvent(event)
