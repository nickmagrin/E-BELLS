import math
import time
from core.config import (
    PI, RIPOSO, SALITA, BICCHIERE, CONCERTO, CALATA, 
    DISTESA_SALITA, DISTESA_DISCESA, DISTESA_REGIME,
    SPINTA, SMORZAMENTO, REGIME,
    SOGLIA_PICCO, SOGLIA_ZERO, KP_POSIZIONE_SIM,
    CAMPANE_CONFIG
)

def omega_da_ampiezza(omega0, ampiezza):
    """Calcola la pulsazione omega del pendolo reale con l'integrale ellittico AGM."""
    a = 1.0
    g = math.cos(ampiezza * 0.5)
    for _ in range(5):
        a_new = (a + g) * 0.5
        g = math.sqrt(a * g) if a * g > 0 else 0
        a = a_new
    return omega0 * a

def tratto_percorso(theta1, theta2, limite):
    """Calcola l'angolo percorso dalla campana all'interno della zona di spinta [-limite, +limite]."""
    if theta1 < -limite and theta2 < -limite: 
        return 0.0
    if theta1 > limite and theta2 > limite: 
        return 0.0
    a = max(min(theta1, limite), -limite)
    b = max(min(theta2, limite), -limite)
    return abs(b - a)

class CampanaSimulata:
    """Modello fisico del gemello digitale per la simulazione offline della campana."""
    def __init__(self, id_campana):
        self.cfg = CAMPANE_CONFIG[id_campana]
        
        self.microstepping = 8
        self.passi_per_rad = (self.cfg["passiGiroMotore"] * self.microstepping * self.cfg["rapportoRiduzione"]) / (2.0 * PI)
        self.intervallo_min_step_us = max(self.cfg["intervalloMinStepUs"] / self.microstepping, 40.0)
        self.max_step_rate = min(1e6 / self.intervallo_min_step_us, 20000.0)  # F_TICK_HZ = 20000
        
        self.fase_operativa = SPINTA
        self.A = self.cfg["aIniziale"]
        self.fase_angolare = -PI / 2.0
        self.theta = 0.0
        self.theta_prec = 0.0
        self.vel_theta = 0.0    # velocita' angolare istantanea [rad/s] — feed-forward
        self.step_attuale = 0.0   # float per integrazione continua
        self.step_target = 0
        self.theta_reale = 0.0
        
        self.stato = RIPOSO
        self.lato_bicchiere = 1
        self.concerto_passato_zero = False
        
        self.gia_destro = False
        self.gia_sinistro = False
        self.a_tocco = 30.0 * PI / 180.0
        self.suona_tocco = False
        
        self.ultimo_tempo = time.time()

    def aggiorna(self):
        """Evolve il modello fisico del pendolo nel tempo."""
        ora = time.time()
        dt = ora - self.ultimo_tempo
        self.ultimo_tempo = ora
        if dt <= 0.0 or dt > 0.1: 
            return

        self.suona_tocco = False

        if self.stato != RIPOSO and self.stato != BICCHIERE:
            self.theta_prec = self.theta
            omega = omega_da_ampiezza(self.cfg["omega0"], self.A)
            self.fase_angolare += omega * dt
            if self.fase_angolare > 2 * PI: 
                self.fase_angolare -= 2 * PI
            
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

        # Modello motore: feed-forward + correzione proporzionale
        errore = float(self.step_target) - self.step_attuale
        v = self.vel_theta * self.passi_per_rad + KP_POSIZIONE_SIM * errore
        v = max(-self.max_step_rate, min(self.max_step_rate, v))
        self.step_attuale += v * dt

        self.theta_reale = self.step_attuale / self.passi_per_rad
        self._aggiorna_stato()

    def _aggiorna_stato(self):
        """Gestisce le transizioni della macchina a stati finiti della campana simulata."""
        A, theta, cc = self.A, self.theta, self.cfg
        if self.stato == SALITA:
            if A > cc["aMinBicchiere"] and abs(theta) > A * SOGLIA_PICCO:
                self.lato_bicchiere = 1 if theta > 0 else -1
                self.fase_angolare = PI / 2.0 if self.lato_bicchiere > 0 else 3.0 * PI / 2.0
                self.theta = A * math.sin(self.fase_angolare)
                self.vel_theta = 0.0
                self.step_target = int(round(self.theta * self.passi_per_rad))
                self.step_attuale = float(self.step_target)
                self.stato = BICCHIERE
        elif self.stato == CONCERTO:
            if not self.concerto_passato_zero and abs(theta) < A * SOGLIA_ZERO:
                self.concerto_passato_zero = True
            if self.concerto_passato_zero and abs(theta) > A * SOGLIA_PICCO:
                lato_att = 1 if theta > 0 else -1
                if lato_att != self.lato_bicchiere:
                    self.lato_bicchiere = lato_att
                    self.fase_angolare = PI / 2.0 if self.lato_bicchiere > 0 else 3.0 * PI / 2.0
                    self.theta = A * math.sin(self.fase_angolare)
                    self.vel_theta = 0.0
                    self.step_target = int(round(self.theta * self.passi_per_rad))
                    self.step_attuale = float(self.step_target)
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

    def imposta_in_moto(self, ampiezza=None):
        """Avvia istantaneamente l'oscillazione a regime operativo (per riproduzione fedele sequenze/audio)."""
        target_a = ampiezza or self.cfg.get("aMaxDistesa", 70.0 * PI / 180.0)
        self.A = max(self.A, target_a)
        self.stato = DISTESA_REGIME
        self.fase_operativa = REGIME
        if abs(self.theta) < 0.05:
            self.fase_angolare = PI / 2.0
            self.theta = self.A
            self.step_attuale = float(round(self.theta * self.passi_per_rad))
            self.step_target = int(self.step_attuale)

    def impulso_rintocco(self, lato=1):
        """Sincronizza l'oscillazione in corrispondenza del tocco acustico."""
        if self.stato == RIPOSO or self.A < self.cfg.get("aMaxDistesa", 70.0 * PI / 180.0) * 0.4:
            self.imposta_in_moto()
        self.fase_angolare = (PI / 2.0) if lato >= 0 else (3.0 * PI / 2.0)
        self.theta = self.A * math.sin(self.fase_angolare)
        self.step_target = int(round(self.theta * self.passi_per_rad))
        self.step_attuale = float(self.step_target)
        self.suona_tocco = False

    def elabora_comando(self, cmd, avvio_rapido=False):
        """Applica i comandi dei pulsanti (P1..P4) modificando stato e fase operativa."""
        if cmd == "P1":
            if self.stato == RIPOSO:
                self.fase_operativa, self.stato = SPINTA, DISTESA_SALITA
                if avvio_rapido:
                    self.A = max(self.A, self.cfg["aMaxDistesa"] * 0.6)
            elif self.stato == BICCHIERE:
                self.fase_operativa, self.stato = SMORZAMENTO, DISTESA_DISCESA
        elif cmd == "P2" and self.stato in [RIPOSO, DISTESA_SALITA, DISTESA_REGIME]:
            self.fase_operativa, self.stato = SPINTA, SALITA
            if avvio_rapido and self.A < self.cfg["aMaxDistesa"] * 0.5:
                self.A = max(self.A, self.cfg["aMaxDistesa"] * 0.6)
        elif cmd == "P3" and self.stato == BICCHIERE:
            self.fase_operativa, self.concerto_passato_zero, self.stato = REGIME, False, CONCERTO
        elif cmd == "P4" and self.stato in [SALITA, BICCHIERE, DISTESA_SALITA, DISTESA_DISCESA, DISTESA_REGIME]:
            self.fase_operativa, self.stato = SMORZAMENTO, CALATA
