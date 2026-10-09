import math
from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush
from PyQt6.QtCore import Qt
from core import config

class WidgetCampana(QWidget):
    """Widget per il disegno dinamico del pendolo e della ruota motrice della campana."""
    def __init__(self, dim_min=100, dim_max=250):
        super().__init__()
        self.theta = 0.0
        self.theta_reale = 0.0
        self.setMinimumSize(dim_min, dim_min)
        self.setMaximumSize(dim_max, dim_max)

    def set_theta(self, theta_rad, theta_reale_rad):
        """Aggiorna gli angoli teorico e reale della campana e richiede il ridisegno."""
        self.theta = theta_rad
        self.theta_reale = theta_reale_rad
        self.update()

    def paintEvent(self, event):
        """Disegna la ruota motrice e le sagome della campana (ideale tratteggiata e reale piena)."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() // 2, self.height() // 2
        
        s = min(self.width() / 220.0, self.height() / 220.0)

        # Ruota motrice (ruota con theta_reale)
        painter.save()
        painter.translate(cx, cy)
        painter.scale(s, s)
        painter.rotate(math.degrees(self.theta_reale)) 
        painter.setPen(QPen(Qt.GlobalColor.darkGray, 2))
        painter.setBrush(QBrush(QColor(180, 180, 180)))
        painter.drawEllipse(-30, -30, 60, 60)
        for i in range(12):
            painter.save()
            painter.rotate((360 / 12) * i)
            painter.drawRect(-3, -35, 6, 6)
            painter.restore()
        painter.restore()

        # Campana ideale (Trasparente tratteggiata)
        painter.save()
        painter.translate(cx, cy)
        painter.scale(s, s)
        painter.rotate(math.degrees(self.theta))
        painter.setPen(QPen(QColor(150, 75, 0, 100), 2, Qt.PenStyle.DashLine))
        painter.drawLine(0, 0, 0, 90)
        painter.setBrush(QBrush(QColor(212, 143, 56, 80)))
        painter.drawChord(-25, 65, 50, 40, 0 * 16, 180 * 16)
        painter.restore()

        # Campana reale (Piena)
        painter.save()
        painter.translate(cx, cy)
        painter.scale(s, s)
        painter.rotate(math.degrees(self.theta_reale))
        col_asta = QColor("#f8fafc") if config.TEMA_ATTUALE == "scuro" else Qt.GlobalColor.black
        painter.setPen(QPen(col_asta, 3))
        painter.drawLine(0, 0, 0, 90)
        painter.setPen(QPen(QColor(150, 75, 0), 2))
        painter.setBrush(QBrush(QColor(212, 143, 56)))
        painter.drawChord(-25, 65, 50, 40, 0 * 16, 180 * 16)
        painter.restore()
