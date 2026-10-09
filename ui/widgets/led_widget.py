from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush

class LedWidget(QWidget):
    """Widget circolare per la visualizzazione grafica di un indicatore LED di stato."""
    def __init__(self, color_name, diametro=16):
        super().__init__()
        self.color_name = color_name
        self.is_on = False
        self.diametro = diametro
        self.setFixedSize(diametro, diametro)

    def set_color(self, color_name):
        self.color_name = color_name
        self.update()

    def set_diametro(self, diametro):
        """Aggiorna il diametro del LED graficamente."""
        self.diametro = diametro
        self.setFixedSize(diametro, diametro)
        self.update()

    def set_state(self, state: bool):
        """Imposta lo stato acceso/spento del LED."""
        if self.is_on != state:
            self.is_on = state
            self.update()

    def paintEvent(self, event):
        """Disegna graficamente il LED con effetto luminoso se acceso o scuro se spento."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        base_color = QColor(self.color_name)
        if self.is_on:
            brush_color = base_color
            pen_color = base_color.lighter(130)
        else:
            brush_color = QColor(60, 60, 60)
            pen_color = QColor(90, 90, 90)

        painter.setPen(QPen(pen_color, 1 if self.diametro < 14 else 2))
        painter.setBrush(QBrush(brush_color))
        d = max(4, self.diametro - 3)
        painter.drawEllipse(1, 1, d, d)
