import sys
import math
import serial
import pygame
import serial.tools.list_ports
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QPushButton, 
                             QVBoxLayout, QHBoxLayout, QLabel, QFrame, QScrollArea)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush

pygame.mixer.init()
try:
    suono_battacchio = pygame.mixer.Sound("bell_sound.mp3")
except Exception:
    suono_battacchio = None

# ----------------------------------------------------------------------
# WIDGET GRAFICO DEL SINGOLO LED DI STATO
# ----------------------------------------------------------------------
class LedWidget(QWidget):
    def __init__(self, color_name):
        super().__init__()
        self.color_name = color_name
        self.is_on = False
        self.setFixedSize(18, 18)

    def set_state(self, state: bool):
        if self.is_on != state:
            self.is_on = state
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        base_color = QColor(self.color_name)
        if self.is_on:
            brush_color = base_color
            pen_color = base_color.lighter(130)
        else:
            brush_color = QColor(60, 60, 60) # Spento
            pen_color = QColor(90, 90, 90)

        painter.setPen(QPen(pen_color, 2))
        painter.setBrush(QBrush(brush_color))
        painter.drawEllipse(1, 1, 15, 15)

# ----------------------------------------------------------------------
# THREAD PER LA LETTURA SERIALE MULTI-CAMPANA
# ----------------------------------------------------------------------
class SerialThread(QThread):
    data_received = pyqtSignal(dict, int)  # {ic: {'theta':..., 'ampiezza':..., 'stato':...}}, sganciato
    tocco_received = pyqtSignal(int)      # id_campana
    num_campanes_received = pyqtSignal(int)  # numero di campane

    def __init__(self, port, baudrate=115200):
        super().__init__()
        try:
            self.ser = serial.Serial(port, baudrate, timeout=0.1)
        except Exception as e:
            print(f"Errore apertura porta {port}: {e}")
            self.ser = None

    def run(self):
        if not self.ser:
            return
        while True:
            if self.ser.in_waiting > 0:
                try:
                    line = self.ser.readline().decode('utf-8').strip()
                    
                    if line.startswith("NUM_CAMPANES:"):
                        num_campanes = int(line.split(":")[1])
                        self.num_campanes_received.emit(num_campanes)
                    
                    elif line.startswith("TOCCO:"):
                        id_campana = int(line.split(":")[1])
                        self.tocco_received.emit(id_campana)

                    elif line.startswith("DATA:"):
                        main_parts = line.replace("DATA:", "").split("|SGANCIATO:")
                        campane_data = main_parts[0].split(";")
                        sganciato = int(main_parts[1]) if len(main_parts) > 1 else 0

                        stati_dict = {}
                        for c_str in campane_data:
                            vals = c_str.split(",")
                            if len(vals) == 5:
                                ic = int(vals[0])
                                stati_dict[ic] = {
                                    'theta': float(vals[1]),
                                    'theta_reale': float(vals[2]),    # Angolo Reale (Passi)
                                    'ampiezza': float(vals[3]),
                                    'stato': int(vals[4])
                                }
                        self.data_received.emit(stati_dict, sganciato)
                except Exception:
                    pass

    def send_cmd(self, ig, cmd):
        if self.ser and self.ser.is_open:
            self.ser.write(f"CMD:{ig},{cmd}\n".encode('utf-8'))

# ----------------------------------------------------------------------
# WIDGET GRAFICO DELLA CAMPANA
# ----------------------------------------------------------------------
class WidgetCampana(QWidget):
    def __init__(self, scala_dim=1.0):
        super().__init__()
        self.theta = 0.0
        self.theta_reale = 0.0 # Modello Reale (Pieno)
        self.setMinimumSize(int(220 * scala_dim), int(220 * scala_dim))

    def set_theta(self, theta_rad, theta_reale_rad):
        self.theta = theta_rad
        self.theta_reale = theta_reale_rad
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        cx, cy = self.width() // 2, self.height() // 2
        
        # 1. RUOTA DENTATA (Solidale all'asse reale)
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(math.degrees(self.theta_reale)) 
        
        painter.setPen(QPen(Qt.GlobalColor.darkGray, 2))
        painter.setBrush(QBrush(QColor(180, 180, 180)))
        
        r_est = 30
        painter.drawEllipse(-r_est, -r_est, r_est * 2, r_est * 2)
        
        num_denti = 12
        for i in range(num_denti):
            angle = (360 / num_denti) * i
            painter.save()
            painter.rotate(angle)
            painter.drawRect(-3, -r_est - 5, 6, 6)
            painter.restore()
        painter.restore()

        # 2. CAMPANA IDEALE (L'ombra/fantasma del modello matematico)
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(math.degrees(self.theta))
        
        # Colori semi-trasparenti
        pen_fantasma = QPen(QColor(150, 75, 0, 100), 2, Qt.PenStyle.DashLine)
        brush_fantasma = QBrush(QColor(212, 143, 56, 80))
        
        painter.setPen(pen_fantasma)
        painter.drawLine(0, 0, 0, 90)
        painter.setBrush(brush_fantasma)
        painter.drawChord(-25, 65, 50, 40, 0 * 16, 180 * 16)
        painter.restore()

        # 3. CAMPANA REALE (Posizione effettiva del motore)
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(math.degrees(self.theta_reale))
        
        painter.setPen(QPen(Qt.GlobalColor.black, 3))
        painter.drawLine(0, 0, 0, 90)
        
        painter.setPen(QPen(QColor(150, 75, 0), 2))
        painter.setBrush(QBrush(QColor(212, 143, 56)))
        painter.drawChord(-25, 65, 50, 40, 0 * 16, 180 * 16)
        painter.restore()

# ----------------------------------------------------------------------
# PANNELLO MODULARE PER SINGOLA CAMPANA
# ----------------------------------------------------------------------
class PannelloCampanaWidget(QFrame):
    def __init__(self, id_gruppo, send_cmd_callback):
        super().__init__()
        self.id_gruppo = id_gruppo
        self.send_cmd_callback = send_cmd_callback

        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet("QFrame { border: 2px solid #a0a0a0; border-radius: 8px; background: #f8f9fa; }")

        layout = QVBoxLayout()

        # Titolo Campana
        lbl_titolo = QLabel(f"<b>CAMPANA {id_gruppo + 1}</b>")
        lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_titolo.setStyleSheet("font-size: 16px; border: none;")
        layout.addWidget(lbl_titolo)

        # SEZIONE CENTRALE: LED Sinistra + Grafica Campana
        center_layout = QHBoxLayout()
        center_layout.setContentsMargins(4, 0, 0, 0)  # Ridotta distanza dal bordo sinistro
        center_layout.setSpacing(0)

        # Colonna LED sulla Sinistra
        led_layout = QVBoxLayout()
        led_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        led_layout.setContentsMargins(0, 0, 0, 0)
        led_layout.setSpacing(12)
        
        self.led_salita   = LedWidget("orange")
        self.led_concerto = LedWidget("lightblue")
        self.led_calata   = LedWidget("red")
        self.led_distesa  = LedWidget("green")

        led_layout.addWidget(self.led_salita)
        led_layout.addWidget(self.led_concerto)
        led_layout.addWidget(self.led_calata)
        led_layout.addWidget(self.led_distesa)

        # Aggiunta LED e Campana al layout orizzontale
        center_layout.addLayout(led_layout)

        self.widget_grafico = WidgetCampana()
        center_layout.addWidget(self.widget_grafico, stretch=1)

        layout.addLayout(center_layout)

        # Etichetta Stato / Angolo
        self.lbl_info = QLabel("Angolo: 0.0°\nStato: RIPOSO")
        self.lbl_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_info.setStyleSheet("border: none; font-size: 12px;")
        layout.addWidget(self.lbl_info)

        # Pulsantiera P1-P4
        btn_layout = QVBoxLayout()
        self.btn_salita   = QPushButton("P1 - SALITA")
        self.btn_concerto = QPushButton("P2 - CONCERTO")
        self.btn_calata   = QPushButton("P3 - CALATA")
        self.btn_distesa  = QPushButton("P4 - DISTESA")

        self.btn_salita.setStyleSheet("background-color: orange; font-weight: bold; padding: 6px;")
        self.btn_concerto.setStyleSheet("background-color: lightblue; font-weight: bold; padding: 6px;")
        self.btn_calata.setStyleSheet("background-color: red; color: white; font-weight: bold; padding: 6px;")
        self.btn_distesa.setStyleSheet("background-color: green; color: white; font-weight: bold; padding: 6px;")

        self.btn_salita.clicked.connect(lambda: self.send_cmd_callback(self.id_gruppo, "P1"))
        self.btn_concerto.clicked.connect(lambda: self.send_cmd_callback(self.id_gruppo, "P2"))
        self.btn_calata.clicked.connect(lambda: self.send_cmd_callback(self.id_gruppo, "P3"))
        self.btn_distesa.clicked.connect(lambda: self.send_cmd_callback(self.id_gruppo, "P4"))

        btn_layout.addWidget(self.btn_salita)
        btn_layout.addWidget(self.btn_concerto)
        btn_layout.addWidget(self.btn_calata)
        btn_layout.addWidget(self.btn_distesa)

        layout.addLayout(btn_layout)
        self.setLayout(layout)

    def aggiorna_dati(self, theta, theta_reale, ampiezza, stato):
        self.widget_grafico.set_theta(theta, theta_reale)
        
        stati_nomi = ["RIPOSO", "SALITA", "BICCHIERE", "CONCERTO", "CALATA", "DISTESA_SALITA", "DISTESA_DISCESA", "DISTESA_REGIME"]
        nome_stato = stati_nomi[stato] if stato < len(stati_nomi) else "SCONOSCIUTO"
        
        # Mostriamo entrambi gli angoli nell'etichetta
        deg_ideale = math.degrees(theta)
        deg_reale = math.degrees(theta_reale)
        self.lbl_info.setText(f"Id: {deg_ideale:.1f}° | Re: {deg_reale:.1f}°\nStato: {nome_stato}")

        self.led_salita.set_state(stato == 1)
        self.led_concerto.set_state(stato == 3)
        self.led_calata.set_state(stato == 4)
        self.led_distesa.set_state(stato in [5, 6, 7])

# ----------------------------------------------------------------------
# FINESTRA PRINCIPALE
# ----------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.num_campane = 1  # Default a 1, verrà aggiornato dinamicamente
        self.setWindowTitle("EBells26 - Quadro di Comando Campanile")

        port = self.trova_arduino_port()
        self.serial_thread = SerialThread(port)
        self.serial_thread.data_received.connect(self.aggiorna_stato_generale)
        self.serial_thread.tocco_received.connect(self.suona_battacchio)
        self.serial_thread.num_campanes_received.connect(self.crea_campane_dinamicamente)
        self.serial_thread.start()

        # Layout iniziale (verrà aggiornato quando riceve NUM_CAMPANES)
        self.campane_layout = QHBoxLayout()
        self.campane_container = QWidget()
        self.campane_container.setLayout(self.campane_layout)
        
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.campane_container)
        self.scroll.setWidgetResizable(True)
        self.setCentralWidget(self.scroll)

        self.campane_widgets = {}
        self.resize(750, 550)

    def crea_campane_dinamicamente(self, num_campane):
        """Crea i widget delle campane in base al numero ricevuto dall'Arduino"""
        self.num_campane = num_campane
        
        # Pulisci il layout precedente
        while self.campane_layout.count():
            self.campane_layout.takeAt(0).widget().deleteLater()
        self.campane_widgets.clear()

        # Crea i nuovi widget
        for i in range(self.num_campane):
            pw = PannelloCampanaWidget(i, self.serial_thread.send_cmd)
            self.campane_widgets[i] = pw
            self.campane_layout.addWidget(pw)

        # Aggiorna la dimensione della finestra
        self.resize(min(1400, 320 * self.num_campane + 40), 550)
        print(f"GUI aggiornata: {self.num_campane} campane create")

    def trova_arduino_port(self):
        ports = list(serial.tools.list_ports.comports())
        for p in ports:
            desc = p.description.upper()
            if "ARDUINO" in desc or "CH340" in desc or "USB" in desc or "SERIAL" in desc:
                return p.device
        return ports[0].device if ports else "COM3"

    def suona_battacchio(self, id_campana):
        if suono_battacchio:
            suono_battacchio.play()

    def aggiorna_stato_generale(self, stati_dict, sganciato):
        for ic, dati in stati_dict.items():
            if ic in self.campane_widgets:
                # Ora passiamo anche il theta_reale al pannello
                self.campane_widgets[ic].aggiorna_dati(
                    dati['theta'], 
                    dati['theta_reale'], 
                    dati['ampiezza'], 
                    dati['stato']
                )
if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    window = MainWindow()  # Numero di campane determinato dinamicamente dall'Arduino
    window.show()
    sys.exit(app.exec())
    sys.exit(app.exec())