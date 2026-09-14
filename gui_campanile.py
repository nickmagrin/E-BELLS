import sys
import math
import time
import serial
import serial.tools.list_ports
import pygame
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QPushButton, 
                             QVBoxLayout, QHBoxLayout, QLabel, QFrame, QScrollArea)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush

pygame.mixer.init()
try:
    suono_battacchio = pygame.mixer.Sound("bell_sound.mp3")
except Exception:
    suono_battacchio = None

PI = math.pi

# --- COSTANTI DI STATO (Come in C++) ---
RIPOSO, SALITA, BICCHIERE, CONCERTO, CALATA, DISTESA_SALITA, DISTESA_DISCESA, DISTESA_REGIME = range(8)
SPINTA, SMORZAMENTO, REGIME = range(3)
SOGLIA_PICCO     = 0.97
SOGLIA_ZERO      = 0.08
KP_POSIZIONE_SIM = 30.0   # Guadagno correzione posizione [1/s] — identico a motore_stepper.cpp

# --- CONFIGURAZIONE FISICA DELLE CAMPANE (Gemello Digitale) ---

CAMPANE_CONFIG = [
    {
        "omega0": 1.5 * PI / 1.40, # prima era 2
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 70.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 20.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.01, # prima era 0.015
        "kSmorzamentoForzato": 0.400,
        # --- MODIFICA QUI: Inserisci i dati meccanici base ---
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 4.0,      # 4:1 come in campane.h (era 2.0 — bug)
        "intervalloMinStepUs": 500     # valore raw; divisione per microstepping in CampanaSimulata
    },
    {
        "omega0": 2.0 * PI / 2.00,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 70.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 7.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.015,
        "kSmorzamentoForzato": 0.080,
        # --- MODIFICA QUI: Inserisci i dati meccanici base ---
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 2.0,
        "intervalloMinStepUs": 500     # valore raw; divisione per microstepping in CampanaSimulata
    }
]

# ----------------------------------------------------------------------
# SIMULATORE FISICO (Attivo solo offline)
# ----------------------------------------------------------------------
def omega_da_ampiezza(omega0, ampiezza):
    a = 1.0
    g = math.cos(ampiezza * 0.5)
    for _ in range(5):
        a_new = (a + g) * 0.5
        g = math.sqrt(a * g) if a * g > 0 else 0
        a = a_new
    return omega0 * a

def tratto_percorso(theta1, theta2, limite):
    if theta1 < -limite and theta2 < -limite: return 0.0
    if theta1 > limite and theta2 > limite: return 0.0
    a = max(min(theta1, limite), -limite)
    b = max(min(theta2, limite), -limite)
    return abs(b - a)

class CampanaSimulata:
    def __init__(self, id_campana):
        self.cfg = CAMPANE_CONFIG[id_campana]
        
        # --- NUOVO: Imposta il microstepping iniziale e calcola la costante ---
        self.microstepping = 8 # O il valore di default che preferisci
        self.passi_per_rad = (self.cfg["passiGiroMotore"] * self.microstepping * self.cfg["rapportoRiduzione"]) / (2.0 * PI)
        # Intervallo minimo efficace e velocita' massima passi (come configuraMotore in C++)
        self.intervallo_min_step_us = max(self.cfg["intervalloMinStepUs"] / self.microstepping, 40.0)
        self.max_step_rate = min(1e6 / self.intervallo_min_step_us, 20000.0)  # F_TICK_HZ = 20000
        
        self.fase_operativa = SPINTA
        self.A = self.cfg["aIniziale"]
        self.fase_angolare = -PI / 2.0
        self.theta = 0.0
        self.theta_prec = 0.0
        self.vel_theta    = 0.0    # velocita' angolare istantanea [rad/s] — feed-forward
        self.step_attuale = 0.0   # float per integrazione continua (come posizione ISR in C++)
        self.step_target  = 0
        self.theta_reale  = 0.0
        
        self.stato = RIPOSO
        self.lato_bicchiere = 1
        self.concerto_passato_zero = False
        
        self.gia_destro = False
        self.gia_sinistro = False
        self.a_tocco = 30.0 * PI / 180.0
        self.suona_tocco = False
        
        self.ultimo_tempo = time.time()

    # --- NUOVO METODO: Per cambiare il microstepping "al volo" ---
    def aggiorna_microstepping(self, nuovo_valore):
        self.microstepping = nuovo_valore
        # Ricalcola le costanti fisiche
        self.passi_per_rad = (self.cfg["passiGiroMotore"] * self.microstepping * self.cfg["rapportoRiduzione"]) / (2.0 * PI)
        self.intervallo_min_step_us = max(self.cfg["intervalloMinStepUs"] / self.microstepping, 40.0)
        self.max_step_rate = min(1e6 / self.intervallo_min_step_us, 20000.0)
        # Riallinea i target per evitare scatti visivi nel simulatore
        self.step_attuale = float(round(self.theta_reale * self.passi_per_rad))
        self.step_target = int(round(self.step_attuale))

    def aggiorna(self):
        ora = time.time()
        dt = ora - self.ultimo_tempo
        self.ultimo_tempo = ora
        if dt <= 0.0 or dt > 0.1: return

        self.suona_tocco = False

        if self.stato != RIPOSO and self.stato != BICCHIERE:
            self.theta_prec = self.theta
            omega = omega_da_ampiezza(self.cfg["omega0"], self.A)
            self.fase_angolare += omega * dt
            if self.fase_angolare > 2*PI: self.fase_angolare -= 2*PI
            
            sin_phi = math.sin(self.fase_angolare)
            cos_phi = math.cos(self.fase_angolare)
            self.theta = self.A * sin_phi

            if self.theta_prec >= 0.0 and self.theta < 0.0:
                self.gia_destro = False
            if self.theta_prec <= 0.0 and self.theta > 0.0:
                self.gia_sinistro = False

            if self.theta > self.a_tocco and not self.gia_destro:
                self.gia_destro = True
                self.suona_tocco = True
            elif self.theta < -self.a_tocco and not self.gia_sinistro:
                self.gia_sinistro = True
                self.suona_tocco = True

            if self.fase_operativa != REGIME:
                k = self.cfg["kSmorzamentoNaturale"]
                if self.fase_operativa == SMORZAMENTO:
                    k += self.cfg["kSmorzamentoForzato"]
                self.A *= math.exp(-k * dt)
                
            if self.fase_operativa == SPINTA:
                tratto = tratto_percorso(self.theta_prec, self.theta, self.cfg["angoloSpinta"])
                frazione = tratto / (2.0 * self.cfg["angoloSpinta"])
                self.A += self.cfg["incrementoA"] * frazione

            aMinCorr = 0.0 if self.fase_operativa == SMORZAMENTO else self.cfg["aMin"]
            self.A = max(min(self.A, self.cfg["aMax"]), aMinCorr)
            self.theta = self.A * sin_phi

            # Velocita' istantanea analitica: d(A·sin φ)/dt ≈ A·ω·cos φ  (feed-forward)
            self.vel_theta = self.A * omega * cos_phi
            self.step_target = int(round(self.theta * self.passi_per_rad))
        else:
            self.vel_theta = 0.0  # modello in pausa (RIPOSO o BICCHIERE)

        # Modello motore: feed-forward + correzione proporzionale (specchio di aggiornaMotore())
        errore = float(self.step_target) - self.step_attuale
        v = self.vel_theta * self.passi_per_rad + KP_POSIZIONE_SIM * errore
        v = max(-self.max_step_rate, min(self.max_step_rate, v))
        self.step_attuale += v * dt

        self.theta_reale = self.step_attuale / self.passi_per_rad
        self._aggiorna_stato()


    def _aggiorna_stato(self):
        A, theta, cc = self.A, self.theta, self.cfg
        if self.stato == SALITA:
            if A > cc["aMinBicchiere"] and abs(theta) > A * SOGLIA_PICCO:
                self.lato_bicchiere = 1 if theta > 0 else -1
                self.fase_angolare = PI/2.0 if self.lato_bicchiere > 0 else 3.0*PI/2.0
                self.theta = A * math.sin(self.fase_angolare)
                self.vel_theta    = 0.0  # al picco la campana e' ferma
                self.step_target  = int(round(self.theta * self.passi_per_rad))
                self.step_attuale = float(self.step_target)  # teleporta: elimina errore Kp
                self.stato = BICCHIERE
        elif self.stato == CONCERTO:
            if not self.concerto_passato_zero and abs(theta) < A * SOGLIA_ZERO:
                self.concerto_passato_zero = True
            if self.concerto_passato_zero and abs(theta) > A * SOGLIA_PICCO:
                lato_att = 1 if theta > 0 else -1
                if lato_att != self.lato_bicchiere:
                    self.lato_bicchiere = lato_att
                    self.fase_angolare = PI/2.0 if self.lato_bicchiere > 0 else 3.0*PI/2.0
                    self.theta = A * math.sin(self.fase_angolare)
                    self.vel_theta    = 0.0  # al picco la campana e' ferma
                    self.step_target  = int(round(self.theta * self.passi_per_rad))
                    self.step_attuale = float(self.step_target)  # teleporta: elimina errore Kp
                    self.stato = BICCHIERE
        elif self.stato == CALATA:
            if A < cc["aMin"]:
                self.step_target = 0
                self.stato = RIPOSO
        elif self.stato == DISTESA_SALITA:
            if A >= cc["aMaxDistesa"]:
                self.fase_operativa = REGIME
                self.stato = DISTESA_REGIME
        elif self.stato == DISTESA_DISCESA:
            if A <= cc["aMaxDistesa"]:
                self.fase_operativa = REGIME
                self.stato = DISTESA_REGIME

    def elabora_comando(self, cmd):
        if cmd == "P1" and self.stato in [RIPOSO, DISTESA_SALITA, DISTESA_REGIME]:
            self.fase_operativa, self.stato = SPINTA, SALITA
        elif cmd == "P2" and self.stato == BICCHIERE:
            self.fase_operativa, self.concerto_passato_zero, self.stato = REGIME, False, CONCERTO
        elif cmd == "P3" and self.stato in [SALITA, BICCHIERE, DISTESA_SALITA, DISTESA_DISCESA, DISTESA_REGIME]:
            self.fase_operativa, self.stato = SMORZAMENTO, CALATA
        elif cmd == "P4":
            if self.stato == RIPOSO:
                self.fase_operativa, self.stato = SPINTA, DISTESA_SALITA
            elif self.stato == BICCHIERE:
                self.fase_operativa, self.stato = SMORZAMENTO, DISTESA_DISCESA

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
            brush_color = QColor(60, 60, 60)
            pen_color = QColor(90, 90, 90)

        painter.setPen(QPen(pen_color, 2))
        painter.setBrush(QBrush(brush_color))
        painter.drawEllipse(1, 1, 15, 15)

# ----------------------------------------------------------------------
# THREAD PER LA LETTURA SERIALE (Modalità Hardware)
# ----------------------------------------------------------------------
class SerialThread(QThread):
    data_received = pyqtSignal(dict, int)
    num_campanes_received = pyqtSignal(int)

    def __init__(self, port, baudrate=115200):
        super().__init__()
        self.ser = serial.Serial(port, baudrate, timeout=0.1)
        self._running = True

    def run(self):
        while self._running:
            if self.ser.in_waiting > 0:
                try:
                    line = self.ser.readline().decode('utf-8').strip()
                    if line.startswith("NUM_CAMPANES:"):
                        self.num_campanes_received.emit(int(line.split(":")[1]))
                    elif line.startswith("TOCCO:"):
                        if suono_battacchio: suono_battacchio.play()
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
                                    'theta_reale': float(vals[2]),
                                    'ampiezza': float(vals[3]),
                                    'stato': int(vals[4])
                                }
                        self.data_received.emit(stati_dict, sganciato)
                except Exception:
                    pass

    def send_cmd(self, ig, cmd):
        if self.ser and self.ser.is_open:
            self.ser.write(f"CMD:{ig},{cmd}\n".encode('utf-8'))

    def stop(self):
        self._running = False
        try:
            self.ser.close()
        except Exception:
            pass
        self.wait()

# ----------------------------------------------------------------------
# WIDGET GRAFICO DELLA CAMPANA
# ----------------------------------------------------------------------
class WidgetCampana(QWidget):
    def __init__(self, scala_dim=1.0):
        super().__init__()
        self.theta = 0.0
        self.theta_reale = 0.0
        self.setMinimumSize(int(220 * scala_dim), int(220 * scala_dim))

    def set_theta(self, theta_rad, theta_reale_rad):
        self.theta = theta_rad
        self.theta_reale = theta_reale_rad
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() // 2, self.height() // 2
        
        painter.save()
        painter.translate(cx, cy)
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

        # Campana ideale (Trasparente)
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(math.degrees(self.theta))
        painter.setPen(QPen(QColor(150, 75, 0, 100), 2, Qt.PenStyle.DashLine))
        painter.drawLine(0, 0, 0, 90)
        painter.setBrush(QBrush(QColor(212, 143, 56, 80)))
        painter.drawChord(-25, 65, 50, 40, 0 * 16, 180 * 16)
        painter.restore()

        # Campana reale (Piena)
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
    def __init__(self, id_gruppo, dispatch_comando_callback):
        super().__init__()
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet("QFrame { border: 2px solid #a0a0a0; border-radius: 8px; background: #f8f9fa; }")

        layout = QVBoxLayout()
        lbl_titolo = QLabel(f"<b>CAMPANA {id_gruppo + 1}</b>")
        lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_titolo)

        center_layout = QHBoxLayout()
        led_layout = QVBoxLayout()
        
        self.led_salita   = LedWidget("orange")
        self.led_concerto = LedWidget("lightblue")
        self.led_calata   = LedWidget("red")
        self.led_distesa  = LedWidget("green")

        for w in (self.led_salita, self.led_concerto, self.led_calata, self.led_distesa):
            led_layout.addWidget(w)

        center_layout.addLayout(led_layout)
        self.widget_grafico = WidgetCampana()
        center_layout.addWidget(self.widget_grafico, stretch=1)
        layout.addLayout(center_layout)

        self.lbl_info = QLabel("Stato: RIPOSO")
        self.lbl_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_info)

        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(4)
        bottoni = [("P1 - SALITA", "orange", "black", "P1"), 
                   ("P2 - CONCERTO", "lightblue", "black", "P2"),
                   ("P3 - CALATA", "red", "white", "P3"), 
                   ("P4 - DISTESA", "green", "white", "P4")]

        for testo, bg, fg, cmd in bottoni:
            btn = QPushButton(testo)
            btn.setStyleSheet(f"background-color: {bg}; color: {fg}; font-weight: bold; padding: 6px;")
            btn.clicked.connect(lambda checked, i=id_gruppo, c=cmd: dispatch_comando_callback(i, c))
            btn_layout.addWidget(btn)

        layout.addLayout(btn_layout)
        self.setLayout(layout)

    def aggiorna_dati(self, theta, theta_reale, ampiezza, stato):
        self.widget_grafico.set_theta(theta, theta_reale)
        nomi = ["RIPOSO", "SALITA", "BICCHIERE", "CONCERTO", "CALATA", "DISTESA_SALITA", "DISTESA_DISCESA", "DISTESA_REGIME"]
        nome = nomi[stato] if stato < len(nomi) else "SCONOSCIUTO"
        self.lbl_info.setText(f"Id: {math.degrees(theta):.1f}° | Re: {math.degrees(theta_reale):.1f}°\nStato: {nome}")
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
        self.setWindowTitle("EBells26 - Quadro di Comando (Auto-Detect)")
        
        self.campane_widgets = {}
        self.campane_simulate = {}
        self.is_offline = False

        # --- SETUP LAYOUT MASTER ---
        widget_centrale = QWidget()
        layout_master = QHBoxLayout() # Layout principale per affiancare campane e pannello destro

        # 1. Zona sinistra: Area scrollabile per le campane
        self.campane_layout = QHBoxLayout()
        self.campane_container = QWidget()
        self.campane_container.setLayout(self.campane_layout)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.campane_container)
        self.scroll.setWidgetResizable(True)
        layout_master.addWidget(self.scroll, stretch=1) # stretch=1 dà tutto lo spazio extra alle campane

        # 2. Zona destra: Pannello Globale
        layout_destro = QVBoxLayout()
        layout_destro.setAlignment(Qt.AlignmentFlag.AlignTop) # Allinea in alto

        label_titolo_destro = QLabel("<b>CONTROLLO<br>GLOBALE</b>")
        label_titolo_destro.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout_destro.addWidget(label_titolo_destro)

        # LED Sgancio
        self.led_sgancio = QLabel()
        self.led_sgancio.setFixedSize(20, 20)
        self.stato_sgancio_simulato = False
        
        layout_led = QHBoxLayout()
        layout_led.addWidget(QLabel("Sgancio:"))
        layout_led.addWidget(self.led_sgancio)
        layout_led.addStretch()
        layout_destro.addLayout(layout_led)

        # Pulsante Sgancio
        self.btn_sgancio = QPushButton("Sgancio /\nRiaggancio")
        self.btn_sgancio.setMinimumHeight(45)
        self.btn_sgancio.setStyleSheet("background-color: #ffcc00; font-weight: bold;")
        self.btn_sgancio.clicked.connect(self.premi_pulsante_sgancio)
        layout_destro.addWidget(self.btn_sgancio)

        layout_master.addLayout(layout_destro)
        
        widget_centrale.setLayout(layout_master)
        self.setCentralWidget(widget_centrale)
        self.aggiorna_led_sgancio(False) # Inizializza colore LED

        self.resize(850, 550) # Leggermente più larga per far spazio al pannello

        port = self.trova_arduino_port()
        
        # --- TENTATIVO DI CONNESSIONE HARDWARE ---
        if port:
            connesso = False
            for tentativo in range(3):
                try:
                    self.serial_thread = SerialThread(port)
                    self.serial_thread.data_received.connect(self.aggiorna_stato_generale)
                    self.serial_thread.num_campanes_received.connect(self.crea_campane_dinamicamente)
                    self.serial_thread.start()
                    self.setWindowTitle(f"EBells26 - Connesso ({port})")
                    self.is_offline = False
                    connesso = True
                    break
                except Exception as e:
                    time.sleep(0.5)
            if not connesso:
                self.is_offline = True
        else:
            self.is_offline = True

        # --- MODALITÀ OFFLINE SIMULATA ---
        if self.is_offline:
            print("Nessun hardware rilevato. Avvio motore fisico simulato (Offline).")
            self.setWindowTitle("EBells26 - SIMULAZIONE OFFLINE")
            self.crea_campane_dinamicamente(2)  # Ora il layout esiste quando viene chiamata
            
            # Attiva il metronomo interno a 50Hz (20ms)
            self.timer_fisica = QTimer(self)
            self.timer_fisica.timeout.connect(self.tick_fisica_simulata)
            self.timer_fisica.start(20)

    def trova_arduino_port(self):
        # VID noti: Arduino (0x2341/0x2A03), CH340 (0x1A86), FTDI (0x0403), CP210x (0x10C4)
        ARDUINO_VIDS = {0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4}
        for p in serial.tools.list_ports.comports():
            desc = p.description.upper()
            if any(x in desc for x in ["ARDUINO", "CH340", "CH34"]):
                return p.device
            if hasattr(p, 'vid') and p.vid in ARDUINO_VIDS:
                return p.device
        return None

    def crea_campane_dinamicamente(self, num_campane):
        while self.campane_layout.count():
            self.campane_layout.takeAt(0).widget().deleteLater()
        self.campane_widgets.clear()

        for i in range(num_campane):
            pw = PannelloCampanaWidget(i, self.dispatch_comando)
            self.campane_widgets[i] = pw
            self.campane_layout.addWidget(pw)
            
            if self.is_offline:
                cfg_idx = min(i, len(CAMPANE_CONFIG) - 1)  # evita IndexError se num_campane > config
                self.campane_simulate[i] = CampanaSimulata(cfg_idx)
                
        self.resize(min(1400, 320 * num_campane + 40), 550)

    def dispatch_comando(self, ig, cmd):
        if self.is_offline:
            # Se siamo offline e i motori sono sganciati, ignora la pressione dei tasti
            if self.stato_sgancio_simulato:
                return
                
            if ig in self.campane_simulate:
                self.campane_simulate[ig].elabora_comando(cmd)
        else:
            self.serial_thread.send_cmd(ig, cmd)

    def tick_fisica_simulata(self):
        stati_dict = {}
        for ic, campana in self.campane_simulate.items():
            campana.aggiorna()
            stati_dict[ic] = {
                'theta': campana.theta,
                'theta_reale': campana.theta_reale,
                'ampiezza': campana.A,
                'stato': campana.stato
            }
            # --- SUONO DEL BATTACCHIO ---
            if campana.suona_tocco and suono_battacchio:
                suono_battacchio.play()
                
        sganciato_int = 1 if self.stato_sgancio_simulato else 0
        self.aggiorna_stato_generale(stati_dict, sganciato_int)

    def aggiorna_stato_generale(self, stati_dict, sganciato):
        # Aggiorna il LED globale
        self.aggiorna_led_sgancio(bool(sganciato))
        
        # Aggiorna le singole campane
        for ic, dati in stati_dict.items():
            if ic in self.campane_widgets:
                self.campane_widgets[ic].aggiorna_dati(
                    dati['theta'], 
                    dati['theta_reale'], 
                    dati['ampiezza'], 
                    dati['stato']
                )

    def aggiorna_led_sgancio(self, attivo):
        if attivo:
            # LED Rosso Acceso
            self.led_sgancio.setStyleSheet("background-color: red; border-radius: 10px; border: 2px solid darkred;")
        else:
            # LED Spento
            self.led_sgancio.setStyleSheet("background-color: lightgray; border-radius: 10px; border: 1px solid gray;")

    def premi_pulsante_sgancio(self):
        if not self.is_offline:
            # Modalità Hardware: Invia il comando alla scheda
            self.serial_thread.send_cmd(0, "SGANCIOTOGGLE")
        else:
            # Modalità Offline (Simulata)
            self.stato_sgancio_simulato = not self.stato_sgancio_simulato
            self.aggiorna_led_sgancio(self.stato_sgancio_simulato)
            
            # Se abbiamo appena sganciato, imponiamo il reset fisico alle campane simulate
            if self.stato_sgancio_simulato:
                for campana in self.campane_simulate.values():
                    # Ripristina istantaneamente tutte le variabili allo stato iniziale (come in configuraMotore C++)
                    campana.fase_operativa = SPINTA
                    campana.stato = RIPOSO
                    campana.A = campana.cfg["aIniziale"]
                    campana.fase_angolare = -math.pi / 2.0
                    campana.theta = 0.0
                    campana.theta_prec = 0.0
                    campana.vel_theta    = 0.0
                    campana.step_attuale = 0.0
                    campana.step_target  = 0
                    campana.theta_reale  = 0.0
                    
                    # Reset variabili di stato secondarie
                    campana.lato_bicchiere = 1
                    campana.concerto_passato_zero = False
                    campana.gia_destro = False
                    campana.gia_sinistro = False

    def closeEvent(self, event):
        if hasattr(self, 'serial_thread') and self.serial_thread.isRunning():
            self.serial_thread.stop()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
