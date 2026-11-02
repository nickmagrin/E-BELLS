"""
EBells26 - Canvas Dinamico Campana
Disegno vettoriale realistico ad altissime prestazioni per pendolo e ruota motrice.
Tutti i percorsi (QPainterPath) e gradienti in bronzo lucido sono pre-calcolati una sola volta
all'inizializzazione per garantire rendering a 60+ FPS a carico CPU minimo.
"""

import math
from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QPainterPath,
    QLinearGradient
)
from PyQt6.QtCore import Qt, QTimer
from core import config


class WidgetCampana(QWidget):
    """Widget per il disegno dinamico del pendolo realistico in bronzo lucido e della ruota motrice."""
    def __init__(self, dim_min=100, dim_max=250):
        super().__init__()
        self.theta = 0.0
        self.theta_reale = 0.0
        self.setMinimumSize(dim_min, dim_min)
        self.setMaximumSize(dim_max, dim_max)

        self.impulso_attivo = False
        self.direzione_impulso = 1
        self.timer_impulso = QTimer(self)
        self.timer_impulso.setSingleShot(True)
        self.timer_impulso.timeout.connect(self._reset_impulso)

        # Pre-calcolo di tutte le geometrie vettoriali, gradienti e pennelli per prestazioni ottimali
        self._init_geometrie_e_stile()

    def _init_geometrie_e_stile(self):
        """Inizializza una tantum i vettori grafici e i gradienti metallici per azzerare l'overhead in paintEvent."""
        # 1. Sagoma realistica della campana (calotta, spalla bombata, cintola concava e bocca svasata)
        p = QPainterPath()
        p.moveTo(-8.0, 48.5)
        # Calotta superiore ad arco
        p.quadTo(0.0, 46.5, 8.0, 48.5)
        # Spalla bombata verso l'esterno
        p.cubicTo(11.0, 49.0, 16.0, 53.0, 16.0, 59.0)
        # Fusto / cintola sciancrata verso l'interno
        p.cubicTo(16.0, 65.0, 16.5, 71.0, 17.5, 76.0)
        # Svasatura del ginocchio e del labbro verso l'esterno
        p.cubicTo(18.5, 82.0, 21.5, 88.0, 27.0, 92.5)
        # Bordo sonoro ispessito / orlo inferiore destro
        p.cubicTo(27.8, 93.5, 27.8, 94.8, 26.5, 95.2)
        # Base inferiore della bocca (leggero arco tridimensionale)
        p.quadTo(0.0, 96.6, -26.5, 95.2)
        # Bordo sonoro ispessito / orlo inferiore sinistro
        p.cubicTo(-27.8, 94.8, -27.8, 93.5, -27.0, 92.5)
        # Risalita svasatura ginocchio sinistro
        p.cubicTo(-21.5, 88.0, -18.5, 82.0, -17.5, 76.0)
        # Risalita cintola sinistra
        p.cubicTo(-16.5, 71.0, -16.0, 65.0, -16.0, 59.0)
        # Risalita spalla sinistra
        p.cubicTo(-16.0, 53.0, -11.0, 49.0, -8.0, 48.5)
        p.closeSubpath()
        self.path_campana = p

        # 2. Ceppo e corona d'attacco superiore (tra l'asta e la calotta)
        p_cor = QPainterPath()
        p_cor.addRoundedRect(-7.0, 43.5, 14.0, 5.0, 1.5, 1.5)
        self.path_corona = p_cor

        # 3. Battacchio realistico (asta interna + sfera che sporge sotto il bordo sonoro)
        p_bat = QPainterPath()
        # Asta del battacchio
        p_bat.moveTo(0.0, 68.0)
        p_bat.lineTo(0.0, 95.0)
        # Sfera / pera del battacchio sporgente
        p_bat.addEllipse(-4.2, 94.0, 8.4, 8.4)
        self.path_battacchio = p_bat

        # 4. Modanature decorative in rilievo (fasce orizzontali ad arco su spalla e labbro)
        p_f1 = QPainterPath()
        p_f1.moveTo(-15.0, 57.5)
        p_f1.quadTo(0.0, 59.0, 15.0, 57.5)
        self.path_fascia_spalla = p_f1

        p_f2 = QPainterPath()
        p_f2.moveTo(-24.0, 88.5)
        p_f2.quadTo(0.0, 90.2, 24.0, 88.5)
        self.path_fascia_labbro = p_f2

        # 5. Gradienti di bronzo lucido con riflesso speculare dorato (coordinate locali x: -28 -> 28)
        grad_reale = QLinearGradient(-28.0, 0.0, 28.0, 0.0)
        grad_reale.setColorAt(0.00, QColor("#6c330c"))  # Ombra profonda bordo sinistro
        grad_reale.setColorAt(0.18, QColor("#9a4a0c"))  # Bronzo caldo
        grad_reale.setColorAt(0.38, QColor("#d97706"))  # Oro ambrato
        grad_reale.setColorAt(0.50, QColor("#fef08a"))  # Riflesso speculare dorato lucido
        grad_reale.setColorAt(0.65, QColor("#f59e0b"))  # Oro caldo
        grad_reale.setColorAt(0.85, QColor("#b45309"))  # Bronzo medio
        grad_reale.setColorAt(1.00, QColor("#542405"))  # Ombra profonda bordo destro
        self.brush_bronzo_reale = QBrush(grad_reale)

        # Gradiente ideale semitrasparente (per campana teorica tratteggiata)
        grad_ideale = QLinearGradient(-28.0, 0.0, 28.0, 0.0)
        grad_ideale.setColorAt(0.00, QColor(108, 51, 12, 60))
        grad_ideale.setColorAt(0.40, QColor(217, 119, 6, 85))
        grad_ideale.setColorAt(0.50, QColor(254, 240, 138, 120))
        grad_ideale.setColorAt(0.70, QColor(245, 158, 11, 85))
        grad_ideale.setColorAt(1.00, QColor(84, 36, 5, 60))
        self.brush_bronzo_ideale = QBrush(grad_ideale)

        # 6. Pennelli e penne pre-calcolati
        self.pen_bordo_campana = QPen(QColor("#542405"), 1.3)
        self.pen_bordo_ideale = QPen(QColor(154, 74, 12, 140), 1.3, Qt.PenStyle.DashLine)

        # Rilievi dorati per le scanalature
        self.pen_luce_fascia = QPen(QColor("#fef08a"), 1.0)
        self.pen_ombra_fascia = QPen(QColor(84, 36, 5, 180), 0.8)

        # Battacchio in ferro brunito
        self.pen_battacchio = QPen(QColor("#1e293b"), 2.2)
        self.brush_battacchio = QBrush(QColor("#334155"))
        self.pen_battacchio_ideale = QPen(QColor(51, 65, 85, 90), 2.0, Qt.PenStyle.DashLine)
        self.brush_battacchio_ideale = QBrush(QColor(51, 65, 85, 70))

        # Corona superiore
        self.brush_corona = QBrush(QColor("#451a03"))
        self.pen_corona = QPen(QColor("#78350f"), 1.0)

    def set_theta(self, theta_rad, theta_reale_rad):
        """Aggiorna gli angoli teorico e reale della campana e richiede il ridisegno."""
        self.theta = theta_rad
        self.theta_reale = theta_reale_rad
        self.update()

    def attiva_impulso_visivo(self, direzione=1):
        """Attiva un impulso visivo temporaneo del battacchio e del rintocco dorato sul bordo sonoro."""
        self.impulso_attivo = True
        self.direzione_impulso = 1 if direzione >= 0 else -1
        self.timer_impulso.start(140)
        self.update()

    def _reset_impulso(self):
        """Ripristina lo stato visivo standard al termine dell'impulso di tocco."""
        self.impulso_attivo = False
        self.update()

    def paintEvent(self, event):
        """Disegna la ruota motrice e le campane (ideale e reale in bronzo lucido)."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() // 2, self.height() // 2

        s = min(self.width() / 220.0, self.height() / 220.0)

        # 1. Ruota motrice dentata (ruota con theta_reale)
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

        # 2. Campana ideale (Trasparente tratteggiata)
        painter.save()
        painter.translate(cx, cy)
        painter.scale(s, s)
        painter.rotate(math.degrees(self.theta))

        # Asta teorica tratteggiata
        painter.setPen(QPen(QColor(154, 74, 12, 130), 2, Qt.PenStyle.DashLine))
        painter.drawLine(0, 0, 0, 44)

        # Battacchio ideale
        painter.setPen(self.pen_battacchio_ideale)
        painter.setBrush(self.brush_battacchio_ideale)
        painter.drawPath(self.path_battacchio)

        # Corpo campana ideale
        painter.setPen(self.pen_bordo_ideale)
        painter.setBrush(self.brush_bronzo_ideale)
        painter.drawPath(self.path_campana)
        painter.restore()

        # 3. Campana reale (Piena in bronzo lucido con riflessi e modanature)
        painter.save()
        painter.translate(cx, cy)
        painter.scale(s, s)
        painter.rotate(math.degrees(self.theta_reale))

        # Asta di sospensione metallica
        col_asta = QColor("#f8fafc") if config.TEMA_ATTUALE in ("scuro", "notte") else QColor("#0f172a")
        painter.setPen(QPen(col_asta, 3))
        painter.drawLine(0, 0, 0, 44)

        # Ceppo e corona d'attacco
        painter.setPen(self.pen_corona)
        painter.setBrush(self.brush_corona)
        painter.drawPath(self.path_corona)

        # Battacchio in ferro brunito con palla sporgente
        painter.setPen(self.pen_battacchio)
        painter.setBrush(self.brush_battacchio)
        painter.drawPath(self.path_battacchio)

        # Corpo campana in bronzo lucido sagomato
        painter.setPen(self.pen_bordo_campana)
        painter.setBrush(self.brush_bronzo_reale)
        painter.drawPath(self.path_campana)

        # Modanature decorative in rilievo dorato
        # Fascia sulla spalla (linea di luce + ombra sottostante)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(self.pen_luce_fascia)
        painter.drawPath(self.path_fascia_spalla)
        painter.setPen(self.pen_ombra_fascia)
        painter.drawPath(self.path_fascia_labbro)

        # Perno di rotazione centrale
        painter.setPen(QPen(col_asta, 1))
        painter.setBrush(QBrush(QColor("#cbd5e1")))
        painter.drawEllipse(-3, -3, 6, 6)

        # 4. Impulso visivo del tocco sonoro (lampo dorato sul labbro e contatto battacchio)
        if getattr(self, 'impulso_attivo', False):
            painter.setPen(QPen(QColor(245, 158, 11, 230), 2.2))
            painter.setBrush(QBrush(QColor(254, 240, 138, 190)))
            x_rim = 26.5 if self.direzione_impulso > 0 else -26.5
            painter.drawEllipse(int(x_rim - 6), 90, 12, 12)
            painter.setPen(QPen(QColor(255, 255, 255, 240), 1.5))
            painter.setBrush(QBrush(QColor(255, 255, 255, 220)))
            painter.drawEllipse(int(x_rim - 3), 93, 6, 6)

        painter.restore()
