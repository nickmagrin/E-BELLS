import os
import shutil
import subprocess
import sys
import math
import time
import struct
import copy
import json
import re
import serial
import serial.tools.list_ports
import pygame
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QPushButton, 
                             QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame, QScrollArea,
                             QMenu, QDialog, QTextEdit, QTextBrowser, QProgressBar, QMessageBox, QFileDialog,
                             QFormLayout, QSpinBox, QDoubleSpinBox, QComboBox, QLineEdit, QGroupBox,
                             QColorDialog, QCheckBox, QListWidget, QListWidgetItem, QAbstractItemView)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QTextCursor, QTextDocument

def get_base_dir():
    """Restituisce la cartella base dell'applicazione, sia in esecuzione come script .py che compilato .exe."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

BASE_DIR = get_base_dir()

def trova_file_risorsa(nome_file):
    """Trova un file di risorsa (audio, config) verificando la cartella base e l'eventuale bundle PyInstaller."""
    p = os.path.join(BASE_DIR, nome_file)
    if os.path.isfile(p):
        return p
    if hasattr(sys, '_MEIPASS'):
        p_mei = os.path.join(sys._MEIPASS, nome_file)
        if os.path.isfile(p_mei):
            return p_mei
    return nome_file

def cerca_file_documento(nome_file):
    """Cerca un file di documentazione (.md o testo) nella cartella base o corrente con controllo di sicurezza."""
    if os.path.isabs(nome_file) and os.path.isfile(nome_file):
        return nome_file
    nomi_da_cercare = [nome_file, nome_file.lower(), nome_file.upper()]
    cartelle = [BASE_DIR, os.getcwd()]
    if hasattr(sys, '_MEIPASS'):
        cartelle.append(sys._MEIPASS)

    for c in cartelle:
        for n in nomi_da_cercare:
            p = os.path.join(c, n)
            if os.path.isfile(p):
                return p
    return None

pygame.mixer.init()
try:
    suono_battacchio = pygame.mixer.Sound(trova_file_risorsa("bell_sound.mp3"))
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

NOTE_FREQUENZE_DEFAULT = [880, 440, 523, 587, 784, 988]

CAMPANE_CONFIG = [
    {
        "nome": "Campana 1",
        "freq_hz": 880,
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
        "nome": "Campana 2",
        "freq_hz": 440,
        "omega0": 2.0 * PI / 2.00,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 150.0 * PI / 180.0,
        "aMinBicchiere": 170.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 7.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.015,
        "kSmorzamentoForzato": 0.080,
        # --- MODIFICA QUI: Inserisci i dati meccanici base ---
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 2.0,
        "intervalloMinStepUs": 500     # valore raw; divisione per microstepping in CampanaSimulata
    },
    {   # [2] NEMA 23 3 Nm — riduzione 2:1, pendolo T~1.80 s
        "nome": "Campana 3",
        "freq_hz": 523,
        "omega0": 2.0 * PI / 1.80,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 150.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 10.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.015,
        "kSmorzamentoForzato": 0.100,
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 2.0,
        "intervalloMinStepUs": 500
    },
    {   # [3] NEMA 23 1.9 Nm — riduzione 2:1, pendolo T~1.60 s
        "nome": "Campana 4",
        "freq_hz": 587,
        "omega0": 2.0 * PI / 1.60,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 150.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 9.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.015,
        "kSmorzamentoForzato": 0.090,
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 2.0,
        "intervalloMinStepUs": 500
    },
    {   # [4] NEMA 17 — riduzione 4:1, pendolo T~1.20 s
        "nome": "Campana 5",
        "freq_hz": 784,
        "omega0": 1.5 * PI / 1.20,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 70.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 18.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.01,
        "kSmorzamentoForzato": 0.350,
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 4.0,
        "intervalloMinStepUs": 500
    },
    {   # [5] NEMA 17 — riduzione 4:1, pendolo T~1.00 s
        "nome": "Campana 6",
        "freq_hz": 988,
        "omega0": 1.5 * PI / 1.00,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 70.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 22.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.01,
        "kSmorzamentoForzato": 0.450,
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 4.0,
        "intervalloMinStepUs": 500
    }
]

CAMPANE_DEFAULT_CONFIG = copy.deepcopy(CAMPANE_CONFIG)

# ----------------------------------------------------------------------
# SIMULATORE FISICO (Attivo solo offline)
# ----------------------------------------------------------------------
# Calcola la pulsazione omega in funzione dell'ampiezza di oscillazione (integrale ellittico AGM).
def omega_da_ampiezza(omega0, ampiezza):
    a = 1.0
    g = math.cos(ampiezza * 0.5)
    for _ in range(5):
        a_new = (a + g) * 0.5
        g = math.sqrt(a * g) if a * g > 0 else 0
        a = a_new
    return omega0 * a

# Calcola l'angolo percorso dalla campana all'interno della zona di spinta [-limite, +limite].
def tratto_percorso(theta1, theta2, limite):
    if theta1 < -limite and theta2 < -limite: return 0.0
    if theta1 > limite and theta2 > limite: return 0.0
    a = max(min(theta1, limite), -limite)
    b = max(min(theta2, limite), -limite)
    return abs(b - a)

class CampanaSimulata:
    # Inizializza i parametri fisici e lo stato runtime della campana simulata.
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

    # Evolve il modello fisico del pendolo nel tempo (integrazione numerica, smorzamento e spinta).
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

    # Gestisce le transizioni della macchina a stati finiti della campana simulata.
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

    # Applica i comandi dei pulsanti (P1..P4) modificando stato e fase operativa della campana simulata.
    def elabora_comando(self, cmd):
        if cmd == "P1":
            if self.stato == RIPOSO:
                self.fase_operativa, self.stato = SPINTA, DISTESA_SALITA
            elif self.stato == BICCHIERE:
                self.fase_operativa, self.stato = SMORZAMENTO, DISTESA_DISCESA
        elif cmd == "P2" and self.stato in [RIPOSO, DISTESA_SALITA, DISTESA_REGIME]:
            self.fase_operativa, self.stato = SPINTA, SALITA
        elif cmd == "P3" and self.stato == BICCHIERE:
            self.fase_operativa, self.concerto_passato_zero, self.stato = REGIME, False, CONCERTO
        elif cmd == "P4" and self.stato in [SALITA, BICCHIERE, DISTESA_SALITA, DISTESA_DISCESA, DISTESA_REGIME]:
            self.fase_operativa, self.stato = SMORZAMENTO, CALATA

# ----------------------------------------------------------------------
# WIDGET GRAFICO DEL SINGOLO LED DI STATO
# ----------------------------------------------------------------------
class LedWidget(QWidget):
    # Inizializza il widget circolare per la visualizzazione grafica di un LED di stato.
    def __init__(self, color_name, diametro=16):
        super().__init__()
        self.color_name = color_name
        self.is_on = False
        self.diametro = diametro
        self.setFixedSize(diametro, diametro)

    def set_color(self, color_name):
        self.color_name = color_name
        self.update()

    # Imposta lo stato acceso/spento del LED e ne richiede il ridisegno.
    def set_state(self, state: bool):
        if self.is_on != state:
            self.is_on = state
            self.update()

    # Disegna graficamente il LED con effetto luminoso se acceso o scuro se spento.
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

        painter.setPen(QPen(pen_color, 1 if self.diametro < 14 else 2))
        painter.setBrush(QBrush(brush_color))
        d = max(4, self.diametro - 3)
        painter.drawEllipse(1, 1, d, d)

# ----------------------------------------------------------------------
# GESTIONE E PERSISTENZA COLORI LED DI STATO
# ----------------------------------------------------------------------
COLORI_LED_FILE = os.path.join(BASE_DIR, "colori_led.json")

COLORI_LED_DEFAULT = {
    "salita": "orange",
    "distesa": "green",
    "concerto": "lightblue",
    "calata": "red",
    "applica_a_pulsanti": True
}

COLORI_LED_ATTUALI = dict(COLORI_LED_DEFAULT)

def carica_colori_led():
    """Carica la configurazione dei colori LED da file JSON, se esistente."""
    global COLORI_LED_ATTUALI
    if os.path.isfile(COLORI_LED_FILE):
        try:
            with open(COLORI_LED_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    COLORI_LED_ATTUALI.update(data)
        except Exception as e:
            print(f"Avviso caricamento colori LED: {e}")

def salva_colori_led(nuovi_colori):
    """Salva i colori personalizzati dei LED nel file JSON (e nella cartella dist se presente)."""
    global COLORI_LED_ATTUALI
    COLORI_LED_ATTUALI.update(nuovi_colori)
    percorsi = [COLORI_LED_FILE]
    dist_dir = os.path.join(BASE_DIR, "dist")
    if os.path.isdir(dist_dir):
        percorsi.append(os.path.join(dist_dir, "colori_led.json"))

    for p in percorsi:
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(COLORI_LED_ATTUALI, f, indent=2)
        except Exception as e:
            print(f"Errore salvataggio colori LED {p}: {e}")

# ----------------------------------------------------------------------
# PROTOCOLLO SERIALE BINARIO & THREAD HARDWARE
# ----------------------------------------------------------------------
SYNC1 = 0xAA
SYNC2 = 0x55

MSG_DATA   = 0x01
MSG_TOCCO  = 0x02
MSG_CONFIG = 0x03

class SerialThread(QThread):
    data_received = pyqtSignal(dict, int)
    num_campanes_received = pyqtSignal(int)

    # Inizializza la connessione seriale e il buffer per i byte in ingresso.
    def __init__(self, port, baudrate=115200):
        super().__init__()
        self.ser = serial.Serial(port, baudrate, timeout=0.1)
        self._running = True
        self._buffer = bytearray()

    # Ciclo di lettura continuo: preleva i byte disponibili e avvia il parsing dei pacchetti.
    def run(self):
        while self._running:
            try:
                waiting = self.ser.in_waiting
                if waiting > 0:
                    chunk = self.ser.read(waiting)
                    if chunk:
                        self._buffer.extend(chunk)
                        self._parse_buffer()
                else:
                    time.sleep(0.002)
            except Exception:
                time.sleep(0.01)

    # Scansiona il buffer cercando header sincroni 0xAA 0x55, verifica il checksum ed estrae i frame.
    def _parse_buffer(self):
        while len(self._buffer) >= 4:
            # Ricerca dei byte di sincronizzazione SYNC1 e SYNC2
            if self._buffer[0] != SYNC1 or self._buffer[1] != SYNC2:
                self._buffer.pop(0)
                continue

            msg_type = self._buffer[2]
            payload_len = self._buffer[3]
            frame_len = 4 + payload_len + 1  # 2 sync + 1 type + 1 len + payload + 1 checksum

            if len(self._buffer) < frame_len:
                # Frame incompleto: attesa arrivo byte successivi
                break

            frame = self._buffer[:frame_len]
            # Calcolo e verifica del checksum XOR
            chk = 0
            for b in frame[2:4 + payload_len]:
                chk ^= b

            if chk == frame[4 + payload_len]:
                # Frame valido! Estrazione payload
                payload = frame[4:4 + payload_len]
                self._handle_payload(msg_type, payload)
                del self._buffer[:frame_len]
            else:
                # Checksum non corrispondente: scarta un byte per risincronizzare
                self._buffer.pop(0)

    # Decodifica il payload binario (dati campane, tocco o configurazione) ed emette i segnali Qt.
    def _handle_payload(self, msg_type, payload):
        try:
            if msg_type == MSG_DATA:
                # Payload: n_campane (1) + n * [ic(1), th(2), thr(2), amp(2), stato(1)] + sganciato(1)
                if len(payload) < 2:
                    return
                n_campane = payload[0]
                expected_len = 1 + n_campane * 8 + 1
                if len(payload) < expected_len:
                    return

                stati_dict = {}
                offset = 1
                for _ in range(n_campane):
                    ic, th, thr, amp, stato = struct.unpack_from('<BhhhB', payload, offset)
                    stati_dict[ic] = {
                        'theta': th / 1000.0,
                        'theta_reale': thr / 1000.0,
                        'ampiezza': amp / 1000.0,
                        'stato': stato
                    }
                    offset += 8

                sganciato = int(payload[offset])
                self.data_received.emit(stati_dict, sganciato)

            elif msg_type == MSG_TOCCO:
                if len(payload) >= 1:
                    if suono_battacchio:
                        suono_battacchio.play()

            elif msg_type == MSG_CONFIG:
                if len(payload) >= 1:
                    num_campanes = int(payload[0])
                    self.num_campanes_received.emit(num_campanes)

        except Exception:
            pass

    # Invia un comando testuale ad Arduino (es. CMD:0,P1 o CMD:0,SGANCIOTOGGLE).
    def send_cmd(self, ig, cmd):
        if self.ser and self.ser.is_open:
            self.ser.write(f"CMD:{ig},{cmd}\n".encode('utf-8'))

    # Arresta il thread in background e chiude la porta seriale.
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
    # Inizializza il widget con dimensioni minime e massime per il disegno.
    def __init__(self, dim_min=100, dim_max=250):
        super().__init__()
        self.theta = 0.0
        self.theta_reale = 0.0
        self.setMinimumSize(dim_min, dim_min)
        self.setMaximumSize(dim_max, dim_max)

    # Aggiorna gli angoli teorico e reale della campana e richiede il ridisegno.
    def set_theta(self, theta_rad, theta_reale_rad):
        self.theta = theta_rad
        self.theta_reale = theta_reale_rad
        self.update()

    # Disegna la ruota motrice e le sagome della campana (teorica tratteggiata e reale piena).
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() // 2, self.height() // 2
        
        # Scala vettoriale dinamica rispetto alla dimensione base (220x220)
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

        # Campana ideale (Trasparente)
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
    # Costruisce il layout della campana: titolo, frequenza, LED, grafica oscillante e pulsanti di comando.
    def __init__(self, id_gruppo, dispatch_comando_callback, scala=1.0, nome_campana=None, freq_hz=None):
        super().__init__()
        self.id_gruppo = id_gruppo
        self.on_selezione_rimozione_callback = None
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setObjectName("riquadro_campana")
        self.setStyleSheet("PannelloCampanaWidget#riquadro_campana { border: 2px solid #a0a0a0; border-radius: 8px; background: #f8f9fa; }")

        padding_btn = max(2, int(5 * scala))
        font_size_btn = max(8, int(10 * scala))
        font_size_info = max(7, int(9 * scala))
        font_size_titolo = max(9, int(11 * scala))
        led_diam = max(11, int(16 * scala))
        dim_grafico = max(90, int(170 * scala))
        dim_grafico_max = max(120, int(240 * scala))
        margin_layout = max(3, int(8 * scala))
        spacing_layout = max(2, int(4 * scala))

        layout = QVBoxLayout()
        layout.setContentsMargins(margin_layout, margin_layout, margin_layout, margin_layout)
        layout.setSpacing(spacing_layout)

        # Barra superiore del riquadro: titolo e frequenza centrati, pulsante 'x' in alto a destra
        layout_top_header = QHBoxLayout()
        layout_top_header.setContentsMargins(0, 0, 0, 0)

        # Spaziatore a sinistra (stessa dimensione di btn_rimuovi) per mantenere il titolo perfettamente centrato
        self.dummy_spacer_left = QWidget()
        self.dummy_spacer_left.setFixedSize(22, 22)
        self.dummy_spacer_left.setVisible(False)
        layout_top_header.addWidget(self.dummy_spacer_left)

        # Riquadro verticale con Nome Campana in alto ed Etichetta Frequenza sotto
        layout_titolo_v = QVBoxLayout()
        layout_titolo_v.setContentsMargins(0, 0, 0, 0)
        layout_titolo_v.setSpacing(1)
        layout_titolo_v.setAlignment(Qt.AlignmentFlag.AlignCenter)

        titolo_testo = nome_campana if nome_campana else f"CAMPANA {id_gruppo + 1}"
        self.lbl_titolo = QLabel(f"<b>{titolo_testo.upper()}</b>")
        self.lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_titolo.setStyleSheet(f"font-size: {font_size_titolo}pt; color: #0f172a;")
        layout_titolo_v.addWidget(self.lbl_titolo)

        freq_val = f"{freq_hz} Hz" if freq_hz else "--- Hz"
        self.lbl_frequenza = QLabel(freq_val)
        self.lbl_frequenza.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font_size_freq = max(7, font_size_titolo - 2)
        self.lbl_frequenza.setStyleSheet(f"""
            QLabel {{
                font-size: {font_size_freq}pt;
                color: #2563eb;
                font-weight: bold;
                background-color: #eff6ff;
                border: 1px solid #bfdbfe;
                border-radius: 4px;
                padding: 1px 6px;
            }}
        """)
        layout_titolo_v.addWidget(self.lbl_frequenza, alignment=Qt.AlignmentFlag.AlignCenter)

        layout_top_header.addLayout(layout_titolo_v, stretch=1)

        # Pulsante con la "x" in alto a destra nel riquadro per selezionare la rimozione
        self.btn_rimuovi = QPushButton("✕")
        self.btn_rimuovi.setFixedSize(22, 22)
        self.btn_rimuovi.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_rimuovi.setCheckable(True)
        self.btn_rimuovi.setToolTip("Seleziona per rimuovere questa campana")
        self.btn_rimuovi.setVisible(False)
        self.btn_rimuovi.setStyleSheet("""
            QPushButton {
                background-color: #fee2e2;
                color: #ef4444;
                font-weight: bold;
                font-size: 10pt;
                border: 1px solid #f87171;
                border-radius: 11px;
                padding: 0px;
            }
            QPushButton:hover {
                background-color: #fca5a5;
                color: #991b1b;
            }
            QPushButton:checked {
                background-color: #dc2626;
                color: #ffffff;
                border: 1px solid #991b1b;
            }
        """)
        self.btn_rimuovi.toggled.connect(self._on_toggled_rimuovi)
        layout_top_header.addWidget(self.btn_rimuovi)

        layout.addLayout(layout_top_header)

        center_layout = QHBoxLayout()
        center_layout.setSpacing(spacing_layout)
        led_layout = QVBoxLayout()
        led_layout.setSpacing(max(1, int(3 * scala)))
        
        col_distesa = COLORI_LED_ATTUALI.get("distesa", "green")
        col_salita = COLORI_LED_ATTUALI.get("salita", "orange")
        col_concerto = COLORI_LED_ATTUALI.get("concerto", "lightblue")
        col_calata = COLORI_LED_ATTUALI.get("calata", "red")

        self.led_distesa  = LedWidget(col_distesa, led_diam)
        self.led_salita   = LedWidget(col_salita, led_diam)
        self.led_concerto = LedWidget(col_concerto, led_diam)
        self.led_calata   = LedWidget(col_calata, led_diam)

        for w in (self.led_distesa, self.led_salita, self.led_concerto, self.led_calata):
            led_layout.addWidget(w)

        center_layout.addLayout(led_layout)
        self.widget_grafico = WidgetCampana(dim_min=dim_grafico, dim_max=dim_grafico_max)
        center_layout.addWidget(self.widget_grafico, stretch=1)
        layout.addLayout(center_layout)

        self.lbl_info = QLabel("Stato: RIPOSO")
        self.lbl_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_info.setStyleSheet(f"font-size: {font_size_info}pt;")
        layout.addWidget(self.lbl_info)

        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(max(2, int(3 * scala)))
        self.padding_btn = padding_btn
        self.font_size_btn = font_size_btn
        self.bottoni_comando = {}

        bottoni = [("P1 - DISTESA", "distesa", "green", "white", "P1"), 
                   ("P2 - SALITA", "salita", "orange", "black", "P2"),
                   ("P3 - CONCERTO", "concerto", "lightblue", "black", "P3"), 
                   ("P4 - CALATA", "calata", "red", "white", "P4")]

        sync_btn = COLORI_LED_ATTUALI.get("applica_a_pulsanti", True)
        for testo, chiave, def_bg, def_fg, cmd in bottoni:
            bg_col = COLORI_LED_ATTUALI.get(chiave, def_bg) if sync_btn else def_bg
            if sync_btn and bg_col != def_bg:
                qc = QColor(bg_col)
                lum = qc.red() * 0.299 + qc.green() * 0.587 + qc.blue() * 0.114
                fg_col = "white" if lum < 140 else "black"
            else:
                fg_col = def_fg

            btn = QPushButton(testo)
            btn.setStyleSheet(f"background-color: {bg_col}; color: {fg_col}; font-weight: bold; padding: {padding_btn}px; font-size: {font_size_btn}pt;")
            btn.clicked.connect(lambda checked, i=id_gruppo, c=cmd: dispatch_comando_callback(i, c))
            btn_layout.addWidget(btn)
            self.bottoni_comando[cmd] = (btn, def_bg, def_fg)

        layout.addLayout(btn_layout)
        self.setLayout(layout)

    def aggiorna_colori_led(self, colori):
        """Aggiorna i colori dei LED di stato (e pulsanti di comando se abilitato) in tempo reale."""
        if "distesa" in colori:
            self.led_distesa.set_color(colori["distesa"])
        if "salita" in colori:
            self.led_salita.set_color(colori["salita"])
        if "concerto" in colori:
            self.led_concerto.set_color(colori["concerto"])
        if "calata" in colori:
            self.led_calata.set_color(colori["calata"])

        sync_btn = colori.get("applica_a_pulsanti", True)
        mappa = {
            "P1": ("distesa", "green", "white"),
            "P2": ("salita", "orange", "black"),
            "P3": ("concerto", "lightblue", "black"),
            "P4": ("calata", "red", "white")
        }
        for cmd, (chiave, def_bg, def_fg) in mappa.items():
            if cmd in self.bottoni_comando:
                btn, _, _ = self.bottoni_comando[cmd]
                bg_col = colori.get(chiave, def_bg) if sync_btn else def_bg
                if sync_btn and bg_col != def_bg:
                    qc = QColor(bg_col)
                    lum = qc.red() * 0.299 + qc.green() * 0.587 + qc.blue() * 0.114
                    fg_col = "white" if lum < 140 else "black"
                else:
                    fg_col = def_fg
                btn.setStyleSheet(f"background-color: {bg_col}; color: {fg_col}; font-weight: bold; padding: {self.padding_btn}px; font-size: {self.font_size_btn}pt;")

    def set_modalita_rimozione(self, attiva):
        """Attiva o disattiva la modalità rimozione mostrando/nascondendo il pulsante 'x'."""
        self.btn_rimuovi.setVisible(attiva)
        self.dummy_spacer_left.setVisible(attiva)
        if not attiva:
            self.btn_rimuovi.setChecked(False)
            self.imposta_evidenziazione_rimozione(False)

    def _on_toggled_rimuovi(self, checked):
        self.imposta_evidenziazione_rimozione(checked)
        if self.on_selezione_rimozione_callback:
            self.on_selezione_rimozione_callback(self.id_gruppo, checked)

    def imposta_evidenziazione_rimozione(self, evidenzia):
        """Evidenzia il riquadro della campana in rosso se selezionata per la rimozione."""
        if evidenzia:
            self.setStyleSheet("PannelloCampanaWidget#riquadro_campana { border: 3px solid #dc2626; border-radius: 8px; background: #fef2f2; }")
        else:
            self.setStyleSheet("PannelloCampanaWidget#riquadro_campana { border: 2px solid #a0a0a0; border-radius: 8px; background: #f8f9fa; }")

    def is_selezionata_per_rimozione(self):
        return self.btn_rimuovi.isChecked()

    def imposta_identita(self, nome, freq_hz):
        """Aggiorna il nome e l'etichetta di frequenza visualizzata per questa campana."""
        self.lbl_titolo.setText(f"<b>{nome.upper()}</b>")
        self.lbl_frequenza.setText(f"{freq_hz} Hz" if freq_hz else "--- Hz")

    # Aggiorna gli angoli visualizzati, il testo di stato e l'accensione dei LED.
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
# GESTIONE CARICAMENTO FIRMWARE (PlatformIO)
# ----------------------------------------------------------------------
CONFIG_PIO_PATH_FILE = os.path.join(BASE_DIR, ".pio_config")

def salva_percorso_pio(percorso):
    try:
        with open(CONFIG_PIO_PATH_FILE, "w", encoding="utf-8") as f:
            f.write(percorso)
    except Exception:
        pass

def carica_percorso_pio():
    if os.path.isfile(CONFIG_PIO_PATH_FILE):
        try:
            with open(CONFIG_PIO_PATH_FILE, "r", encoding="utf-8") as f:
                p = f.read().strip()
                if os.path.isfile(p):
                    return p
        except Exception:
            pass
    return None

def trova_eseguibile_pio():
    """Cerca l'eseguibile di PlatformIO nel sistema o nelle configurazioni salvate."""
    # 0. Verifica percorso salvato in precedenza
    salvato = carica_percorso_pio()
    if salvato:
        return salvato

    # 1. Verifica nel PATH di sistema
    for nome in ["pio", "pio.exe", "platformio", "platformio.exe"]:
        p = shutil.which(nome)
        if p and os.path.isfile(p):
            return p

    # 2. Verifica nei percorsi standard di PlatformIO Core (VS Code / virtualenv / Python)
    home = os.path.expanduser("~")
    userprofile = os.environ.get("USERPROFILE", home)
    localappdata = os.environ.get("LOCALAPPDATA", "")

    candidati = [
        os.path.join(home, ".platformio", "penv", "Scripts", "pio.exe"),
        os.path.join(userprofile, ".platformio", "penv", "Scripts", "pio.exe"),
        os.path.join(home, ".platformio", "penv", "bin", "pio"),
        os.path.join(home, ".platformio", "penv", "bin", "pio.exe"),
        os.path.join(localappdata, "Programs", "Python", "Python313", "Scripts", "pio.exe"),
        os.path.join(localappdata, "Programs", "Python", "Python312", "Scripts", "pio.exe"),
        os.path.join(localappdata, "Programs", "Python", "Python311", "Scripts", "pio.exe"),
        os.path.join(localappdata, "Programs", "Python", "Python310", "Scripts", "pio.exe"),
    ]

    for p in candidati:
        if p and os.path.isfile(p):
            return p

    return None


class UploadThread(QThread):
    log_output = pyqtSignal(str)
    upload_finished = pyqtSignal(bool, str)

    def __init__(self, pio_path, project_dir):
        super().__init__()
        self.pio_path = pio_path
        self.project_dir = project_dir
        self.process = None
        self._is_cancelled = False

    def run(self):
        try:
            cmd = [self.pio_path, "run", "-t", "upload"]
            self.log_output.emit(f"Comando: {' '.join(cmd)}\n")
            self.log_output.emit(f"Cartella di lavoro: {self.project_dir}\n")
            self.log_output.emit("Avvio compilazione e caricamento con PlatformIO...\n")
            self.log_output.emit("=" * 60 + "\n\n")

            creationflags = 0
            if sys.platform == "win32":
                creationflags = subprocess.CREATE_NO_WINDOW

            self.process = subprocess.Popen(
                cmd,
                cwd=self.project_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                creationflags=creationflags
            )

            for line in iter(self.process.stdout.readline, ''):
                if line:
                    self.log_output.emit(line)
                if self._is_cancelled:
                    break

            self.process.stdout.close()
            return_code = self.process.wait()

            if self._is_cancelled:
                self.upload_finished.emit(False, "Caricamento annullato dall'utente.")
            elif return_code == 0:
                self.upload_finished.emit(True, "Upload completato con successo!")
            else:
                self.upload_finished.emit(False, f"Upload fallito (codice di uscita: {return_code}).")

        except Exception as e:
            self.log_output.emit(f"\nErrore durante l'esecuzione: {str(e)}\n")
            self.upload_finished.emit(False, f"Errore durante l'avvio del processo: {str(e)}")

    def annulla(self):
        self._is_cancelled = True
        if self.process:
            try:
                self.process.terminate()
            except Exception:
                pass


class DialogCaricamento(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Caricamento Codice sulla Scheda")
        self.resize(650, 420)

        layout = QVBoxLayout(self)

        self.lbl_stato = QLabel("<b>Compilazione e caricamento in corso...</b>")
        self.lbl_stato.setStyleSheet("font-size: 11pt;")
        layout.addWidget(self.lbl_stato)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # Animazione continua / indeterminata
        self.progress_bar.setStyleSheet("QProgressBar { height: 16px; border-radius: 4px; text-align: center; }")
        layout.addWidget(self.progress_bar)

        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setStyleSheet(
            "background-color: #1e1e1e; color: #f0f0f0; font-family: Consolas, 'Courier New', monospace; "
            "font-size: 9pt; border-radius: 4px; padding: 6px;"
        )
        layout.addWidget(self.txt_log)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.btn_azione = QPushButton("Annulla")
        self.btn_azione.setStyleSheet("font-weight: bold; padding: 5px 15px;")
        self.btn_azione.clicked.connect(self.azione_cliccata)
        btn_layout.addWidget(self.btn_azione)
        layout.addLayout(btn_layout)

        self.upload_in_corso = True
        self.annulla_callback = None

    def append_log(self, text):
        self.txt_log.moveCursor(self.txt_log.textCursor().MoveOperation.End)
        self.txt_log.insertPlainText(text)
        self.txt_log.moveCursor(self.txt_log.textCursor().MoveOperation.End)

    def set_finito(self, successo, messaggio):
        self.upload_in_corso = False
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100 if successo else 0)

        if successo:
            self.lbl_stato.setText(f"<b style='color: #16a34a;'>✔ {messaggio}</b>")
        else:
            self.lbl_stato.setText(f"<b style='color: #dc2626;'>✖ {messaggio}</b>")

        self.btn_azione.setText("Chiudi")
        self.btn_azione.setEnabled(True)

    def azione_cliccata(self):
        if self.upload_in_corso:
            if self.annulla_callback:
                self.annulla_callback()
            self.lbl_stato.setText("<b style='color: #ea580c;'>Interruzione richiesta...</b>")
            self.btn_azione.setEnabled(False)
        else:
            self.accept()

    def closeEvent(self, event):
        if self.upload_in_corso:
            risp = QMessageBox.question(
                self,
                "Conferma interruzione",
                "Il caricamento del firmware è ancora in corso.\nVuoi interromperlo?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if risp == QMessageBox.StandardButton.Yes:
                if self.annulla_callback:
                    self.annulla_callback()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()


# ----------------------------------------------------------------------
# GESTIONE ESTRAZIONE ESEGUIBILE (.EXE) CON PYINSTALLER
# ----------------------------------------------------------------------
class BuildExeThread(QThread):
    log_output = pyqtSignal(str)
    build_finished = pyqtSignal(bool, str, str)  # (successo, messaggio, cartella_dist)

    def __init__(self, script_path, project_dir):
        super().__init__()
        self.script_path = script_path
        self.project_dir = project_dir
        self.process = None
        self._is_cancelled = False

    def run(self):
        try:
            creationflags = 0
            if sys.platform == "win32":
                creationflags = subprocess.CREATE_NO_WINDOW

            self.log_output.emit("Controllo presenza di PyInstaller nell'ambiente Python in uso...\n")

            # 1. Verifica se PyInstaller è già installato
            test_proc = subprocess.run(
                [sys.executable, "-m", "PyInstaller", "--version"],
                cwd=self.project_dir,
                capture_output=True,
                text=True,
                creationflags=creationflags
            )

            if test_proc.returncode != 0:
                self.log_output.emit("PyInstaller non trovato. Avvio installazione automatica con pip...\n")
                pip_proc = subprocess.Popen(
                    [sys.executable, "-m", "pip", "install", "pyinstaller"],
                    cwd=self.project_dir,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    universal_newlines=True,
                    creationflags=creationflags
                )
                for line in iter(pip_proc.stdout.readline, ''):
                    if line:
                        self.log_output.emit(line)
                    if self._is_cancelled:
                        pip_proc.terminate()
                        break
                pip_proc.stdout.close()
                pip_proc.wait()

                if self._is_cancelled:
                    self.build_finished.emit(False, "Operazione annullata dall'utente.", "")
                    return

            self.log_output.emit("\nAvvio compilazione dell'eseguibile standalone (.exe)...\n" + "=" * 60 + "\n")

            cmd = [
                sys.executable, "-m", "PyInstaller",
                "--noconsole",
                "--onefile",
                "--name", "EBells26",
                "--clean"
            ]

            # Includi file audio se presente nel progetto
            suono_path = os.path.join(self.project_dir, "bell_sound.mp3")
            if os.path.isfile(suono_path):
                cmd.extend(["--add-data", f"bell_sound.mp3;."])

            cmd.append(self.script_path)
            self.log_output.emit(f"Comando di build: {' '.join(cmd)}\n\n")

            self.process = subprocess.Popen(
                cmd,
                cwd=self.project_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                creationflags=creationflags
            )

            for line in iter(self.process.stdout.readline, ''):
                if line:
                    self.log_output.emit(line)
                if self._is_cancelled:
                    break

            self.process.stdout.close()
            ret = self.process.wait()

            if self._is_cancelled:
                self.build_finished.emit(False, "Compilazione annullata dall'utente.", "")
                return

            if ret == 0:
                dist_dir = os.path.join(self.project_dir, "dist")
                self.log_output.emit("\nCopia dei file ausiliari (.json, .mp3, .md) nella cartella 'dist'...\n")

                # Copia automatica dei file ausiliari affinché l'utente trovi tutto pronto
                file_da_copiare = [
                    "bell_sound.mp3", "parametri_campane.json", "diagram.json", 
                    "CABLAGGIO.md", "cablaggio.md", "README.md", "Upgrade_Codice.md",
                    "colori_led.json"
                ]
                for nome in file_da_copiare:
                    src = os.path.join(self.project_dir, nome)
                    dst = os.path.join(dist_dir, nome)
                    if os.path.isfile(src):
                        try:
                            shutil.copy2(src, dst)
                            self.log_output.emit(f"✔ Copiato nella cartella di output: {nome}\n")
                        except Exception as e:
                            self.log_output.emit(f"Avviso copia {nome}: {e}\n")

                # Crea un file leggimi di promemoria nella cartella dist
                try:
                    leggimi_path = os.path.join(dist_dir, "ISTRUZIONI.txt")
                    with open(leggimi_path, "w", encoding="utf-8") as f:
                        f.write(
                            "EBells26 - Istruzioni Eseguibile Standalone\n"
                            "===========================================\n\n"
                            "Per utilizzare l'eseguibile su un qualsiasi computer Windows:\n"
                            "1. Copia l'intera cartella 'dist' (o mantieni EBells26.exe assieme ai file .json, .mp3 e .md).\n"
                            "2. Il file parametri_campane.json contiene le caratteristiche fisiche personalizzate.\n"
                            "3. I file README.md, CABLAGGIO.md e Upgrade_Codice.md contengono la documentazione e i pin.\n"
                            "4. Avvia EBells26.exe facendo doppio click.\n"
                        )
                except Exception:
                    pass

                self.build_finished.emit(True, "File .exe creato ed estratto con successo!", dist_dir)
            else:
                self.build_finished.emit(False, f"Errore durante la compilazione (codice {ret}).", "")

        except Exception as e:
            self.log_output.emit(f"\nErrore imprevisto durante l'estrazione: {str(e)}\n")
            self.build_finished.emit(False, str(e), "")

    def annulla(self):
        self._is_cancelled = True
        if self.process:
            try:
                self.process.terminate()
            except Exception:
                pass


class DialogEstraiExe(QDialog):
    # Finestra modale con avanzamento, log e promemoria per i file .json necessari.
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Estrai Eseguibile (.exe)")
        self.resize(650, 450)
        self.dist_dir = ""
        self.annulla_callback = None
        self.in_corso = True

        layout = QVBoxLayout(self)

        self.lbl_stato = QLabel("<b>Creazione del pacchetto eseguibile (.exe) in corso...</b>")
        self.lbl_stato.setStyleSheet("font-size: 11pt;")
        layout.addWidget(self.lbl_stato)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setStyleSheet("QProgressBar { height: 16px; border-radius: 4px; text-align: center; }")
        layout.addWidget(self.progress_bar)

        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setStyleSheet(
            "background-color: #1e1e1e; color: #f0f0f0; font-family: Consolas, 'Courier New', monospace; "
            "font-size: 9pt; border-radius: 4px; padding: 6px;"
        )
        layout.addWidget(self.txt_log)

        # Riquadro di avviso per i file .json
        self.lbl_avviso = QLabel(
            "📌 <b>IMPORTANTE:</b> Per eseguire l'applicazione su qualsiasi computer, "
            "i file di configurazione <code>.json</code> (es. <code>parametri_campane.json</code>) "
            "e <code>bell_sound.mp3</code> devono trovarsi <b>nella stessa cartella del file .exe</b>.<br>"
            "<i>(I file sono stati copiati automaticamente nella cartella 'dist' insieme all'eseguibile).</i>"
        )
        self.lbl_avviso.setWordWrap(True)
        self.lbl_avviso.setStyleSheet(
            "background-color: #eff6ff; border: 1px solid #bfdbfe; border-radius: 6px; padding: 8px; color: #1e3a8a; font-size: 8.5pt;"
        )
        layout.addWidget(self.lbl_avviso)

        btn_layout = QHBoxLayout()
        self.btn_apri_cartella = QPushButton("📁 Apri cartella con .exe")
        self.btn_apri_cartella.setStyleSheet("font-weight: bold; padding: 6px 14px; background-color: #2563eb; color: white; border-radius: 4px;")
        self.btn_apri_cartella.setEnabled(False)
        self.btn_apri_cartella.clicked.connect(self.apri_cartella_destinazione)
        btn_layout.addWidget(self.btn_apri_cartella)

        btn_layout.addStretch()

        self.btn_azione = QPushButton("Annulla")
        self.btn_azione.setStyleSheet("font-weight: bold; padding: 6px 16px;")
        self.btn_azione.clicked.connect(self.azione_cliccata)
        btn_layout.addWidget(self.btn_azione)

        layout.addLayout(btn_layout)

    def append_log(self, text):
        self.txt_log.moveCursor(self.txt_log.textCursor().MoveOperation.End)
        self.txt_log.insertPlainText(text)
        self.txt_log.moveCursor(self.txt_log.textCursor().MoveOperation.End)

    def set_finito(self, successo, messaggio, dist_dir):
        self.in_corso = False
        self.dist_dir = dist_dir
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100 if successo else 0)

        if successo:
            self.lbl_stato.setText(f"<b style='color: #16a34a;'>✔ {messaggio}</b>")
            self.btn_apri_cartella.setEnabled(bool(dist_dir and os.path.isdir(dist_dir)))
        else:
            self.lbl_stato.setText(f"<b style='color: #dc2626;'>✖ {messaggio}</b>")

        self.btn_azione.setText("Chiudi")
        self.btn_azione.setEnabled(True)

    def apri_cartella_destinazione(self):
        if self.dist_dir and os.path.isdir(self.dist_dir):
            if hasattr(os, 'startfile'):
                os.startfile(self.dist_dir)
            else:
                subprocess.Popen(["explorer", self.dist_dir])

    def azione_cliccata(self):
        if self.in_corso:
            if self.annulla_callback:
                self.annulla_callback()
            self.lbl_stato.setText("<b style='color: #ea580c;'>Interruzione richiesta...</b>")
            self.btn_azione.setEnabled(False)
        else:
            self.accept()

    def closeEvent(self, event):
        if self.in_corso:
            risp = QMessageBox.question(
                self,
                "Conferma interruzione",
                "L'estrazione dell'eseguibile è ancora in corso.\nVuoi interromperla?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if risp == QMessageBox.StandardButton.Yes:
                if self.annulla_callback:
                    self.annulla_callback()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()


# ----------------------------------------------------------------------
# CONVERSIONE E GESTIONE PARAMETRI CAMPANE (Pannello di Controllo)
# ----------------------------------------------------------------------
PARAMETRI_JSON_FILE = os.path.join(BASE_DIR, "parametri_campane.json")

def calcola_parametri_campana(cfg):
    """Estrae i parametri human-friendly (rintocchi, angoli in gradi, periodo) dalla configurazione interna."""
    a_iniziale = cfg.get("aIniziale", 3.0 * PI / 180.0)
    a_bicchiere = cfg.get("aMinBicchiere", 165.0 * PI / 180.0)
    inc_a = max(1e-4, cfg.get("incrementoA", 10.0 * PI / 180.0))
    rintocchi_salita = max(1, int(round((a_bicchiere - a_iniziale) / inc_a)))

    a_distesa_deg = round(math.degrees(cfg.get("aMaxDistesa", 70.0 * PI / 180.0)), 1)
    a_bicchiere_deg = round(math.degrees(a_bicchiere), 1)

    omega0 = max(1e-4, cfg.get("omega0", 2.0 * PI / 1.5))
    rid = float(cfg.get("rapportoRiduzione", 4.0))
    fattore = 1.5 if rid > 3.0 else 2.0
    periodo_t = round((fattore * PI) / omega0, 2)

    k_forzato = max(1e-4, cfg.get("kSmorzamentoForzato", 0.1))
    semi_t = max(0.1, periodo_t / 2.0)
    rintocchi_calata = max(1, int(round(5.8 / (k_forzato * semi_t))))

    res = {
        "rintocchi_salita": rintocchi_salita,
        "a_distesa_deg": a_distesa_deg,
        "rintocchi_calata": rintocchi_calata,
        "a_bicchiere_deg": a_bicchiere_deg,
        "periodo_t": periodo_t,
        "riduzione": rid
    }
    if "nome" in cfg:
        res["nome"] = cfg["nome"]
    if "freq_hz" in cfg:
        res["freq_hz"] = int(cfg["freq_hz"])
    if "pins" in cfg:
        res["pins"] = cfg["pins"]
    return res

def applica_parametri_campana(cfg, params):
    """Applica i parametri modificati dal pannello di controllo alla configurazione della campana."""
    a_iniziale = cfg.get("aIniziale", 3.0 * PI / 180.0)
    a_bicchiere = math.radians(params["a_bicchiere_deg"])
    cfg["aMinBicchiere"] = a_bicchiere
    cfg["aMaxDistesa"] = math.radians(params["a_distesa_deg"])

    r_salita = max(1, int(params["rintocchi_salita"]))
    cfg["incrementoA"] = (a_bicchiere - a_iniziale) / float(r_salita)

    periodo_t = max(0.2, float(params["periodo_t"]))
    rid = float(params["riduzione"])
    cfg["rapportoRiduzione"] = rid
    fattore = 1.5 if rid > 3.0 else 2.0
    cfg["omega0"] = fattore * PI / periodo_t

    r_calata = max(1, int(params["rintocchi_calata"]))
    semi_t = periodo_t / 2.0
    cfg["kSmorzamentoForzato"] = 5.8 / (float(r_calata) * semi_t)
    cfg["kSmorzamentoNaturale"] = 0.01 if rid > 3.0 else 0.015
    if "nome" in params:
        cfg["nome"] = params["nome"]
    if "freq_hz" in params:
        cfg["freq_hz"] = int(params["freq_hz"])
    if "pins" in params:
        cfg["pins"] = params["pins"]

def crea_config_base_campana(id_campana=0):
    """Genera una configurazione fisica di default per una nuova campana."""
    def_freq = NOTE_FREQUENZE_DEFAULT[id_campana] if id_campana < len(NOTE_FREQUENZE_DEFAULT) else 659
    return {
        "nome": f"Campana {id_campana + 1}",
        "omega0": 1.5 * PI / 1.40,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 70.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 20.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.01,
        "kSmorzamentoForzato": 0.400,
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 4.0,
        "intervalloMinStepUs": 500,
        "freq_hz": def_freq
    }

def carica_parametri_salvati():
    """Carica i parametri precedentemente salvati in parametri_campane.json, se presenti."""
    if os.path.isfile(PARAMETRI_JSON_FILE):
        try:
            with open(PARAMETRI_JSON_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    while len(CAMPANE_CONFIG) < len(data):
                        CAMPANE_CONFIG.append(crea_config_base_campana(len(CAMPANE_CONFIG)))
                    while len(CAMPANE_CONFIG) > len(data):
                        CAMPANE_CONFIG.pop()
                    for i, p in enumerate(data):
                        if i < len(CAMPANE_CONFIG):
                            if "nome" not in p:
                                p["nome"] = f"Campana {i + 1}"
                            if "freq_hz" not in p:
                                p["freq_hz"] = NOTE_FREQUENZE_DEFAULT[i] if i < len(NOTE_FREQUENZE_DEFAULT) else 659
                            applica_parametri_campana(CAMPANE_CONFIG[i], p)
        except Exception as e:
            print(f"Avviso caricamento parametri: {e}")

def salva_file_parametri_json(tutti_params):
    """Salva la lista dei parametri nel file parametri_campane.json (principale e dist se presente)."""
    percorsi = [PARAMETRI_JSON_FILE]
    dist_json = os.path.join(BASE_DIR, "dist", "parametri_campane.json")
    if os.path.isfile(dist_json) and os.path.abspath(dist_json) != os.path.abspath(PARAMETRI_JSON_FILE):
        percorsi.append(dist_json)

    for p in percorsi:
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(tutti_params, f, indent=2)
        except Exception as e:
            print(f"Errore salvataggio {p}: {e}")

def aggiorna_file_campane_h(tutti_params):
    """Riscrive include/campane.h con i parametri aggiornati per consentire il flashing con PlatformIO."""
    c_path = os.path.join(BASE_DIR, "include", "campane.h")
    include_dir = os.path.dirname(c_path)
    if not os.path.isdir(include_dir):
        return

    note_frequenze = [880, 440, 523, 587, 784, 988]
    nomi_campane = [
        "Campana piccola — riduzione 4:1",
        "Campana grande — riduzione 2:1",
        "Campana 3 — NEMA 23 3 Nm, riduzione 2:1",
        "Campana 4 — NEMA 23 1.9 Nm, riduzione 2:1",
        "Campana 5 — NEMA 17, riduzione 4:1",
        "Campana 6 — NEMA 17, riduzione 4:1"
    ]

    blocchi = []
    for i, p in enumerate(tutti_params):
        freq = int(p.get("freq_hz", note_frequenze[i] if i < len(note_frequenze) else 659))
        rid = float(p["riduzione"])
        fattore_w = 1.5 if rid > 3.0 else 2.0
        periodo_t = float(p["periodo_t"])
        a_distesa = float(p["a_distesa_deg"])
        a_bicchiere = float(p["a_bicchiere_deg"])
        r_salita = max(1, int(p["rintocchi_salita"]))
        r_calata = max(1, int(p["rintocchi_calata"]))
        nome = p.get("nome", nomi_campane[i] if i < len(nomi_campane) else f"Campana {i+1} — riduzione {int(rid)}:1")
        
        inc_rad = (math.radians(a_bicchiere) - (3.0 * PI / 180.0)) / float(r_salita)
        inc_deg = math.degrees(inc_rad)
        k_forzato = 5.8 / (float(r_calata) * (periodo_t / 2.0))
        k_naturale = 0.01 if rid > 3.0 else 0.015

        blocco = f"""    // [{i}] {nome}, pendolo T={periodo_t:.2f} s
    {{
        200.0f,                      // passiGiroMotore
        {rid:.1f}f,                        // rapportoRiduzione
        {fattore_w:.1f}f * PI / {periodo_t:.2f}f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        {a_distesa:.1f}f * PI / 180.0f,         // aMaxDistesa
        {a_bicchiere:.1f}f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        {inc_deg:.2f}f * PI / 180.0f,          // incrementoA (~{r_salita} rintocchi salita)
        {k_naturale:.3f}f,                      // kSmorzamentoNaturale
        {k_forzato:.3f}f,                      // kSmorzamentoForzato (~{r_calata} rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        {freq}                          // freqToccoHz
    }}"""
        blocchi.append(blocco)

    header = """#pragma once

#ifndef PI
  #define PI 3.14159265358979323846f
#endif

struct ConfigCampana {
    float         passiGiroMotore;
    float         rapportoRiduzione;
    float         omega0;
    float         aIniziale;
    float         aMax;
    float         aMin;
    float         aMaxDistesa;
    float         aMinBicchiere;
    float         angoloSpinta;
    float         incrementoA;
    float         kSmorzamentoNaturale;
    float         kSmorzamentoForzato;
    unsigned long intervalloMinStepUs;
    float         aTocco;
    unsigned int  freqToccoHz;
};

static const ConfigCampana campane[] = {
""" + ",\n".join(blocchi) + "\n};\n"

    try:
        with open(c_path, "w", encoding="utf-8") as f:
            f.write(header)
    except Exception as e:
        print(f"Errore scrittura campane.h: {e}")

# Mappatura predefinita dei pin Arduino Mega 2560 per le campane aggiuntive (Idx >= 6)
PIN_DEFAULT_NUOVE_CAMPANE = [
    # Campana 7 (Idx 6)
    {"step": "D18", "dir": "D19", "en": "D20", "p1": "D21", "p2": "D22", "p3": "D23", "p4": "D24"},
    # Campana 8 (Idx 7)
    {"step": "D25", "dir": "D28", "en": "D29", "p1": "D30", "p2": "D31", "p3": "D34", "p4": "D35"},
    # Campana 9 (Idx 8)
    {"step": "D36", "dir": "D37", "en": "D42", "p1": "D43", "p2": "D47", "p3": "D48", "p4": "A14"},
]

def ottieni_pin_proposti_campana(id_campana):
    """Restituisce la mappatura pin di default per una nuova campana su Arduino Mega 2560."""
    idx_rel = id_campana - 6
    if 0 <= idx_rel < len(PIN_DEFAULT_NUOVE_CAMPANE):
        return dict(PIN_DEFAULT_NUOVE_CAMPANE[idx_rel])
    base = 18 + ((id_campana - 6) * 7) % 36
    return {
        "step": f"D{base}",
        "dir": f"D{base + 1}",
        "en": f"D{base + 2}",
        "p1": f"D{base + 3}",
        "p2": f"D{base + 4}",
        "p3": f"D{base + 5}",
        "p4": f"D{base + 6}"
    }

def trova_file_cablaggio():
    """Trova il percorso di CABLAGGIO.md verificando le varianti di maiuscole/minuscole."""
    for nome in ["CABLAGGIO.md", "cablaggio.md", "Cablaggio.md"]:
        p = os.path.join(BASE_DIR, nome)
        if os.path.isfile(p):
            return p
    return os.path.join(BASE_DIR, "CABLAGGIO.md")

def aggiorna_file_cablaggio_md(nuova_campana_idx, params, pins):
    """Aggiorna il file CABLAGGIO.md (e dist/CABLAGGIO.md se presente) con i pin assegnati alla nuova campana."""
    c_path = trova_file_cablaggio()
    if not os.path.isfile(c_path):
        return

    try:
        with open(c_path, "r", encoding="utf-8") as f:
            contenuto = f.read()

        num_campana = nuova_campana_idx + 1
        rid = int(params.get("riduzione", 4.0))
        motore = "NEMA 17" if rid > 3 else "NEMA 23"
        driver = "TB6600" if rid > 3 else "DM556T"

        step = pins.get("step", "D18")
        dir_p = pins.get("dir", "D19")
        en = pins.get("en", "D20")
        p1 = pins.get("p1", "D21")
        p2 = pins.get("p2", "D22")
        p3 = pins.get("p3", "D23")
        p4 = pins.get("p4", "D24")

        # 1. Aggiorna tabella panoramica (Sezione 1) se la riga non è già presente
        riga_check = f"| {nuova_campana_idx} |"
        if riga_check not in contenuto:
            nuova_riga = f"| {nuova_campana_idx} | Campana {num_campana} | {motore} | — | {driver} | {rid}:1 | Aggiunta da GUI |"
            idx_sec1 = contenuto.find("## 1. Panoramica")
            if idx_sec1 != -1:
                pos_div = contenuto.find("\n---", idx_sec1)
                if pos_div != -1:
                    idx_nl = contenuto.rfind("\n|", idx_sec1, pos_div)
                    if idx_nl != -1:
                        fine_riga = contenuto.find("\n", idx_nl + 1)
                        contenuto = contenuto[:fine_riga] + "\n" + nuova_riga + contenuto[fine_riga:]

        # 2. Aggiorna sezione mappatura (Sezione 2)
        sezione_check = f"### 🔔 Campana {num_campana} "
        if sezione_check not in contenuto:
            blocco_campana = f"""### 🔔 Campana {num_campana} (Idx {nuova_campana_idx}) — {motore} + {driver}, riduzione {rid}:1

| Funzione | Pin Mega | Destinazione | Note |
|---|---|---|---|
| STEP | **{step}** | {driver} `PUL+` (`PUL-` a GND) | Segnale passo (`PIN_STEP[{nuova_campana_idx}]`) |
| DIR | **{dir_p}** | {driver} `DIR+` (`DIR-` a GND) | Segnale direzione (`PIN_DIR[{nuova_campana_idx}]`) |
| EN | **{en}** | {driver} `ENA+` (`ENA-` a GND) | Sgancio di emergenza (`PIN_EN[{nuova_campana_idx}]`) |
| Pulsante P1 (DISTESA) | **{p1}** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P2 (SALITA) | **{p2}** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P3 (CONCERTO) | **{p3}** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P4 (CALATA) | **{p4}** | Pulsante verso GND | `INPUT_PULLUP` |
| *LED P1..P4* | *Solo GUI* | Visualizzati a schermo | Nessun pin fisico |

---

"""
            # Inserisce la nuova campana sotto le altre campane, PRIMA dei warning/note e dei servizi comuni
            pos_inserimento = -1
            idx_sec2 = contenuto.find("## 2. Mappatura")
            if idx_sec2 == -1:
                idx_sec2 = 0

            for marker in ["> [!NOTE]", "> [!WARNING]", "### 🎛️ Servizi Comuni"]:
                idx_m = contenuto.find(marker, idx_sec2)
                if idx_m != -1:
                    if pos_inserimento == -1 or idx_m < pos_inserimento:
                        pos_inserimento = idx_m

            if pos_inserimento != -1:
                contenuto = contenuto[:pos_inserimento] + blocco_campana + contenuto[pos_inserimento:]
            else:
                contenuto += "\n" + blocco_campana

        # Salva file principale
        with open(c_path, "w", encoding="utf-8") as f:
            f.write(contenuto)

        # Salva copia in dist/ se presente
        dist_path = os.path.join(BASE_DIR, "dist", os.path.basename(c_path))
        if os.path.isfile(dist_path):
            with open(dist_path, "w", encoding="utf-8") as f:
                f.write(contenuto)

    except Exception as e:
        print(f"Errore aggiornamento file cablaggio: {e}")

def rimuovi_campane_da_cablaggio_md(indici_rimossi):
    """Rimuove dal file CABLAGGIO.md (e dist/CABLAGGIO.md se presente) le sezioni e le righe relative alle campane eliminate."""
    c_path = trova_file_cablaggio()
    if not os.path.isfile(c_path):
        return

    try:
        with open(c_path, "r", encoding="utf-8") as f:
            contenuto = f.read()

        for idx in indici_rimossi:
            num = idx + 1
            # 1. Rimuove la riga dalla tabella panoramica Sezione 1
            righe = contenuto.splitlines()
            nuove_righe = []
            for r in righe:
                if (f"| {idx} |" in r and f"Campana {num}" in r) or (f"| {idx} |" in r and "Aggiunta da GUI" in r):
                    continue
                nuove_righe.append(r)
            contenuto = "\n".join(nuove_righe)

            # 2. Rimuove il blocco della campana da Sezione 2
            pattern_start = f"### 🔔 Campana {num}"
            pos_start = contenuto.find(pattern_start)
            if pos_start != -1:
                pos_sep = contenuto.find("\n---", pos_start)
                if pos_sep != -1:
                    pos_fine = pos_sep + 4
                    while pos_fine < len(contenuto) and contenuto[pos_fine] in ['\r', '\n']:
                        pos_fine += 1
                    contenuto = contenuto[:pos_start] + contenuto[pos_fine:]
                else:
                    pos_next = contenuto.find("\n### ", pos_start + 1)
                    if pos_next != -1:
                        contenuto = contenuto[:pos_start] + contenuto[pos_next + 1:]
                    else:
                        contenuto = contenuto[:pos_start]

        # Salva file principale
        with open(c_path, "w", encoding="utf-8") as f:
            f.write(contenuto)

        # Salva copia in dist/ se presente
        dist_path = os.path.join(BASE_DIR, "dist", os.path.basename(c_path))
        if os.path.isfile(dist_path):
            with open(dist_path, "w", encoding="utf-8") as f:
                f.write(contenuto)

    except Exception as e:
        print(f"Errore rimozione da cablaggio: {e}")

def genera_blocco_potenza_md(tutti_params):
    """Genera la sezione del bilancio di potenza a pieno regime e lo schema di cablaggio (1 o 2 alimentatori)."""
    tb6600 = []
    dm556t_3nm = []
    dm556t_1_9nm = []
    dm556t_altri = []

    for i, p in enumerate(tutti_params):
        num = i + 1
        rid = float(p.get("riduzione", 4.0))
        if i in [1, 2]:
            dm556t_3nm.append(num)
        elif i == 3:
            dm556t_1_9nm.append(num)
        elif rid > 3.0:
            tb6600.append(num)
        else:
            dm556t_altri.append(num)

    righe_tabella = []
    tot_w = 0.0
    tot_campane = len(tutti_params)

    if tb6600:
        w = len(tb6600) * 20.0
        a = w / 24.0
        tot_w += w
        camp_str = ", ".join(map(str, tb6600))
        righe_tabella.append(f"| **TB6600 / NEMA 17** (Camp. {camp_str}) | 1.5 A RMS | ~18 – 20 W | {len(tb6600)} | **~{w:.0f} W** | {a:.2f} A |")

    if dm556t_3nm:
        w = len(dm556t_3nm) * 45.0
        a = w / 24.0
        tot_w += w
        camp_str = ", ".join(map(str, dm556t_3nm))
        righe_tabella.append(f"| **DM556T / NEMA 23 3Nm** (Camp. {camp_str}) | 2.7 A RMS | ~40 – 45 W | {len(dm556t_3nm)} | **~{w:.0f} W** | {a:.2f} A |")

    if dm556t_1_9nm:
        w = len(dm556t_1_9nm) * 30.0
        a = w / 24.0
        tot_w += w
        camp_str = ", ".join(map(str, dm556t_1_9nm))
        righe_tabella.append(f"| **DM556T / NEMA 23 1.9Nm** (Camp. {camp_str}) | 2.1 A RMS | ~30 W | {len(dm556t_1_9nm)} | **~{w:.0f} W** | {a:.2f} A |")

    if dm556t_altri:
        w = len(dm556t_altri) * 40.0
        a = w / 24.0
        tot_w += w
        camp_str = ", ".join(map(str, dm556t_altri))
        righe_tabella.append(f"| **DM556T / NEMA 23** (Camp. {camp_str}) | 2.5 A RMS | ~40 W | {len(dm556t_altri)} | **~{w:.0f} W** | {a:.2f} A |")

    tot_a = tot_w / 24.0
    righe_tabella.append(f"| **TOTALE ({tot_campane} campane attive)** | — | — | **{tot_campane}** | **~{tot_w:.0f} W** | **~{tot_a:.2f} A** |")

    testo_tabella = "\n".join(righe_tabella)
    supera_singolo = tot_w > 240.0

    if not supera_singolo:
        margine = max(0.0, ((240.0 - tot_w) / 240.0) * 100.0)
        carico = 100.0 - margine
        blocco = f"""#### Bilancio di Potenza a Pieno Regime:
| Driver / Motore | Corrente Fase (DIP) | Potenza Asse (Elettrica + Meccanica) | Quantità | Potenza Totale | Corrente a 24V |
|---|---|---|---|---|---|
{testo_tabella}

* **Potenza disponibile (1 alimentatore 24V 10A)**: 24V × 10A = **240 W**
* **Potenza massima assorbita**: **~{tot_w:.0f} W**
* **Margine di sicurezza**: **{margine:.0f}%** (l'alimentatore lavora al {carico:.0f}% del suo carico nominale, garantendo bassa temperatura d'esercizio e assenza di trip termici).

---

### 🔌 Schema di Cablaggio con Alimentatore Unico 24V 10A

> [!CAUTION]
> **MAI collegare i driver a catena (Daisy-Chain)**: non portare i fili di alimentazione da un driver al successivo. Le commutazioni PWM ad alta frequenza genererebbero cadute di tensione e disturbi elettromagnetici.
> 
> Utilizzare sempre un **cablaggio a stella** mediante una morsettiera di distribuzione bipolare (+24V e GND).

```
                      ┌──────────────────────────────────────────────┐
                      │    ALIMENTATORE SWITCHING 24V 10A (240W)    │
                      │         [ +V (24V) ]       [ -V (GND) ]      │
                      └──────────────┬───────────────────┬───────────┘
                                     │ Cavo 2.5 mm²      │ Cavo 2.5 mm²
                                     ▼                   ▼
                      ┌──────────────────────────┐┌──────────────────────────┐
                      │ BARRA DISTRIBUZIONE +24V ││ BARRA DISTRIBUZIONE GND  │
                      └──────┬───┬───┬───┬───┬───┘└──────┬───┬───┬───┬───┬───┘
                             │   │   │   │   │   │       │   │   │   │   │   │   Fili 0.75-1.0 mm²
      ┌──────────────────────┘   │   │   │   │   └─┐     │   │   │   │   │   └──┐
      │  ┌───────────────────────┘   │   │   └─┐   │     │   │   │   │   └──┐   │
      │  │  ┌────────────────────────┘   └──┐  │   │     │   │   │   └──┐   │   │   │
      │  │  │                               │  │   │     │   │   └──┐   │   │   │   │
      ▼  ▼  ▼                               ▼  ▼   ▼     ▼   ▼   ▼  ▼   ▼   ▼   ▼   ▼
    ┌──────────┐                          ┌──────────┐   │   │   │  │   │   │   │   │
    │  TB6600  │                          │  DM556T  │   │   │   │  │   │   │   │   │
    │ VCC  GND │                          │  +V  GND │   │   │   │  │   │   │   │   │
    └──┬────┬──┘                          └──┬────┬──┘   │   │   │  │   │   │   │   │
       │    └────────────────────────────────┼────┼──────┘   │   │  │   │   │   │   │
       │                                     │    └──────────┘   │  │   │   │   │   │
       │                                     └───────────────────┼──┘   │   │   │   │
       └─────────────────────────────────────────────────────────┼──────┘   │   │   │
                                                                 │          │   │   │
                                        ┌────────────────────────┴──────────┴───┴─────┐
                                        │ COLLEGAMENTO GND COMUNE VERSO ARDUINO MEGA  │
                                        │       (Pin GND su Arduino Mega 2560)        │
                                        └─────────────────────────────────────────────┘
```

#### Regole fondamentali per il cablaggio a 24V:
1. **GND comune obbligatorio con Arduino**: Il polo negativo (GND / `-V`) dell'alimentatore a 24V deve essere collegato a uno dei pin **GND di Arduino Mega**. Questo è indispensabile per chiudere il circuito di riferimento dei segnali logici `STEP`, `DIR` ed `EN`.
2. **Sezione dei conduttori**:
   * Dorsale principale (dall'alimentatore alla morsettiera di distribuzione): cavo unipolare da **2.5 mm²** (adatto a correnti fino a 15–20A).
   * Derivazioni individuali (dalla morsettiera a ogni singolo driver): cavi da **0.75 - 1.0 mm²**.
3. **Alimentatore stabilizzato DC**: Usare esclusivamente alimentatori in corrente continua stabilizzata (**DC**), mai trasformatori in alternata pura (AC).
4. **DIP Switch "Half Current" attivato**:
   * Driver DM556T: impostare `SW4 = OFF` (Half Current). Quando la campana è ferma (in `RIPOSO` o a `BICCHIERE`), la corrente di fase si dimezza automaticamente, riducendo l'assorbimento dell'intero asse a soli 3–5 Watt.
5. **Arduino Mega indipendente**: Il Mega viene alimentato separatamente via USB dal PC o tramite jack DC esterno (7–9V), mai dall'uscita di potenza a 24V.
6. **MAI scollegare i motori sotto tensione**: Spegnere sempre l'alimentatore a 24V prima di scollegare o collegare i cavi a 4 poli dei motori passo-passo (scollegare una fase sotto carico distruggerebbe i MOSFET del driver).

---

"""
    else:
        metà = max(1, tot_campane // 2)
        blocco = f"""#### Bilancio di Potenza a Pieno Regime:
| Driver / Motore | Corrente Fase (DIP) | Potenza Asse (Elettrica + Meccanica) | Quantità | Potenza Totale | Corrente a 24V |
|---|---|---|---|---|---|
{testo_tabella}

* **Potenza totale richiesta**: **~{tot_w:.0f} W** ({tot_a:.2f} A @ 24V)
* **Capacità singolo alimentatore (24V 10A = 240W)**: **SUPERATA** (eccedenza di circa {tot_w - 240.0:.0f} W).
* **Configurazione necessaria**: **2 Alimentatori Switching da 24V 10A (240W ciascuno)**.

> [!WARNING]
> **ATTENZIONE: RICHIESTI 2 ALIMENTATORI 24V 10A**
> La potenza complessiva assorbita dalle {tot_campane} campane a pieno regime è di **~{tot_w:.0f} W** ({tot_a:.1f} A a 24V) e supera la capacità nominale di un singolo alimentatore da 240 W (24V 10A).
> È indispensabile collegare **DUE ALIMENTATORI da 24V 10A** suddividendo i driver in due rami separati (+24V_1 e +24V_2), mantenendo il **GND comune a stella verso Arduino Mega**, come mostrato nello schema seguente.

---

### 🔌 Schema di Cablaggio con 2 Alimentatori 24V 10A (GND Comune a Stella)

```
    ┌──────────────────────────────┐          ┌──────────────────────────────┐
    │  ALIMENTATORE 1: 24V 10A     │          │  ALIMENTATORE 2: 24V 10A     │
    │   [ +V (24V_1) ] [ -V (GND) ]│          │   [ +V (24V_2) ] [ -V (GND) ]│
    └────────┬──────────────┬──────┘          └────────┬──────────────┬──────┘
             │ Cavo 2.5 mm² │ Cavo 2.5 mm²             │ Cavo 2.5 mm² │ Cavo 2.5 mm²
             ▼              │                          ▼              │
    ┌──────────────────┐    │                 ┌──────────────────┐    │
    │ BARRA +24V_ALIM1 │    │                 │ BARRA +24V_ALIM2 │    │
    │ (Gruppo Driver A)│    │                 │ (Gruppo Driver B)│    │
    └────────┬─────────┘    │                 └────────┬─────────┘    │
             │              │                          │              │
      Ai driver Gruppo A    │                   Ai driver Gruppo B    │
      (Campane 1..{metà})        │                   (Campane {metà+1}..{tot_campane})       │
                            ▼                                         ▼
                   ┌─────────────────────────────────────────────────────────┐
                   │           BARRA COMUNE DI DISTRIBUZIONE GND             │
                   │              (STELLA DI MASSA UNIFICATA)                │
                   └──────────────────────────┬──────────────────────────────┘
                                              │ Cavo 2.5 mm² verso GND Arduino
                                              ▼
                               ┌─────────────────────────────┐
                               │ PIN GND SU ARDUINO MEGA 2560│
                               └─────────────────────────────┘
```

#### Regole fondamentali per il cablaggio con 2 Alimentatori:
1. **GND UNIFICATO A STELLA (Obbligatorio)**: I morsetti negativi (`-V` / GND) di **entrambi** gli alimentatori devono confluire sulla stessa barra di terra comune (stella di massa) collegata al pin **GND di Arduino Mega**. Senza questo riferimento comune, i segnali logici `STEP`, `DIR` ed `EN` non funzionerebbero.
2. **LINEE POSITIVE +24V SEPARATE (CRITICO)**: I poli positivi `+V` dei due alimentatori **NON DEVONO MAI ESSERE COLLEGATI IN PARALLELO TRA LORO**. Ogni alimentatore alimenta unicamente il proprio gruppo dedicato di driver (es. Alimentatore 1 per Campane 1–{metà}, Alimentatore 2 per Campane {metà+1}–{tot_campane}).
3. **Sezione dei conduttori**:
   * Dorsali di potenza (uscite alimentatori e bus GND): cavo unipolare da **2.5 mm²**.
   * Derivazioni individuali ai singoli driver: cavi da **0.75 - 1.0 mm²**.
4. **DIP Switch "Half Current" attivo**: impostare `SW4 = OFF` sui driver DM556T per dimezzare la corrente quando le campane sono ferme.
5. **Alimentazione Arduino Mega**: Mantenere Arduino Mega alimentato autonomamente via porta USB o presa jack esterna (7–9V), mai dalle linee a 24V.

---

"""

    return blocco, supera_singolo, tot_w, tot_a

def aggiorna_analisi_potenza_cablaggio(tutti_params):
    """Aggiorna il bilancio di potenza e lo schema di cablaggio (1 o 2 alimentatori) in CABLAGGIO.md e dist/CABLAGGIO.md."""
    c_path = trova_file_cablaggio()
    if not os.path.isfile(c_path):
        return False, 0.0, 0.0

    blocco_nuovo, supera_singolo, tot_w, tot_a = genera_blocco_potenza_md(tutti_params)

    try:
        with open(c_path, "r", encoding="utf-8") as f:
            contenuto = f.read()

        tag_inizio = "#### Bilancio di Potenza a Pieno Regime:"
        tag_fine = "## 6. Configurazione DIP Switch"

        pos_inizio = contenuto.find(tag_inizio)
        pos_fine = contenuto.find(tag_fine)

        if pos_inizio != -1 and pos_fine != -1:
            contenuto = contenuto[:pos_inizio] + blocco_nuovo + contenuto[pos_fine:]
            with open(c_path, "w", encoding="utf-8") as f:
                f.write(contenuto)

            dist_path = os.path.join(BASE_DIR, "dist", os.path.basename(c_path))
            if os.path.isfile(dist_path):
                with open(dist_path, "w", encoding="utf-8") as f:
                    f.write(contenuto)

        return supera_singolo, tot_w, tot_a
    except Exception as e:
        print(f"Errore aggiornamento potenza in cablaggio: {e}")
        return False, 0.0, 0.0


# ----------------------------------------------------------------------
# WIDGET E FINESTRA DEL PANNELLO DI CONTROLLO CARATTERISTICHE
# ----------------------------------------------------------------------
class PannelloParametriCampanaWidget(QFrame):
    # Riquadro di controllo per una singola campana: visualizza sagoma e parametri modificabili.
    def __init__(self, id_campana, params):
        super().__init__()
        self.id_campana = id_campana
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet("""
            QFrame {
                border: 2px solid #a0a0a0;
                border-radius: 8px;
                background: #f8f9fa;
            }
            QLabel {
                color: #1e293b;
                font-size: 8.5pt;
            }
        """)
        self.setMinimumWidth(185)
        self.setMaximumWidth(225)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.nome_campana = params.get("nome", f"Campana {id_campana + 1}")
        self.lbl_titolo = QLabel(f"<b>{self.nome_campana.upper()}</b>")
        self.lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_titolo.setStyleSheet("font-size: 11pt; color: #0f172a;")
        layout.addWidget(self.lbl_titolo)

        def_freq = NOTE_FREQUENZE_DEFAULT[id_campana] if id_campana < len(NOTE_FREQUENZE_DEFAULT) else 659
        freq_init = int(params.get("freq_hz", def_freq))
        self.lbl_freq_header = QLabel(f"{freq_init} Hz")
        self.lbl_freq_header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_freq_header.setStyleSheet("""
            QLabel {
                font-size: 8pt;
                color: #2563eb;
                font-weight: bold;
                background-color: #eff6ff;
                border: 1px solid #bfdbfe;
                border-radius: 4px;
                padding: 1px 6px;
            }
        """)
        layout.addWidget(self.lbl_freq_header, alignment=Qt.AlignmentFlag.AlignCenter)

        self.widget_grafico = WidgetCampana(dim_min=75, dim_max=105)
        layout.addWidget(self.widget_grafico, alignment=Qt.AlignmentFlag.AlignCenter)

        form = QFormLayout()
        form.setContentsMargins(0, 4, 0, 4)
        form.setSpacing(4)

        # 1. Rintocchi Salita
        self.spin_rintocchi_salita = QSpinBox()
        self.spin_rintocchi_salita.setRange(1, 100)
        self.spin_rintocchi_salita.setValue(params.get("rintocchi_salita", 10))
        self.spin_rintocchi_salita.setToolTip("Numero di oscillazioni per raggiungere la posizione a bicchiere")
        form.addRow("Rintocchi salita:", self.spin_rintocchi_salita)

        # 2. Angolo Distesa
        self.spin_angolo_distesa = QDoubleSpinBox()
        self.spin_angolo_distesa.setRange(10.0, 180.0)
        self.spin_angolo_distesa.setDecimals(1)
        self.spin_angolo_distesa.setSingleStep(5.0)
        self.spin_angolo_distesa.setSuffix("°")
        self.spin_angolo_distesa.setValue(params.get("a_distesa_deg", 70.0))
        self.spin_angolo_distesa.setToolTip("Ampiezza massima di oscillazione a regime nella sonata a distesa")
        form.addRow("Angolo distesa:", self.spin_angolo_distesa)

        # 3. Rintocchi Calata
        self.spin_rintocchi_calata = QSpinBox()
        self.spin_rintocchi_calata.setRange(1, 200)
        self.spin_rintocchi_calata.setValue(params.get("rintocchi_calata", 15))
        self.spin_rintocchi_calata.setToolTip("Numero di oscillazioni per l'arresto completo durante la calata")
        form.addRow("Rintocchi calata:", self.spin_rintocchi_calata)

        # 4. Angolo Bicchiere
        self.spin_angolo_bicchiere = QDoubleSpinBox()
        self.spin_angolo_bicchiere.setRange(90.0, 180.0)
        self.spin_angolo_bicchiere.setDecimals(1)
        self.spin_angolo_bicchiere.setSingleStep(1.0)
        self.spin_angolo_bicchiere.setSuffix("°")
        self.spin_angolo_bicchiere.setValue(params.get("a_bicchiere_deg", 165.0))
        self.spin_angolo_bicchiere.setToolTip("Angolo di blocco al punto morto superiore (a bicchiere)")
        form.addRow("Angolo bicchiere:", self.spin_angolo_bicchiere)

        # 5. Periodo T
        self.spin_periodo_t = QDoubleSpinBox()
        self.spin_periodo_t.setRange(0.40, 5.00)
        self.spin_periodo_t.setDecimals(2)
        self.spin_periodo_t.setSingleStep(0.05)
        self.spin_periodo_t.setSuffix(" s")
        self.spin_periodo_t.setValue(params.get("periodo_t", 1.40))
        self.spin_periodo_t.setToolTip("Periodo proprio del pendolo per piccole oscillazioni")
        form.addRow("Periodo T:", self.spin_periodo_t)

        # 6. Riduzione Meccanica
        self.combo_riduzione = QComboBox()
        self.combo_riduzione.addItems(["4:1", "2:1", "1:1"])
        rid_str = f"{int(params.get('riduzione', 4.0))}:1"
        idx = self.combo_riduzione.findText(rid_str)
        if idx >= 0:
            self.combo_riduzione.setCurrentIndex(idx)
        form.addRow("Riduzione:", self.combo_riduzione)

        # 7. Frequenza Tocco
        self.spin_frequenza = QSpinBox()
        self.spin_frequenza.setRange(100, 3000)
        self.spin_frequenza.setSingleStep(10)
        self.spin_frequenza.setSuffix(" Hz")
        self.spin_frequenza.setValue(freq_init)
        self.spin_frequenza.setToolTip("Frequenza audio del rintocco (buzzer/suono) in Hertz")
        self.spin_frequenza.valueChanged.connect(lambda v: self.lbl_freq_header.setText(f"{v} Hz"))
        form.addRow("Freq. tocco:", self.spin_frequenza)

        layout.addLayout(form)

        # Aggiorna graficamente l'inclinazione della campana quando cambia l'angolo distesa
        self.spin_angolo_distesa.valueChanged.connect(self._aggiorna_anteprima)
        self._aggiorna_anteprima(self.spin_angolo_distesa.value())

    def _aggiorna_anteprima(self, gradi):
        rad = math.radians(gradi)
        self.widget_grafico.set_theta(rad, rad)

    # Raccoglie i valori correnti impostati nei controlli della campana.
    def ottieni_parametri(self):
        rid_val = 4.0 if "4" in self.combo_riduzione.currentText() else (2.0 if "2" in self.combo_riduzione.currentText() else 1.0)
        p = {
            "nome": self.nome_campana,
            "rintocchi_salita": self.spin_rintocchi_salita.value(),
            "a_distesa_deg": self.spin_angolo_distesa.value(),
            "rintocchi_calata": self.spin_rintocchi_calata.value(),
            "a_bicchiere_deg": self.spin_angolo_bicchiere.value(),
            "periodo_t": self.spin_periodo_t.value(),
            "riduzione": rid_val
        }
        if hasattr(self, 'spin_frequenza'):
            p["freq_hz"] = self.spin_frequenza.value()
        return p

    # Carica e visualizza i parametri forniti nei controlli.
    def imposta_parametri(self, params):
        if "nome" in params:
            self.nome_campana = params["nome"]
            self.lbl_titolo.setText(f"<b>{self.nome_campana.upper()}</b>")
        self.spin_rintocchi_salita.setValue(params.get("rintocchi_salita", 10))
        self.spin_angolo_distesa.setValue(params.get("a_distesa_deg", 70.0))
        self.spin_rintocchi_calata.setValue(params.get("rintocchi_calata", 15))
        self.spin_angolo_bicchiere.setValue(params.get("a_bicchiere_deg", 165.0))
        self.spin_periodo_t.setValue(params.get("periodo_t", 1.40))
        rid_str = f"{int(params.get('riduzione', 4.0))}:1"
        idx = self.combo_riduzione.findText(rid_str)
        if idx >= 0:
            self.combo_riduzione.setCurrentIndex(idx)
        if hasattr(self, 'spin_frequenza'):
            def_freq = NOTE_FREQUENZE_DEFAULT[self.id_campana] if self.id_campana < len(NOTE_FREQUENZE_DEFAULT) else 659
            freq_v = int(params.get("freq_hz", def_freq))
            self.spin_frequenza.setValue(freq_v)
            self.lbl_freq_header.setText(f"{freq_v} Hz")
        self._aggiorna_anteprima(self.spin_angolo_distesa.value())


class FinestraPannelloControllo(QDialog):
    # Finestra pop-up contenente i pannelli caratteristiche delle 6 campane e i comandi di salvataggio.
    def __init__(self, parent=None, campane_simulate=None, on_salva_callback=None):
        super().__init__(parent)
        self.setWindowTitle("EBells26 - Pannello di Controllo Caratteristiche")
        self.resize(1180, 580)
        self.campane_simulate = campane_simulate
        self.on_salva_callback = on_salva_callback

        layout_master = QHBoxLayout(self)

        # 1. Zona sinistra: Area scrollabile con le 6 campane affiancate
        self.campane_layout = QHBoxLayout()
        self.campane_layout.setSpacing(8)
        self.campane_container = QWidget()
        self.campane_container.setLayout(self.campane_layout)
        
        scroll = QScrollArea()
        scroll.setWidget(self.campane_container)
        scroll.setWidgetResizable(True)
        layout_master.addWidget(scroll, stretch=1)

        self.widgets_parametri = []
        for i in range(len(CAMPANE_CONFIG)):
            p = calcola_parametri_campana(CAMPANE_CONFIG[i])
            w = PannelloParametriCampanaWidget(i, p)
            self.widgets_parametri.append(w)
            self.campane_layout.addWidget(w)

        # 2. Zona destra: Pannello di comando
        layout_destro = QVBoxLayout()
        layout_destro.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout_destro.setSpacing(10)

        lbl_titolo_destro = QLabel("<b>PANNELLO<br>CONTROLLO</b>")
        lbl_titolo_destro.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_titolo_destro.setStyleSheet("font-size: 11pt;")
        layout_destro.addWidget(lbl_titolo_destro)

        lbl_desc = QLabel("Modifica le caratteristiche fisiche e dinamiche delle campane.<br><br>"
                          "I parametri aggiornano la simulazione e vengono scritti nel firmware per il caricamento sulla scheda.")
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("color: #475569; font-size: 8.5pt;")
        lbl_desc.setFixedWidth(160)
        layout_destro.addWidget(lbl_desc)

        layout_destro.addSpacing(15)

        self.btn_salva = QPushButton("💾 Salva ed Applica")
        self.btn_salva.setMinimumHeight(44)
        self.btn_salva.setStyleSheet("background-color: #16a34a; color: white; font-weight: bold; font-size: 9.5pt; border-radius: 5px;")
        self.btn_salva.clicked.connect(self.salva_ed_applica)
        layout_destro.addWidget(self.btn_salva)

        self.btn_colori_led = QPushButton("🎨 Colori Led")
        self.btn_colori_led.setMinimumHeight(38)
        self.btn_colori_led.setStyleSheet("""
            QPushButton {
                background-color: #0284c7;
                color: white;
                font-weight: bold;
                font-size: 9pt;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #0369a1;
            }
        """)
        self.btn_colori_led.setToolTip("Personalizza i colori dei LED di stato (Salita, Distesa, Concerto, Calata)")
        self.btn_colori_led.clicked.connect(self.apri_dialog_colori_led)
        layout_destro.addWidget(self.btn_colori_led)

        self.btn_default = QPushButton("↺ Ripristina Default")
        self.btn_default.setMinimumHeight(38)
        self.btn_default.setStyleSheet("background-color: #64748b; color: white; font-weight: bold; font-size: 9pt; border-radius: 5px;")
        self.btn_default.clicked.connect(self.ripristina_default)
        layout_destro.addWidget(self.btn_default)

        layout_destro.addSpacing(10)

        self.btn_chiudi = QPushButton("Chiudi")
        self.btn_chiudi.setMinimumHeight(36)
        self.btn_chiudi.setStyleSheet("background-color: #e2e8f0; color: #1e293b; font-weight: bold; font-size: 9pt; border-radius: 5px;")
        self.btn_chiudi.clicked.connect(self.accept)
        layout_destro.addWidget(self.btn_chiudi)

        layout_master.addLayout(layout_destro)

    # Apre la finestra pop-up per personalizzare i colori dei LED di stato.
    def apri_dialog_colori_led(self):
        parent_mw = self.parent()
        def callback_salva(nuovi_colori):
            salva_colori_led(nuovi_colori)
            if parent_mw and hasattr(parent_mw, 'aggiorna_colori_tutte_campane'):
                parent_mw.aggiorna_colori_tutte_campane(nuovi_colori)
            QMessageBox.information(
                self,
                "Colori LED Aggiornati",
                "I colori dei LED sono stati aggiornati con successo nel quadro di comando!"
            )

        dialog = DialogColoriLed(self, on_salva_callback=callback_salva)
        dialog.exec()

    # Raccoglie i parametri da ciascun riquadro e invoca la callback di salvataggio.
    def salva_ed_applica(self):
        tutti_params = [w.ottieni_parametri() for w in self.widgets_parametri]
        if self.on_salva_callback:
            self.on_salva_callback(tutti_params)
        QMessageBox.information(
            self,
            "Parametri Salvati",
            "Caratteristiche delle campane aggiornate con successo!\n\n"
            "• I nuovi parametri sono attivi per la simulazione.\n"
            "• Il file include/campane.h è stato aggiornato.\n\n"
            "Puoi caricare il nuovo firmware sulla scheda tramite 'Carica codice'."
        )

    # Ripristina i valori predefiniti di fabbrica nei controlli di tutte le campane.
    def ripristina_default(self):
        risp = QMessageBox.question(
            self,
            "Ripristina Parametri",
            "Vuoi ripristinare i valori predefiniti di fabbrica per tutte le 6 campane?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if risp == QMessageBox.StandardButton.Yes:
            for i, w in enumerate(self.widgets_parametri):
                if i < len(CAMPANE_DEFAULT_CONFIG):
                    p = calcola_parametri_campana(CAMPANE_DEFAULT_CONFIG[i])
                    w.imposta_parametri(p)


# ----------------------------------------------------------------------
# DIALOG PERSONALIZZAZIONE COLORI LED (Salita, Distesa, Concerto, Calata)
# ----------------------------------------------------------------------
class DialogColoriLed(QDialog):
    """Finestra pop-up per personalizzare i colori dei LED di stato delle campane."""
    def __init__(self, parent=None, on_salva_callback=None):
        super().__init__(parent)
        self.setWindowTitle("EBells26 - Personalizzazione Colori LED")
        self.setFixedSize(520, 520)
        self.on_salva_callback = on_salva_callback

        # Copia di lavoro per anteprima e modifiche non definitive
        self.colori_temp = dict(COLORI_LED_ATTUALI)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        # Intestazione con titolo e spiegazione
        lbl_titolo = QLabel("<b>CONFIGURAZIONE COLORI LED</b>")
        lbl_titolo.setStyleSheet("font-size: 11.5pt; color: #0f172a;")
        lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_titolo)

        lbl_desc = QLabel(
            "Personalizza i colori dei LED per le diverse modalità operative delle campane.\n"
            "Puoi cliccare su ciascun colore o sul pulsante 'Scegli...' per selezionare qualsiasi tonalità."
        )
        lbl_desc.setStyleSheet("color: #475569; font-size: 8.5pt;")
        lbl_desc.setWordWrap(True)
        layout.addWidget(lbl_desc)

        # Riquadro Stati operativi e colori associati
        group = QGroupBox("Stati Operativi e Colori LED")
        group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 9pt;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                margin-top: 8px;
                padding-top: 12px;
                background: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 4px;
            }
        """)
        grid = QGridLayout(group)
        grid.setContentsMargins(14, 14, 14, 14)
        grid.setSpacing(10)

        # Intestazioni colonne della tabella
        lbl_h_stato = QLabel("<b>Modalità / Tasto</b>")
        lbl_h_led   = QLabel("<b>LED Acceso</b>")
        lbl_h_col   = QLabel("<b>Colore Attuale</b>")
        lbl_h_act   = QLabel("<b>Azione</b>")
        for h, c in [(lbl_h_stato, 0), (lbl_h_led, 1), (lbl_h_col, 2), (lbl_h_act, 3)]:
            h.setStyleSheet("color: #64748b; font-size: 8pt;")
            grid.addWidget(h, 0, c)

        self.stati_config = [
            ("salita", "Salita (P2)", "Rintocchi verso la posizione a bicchiere"),
            ("distesa", "Distesa (P1)", "Suono a distesa a pieno regime"),
            ("concerto", "Concerto (P3)", "Suono a concerto / bicchiere"),
            ("calata", "Calata (P4)", "Smorzamento e frenata della campana")
        ]

        self.swatches = {}
        self.led_previews = {}

        for row_idx, (chiave, nome_visibile, tooltip) in enumerate(self.stati_config, start=1):
            lbl_nome = QLabel(f"<b>{nome_visibile}</b>")
            lbl_nome.setToolTip(tooltip)
            lbl_nome.setStyleSheet("font-size: 9pt; color: #1e293b;")
            grid.addWidget(lbl_nome, row_idx, 0)

            # Preview LED (acceso e luminoso)
            led_prev = LedWidget(self.colori_temp.get(chiave, "gray"), diametro=22)
            led_prev.set_state(True)
            self.led_previews[chiave] = led_prev
            grid.addWidget(led_prev, row_idx, 1, alignment=Qt.AlignmentFlag.AlignCenter)

            # Swatch rettangolare cliccabile con nome / codice hex
            btn_swatch = QPushButton()
            btn_swatch.setFixedSize(120, 28)
            btn_swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_swatch.setToolTip("Clicca per selezionare un nuovo colore per questo stato")
            btn_swatch.clicked.connect(lambda checked, k=chiave: self.scegli_colore(k))
            self.swatches[chiave] = btn_swatch
            grid.addWidget(btn_swatch, row_idx, 2)

            # Pulsante esplicito Scegli Colore
            btn_scegli = QPushButton("🎨 Scegli...")
            btn_scegli.setFixedHeight(28)
            btn_scegli.setStyleSheet("""
                QPushButton {
                    background-color: #f1f5f9;
                    color: #1e293b;
                    font-size: 8.5pt;
                    font-weight: bold;
                    border: 1px solid #cbd5e1;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
                QPushButton:hover {
                    background-color: #e2e8f0;
                }
            """)
            btn_scegli.clicked.connect(lambda checked, k=chiave: self.scegli_colore(k))
            grid.addWidget(btn_scegli, row_idx, 3)

        layout.addWidget(group)

        # Temi rapidi preimpostati
        box_palette = QHBoxLayout()
        box_palette.setSpacing(6)
        lbl_pal = QLabel("<b>Temi rapidi:</b>")
        lbl_pal.setStyleSheet("color: #475569; font-size: 8.5pt;")
        box_palette.addWidget(lbl_pal)

        temi = [
            ("Predefiniti", {"salita": "orange", "distesa": "green", "concerto": "lightblue", "calata": "red"}),
            ("Brillante", {"salita": "#f59e0b", "distesa": "#10b981", "concerto": "#06b6d4", "calata": "#ef4444"}),
            ("Neon", {"salita": "#ffb703", "distesa": "#00f5d4", "concerto": "#7b2cbf", "calata": "#f72585"}),
            ("Pastello", {"salita": "#fdba74", "distesa": "#86efac", "concerto": "#93c5fd", "calata": "#fca5a5"})
        ]
        for nome_tema, dict_tema in temi:
            btn_t = QPushButton(nome_tema)
            btn_t.setFixedHeight(24)
            btn_t.setStyleSheet("""
                QPushButton {
                    background-color: #f8fafc;
                    color: #334155;
                    font-size: 8pt;
                    border: 1px solid #cbd5e1;
                    border-radius: 4px;
                    padding: 2px 8px;
                }
                QPushButton:hover {
                    background-color: #e2e8f0;
                    color: #0f172a;
                }
            """)
            btn_t.clicked.connect(lambda checked, t=dict_tema: self.applica_tema_rapido(t))
            box_palette.addWidget(btn_t)

        box_palette.addStretch()
        layout.addLayout(box_palette)

        # Checkbox sincronizzazione colori sui pulsanti fisici a schermo P1..P4
        self.chk_pulsanti = QCheckBox("Sincronizza i colori anche sui pulsanti di comando (P1..P4)")
        self.chk_pulsanti.setChecked(self.colori_temp.get("applica_a_pulsanti", True))
        self.chk_pulsanti.setStyleSheet("font-size: 8.5pt; color: #334155;")
        layout.addWidget(self.chk_pulsanti)

        # Barra inferiore: Reset, Annulla, Salva ed Applica
        layout_footer = QHBoxLayout()
        btn_reset = QPushButton("↺ Ripristina Default")
        btn_reset.setFixedHeight(32)
        btn_reset.setStyleSheet("""
            QPushButton {
                background-color: #64748b;
                color: #ffffff;
                font-weight: bold;
                font-size: 8.5pt;
                border-radius: 4px;
                padding: 4px 12px;
            }
            QPushButton:hover {
                background-color: #475569;
            }
        """)
        btn_reset.clicked.connect(self.ripristina_default)
        layout_footer.addWidget(btn_reset)

        layout_footer.addStretch()

        btn_annulla = QPushButton("Annulla")
        btn_annulla.setFixedSize(85, 32)
        btn_annulla.setStyleSheet("""
            QPushButton {
                background-color: #e2e8f0;
                color: #1e293b;
                font-weight: bold;
                font-size: 8.5pt;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #cbd5e1;
            }
        """)
        btn_annulla.clicked.connect(self.reject)
        layout_footer.addWidget(btn_annulla)

        btn_salva = QPushButton("💾 Salva ed Applica")
        btn_salva.setFixedHeight(32)
        btn_salva.setStyleSheet("""
            QPushButton {
                background-color: #16a34a;
                color: #ffffff;
                font-weight: bold;
                font-size: 8.5pt;
                border-radius: 4px;
                padding: 4px 16px;
            }
            QPushButton:hover {
                background-color: #15803d;
            }
        """)
        btn_salva.clicked.connect(self.salva_colori)
        layout_footer.addWidget(btn_salva)

        layout.addLayout(layout_footer)

        self.aggiorna_anteprime()

    def scegli_colore(self, chiave):
        col_attuale = QColor(self.colori_temp.get(chiave, "gray"))
        col_scelto = QColorDialog.getColor(col_attuale, self, f"Seleziona colore LED per {chiave.upper()}")
        if col_scelto.isValid():
            self.colori_temp[chiave] = col_scelto.name()
            self.aggiorna_anteprime()

    def applica_tema_rapido(self, tema_dict):
        self.colori_temp.update(tema_dict)
        self.aggiorna_anteprime()

    def ripristina_default(self):
        self.colori_temp.update(COLORI_LED_DEFAULT)
        self.chk_pulsanti.setChecked(True)
        self.aggiorna_anteprime()

    def aggiorna_anteprime(self):
        for chiave, _, _ in self.stati_config:
            col_str = self.colori_temp.get(chiave, "gray")
            qc = QColor(col_str)
            lum = qc.red() * 0.299 + qc.green() * 0.587 + qc.blue() * 0.114
            fg = "#ffffff" if lum < 140 else "#000000"

            if chiave in self.led_previews:
                self.led_previews[chiave].set_color(col_str)

            if chiave in self.swatches:
                hex_str = qc.name().upper()
                self.swatches[chiave].setText(f"{col_str.capitalize()} ({hex_str})")
                self.swatches[chiave].setStyleSheet(f"""
                    QPushButton {{
                        background-color: {col_str};
                        color: {fg};
                        font-weight: bold;
                        font-size: 8pt;
                        border: 1.5px solid #94a3b8;
                        border-radius: 4px;
                    }}
                """)

    def salva_colori(self):
        self.colori_temp["applica_a_pulsanti"] = self.chk_pulsanti.isChecked()
        if self.on_salva_callback:
            self.on_salva_callback(self.colori_temp)
        self.accept()


# ----------------------------------------------------------------------
# DIALOG RIORDINA CAMPANE
# ----------------------------------------------------------------------
class DialogRiordinaCampane(QDialog):
    """Finestra pop-up per riordinare la disposizione delle campane o scambiare posizioni."""
    def __init__(self, parent=None, campane_config=None, on_salva_callback=None):
        super().__init__(parent)
        self.setWindowTitle("EBells26 - Riordina Campane")
        self.resize(650, 520)
        self.setMinimumSize(560, 440)
        self.on_salva_callback = on_salva_callback

        # Copia di lavoro indipendente
        self.lista_originale = copy.deepcopy(campane_config if campane_config is not None else CAMPANE_CONFIG)
        self.lista_lavoro = copy.deepcopy(self.lista_originale)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header
        lbl_titolo = QLabel("<b>RIORDINA DISPOSIZIONE CAMPANE</b>")
        lbl_titolo.setStyleSheet("font-size: 11.5pt; color: #0f172a;")
        lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_titolo)

        lbl_desc = QLabel(
            "Trascina le campane nell'elenco per riordinarle, usa i pulsanti <b>▲ / ▼</b>, "
            "oppure seleziona due campane per scambiarne direttamente la posizione.<br>"
            "Al termine, premi <b>Salva impostazioni</b> per applicare le modifiche al quadro comandi."
        )
        lbl_desc.setStyleSheet("color: #475569; font-size: 8.5pt;")
        lbl_desc.setWordWrap(True)
        layout.addWidget(lbl_desc)

        # Layout centrale: Lista a sinistra, Pannello comandi e scambio a destra
        layout_centro = QHBoxLayout()
        layout_centro.setSpacing(14)

        # 1. Lista interattiva con Drag & Drop
        self.list_widget = QListWidget()
        self.list_widget.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.list_widget.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.list_widget.setStyleSheet("""
            QListWidget {
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                background-color: #ffffff;
                padding: 4px;
                font-size: 9.5pt;
            }
            QListWidget::item {
                border: 1px solid #e2e8f0;
                border-radius: 5px;
                padding: 8px 10px;
                margin: 3px 2px;
                background-color: #f8fafc;
                color: #0f172a;
            }
            QListWidget::item:hover {
                background-color: #f1f5f9;
                border-color: #94a3b8;
            }
            QListWidget::item:selected {
                background-color: #eff6ff;
                border-color: #3b82f6;
                color: #1d4ed8;
                font-weight: bold;
            }
        """)
        self.list_widget.model().rowsMoved.connect(self._on_rows_moved_drag_drop)
        self.list_widget.currentRowChanged.connect(self._aggiorna_stato_pulsanti_sposta)
        layout_centro.addWidget(self.list_widget, stretch=3)

        # 2. Pannello comandi a destra
        layout_destro = QVBoxLayout()
        layout_destro.setSpacing(10)

        # Gruppo Sposta selezione
        box_sposta = QGroupBox("Sposta Selezione")
        box_sposta.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 8.5pt;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                margin-top: 6px;
                padding-top: 10px;
                background: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 8px;
                padding: 0 4px;
            }
        """)
        lay_sposta = QVBoxLayout(box_sposta)
        lay_sposta.setSpacing(6)

        self.btn_su = QPushButton("▲ Sposta Su")
        self.btn_su.setFixedHeight(30)
        self.btn_su.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #1e293b;
                font-weight: bold;
                font-size: 8.5pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
            }
        """)
        self.btn_su.clicked.connect(self.sposta_su)
        lay_sposta.addWidget(self.btn_su)

        self.btn_giu = QPushButton("▼ Sposta Giù")
        self.btn_giu.setFixedHeight(30)
        self.btn_giu.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #1e293b;
                font-weight: bold;
                font-size: 8.5pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
            }
        """)
        self.btn_giu.clicked.connect(self.sposta_giu)
        lay_sposta.addWidget(self.btn_giu)

        layout_destro.addWidget(box_sposta)

        # Gruppo Scambia 2 campane
        box_scambia = QGroupBox("Scambia 2 Campane")
        box_scambia.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 8.5pt;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                margin-top: 6px;
                padding-top: 10px;
                background: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 8px;
                padding: 0 4px;
            }
        """)
        lay_scambia = QVBoxLayout(box_scambia)
        lay_scambia.setSpacing(6)

        self.combo_campana_a = QComboBox()
        self.combo_campana_b = QComboBox()
        self.combo_campana_a.setStyleSheet("padding: 3px; font-size: 8.5pt;")
        self.combo_campana_b.setStyleSheet("padding: 3px; font-size: 8.5pt;")
        lay_scambia.addWidget(QLabel("Prima campana:"))
        lay_scambia.addWidget(self.combo_campana_a)
        lay_scambia.addWidget(QLabel("Seconda campana:"))
        lay_scambia.addWidget(self.combo_campana_b)

        self.btn_scambia = QPushButton("⇄ Scambia Posizioni")
        self.btn_scambia.setFixedHeight(32)
        self.btn_scambia.setStyleSheet("""
            QPushButton {
                background-color: #0284c7;
                color: #ffffff;
                font-weight: bold;
                font-size: 8.5pt;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #0369a1;
            }
        """)
        self.btn_scambia.clicked.connect(self.scambia_campane)
        lay_scambia.addWidget(self.btn_scambia)

        layout_destro.addWidget(box_scambia)

        # Ordinamento rapido per frequenza (crescente / decrescente)
        box_rapido = QGroupBox("Ordinamento Rapido")
        box_rapido.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 8.5pt;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                margin-top: 6px;
                padding-top: 10px;
                background: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 8px;
                padding: 0 4px;
            }
        """)
        lay_rapido = QVBoxLayout(box_rapido)
        lay_rapido.setSpacing(6)

        btn_ordina_freq_asc = QPushButton("♪ Freq. Crescente (Grave → Acuto)")
        btn_ordina_freq_asc.setFixedHeight(26)
        btn_ordina_freq_asc.setStyleSheet("font-size: 8pt; background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 4px;")
        btn_ordina_freq_asc.clicked.connect(lambda: self.ordina_per_frequenza(crescente=True))
        lay_rapido.addWidget(btn_ordina_freq_asc)

        btn_ordina_freq_desc = QPushButton("♫ Freq. Decrescente (Acuto → Grave)")
        btn_ordina_freq_desc.setFixedHeight(26)
        btn_ordina_freq_desc.setStyleSheet("font-size: 8pt; background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 4px;")
        btn_ordina_freq_desc.clicked.connect(lambda: self.ordina_per_frequenza(crescente=False))
        lay_rapido.addWidget(btn_ordina_freq_desc)

        layout_destro.addWidget(box_rapido)
        layout_destro.addStretch()

        layout_centro.addLayout(layout_destro, stretch=2)
        layout.addLayout(layout_centro)

        # Footer con pulsanti azione
        layout_footer = QHBoxLayout()
        btn_reset = QPushButton("↺ Ripristina Originale")
        btn_reset.setFixedHeight(34)
        btn_reset.setStyleSheet("""
            QPushButton {
                background-color: #64748b;
                color: #ffffff;
                font-weight: bold;
                font-size: 8.5pt;
                border-radius: 4px;
                padding: 4px 12px;
            }
            QPushButton:hover {
                background-color: #475569;
            }
        """)
        btn_reset.clicked.connect(self.ripristina_originale)
        layout_footer.addWidget(btn_reset)

        layout_footer.addStretch()

        btn_annulla = QPushButton("Annulla")
        btn_annulla.setFixedSize(90, 34)
        btn_annulla.setStyleSheet("""
            QPushButton {
                background-color: #e2e8f0;
                color: #1e293b;
                font-weight: bold;
                font-size: 8.5pt;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #cbd5e1;
            }
        """)
        btn_annulla.clicked.connect(self.reject)
        layout_footer.addWidget(btn_annulla)

        self.btn_salva = QPushButton("💾 Salva impostazioni")
        self.btn_salva.setFixedHeight(34)
        self.btn_salva.setStyleSheet("""
            QPushButton {
                background-color: #16a34a;
                color: #ffffff;
                font-weight: bold;
                font-size: 9pt;
                border-radius: 4px;
                padding: 4px 18px;
            }
            QPushButton:hover {
                background-color: #15803d;
            }
        """)
        self.btn_salva.clicked.connect(self.salva_modifiche)
        layout_footer.addWidget(self.btn_salva)

        layout.addLayout(layout_footer)

        self.popola_interfaccia()

    def popola_interfaccia(self, riga_selezionata=0):
        """Ricarica la lista degli elementi e i menu a tendina secondo self.lista_lavoro."""
        self.list_widget.blockSignals(True)
        self.list_widget.clear()

        for idx, cfg in enumerate(self.lista_lavoro):
            nome = cfg.get("nome", f"Campana {idx + 1}")
            freq = cfg.get("freq_hz", NOTE_FREQUENZE_DEFAULT[idx] if idx < len(NOTE_FREQUENZE_DEFAULT) else 659)
            rid = int(cfg.get("rapportoRiduzione", 4.0))

            testo_item = (
                f"  [{idx + 1}]   {nome.upper()}   —   {freq} Hz   "
                f"(Riduzione {rid}:1)"
            )
            item = QListWidgetItem(testo_item)
            item.setData(Qt.ItemDataRole.UserRole, cfg)
            self.list_widget.addItem(item)

        if 0 <= riga_selezionata < self.list_widget.count():
            self.list_widget.setCurrentRow(riga_selezionata)

        self.list_widget.blockSignals(False)
        self._aggiorna_combobox_scambio()
        self._aggiorna_stato_pulsanti_sposta()

    def _aggiorna_combobox_scambio(self):
        self.combo_campana_a.blockSignals(True)
        self.combo_campana_b.blockSignals(True)
        self.combo_campana_a.clear()
        self.combo_campana_b.clear()

        for idx, cfg in enumerate(self.lista_lavoro):
            nome = cfg.get("nome", f"Campana {idx + 1}")
            freq = cfg.get("freq_hz", NOTE_FREQUENZE_DEFAULT[idx] if idx < len(NOTE_FREQUENZE_DEFAULT) else 659)
            descr = f"Pos. {idx + 1}: {nome} ({freq} Hz)"
            self.combo_campana_a.addItem(descr, idx)
            self.combo_campana_b.addItem(descr, idx)

        if self.combo_campana_b.count() > 1:
            self.combo_campana_b.setCurrentIndex(1)

        self.combo_campana_a.blockSignals(False)
        self.combo_campana_b.blockSignals(False)

    def _aggiorna_stato_pulsanti_sposta(self):
        row = self.list_widget.currentRow()
        count = self.list_widget.count()
        self.btn_su.setEnabled(row > 0)
        self.btn_giu.setEnabled(row >= 0 and row < count - 1)

    def _on_rows_moved_drag_drop(self):
        """Sincronizza self.lista_lavoro quando l'utente riordina gli elementi tramite drag & drop."""
        nuova_lista = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            cfg = item.data(Qt.ItemDataRole.UserRole)
            nuova_lista.append(cfg)
        self.lista_lavoro = nuova_lista
        self.popola_interfaccia(riga_selezionata=self.list_widget.currentRow())

    def sposta_su(self):
        row = self.list_widget.currentRow()
        if row <= 0:
            return
        self.lista_lavoro[row], self.lista_lavoro[row - 1] = self.lista_lavoro[row - 1], self.lista_lavoro[row]
        self.popola_interfaccia(riga_selezionata=row - 1)

    def sposta_giu(self):
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.lista_lavoro) - 1:
            return
        self.lista_lavoro[row], self.lista_lavoro[row + 1] = self.lista_lavoro[row + 1], self.lista_lavoro[row]
        self.popola_interfaccia(riga_selezionata=row + 1)

    def scambia_campane(self):
        idx_a = self.combo_campana_a.currentIndex()
        idx_b = self.combo_campana_b.currentIndex()
        if idx_a == idx_b or idx_a < 0 or idx_b < 0:
            return
        self.lista_lavoro[idx_a], self.lista_lavoro[idx_b] = self.lista_lavoro[idx_b], self.lista_lavoro[idx_a]
        self.popola_interfaccia(riga_selezionata=idx_b)

    def ordina_per_frequenza(self, crescente=True):
        self.lista_lavoro.sort(
            key=lambda cfg: cfg.get("freq_hz", 659),
            reverse=not crescente
        )
        self.popola_interfaccia(riga_selezionata=0)

    def ripristina_originale(self):
        self.lista_lavoro = copy.deepcopy(self.lista_originale)
        self.popola_interfaccia(riga_selezionata=0)

    def salva_modifiche(self):
        if self.on_salva_callback:
            self.on_salva_callback(self.lista_lavoro)
        self.accept()


# ----------------------------------------------------------------------
# DIALOG AGGIUNGI CAMPANA (Stessa grafica del pannello di controllo)
# ----------------------------------------------------------------------
class DialogAggiungiCampana(QDialog):
    # Finestra pop-up per aggiungere una nuova campana con la stessa grafica del pannello di controllo.
    def __init__(self, parent=None, id_nuova_campana=0, on_salva_callback=None):
        super().__init__(parent)
        self.setWindowTitle(f"EBells26 - Aggiungi Campana {id_nuova_campana + 1}")
        self.resize(520, 530)
        self.id_nuova_campana = id_nuova_campana
        self.on_salva_callback = on_salva_callback

        layout_master = QHBoxLayout(self)
        layout_master.setSpacing(14)
        layout_master.setContentsMargins(14, 14, 14, 14)

        # 1. Riquadro a sinistra: una sola campana con la stessa grafica del pannello di controllo
        note_frequenze = [880, 440, 523, 587, 784, 988]
        def_freq = note_frequenze[id_nuova_campana] if id_nuova_campana < len(note_frequenze) else 659
        default_params = {
            "rintocchi_salita": 10,
            "a_distesa_deg": 70.0,
            "rintocchi_calata": 20,
            "a_bicchiere_deg": 165.0,
            "periodo_t": 1.20,
            "riduzione": 4.0,
            "freq_hz": def_freq
        }
        self.widget_campana = PannelloParametriCampanaWidget(id_nuova_campana, default_params)
        layout_master.addWidget(self.widget_campana)

        # 2. Riquadro a destra: spiegazione, pin fisici e comandi di salvataggio
        layout_destro = QVBoxLayout()
        layout_destro.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout_destro.setSpacing(8)

        lbl_titolo = QLabel(f"<b>AGGIUNGI<br>CAMPANA {id_nuova_campana + 1}</b>")
        lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_titolo.setStyleSheet("font-size: 11pt; color: #0f172a;")
        layout_destro.addWidget(lbl_titolo)

        lbl_desc = QLabel(
            "Configura le caratteristiche fisiche e dinamiche.<br>"
            "I dati e i pin fisici verranno registrati in:<br>"
            "• <b>parametri_campane.json</b><br>"
            "• <b>include/campane.h</b><br>"
            "• <b>CABLAGGIO.md</b>"
        )
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("color: #475569; font-size: 8pt;")
        lbl_desc.setFixedWidth(230)
        layout_destro.addWidget(lbl_desc)

        # Gruppo selezione pin fisici Arduino Mega 2560
        self.pins_proposti = ottieni_pin_proposti_campana(id_nuova_campana)
        box_pin = QGroupBox("Pin Fisici Arduino Mega")
        box_pin.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 8.5pt;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                margin-top: 6px;
                padding-top: 8px;
                background: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 8px;
                padding: 0 4px;
            }
            QLabel {
                font-size: 7.5pt;
                color: #475569;
            }
            QLineEdit {
                border: 1px solid #94a3b8;
                border-radius: 3px;
                padding: 1px 3px;
                font-weight: bold;
                font-size: 8pt;
                color: #1e293b;
                background: #f8fafc;
                min-width: 38px;
                max-width: 48px;
                text-align: center;
            }
        """)
        form_pin = QFormLayout(box_pin)
        form_pin.setContentsMargins(6, 6, 6, 6)
        form_pin.setSpacing(3)

        # Step, Dir, En motore
        layout_mot = QHBoxLayout()
        self.edit_step = QLineEdit(self.pins_proposti["step"])
        self.edit_dir = QLineEdit(self.pins_proposti["dir"])
        self.edit_en = QLineEdit(self.pins_proposti["en"])
        layout_mot.addWidget(QLabel("ST:"))
        layout_mot.addWidget(self.edit_step)
        layout_mot.addWidget(QLabel("DI:"))
        layout_mot.addWidget(self.edit_dir)
        layout_mot.addWidget(QLabel("EN:"))
        layout_mot.addWidget(self.edit_en)
        form_pin.addRow("Motore:", layout_mot)

        # Pulsanti P1-P4
        layout_btn1 = QHBoxLayout()
        self.edit_p1 = QLineEdit(self.pins_proposti["p1"])
        self.edit_p2 = QLineEdit(self.pins_proposti["p2"])
        layout_btn1.addWidget(QLabel("P1:"))
        layout_btn1.addWidget(self.edit_p1)
        layout_btn1.addWidget(QLabel("P2:"))
        layout_btn1.addWidget(self.edit_p2)
        form_pin.addRow("P1 / P2:", layout_btn1)

        layout_btn2 = QHBoxLayout()
        self.edit_p3 = QLineEdit(self.pins_proposti["p3"])
        self.edit_p4 = QLineEdit(self.pins_proposti["p4"])
        layout_btn2.addWidget(QLabel("P3:"))
        layout_btn2.addWidget(self.edit_p3)
        layout_btn2.addWidget(QLabel("P4:"))
        layout_btn2.addWidget(self.edit_p4)
        form_pin.addRow("P3 / P4:", layout_btn2)

        layout_destro.addWidget(box_pin)

        layout_destro.addSpacing(10)

        self.btn_salva = QPushButton("💾 Salva ed Aggiungi")
        self.btn_salva.setMinimumHeight(42)
        self.btn_salva.setStyleSheet("""
            QPushButton {
                background-color: #16a34a;
                color: white;
                font-weight: bold;
                font-size: 9.5pt;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #15803d;
            }
        """)
        self.btn_salva.clicked.connect(self.salva_campana)
        layout_destro.addWidget(self.btn_salva)

        self.btn_annulla = QPushButton("Annulla")
        self.btn_annulla.setMinimumHeight(34)
        self.btn_annulla.setStyleSheet("""
            QPushButton {
                background-color: #e2e8f0;
                color: #1e293b;
                font-weight: bold;
                font-size: 9pt;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #cbd5e1;
            }
        """)
        self.btn_annulla.clicked.connect(self.reject)
        layout_destro.addWidget(self.btn_annulla)

        layout_master.addLayout(layout_destro)

    def salva_campana(self):
        nuovi_params = self.widget_campana.ottieni_parametri()
        nuovi_params["pins"] = {
            "step": self.edit_step.text().strip().upper(),
            "dir": self.edit_dir.text().strip().upper(),
            "en": self.edit_en.text().strip().upper(),
            "p1": self.edit_p1.text().strip().upper(),
            "p2": self.edit_p2.text().strip().upper(),
            "p3": self.edit_p3.text().strip().upper(),
            "p4": self.edit_p4.text().strip().upper()
        }
        if self.on_salva_callback:
            self.on_salva_callback(nuovi_params)
        self.accept()


# ----------------------------------------------------------------------
# MOTORE DI INTERPRETAZIONE FORMULE MATEMATICHE LATEX PER MARKDOWN
# ----------------------------------------------------------------------
def estrai_graffe_latex(s, start_pos):
    """Estrae il contenuto della prima coppia di parentesi graffe bilanciate {...} a partire da start_pos."""
    while start_pos < len(s) and s[start_pos].isspace():
        start_pos += 1
    if start_pos >= len(s):
        return None, start_pos
    if s[start_pos] != '{':
        if s[start_pos] == '\\':
            m = re.match(r'^\\[a-zA-Z]+', s[start_pos:])
            if m:
                return m.group(0), start_pos + len(m.group(0))
        return s[start_pos], start_pos + 1
    contatore = 0
    for i in range(start_pos, len(s)):
        if s[i] == '{':
            contatore += 1
        elif s[i] == '}':
            contatore -= 1
            if contatore == 0:
                return s[start_pos + 1:i], i + 1
    return s[start_pos + 1:], len(s)


def converti_contenuto_latex(expr, is_block=False):
    """Converte una stringa di codice matematico LaTeX in codice HTML/Unicode arricchito per visualizzatore."""
    if not expr:
        return ""

    expr = expr.strip()
    # Unescape entità HTML pre-esistenti se il testo proviene da toHtml()
    expr = expr.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')

    # 1. Gestione \mathbf{...} e \textbf{...} (Grassetto matematico) prima di text per propagare bold
    for cmd in [r"\mathbf", r"\textbf"]:
        while cmd in expr:
            idx = expr.find(cmd)
            txt, end_idx = estrai_graffe_latex(expr, idx + len(cmd))
            if txt is None:
                break
            sub_conv = converti_contenuto_latex(txt, is_block=is_block)
            expr = expr[:idx] + f"<b>{sub_conv}</b>" + expr[end_idx:]

    # 2. Gestione \mathit{...} e \textit{...} (Corsivo matematico esplicito)
    for cmd in [r"\mathit", r"\textit"]:
        while cmd in expr:
            idx = expr.find(cmd)
            txt, end_idx = estrai_graffe_latex(expr, idx + len(cmd))
            if txt is None:
                break
            sub_conv = converti_contenuto_latex(txt, is_block=is_block)
            expr = expr[:idx] + f"<i>{sub_conv}</i>" + expr[end_idx:]

    # 3. Gestione blocchi di testo letterale (\text{...}, \mathrm{...}, \operatorname{...})
    text_blocks = []
    def salva_text(txt):
        idx_t = len(text_blocks)
        # Sostituisci gli spazi interni con &nbsp; per impedire al rendering HTML di collassarli (es. "\text{ Volt}" -> "&nbsp;Volt")
        txt_safe = txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace(" ", "&nbsp;")
        text_blocks.append(f'<font face="Segoe UI, system-ui, sans-serif">{txt_safe}</font>')
        return f"@@TEXT_BLOCK_{idx_t}@@"

    for cmd in [r"\text", r"\mathrm", r"\operatorname"]:
        while cmd in expr:
            idx = expr.find(cmd)
            txt, end_idx = estrai_graffe_latex(expr, idx + len(cmd))
            if txt is None:
                break
            placeholder = salva_text(txt)
            expr = expr[:idx] + placeholder + expr[end_idx:]

    # 4. Frazioni \frac{num}{den}
    while r"\frac" in expr:
        idx = expr.find(r"\frac")
        num, end_num = estrai_graffe_latex(expr, idx + 5)
        if num is None:
            break
        den, end_den = estrai_graffe_latex(expr, end_num)
        if den is None:
            break
        num_c = converti_contenuto_latex(num, is_block=is_block)
        den_c = converti_contenuto_latex(den, is_block=is_block)
        if is_block:
            frac_html = (
                f'<table style="display:inline-table; border-collapse:collapse; vertical-align:middle; text-align:center; margin:0 4px;" border="0" cellpadding="0" cellspacing="0">'
                f'<tr><td align="center" style="border-bottom:1.5px solid #334155; padding:1px 4px; font-size:0.95em;">{num_c}</td></tr>'
                f'<tr><td align="center" style="padding:1px 4px; font-size:0.95em;">{den_c}</td></tr>'
                f'</table>'
            )
        else:
            frac_html = f"<sup>{num_c}</sup>&frasl;<sub>{den_c}</sub>"
        expr = expr[:idx] + frac_html + expr[end_den:]

    # 5. Radici quadrate \sqrt{...}
    while r"\sqrt" in expr:
        idx = expr.find(r"\sqrt")
        rad, end_rad = estrai_graffe_latex(expr, idx + 5)
        if rad is None:
            break
        rad_c = converti_contenuto_latex(rad, is_block=is_block)
        expr = expr[:idx] + f"&radic;({rad_c})" + expr[end_rad:]

    # 6. Mappa simboli matematici, lettere greche e spaziature
    simboli = {
        # Lettere greche minuscole
        r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ",
        r"\epsilon": "ε", r"\varepsilon": "ε", r"\zeta": "ζ", r"\eta": "η",
        r"\theta": "θ", r"\vartheta": "ϑ", r"\iota": "ι", r"\kappa": "κ",
        r"\lambda": "λ", r"\mu": "µ", r"\nu": "ν", r"\xi": "ξ",
        r"\pi": "π", r"\varpi": "ϖ", r"\rho": "ρ", r"\varrho": "ϱ",
        r"\sigma": "σ", r"\varsigma": "ς", r"\tau": "τ", r"\upsilon": "υ",
        r"\phi": "φ", r"\varphi": "ϕ", r"\chi": "χ", r"\psi": "ψ",
        r"\omega": "ω",
        # Lettere greche maiuscole
        r"\Gamma": "Γ", r"\Delta": "Δ", r"\Theta": "Θ", r"\Lambda": "Λ",
        r"\Xi": "Ξ", r"\Pi": "Π", r"\Sigma": "Σ", r"\Upsilon": "Υ",
        r"\Phi": "Φ", r"\Psi": "Ψ", r"\Omega": "Ω",
        # Operatori e relazioni matematiche
        r"\times": "×", r"\cdot": "·", r"\approx": "≈", r"\sim": "∼",
        r"\pm": "±", r"\mp": "∓", r"\le": "≤", r"\leq": "≤",
        r"\ge": "≥", r"\geq": "≥", r"\ne": "≠", r"\neq": "≠",
        r"\equiv": "≡", r"\cong": "≅",
        r"\infty": "∞", r"\partial": "∂", r"\nabla": "∇",
        r"\circ": "°", r"\degree": "°", r"\angle": "∠",
        r"\rightarrow": "→", r"\to": "→", r"\leftarrow": "←",
        r"\Rightarrow": "⇒", r"\Leftarrow": "⇐", r"\Leftrightarrow": "⇔",
        r"\sum": "∑", r"\prod": "∏", r"\int": "∫", r"\iint": "∬", r"\oint": "∮",
        r"\forall": "∀", r"\exists": "∃", r"\in": "∈", r"\notin": "∉",
        r"\subset": "⊂", r"\subseteq": "⊆", r"\cup": "∪", r"\cap": "∩",
        r"\cdots": "···", r"\ldots": "…", r"\vdots": "⋮", r"\ddots": "⋱",
        r"\bullet": "•",
        # Spaziature LaTeX
        r"\qquad": "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;",
        r"\quad": "&nbsp;&nbsp;&nbsp;&nbsp;",
        r"\,": "&nbsp;", r"\:": "&nbsp;", r"\;": "&nbsp;", r"\!": "",
        r"\%": "%", r"\$": "$", r"\&": "&", r"\_": "_",
        # Delimitatori
        r"\left(": "(", r"\right)": ")",
        r"\left[": "[", r"\right]": "]",
        r"\left\{": "{", r"\right\}": "}",
        r"\left|": "|", r"\right|": "|",
        r"\{": "{", r"\}": "}",
    }

    for k, v in simboli.items():
        expr = expr.replace(k, v)

    # 7. Funzioni matematiche standard (sin, cos, exp, log, min, max, ecc.)
    funzioni = [
        r"\sin", r"\cos", r"\tan", r"\cot", r"\sec", r"\csc",
        r"\arcsin", r"\arccos", r"\arctan",
        r"\sinh", r"\cosh", r"\tanh",
        r"\ln", r"\log", r"\exp", r"\max", r"\min", r"\lim", r"\det"
    ]
    for fn in funzioni:
        nome_fn = fn[1:]
        expr = re.sub(re.escape(fn) + r'(?![a-zA-Z])', f'<font face="Segoe UI, sans-serif">{nome_fn}</font>', expr)

    # 8. Gestione esponenti (^) e pedici (_)
    expr = re.sub(r'\^\{?°\}?', '°', expr)
    expr = re.sub(r'\^\{?(\d+)\}?', r'<sup>\1</sup>', expr)
    expr = re.sub(r'\^\{?([a-zA-Z\+\-]+)\}?', r'<sup>\1</sup>', expr)

    expr = re.sub(r'\_\{?(\d+)\}?', r'<sub>\1</sub>', expr)
    expr = re.sub(r'\_\{?([a-zA-Z\+\-]+)\}?', r'<sub>\1</sub>', expr)

    # 9. Corsivo per variabili latine isolate (es. dt, t, x, y, K, A) fuori dai tag HTML e blocchi testo
    parti = re.split(r'(<[^>]+>|@@TEXT_BLOCK_\d+@@)', expr)
    parti_proc = []
    for p in parti:
        if p.startswith('<') or p.startswith('@@TEXT_BLOCK_'):
            parti_proc.append(p)
        else:
            p_it = re.sub(r'\b([a-zA-Z]{1,2})\b', r'<i>\1</i>', p)
            parti_proc.append(p_it)
    expr = "".join(parti_proc)

    # 10. Ripristina i blocchi di testo letterale protetti
    for i, tb in enumerate(text_blocks):
        expr = expr.replace(f"@@TEXT_BLOCK_{i}@@", tb)

    return expr


def render_block_math_html(formula_raw):
    """Genera il blocco HTML per una formula a display centrata ($$...$$)."""
    formula_html = converti_contenuto_latex(formula_raw, is_block=True)
    return (
        '<div align="center" style="margin: 14px 0;">'
        '<table border="0" cellpadding="8" cellspacing="0" style="background-color: #f8fafc; border: 1.5px solid #cbd5e1; border-left: 5px solid #2563eb; border-radius: 6px; margin: 10px auto;">'
        '<tr><td align="center">'
        f'<font face="Cambria Math, STIX Two Math, Latin Modern Math, Times New Roman, serif" size="+1" color="#0f172a"><b>{formula_html}</b></font>'
        '</td></tr>'
        '</table>'
        '</div>'
    )


def render_inline_math_html(formula_raw, is_bold=False):
    """Genera l'HTML per una formula inline ($...$)."""
    formula_html = converti_contenuto_latex(formula_raw, is_block=False)
    return f'<font face="Cambria Math, STIX Two Math, Times New Roman, serif" color="#1e3a8a"><b>{formula_html}</b></font>'


def converti_markdown_in_html_con_formule(testo_md):
    """Converte Markdown in HTML interpretando tutte le formule matematiche LaTeX native."""
    if not testo_md:
        return ""

    # 1. Usa il parser Markdown nativo di Qt (QTextDocument) per convertire la struttura Markdown in HTML
    doc_temp = QTextDocument()
    doc_temp.setMarkdown(testo_md)
    html = doc_temp.toHtml()

    # 2. Proteggi i blocchi di codice <pre>...</pre> e <code>...</code>
    code_blocks = []
    def salva_code(m):
        idx = len(code_blocks)
        code_blocks.append(m.group(0))
        return f"@@CODE_SNIPPET_{idx}@@"

    html = re.sub(r'<pre[\s\S]*?<\/pre>', salva_code, html)
    html = re.sub(r'<code[\s\S]*?<\/code>', salva_code, html)

    # 3. Formule in blocco: <p>$$...$$</p> oppure $$...$$
    def render_block_match(m):
        formula_raw = m.group(1).strip()
        return render_block_math_html(formula_raw)

    html = re.sub(r'<p[^>]*>\s*\$\$([\s\S]+?)\$\$\s*<\/p>', render_block_match, html)
    html = re.sub(r'<p[^>]*>\s*\\\[([\s\S]+?)\\\]\s*<\/p>', render_block_match, html)
    html = re.sub(r'\$\$([\s\S]+?)\$\$', render_block_match, html)
    html = re.sub(r'\\\[([\s\S]+?)\\\]', render_block_match, html)

    # 4. Formule inline con bold: **$...$** o <b>$...$</b> o <span font-weight:700>$...$</span>
    def render_inline_bold(m):
        formula_raw = m.group(1).strip()
        if not formula_raw:
            return m.group(0)
        return render_inline_math_html(formula_raw, is_bold=True)

    def render_inline_std(m):
        formula_raw = m.group(1).strip()
        if not formula_raw:
            return m.group(0)
        return render_inline_math_html(formula_raw, is_bold=False)

    # Caso A: **$...$**
    html = re.sub(r'\*\*\$(?!\$)([^\$\n]+?)(?<!\$)\$\*\*', render_inline_bold, html)
    # Caso B: <b>$...$</b>
    html = re.sub(r'<b>\$(?!\$)([^\$\n]+?)(?<!\$)\$<\/b>', render_inline_bold, html)
    # Caso C: <span style="...font-weight:(?:bold|[6789]00)...">$...$</span>
    html = re.sub(r'(<span[^>]*font-weight:\s*(?:bold|[6789]00)[^>]*>)\s*\$(?!\$)([^\$\n]+?)(?<!\$)\$\s*(<\/span>)',
                  lambda m: m.group(1) + render_inline_bold(m) + m.group(3), html)
    # Caso D: $...$ standard o \(...\)
    html = re.sub(r'(?<!\$)\$(?!\$)([^\$\n]+?)(?<!\$)\$(?!\$)', render_inline_std, html)
    html = re.sub(r'\\\(([^\n]+?)\\\)', render_inline_std, html)

    # 5. Ripristina blocchi di codice originali
    for i, cb in enumerate(code_blocks):
        html = html.replace(f"@@CODE_SNIPPET_{i}@@", cb)

    return html


# ----------------------------------------------------------------------
# DIALOG VISUALIZZATORE DOCUMENTAZIONE MARKDOWN (.md)
# ----------------------------------------------------------------------
class DialogVisualizzaMarkdown(QDialog):
    """Finestra pop-up per la lettura della documentazione tecnica in formato Markdown (.md) con rendering formule LaTeX."""
    def __init__(self, titolo_sezione, nome_file, contenuto_md, percorso_file, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"EBells26 - Documentazione: {titolo_sezione} ({nome_file})")
        self.resize(850, 680)
        self.setMinimumSize(550, 420)

        self.contenuto_md_originale = contenuto_md
        self.contenuto_html_formule = converti_markdown_in_html_con_formule(contenuto_md)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        # Intestazione con info documento, toggle formule e campo di ricerca rapida
        layout_header = QHBoxLayout()
        lbl_info = QLabel(f"<b>Documento:</b> {nome_file} &nbsp;&nbsp;|&nbsp;&nbsp; <i>{percorso_file}</i>")
        lbl_info.setStyleSheet("color: #475569; font-size: 8.5pt;")
        layout_header.addWidget(lbl_info)
        layout_header.addStretch()

        # Pulsante Toggle interpretazione formule LaTeX
        self.btn_toggle_latex = QPushButton("📐 Formule: Attive")
        self.btn_toggle_latex.setCheckable(True)
        self.btn_toggle_latex.setChecked(True)
        self.btn_toggle_latex.setToolTip("Abilita o disabilita l'interpretazione grafica delle formule matematiche LaTeX ($...$ e $$...$$)")
        self.btn_toggle_latex.setFixedHeight(26)
        self.btn_toggle_latex.setStyleSheet("""
            QPushButton {
                background-color: #eff6ff;
                color: #1d4ed8;
                font-size: 8.5pt;
                font-weight: bold;
                border: 1px solid #bfdbfe;
                border-radius: 4px;
                padding: 2px 10px;
            }
            QPushButton:hover {
                background-color: #dbeafe;
            }
        """)
        self.btn_toggle_latex.clicked.connect(self.toggle_interpretazione_formule)
        layout_header.addWidget(self.btn_toggle_latex)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Cerca nel documento...")
        self.search_edit.setFixedWidth(180)
        self.search_edit.setStyleSheet("""
            QLineEdit {
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 8.5pt;
                background-color: #ffffff;
            }
            QLineEdit:focus {
                border-color: #2563eb;
            }
        """)
        self.search_edit.returnPressed.connect(self.cerca_nel_testo)
        layout_header.addWidget(self.search_edit)

        btn_cerca = QPushButton("Cerca")
        btn_cerca.setFixedHeight(26)
        btn_cerca.setStyleSheet("""
            QPushButton {
                background-color: #e2e8f0;
                color: #1e293b;
                font-size: 8.5pt;
                font-weight: bold;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 2px 10px;
            }
            QPushButton:hover {
                background-color: #cbd5e1;
            }
        """)
        btn_cerca.clicked.connect(self.cerca_nel_testo)
        layout_header.addWidget(btn_cerca)

        layout.addLayout(layout_header)

        # Visualizzatore Markdown / HTML
        self.browser = QTextBrowser()
        self.browser.setReadOnly(True)
        self.browser.setOpenExternalLinks(True)
        try:
            self.browser.setHtml(self.contenuto_html_formule)
        except Exception:
            self.browser.setMarkdown(contenuto_md)

        self.browser.setStyleSheet("""
            QTextBrowser {
                background-color: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 14px;
                font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
                font-size: 10pt;
                line-height: 1.6;
            }
        """)
        layout.addWidget(self.browser, stretch=1)

        # Barra inferiore con pulsante di chiusura
        layout_footer = QHBoxLayout()
        layout_footer.addStretch()

        btn_chiudi = QPushButton("Chiudi")
        btn_chiudi.setFixedSize(110, 32)
        btn_chiudi.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: #ffffff;
                font-size: 9pt;
                font-weight: bold;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #1d4ed8;
            }
        """)
        btn_chiudi.clicked.connect(self.accept)
        layout_footer.addWidget(btn_chiudi)

        layout.addLayout(layout_footer)

    def toggle_interpretazione_formule(self):
        """Alterna la visualizzazione tra formule matematiche interpretate graficamente e codice sorgente Markdown grezzo."""
        if self.btn_toggle_latex.isChecked():
            try:
                self.browser.setHtml(self.contenuto_html_formule)
            except Exception:
                self.browser.setMarkdown(self.contenuto_md_originale)
            self.btn_toggle_latex.setText("📐 Formule: Attive")
            self.btn_toggle_latex.setStyleSheet("""
                QPushButton {
                    background-color: #eff6ff;
                    color: #1d4ed8;
                    font-size: 8.5pt;
                    font-weight: bold;
                    border: 1px solid #bfdbfe;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
                QPushButton:hover {
                    background-color: #dbeafe;
                }
            """)
        else:
            try:
                self.browser.setMarkdown(self.contenuto_md_originale)
            except Exception:
                self.browser.setPlainText(self.contenuto_md_originale)
            self.btn_toggle_latex.setText("📐 Formule: Disattivate")
            self.btn_toggle_latex.setStyleSheet("""
                QPushButton {
                    background-color: #f1f5f9;
                    color: #64748b;
                    font-size: 8.5pt;
                    font-weight: bold;
                    border: 1px solid #cbd5e1;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
                QPushButton:hover {
                    background-color: #e2e8f0;
                }
            """)

    def cerca_nel_testo(self):
        query = self.search_edit.text().strip()
        if not query:
            return
        trovato = self.browser.find(query)
        if not trovato:
            # Riparte dall'inizio se non trova occorrenze in avanti
            cursor = self.browser.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            self.browser.setTextCursor(cursor)
            self.browser.find(query)


# ----------------------------------------------------------------------
# FINESTRA PRINCIPALE
# ----------------------------------------------------------------------
class MainWindow(QMainWindow):
    # Inizializza la finestra principale, il layout master e tenta la connessione seriale (o attiva offline).
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EBells26 - Quadro di Comando (Auto-Detect)")
        
        self.campane_widgets = {}
        self.campane_simulate = {}
        self.is_offline = False
        self.serial_thread = None
        self.timer_fisica = None
        self.upload_thread = None
        self.dialog_upload = None

        carica_parametri_salvati()
        carica_colori_led()
        try:
            aggiorna_analisi_potenza_cablaggio([calcola_parametri_campana(c) for c in CAMPANE_CONFIG])
        except Exception:
            pass

        # --- SETUP LAYOUT MASTER ---
        widget_centrale = QWidget()
        layout_root = QVBoxLayout(widget_centrale)
        layout_root.setContentsMargins(8, 6, 8, 8)
        layout_root.setSpacing(6)

        # Barra superiore (posizionata in alto a sinistra sotto al titolo della finestra "EBells26..")
        layout_top = QHBoxLayout()
        layout_top.setContentsMargins(0, 0, 0, 0)
        layout_top.setSpacing(6)

        # Pulsante Impostazioni con menu a tendina (ridotto)
        self.btn_impostazioni = QPushButton("⚙ Impostazioni")
        self.btn_impostazioni.setFixedHeight(26)
        self.btn_impostazioni.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #334155;
                font-weight: bold;
                font-size: 8.5pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 2px 10px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
                border-color: #94a3b8;
            }
        """)

        # Menu a tendina per le impostazioni
        self.menu_impostazioni = QMenu(self)
        self.menu_impostazioni.setStyleSheet("""
            QMenu {
                background-color: #ffffff;
                color: #1e293b;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 4px;
                font-size: 9pt;
            }
            QMenu::item {
                padding: 6px 20px 6px 10px;
                border-radius: 3px;
            }
            QMenu::item:selected {
                background-color: #2563eb;
                color: #ffffff;
            }
        """)

        self.azione_carica_codice = self.menu_impostazioni.addAction("Carica codice")
        self.azione_carica_codice.triggered.connect(self.avvia_caricamento_codice)

        self.azione_pannello_controllo = self.menu_impostazioni.addAction("Pannello di controllo")
        self.azione_pannello_controllo.triggered.connect(self.apri_pannello_controllo)

        self.azione_aggiungi_campana = self.menu_impostazioni.addAction("Aggiungi campana")
        self.azione_aggiungi_campana.triggered.connect(self.apri_dialog_aggiungi_campana)

        self.azione_rimuovi_campana = self.menu_impostazioni.addAction("Rimuovi campana")
        self.azione_rimuovi_campana.triggered.connect(lambda: self.attiva_modalita_rimozione(True))

        self.azione_riordina_campane = self.menu_impostazioni.addAction("Riordina campane")
        self.azione_riordina_campane.triggered.connect(self.apri_dialog_riordina_campane)

        self.azione_estrai_exe = self.menu_impostazioni.addAction("Estrai .exe")
        self.azione_estrai_exe.triggered.connect(self.avvia_estrazione_exe)

        self.btn_impostazioni.setMenu(self.menu_impostazioni)
        layout_top.addWidget(self.btn_impostazioni)

        # Pulsante Info con menu a tendina (ridotto)
        self.btn_info = QPushButton("ℹ Info")
        self.btn_info.setFixedHeight(26)
        self.btn_info.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #334155;
                font-weight: bold;
                font-size: 8.5pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 2px 10px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
                border-color: #94a3b8;
            }
        """)

        # Menu a tendina per Info
        self.menu_info = QMenu(self)
        self.menu_info.setStyleSheet("""
            QMenu {
                background-color: #ffffff;
                color: #1e293b;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 4px;
                font-size: 9pt;
            }
            QMenu::item {
                padding: 6px 20px 6px 10px;
                border-radius: 3px;
            }
            QMenu::item:selected {
                background-color: #2563eb;
                color: #ffffff;
            }
        """)

        self.azione_info_intro = self.menu_info.addAction("Introduzione")
        self.azione_info_intro.triggered.connect(lambda: self.mostra_documento_md("README.md", "Introduzione"))

        self.azione_info_cablaggio = self.menu_info.addAction("Cablaggio")
        self.azione_info_cablaggio.triggered.connect(lambda: self.mostra_documento_md("CABLAGGIO.md", "Cablaggio"))

        self.azione_info_codice = self.menu_info.addAction("Codice")
        self.azione_info_codice.triggered.connect(lambda: self.mostra_documento_md("Upgrade_Codice.md", "Codice"))

        self.menu_info.addSeparator()
        self.azione_info_altro = self.menu_info.addAction("Altro...")
        self.azione_info_altro.triggered.connect(self.apri_file_documento_personalizzato)

        self.btn_info.setMenu(self.menu_info)
        layout_top.addWidget(self.btn_info)

        layout_top.addStretch()
        layout_root.addLayout(layout_top)

        # Layout orizzontale principale per affiancare campane e pannello destro
        layout_master = QHBoxLayout()

        # 1. Zona sinistra: Area scrollabile per le campane (disposte orizzontalmente)
        self.campane_layout = QHBoxLayout()
        self.campane_layout.setSpacing(6)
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

        # Contenitore per la modalità Rimozione Campane (visibile solo quando attiva)
        self.frame_rimozione = QFrame()
        self.frame_rimozione.setStyleSheet("""
            QFrame {
                border: 2px dashed #dc2626;
                border-radius: 6px;
                background-color: #fef2f2;
                padding: 4px;
            }
        """)
        layout_rimozione = QVBoxLayout(self.frame_rimozione)
        layout_rimozione.setContentsMargins(6, 6, 6, 6)
        layout_rimozione.setSpacing(6)

        lbl_rimozione_titolo = QLabel("<b>RIMOZIONE<br>CAMPANE</b>")
        lbl_rimozione_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_rimozione_titolo.setStyleSheet("color: #dc2626; font-size: 8.5pt;")
        layout_rimozione.addWidget(lbl_rimozione_titolo)

        self.lbl_rimozione_conteggio = QLabel("Clicca sulla ✕\ndi una campana")
        self.lbl_rimozione_conteggio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_rimozione_conteggio.setStyleSheet("color: #7f1d1d; font-size: 8pt;")
        layout_rimozione.addWidget(self.lbl_rimozione_conteggio)

        self.btn_salva_rimozione = QPushButton("Salva modifiche")
        self.btn_salva_rimozione.setMinimumHeight(32)
        self.btn_salva_rimozione.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_salva_rimozione.setStyleSheet("""
            QPushButton {
                background-color: #dc2626;
                color: #ffffff;
                font-weight: bold;
                font-size: 8.5pt;
                border-radius: 4px;
                padding: 4px;
            }
            QPushButton:hover {
                background-color: #b91c1c;
            }
        """)
        self.btn_salva_rimozione.clicked.connect(self.conferma_e_rimuovi_campane_selezionate)
        layout_rimozione.addWidget(self.btn_salva_rimozione)

        self.btn_annulla_rimozione = QPushButton("Annulla")
        self.btn_annulla_rimozione.setMinimumHeight(26)
        self.btn_annulla_rimozione.setStyleSheet("""
            QPushButton {
                background-color: #e2e8f0;
                color: #334155;
                font-weight: bold;
                font-size: 8pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #cbd5e1;
            }
        """)
        self.btn_annulla_rimozione.clicked.connect(lambda: self.attiva_modalita_rimozione(False))
        layout_rimozione.addWidget(self.btn_annulla_rimozione)

        self.frame_rimozione.setVisible(False)
        layout_destro.addSpacing(10)
        layout_destro.addWidget(self.frame_rimozione)

        layout_master.addLayout(layout_destro)
        layout_root.addLayout(layout_master, stretch=1)
        
        self.setCentralWidget(widget_centrale)
        self.aggiorna_led_sgancio(False) # Inizializza colore LED

        self.resize(850, 550) # Leggermente più larga per far spazio al pannello

        port = self.trova_arduino_port()
        connesso = False
        if port:
            connesso = self.connetti_seriale(port)

        if not connesso:
            self.attiva_modalita_offline()

    # Scansiona le porte COM disponibili cercando VID/PID noti o descrizioni compatibili con Arduino.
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

    # Crea e dispone orizzontalmente i riquadri di controllo per il numero specificato di campane.
    def crea_campane_dinamicamente(self, num_campane, forza=False):
        if not forza and len(self.campane_widgets) == num_campane:
            return  # Già create: evita la distruzione periodica e lo sfarfallio ogni 5s
        while self.campane_layout.count():
            item = self.campane_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.campane_widgets.clear()

        # Calcola scala proporzionale in base al numero di campane
        # Con 2 campane: scala = 1.0; con 6 campane: scala ≈ 0.63
        if num_campane <= 2:
            scala = 1.0
        elif num_campane == 3:
            scala = 0.88
        elif num_campane == 4:
            scala = 0.78
        elif num_campane == 5:
            scala = 0.70
        else:
            scala = max(0.50, 3.8 / num_campane)

        for i in range(num_campane):
            cfg_i = CAMPANE_CONFIG[i] if i < len(CAMPANE_CONFIG) else {}
            nome_i = cfg_i.get("nome", f"Campana {i + 1}")
            freq_i = int(cfg_i.get("freq_hz", NOTE_FREQUENZE_DEFAULT[i] if i < len(NOTE_FREQUENZE_DEFAULT) else 659))
            pw = PannelloCampanaWidget(i, self.dispatch_comando, scala=scala, nome_campana=nome_i, freq_hz=freq_i)
            self.campane_widgets[i] = pw
            self.campane_layout.addWidget(pw)
            
            if self.is_offline:
                cfg_idx = min(i, len(CAMPANE_CONFIG) - 1)  # evita IndexError se num_campane > config
                self.campane_simulate[i] = CampanaSimulata(cfg_idx)
                
        # Dimensioni ideali per contenere tutte le campane senza tagli o scroll
        largh_pannello = int(240 * scala)
        w_target = largh_pannello * num_campane + 160
        h_target = int(520 * max(0.72, scala))
        self.resize(min(1440, max(700, w_target)), min(650, max(390, h_target)))

    # Inoltra la pressione di un pulsante alla campana simulata (offline) o via seriale (hardware).
    def dispatch_comando(self, ig, cmd):
        if self.is_offline:
            # Se siamo offline e i motori sono sganciati, ignora la pressione dei tasti
            if self.stato_sgancio_simulato:
                return
                
            if ig in self.campane_simulate:
                self.campane_simulate[ig].elabora_comando(cmd)
        else:
            self.serial_thread.send_cmd(ig, cmd)

    # Timer a 50Hz per la simulazione offline: aggiorna la fisica, verifica i tocchi e rinfresca la GUI.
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

    # Aggiorna lo stato di sgancio e inoltra le coordinate angolari a ciascun pannello campana.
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

    # Imposta lo stile grafico (acceso rosso o spento grigio) per il LED di sgancio globale.
    def aggiorna_led_sgancio(self, attivo):
        if attivo:
            # LED Rosso Acceso
            self.led_sgancio.setStyleSheet("background-color: red; border-radius: 10px; border: 2px solid darkred;")
        else:
            # LED Spento
            self.led_sgancio.setStyleSheet("background-color: lightgray; border-radius: 10px; border: 1px solid gray;")

    # Gestisce il click sul pulsante di sgancio/riaggancio (hardware o offline).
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

    # Tenta di aprire la connessione seriale con Arduino sulla porta indicata.
    def connetti_seriale(self, port):
        for tentativo in range(3):
            try:
                self.serial_thread = SerialThread(port)
                self.serial_thread.data_received.connect(self.aggiorna_stato_generale)
                self.serial_thread.num_campanes_received.connect(self.crea_campane_dinamicamente)
                self.serial_thread.start()
                self.setWindowTitle(f"EBells26 - Connesso ({port})")
                self.is_offline = False
                if hasattr(self, 'timer_fisica') and self.timer_fisica and self.timer_fisica.isActive():
                    self.timer_fisica.stop()
                self.campane_simulate.clear()
                return True
            except Exception:
                time.sleep(0.5)
        return False

    # Attiva la modalità offline con fisica simulata (metronomo interno a 50Hz).
    def attiva_modalita_offline(self):
        print("Nessun hardware rilevato (o disconnesso). Avvio motore fisico simulato (Offline).")
        self.setWindowTitle("EBells26 - SIMULAZIONE OFFLINE")
        self.is_offline = True
        if not self.campane_widgets:
            self.crea_campane_dinamicamente(len(CAMPANE_CONFIG))
        if self.timer_fisica is None:
            self.timer_fisica = QTimer(self)
            self.timer_fisica.timeout.connect(self.tick_fisica_simulata)
        if not self.timer_fisica.isActive():
            self.timer_fisica.start(20)

    # Avvia la procedura di compilazione e caricamento del firmware con PlatformIO.
    def avvia_caricamento_codice(self):
        if hasattr(self, 'upload_thread') and self.upload_thread is not None and self.upload_thread.isRunning():
            QMessageBox.warning(self, "Operazione in corso", "Un caricamento firmware è già in corso.")
            return

        pio_exe = trova_eseguibile_pio()
        if not pio_exe:
            risp = QMessageBox.question(
                self,
                "PlatformIO Non Trovato",
                "Impossibile individuare automaticamente l'eseguibile di PlatformIO ('pio.exe').\n\n"
                "Vuoi selezionare manualmente il percorso del file eseguibile?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if risp == QMessageBox.StandardButton.Yes:
                file_scelto, _ = QFileDialog.getOpenFileName(
                    self,
                    "Seleziona pio.exe",
                    os.path.expanduser("~"),
                    "Eseguibile (*pio*.exe pio);;Tutti i file (*.*)"
                )
                if file_scelto and os.path.isfile(file_scelto):
                    salva_percorso_pio(file_scelto)
                    pio_exe = file_scelto
                else:
                    return
            else:
                return

        # Arresta il thread seriale se aperto per liberare la porta COM
        era_connesso = False
        if hasattr(self, 'serial_thread') and self.serial_thread is not None and self.serial_thread.isRunning():
            print("Chiusura porta seriale per consentire il flashing del microcontrollore...")
            self.serial_thread.stop()
            self.serial_thread = None
            era_connesso = True

        project_dir = BASE_DIR

        self.upload_thread = UploadThread(pio_exe, project_dir)
        self.dialog_upload = DialogCaricamento(self)
        self.dialog_upload.annulla_callback = self.annulla_caricamento

        self.upload_thread.log_output.connect(self.dialog_upload.append_log)
        self.upload_thread.upload_finished.connect(
            lambda ok, msg: self.gestisci_fine_upload(ok, msg, era_connesso)
        )

        self.upload_thread.start()
        self.dialog_upload.show()

    # Richiede l'interruzione del processo di upload attivo.
    def annulla_caricamento(self):
        if hasattr(self, 'upload_thread') and self.upload_thread is not None:
            self.upload_thread.annulla()

    # Gestisce il termine dell'upload (successo o errore) e programma la riconnessione alla scheda.
    def gestisci_fine_upload(self, ok, msg, era_connesso):
        self.dialog_upload.set_finito(ok, msg)
        if ok:
            self.dialog_upload.append_log("\n>>> Firmware caricato con successo! Inizializzazione della scheda in corso...\n")
            # Attende 1.5 secondi per il riavvio del bootloader prima di cercare la seriale
            QTimer.singleShot(1500, self.tenta_riconnessione_dopo_upload)
        else:
            self.dialog_upload.append_log(f"\n>>> {msg}\n")
            if era_connesso:
                self.dialog_upload.append_log(">>> Tentativo di ripristino connessione precedente...\n")
                QTimer.singleShot(500, self.tenta_riconnessione_dopo_upload)

    # Cerca la porta seriale della scheda dopo l'upload e stabilisce la comunicazione.
    def tenta_riconnessione_dopo_upload(self):
        port = self.trova_arduino_port()
        if port and self.connetti_seriale(port):
            print(f"Scheda riconnessa con successo su {port}.")
            if hasattr(self, 'dialog_upload') and self.dialog_upload and self.dialog_upload.isVisible():
                self.dialog_upload.append_log(f">>> Connessione seriale stabilita con successo su {port}!\n")
        else:
            print("Scheda non rilevata dopo il caricamento. Rimanendo in offline.")
            if hasattr(self, 'dialog_upload') and self.dialog_upload and self.dialog_upload.isVisible():
                self.dialog_upload.append_log(">>> ATTENZIONE: Porta seriale Arduino non rilevata o occupata.\n>>> La GUI rimane in modalità offline (sarà possibile ritentare o ricaricare).\n")
            if not self.serial_thread or not self.serial_thread.isRunning():
                self.attiva_modalita_offline()

    # Apre la finestra pop-up del Pannello di Controllo per visualizzare e modificare le caratteristiche delle campane.
    def apri_pannello_controllo(self):
        dialog = FinestraPannelloControllo(
            self,
            campane_simulate=self.campane_simulate,
            on_salva_callback=self.salva_e_applica_parametri
        )
        dialog.exec()

    # Salva i parametri modificati dal pannello di controllo, aggiorna la simulazione, il file JSON e include/campane.h.
    def salva_e_applica_parametri(self, tutti_params):
        for i, params in enumerate(tutti_params):
            if i < len(CAMPANE_CONFIG):
                applica_parametri_campana(CAMPANE_CONFIG[i], params)
                if i in self.campane_simulate:
                    campana = self.campane_simulate[i]
                    campana.cfg = CAMPANE_CONFIG[i]
                    campana.passi_per_rad = (campana.cfg["passiGiroMotore"] * campana.microstepping * campana.cfg["rapportoRiduzione"]) / (2.0 * PI)
                    campana.intervallo_min_step_us = max(campana.cfg["intervalloMinStepUs"] / campana.microstepping, 40.0)
                    campana.max_step_rate = min(1e6 / campana.intervallo_min_step_us, 20000.0)

        # Salva su file JSON per persistenza tra riavvii (e in dist se presente)
        salva_file_parametri_json(tutti_params)

        # Aggiorna include/campane.h per consentire a PlatformIO di compilare il nuovo firmware
        aggiorna_file_campane_h(tutti_params)

        # Aggiorna bilancio di potenza nel cablaggio
        aggiorna_analisi_potenza_cablaggio(tutti_params)

    # Aggiorna i colori dei LED e pulsanti su tutti i riquadri delle campane visibili nella finestra principale.
    def aggiorna_colori_tutte_campane(self, nuovi_colori):
        for pw in self.campane_widgets.values():
            pw.aggiorna_colori_led(nuovi_colori)

    # Apre la finestra pop-up per aggiungere una nuova campana con la stessa grafica del pannello di controllo.
    def apri_dialog_aggiungi_campana(self):
        id_nuova = len(CAMPANE_CONFIG)
        dialog = DialogAggiungiCampana(
            self,
            id_nuova_campana=id_nuova,
            on_salva_callback=self.aggiungi_nuova_campana
        )
        dialog.exec()

    # Registra la nuova campana in memoria, nei file JSON e nel file include/campane.h.
    def aggiungi_nuova_campana(self, nuovi_params):
        nuova_cfg = crea_config_base_campana()
        applica_parametri_campana(nuova_cfg, nuovi_params)
        CAMPANE_CONFIG.append(nuova_cfg)

        # Raccoglie tutti i parametri attuali
        tutti_params = [calcola_parametri_campana(cfg) for cfg in CAMPANE_CONFIG]
        tutti_params[-1] = nuovi_params

        # 1. Salva nei file JSON (parametri_campane.json e dist/parametri_campane.json se presente)
        salva_file_parametri_json(tutti_params)

        # 2. Salva in include/campane.h
        aggiorna_file_campane_h(tutti_params)

        # 3. Aggiorna CABLAGGIO.md (e dist/CABLAGGIO.md se presente) con i pin fisici assegnati
        nuovo_id = len(CAMPANE_CONFIG) - 1
        pins = nuovi_params.get("pins", ottieni_pin_proposti_campana(nuovo_id))
        aggiorna_file_cablaggio_md(nuovo_id, nuovi_params, pins)

        # 4. Aggiorna analisi di potenza in CABLAGGIO.md e verifica se serve un secondo alimentatore
        supera_singolo, tot_w, tot_a = aggiorna_analisi_potenza_cablaggio(tutti_params)

        # 5. Aggiorna runtime simulazione offline se attiva
        if self.is_offline:
            self.campane_simulate[nuovo_id] = CampanaSimulata(nuovo_id)

        # 6. Aggiorna interfaccia grafica principale mostrando la nuova campana
        self.crea_campane_dinamicamente(len(CAMPANE_CONFIG), forza=True)

        QMessageBox.information(
            self,
            "Campana Aggiunta",
            f"Campana {nuovo_id + 1} aggiunta con successo!\n\n"
            "• Parametri salvati in parametri_campane.json\n"
            "• File include/campane.h aggiornato\n"
            f"• File CABLAGGIO.md aggiornato con i pin assegnati:\n"
            f"  - STEP: {pins.get('step', '-')}, DIR: {pins.get('dir', '-')}, EN: {pins.get('en', '-')}\n"
            f"  - Pulsanti: P1={pins.get('p1', '-')}, P2={pins.get('p2', '-')}, P3={pins.get('p3', '-')}, P4={pins.get('p4', '-')}\n"
            f"• Bilancio potenza aggiornato: ~{tot_w:.0f} W (~{tot_a:.2f} A @ 24V)\n"
            "• Nuova campana integrata nel quadro di comando e nella simulazione fisica.\n\n"
            "Puoi ora controllarla direttamente dalla finestra principale\n"
            "o caricare il nuovo firmware sulla scheda tramite 'Carica codice'."
        )

        # Se la nuova potenza supera quella di un singolo alimentatore (240W), avvisa con pop-up warning
        if supera_singolo:
            eccedenza = tot_w - 240.0
            QMessageBox.warning(
                self,
                "Alimentatore Aggiuntivo Richiesto!",
                f"⚠️ ATTENZIONE: POTENZA ECCESSIVA PER UN SINGOLO ALIMENTATORE!\n\n"
                f"Con l'aggiunta di Campana {nuovo_id + 1}, la potenza complessiva richiesta a pieno regime è salita a ~{tot_w:.0f} W (~{tot_a:.2f} A a 24V).\n"
                f"Un singolo alimentatore da 24V 10A (240 W) non è più sufficiente (+{eccedenza:.0f} W oltre la potenza nominale).\n\n"
                "⚡ AZIONE RICHIESTA:\n"
                "1. È necessario aggiungere un SECONDO ALIMENTATORE da 24V 10A.\n"
                "2. Consulta il file CABLAGGIO.md (dal pulsante 'Info ➔ Cablaggio') per visionare il nuovo:\n"
                "   'Schema di Cablaggio con 2 Alimentatori 24V 10A (GND Comune a Stella)'\n\n"
                "⚠️ AVVERTENZA: Non collegare mai le linee positive +24V in parallelo tra loro! Mantenere i rami positivi separati e unire unicamente i riferimenti GND verso Arduino Mega."
            )

    # Attiva o disattiva la modalità visiva di rimozione campane
    def attiva_modalita_rimozione(self, attiva=True):
        self.frame_rimozione.setVisible(attiva)
        for w in self.campane_widgets.values():
            w.set_modalita_rimozione(attiva)
            w.on_selezione_rimozione_callback = self._on_campana_rimozione_selezionata
        self.aggiorna_stato_rimozione()

    def _on_campana_rimozione_selezionata(self, id_campana, selezionata):
        self.aggiorna_stato_rimozione()

    def aggiorna_stato_rimozione(self):
        selezionati = [i for i, w in self.campane_widgets.items() if w.is_selezionata_per_rimozione()]
        n = len(selezionati)
        if n == 0:
            self.lbl_rimozione_conteggio.setText("Clicca sulla ✕\ndi una campana")
            self.btn_salva_rimozione.setText("Salva modifiche")
        elif n == 1:
            self.lbl_rimozione_conteggio.setText("<b>1</b> campana\nselezionata")
            self.btn_salva_rimozione.setText("Salva modifiche (1)")
        else:
            self.lbl_rimozione_conteggio.setText(f"<b>{n}</b> campane\nselezionate")
            self.btn_salva_rimozione.setText(f"Salva modifiche ({n})")

    # Verifica la selezione e richiede conferma all'utente prima di procedere con l'eliminazione
    def conferma_e_rimuovi_campane_selezionate(self):
        selezionati = [i for i, w in self.campane_widgets.items() if w.is_selezionata_per_rimozione()]
        if not selezionati:
            QMessageBox.information(
                self,
                "Nessuna selezione",
                "Non hai selezionato alcuna campana da rimuovere.\n"
                "Clicca sulla '✕' in alto a destra nel riquadro delle campane che desideri eliminare."
            )
            return

        if len(selezionati) >= len(CAMPANE_CONFIG):
            QMessageBox.warning(
                self,
                "Operazione non consentita",
                "Non puoi rimuovere tutte le campane.\n"
                "Il campanile deve contenere almeno una campana configurata."
            )
            return

        nomi_campane = [f"Campana {i + 1}" for i in sorted(selezionati)]
        elenco = "\n".join([f"• {nome}" for nome in nomi_campane])

        risp = QMessageBox.question(
            self,
            "Conferma Rimozione Campane",
            f"Sei sicuro di voler rimuovere le seguenti campane?\n\n{elenco}\n\n"
            "Questa operazione rimuoverà definitivamente i parametri, aggiornerà il codice sorgente "
            "(include/campane.h) e rimuoverà le relative voci da CABLAGGIO.md.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if risp != QMessageBox.StandardButton.Yes:
            return

        self.esegui_rimozione_campane(selezionati)

    # Rimuove le campane selezionate da memoria, JSON, include/campane.h e CABLAGGIO.md
    def esegui_rimozione_campane(self, indici_da_rimuovere):
        indici_ordinati = sorted(indici_da_rimuovere, reverse=True)
        nomi_campane = [f"Campana {i + 1}" for i in sorted(indici_da_rimuovere)]

        # 1. Rimuove da CAMPANE_CONFIG
        for idx in indici_ordinati:
            if 0 <= idx < len(CAMPANE_CONFIG):
                del CAMPANE_CONFIG[idx]

        # 2. Aggiorna parametri salvati in parametri_campane.json (e dist/ se presente)
        try:
            with open(PARAMETRI_JSON_FILE, "r", encoding="utf-8") as f:
                lista_params = json.load(f)
        except Exception:
            lista_params = [calcola_parametri_campana(cfg) for cfg in CAMPANE_CONFIG]

        if isinstance(lista_params, list):
            for idx in indici_ordinati:
                if 0 <= idx < len(lista_params):
                    del lista_params[idx]
        else:
            lista_params = [calcola_parametri_campana(cfg) for cfg in CAMPANE_CONFIG]

        salva_file_parametri_json(lista_params)

        # 3. Aggiorna include/campane.h
        aggiorna_file_campane_h(lista_params)

        # 4. Aggiorna CABLAGGIO.md (e dist/CABLAGGIO.md se presente)
        rimuovi_campane_da_cablaggio_md(indici_da_rimuovere)
        supera_singolo, tot_w, tot_a = aggiorna_analisi_potenza_cablaggio(lista_params)

        # 5. Aggiorna simulazione offline se attiva
        if self.is_offline:
            self.campane_simulate = {i: CampanaSimulata(i) for i in range(len(CAMPANE_CONFIG))}

        # 6. Ricrea l'interfaccia grafica principale con le campane rimanenti
        self.crea_campane_dinamicamente(len(CAMPANE_CONFIG), forza=True)

        # 7. Disattiva modalità rimozione
        self.attiva_modalita_rimozione(False)

        QMessageBox.information(
            self,
            "Campane Rimosse",
            f"Campane rimosse con successo: {', '.join(nomi_campane)}\n\n"
            "• File parametri_campane.json aggiornato\n"
            "• File include/campane.h aggiornato\n"
            f"• File CABLAGGIO.md aggiornato (nuovo bilancio di potenza: ~{tot_w:.0f} W / {tot_a:.2f} A)\n"
            "• Quadro di comando aggiornato\n\n"
            "Puoi caricare il nuovo firmware sulla scheda tramite 'Carica codice'."
        )

    # Apre la finestra pop-up per riordinare la sequenza delle campane o scambiare posizioni
    def apri_dialog_riordina_campane(self):
        dialog = DialogRiordinaCampane(
            self,
            campane_config=CAMPANE_CONFIG,
            on_salva_callback=self.salva_nuovo_ordine_campane
        )
        dialog.exec()

    # Salva il nuovo ordine delle campane in memoria, nei file JSON, include/campane.h e aggiorna il quadro principale
    def salva_nuovo_ordine_campane(self, nuova_lista_config):
        global CAMPANE_CONFIG
        CAMPANE_CONFIG.clear()

        # Rinomina sequenzialmente le campane secondo la nuova disposizione
        # (da Campana 2, Campana 3... a Campana 1, Campana 2... cambiando il nome e mantenendo i parametri/frequenze riordinati)
        dettagli_scambio = []
        for idx, cfg in enumerate(nuova_lista_config):
            vecchio_nome = cfg.get("nome", f"Campana {idx + 1}")
            nuovo_nome = f"Campana {idx + 1}"
            cfg["nome"] = nuovo_nome
            CAMPANE_CONFIG.append(cfg)
            freq = cfg.get("freq_hz", NOTE_FREQUENZE_DEFAULT[idx] if idx < len(NOTE_FREQUENZE_DEFAULT) else 659)
            if vecchio_nome != nuovo_nome:
                dettagli_scambio.append(f"• {nuovo_nome}: {freq} Hz (ex {vecchio_nome})")
            else:
                dettagli_scambio.append(f"• {nuovo_nome}: {freq} Hz")

        # Calcola i parametri aggiornati per ciascuna campana nel nuovo ordine
        tutti_params = [calcola_parametri_campana(cfg) for cfg in CAMPANE_CONFIG]

        # 1. Salva nei file JSON (parametri_campane.json e dist/ se presente)
        salva_file_parametri_json(tutti_params)

        # 2. Aggiorna include/campane.h con il nuovo ordine
        aggiorna_file_campane_h(tutti_params)

        # 3. Aggiorna bilancio potenza in CABLAGGIO.md
        supera_singolo, tot_w, tot_a = aggiorna_analisi_potenza_cablaggio(tutti_params)

        # 4. Aggiorna runtime simulazione offline se attiva
        if self.is_offline:
            self.campane_simulate = {i: CampanaSimulata(i) for i in range(len(CAMPANE_CONFIG))}

        # 5. Ricrea l'interfaccia grafica principale con i nuovi titoli e frequenze
        self.crea_campane_dinamicamente(len(CAMPANE_CONFIG), forza=True)

        elenco_str = "\n".join(dettagli_scambio)

        QMessageBox.information(
            self,
            "Campane Riordinate",
            "Disposizione delle campane salvata con successo!\n\n"
            f"Nuova disposizione nel quadro comandi:\n{elenco_str}\n\n"
            "• Le campane sono state rinominate sequenzialmente (Campana 1, Campana 2, ...)\n"
            "• Parametri fisici e frequenze associati alla nuova sequenza\n"
            "• File parametri_campane.json e include/campane.h aggiornati\n"
            f"• Bilancio potenza verificato: ~{tot_w:.0f} W (~{tot_a:.2f} A @ 24V)\n"
            "• Finestra principale e simulazione fisica aggiornate."
        )

    # Avvia la procedura di compilazione ed estrazione del file eseguibile .exe con PyInstaller.
    def avvia_estrazione_exe(self):
        if hasattr(self, 'build_exe_thread') and self.build_exe_thread is not None and self.build_exe_thread.isRunning():
            QMessageBox.warning(self, "Operazione in corso", "La creazione dell'eseguibile è già in corso.")
            return

        script_path = os.path.abspath(__file__)
        project_dir = BASE_DIR

        self.build_exe_thread = BuildExeThread(script_path, project_dir)
        self.dialog_build_exe = DialogEstraiExe(self)
        self.dialog_build_exe.annulla_callback = self.annulla_estrazione_exe

        self.build_exe_thread.log_output.connect(self.dialog_build_exe.append_log)
        self.build_exe_thread.build_finished.connect(
            lambda ok, msg, dist: self.dialog_build_exe.set_finito(ok, msg, dist)
        )

        self.build_exe_thread.start()
        self.dialog_build_exe.show()

    # Richiede l'interruzione del processo di estrazione .exe attivo.
    def annulla_estrazione_exe(self):
        if hasattr(self, 'build_exe_thread') and self.build_exe_thread is not None:
            self.build_exe_thread.annulla()

    # Apre una finestra pop-up per leggere il file specificato (.md o .txt); mostra un warning se assente.
    def mostra_documento_md(self, nome_file, titolo, percorso_diretto=None):
        if percorso_diretto and os.path.isfile(percorso_diretto):
            percorso = percorso_diretto
        else:
            percorso = cerca_file_documento(nome_file)

        if not percorso or not os.path.isfile(percorso):
            QMessageBox.warning(
                self,
                "File non trovato",
                f"Il file di documentazione '{nome_file}' non è stato trovato nella cartella dell'applicazione.\n\n"
                f"Percorso di ricerca principale:\n{os.path.join(BASE_DIR, nome_file)}"
            )
            return

        try:
            with open(percorso, "r", encoding="utf-8", errors="replace") as f:
                contenuto = f.read()
        except Exception as e:
            QMessageBox.warning(
                self,
                "Errore lettura file",
                f"Impossibile leggere il file '{nome_file}':\n{e}"
            )
            return

        dialog = DialogVisualizzaMarkdown(titolo, nome_file, contenuto, percorso, parent=self)
        dialog.exec()

    # Apre un file di documentazione personalizzato (.md o .txt) scelto dall'utente tramite finestra di dialogo.
    def apri_file_documento_personalizzato(self):
        percorso, _ = QFileDialog.getOpenFileName(
            self,
            "Apri Documento (.md o .txt)",
            BASE_DIR,
            "Documenti Markdown e Testo (*.md *.txt);;File Markdown (*.md);;File di Testo (*.txt);;Tutti i file (*.*)"
        )
        if percorso:
            nome_file = os.path.basename(percorso)
            titolo = os.path.splitext(nome_file)[0]
            self.mostra_documento_md(nome_file, titolo, percorso_diretto=percorso)

    # Intercetta la chiusura della finestra per arrestare in sicurezza i thread attivi.
    def closeEvent(self, event):
        if hasattr(self, 'build_exe_thread') and self.build_exe_thread is not None and self.build_exe_thread.isRunning():
            self.build_exe_thread.annulla()
            self.build_exe_thread.wait(1000)
        if hasattr(self, 'upload_thread') and self.upload_thread is not None and self.upload_thread.isRunning():
            self.upload_thread.annulla()
            self.upload_thread.wait(1000)
        if hasattr(self, 'serial_thread') and self.serial_thread is not None and self.serial_thread.isRunning():
            self.serial_thread.stop()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
