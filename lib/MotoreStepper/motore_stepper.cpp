#include "motore_stepper.h"
#include <math.h>
#include <util/atomic.h>
#include <util/delay.h>
#include <util/atomic.h>
#include <util/delay.h>

// ============================================================================
// LOGICA PURA (Originale intatta)
// ============================================================================

float omegaDaAmpiezza(float omega0, float ampiezza) {
    float a = 1.0f;
    float cos_half = cosf(ampiezza * 0.5f);
    
    // FIX CRITICO: Previene radici di numeri negativi causati dall'approssimazione float di PI
    float g = (cos_half > 0.0f) ? cos_half : 0.0f; 
    
    for (int i = 0; i < 5; i++) {
        float a_new = (a + g) * 0.5f;
        g = sqrtf(a * g > 0.0f ? a * g : 0.0f);  // guard contro argomento negativo
        a = a_new;
    }
    return omega0 * a;
}

float trattoPercorsoNellaZonaSpinta(float theta1, float theta2, float limite) {
    if (theta1 < -limite && theta2 < -limite) return 0.0f;
    if (theta1 >  limite && theta2 >  limite) return 0.0f;
    float a = constrainFloat(theta1, -limite, limite);
    float b = constrainFloat(theta2, -limite, limite);
    return fabs(b - a);
}

float constrainFloat(float x, float minimo, float massimo) {
    if (x < minimo) return minimo;
    if (x > massimo) return massimo;
    return x;
}

// ============================================================================
// GENERATORE DI PASSI SU INTERRUPT (Timer1)
// ============================================================================
// Ogni canale accumula la velocita' comandata (in passi per tick, formato
// a virgola fissa Q16) e emette un passo quando l'accumulatore supera 1.
// E' un DDA: la cadenza dei passi risulta uniforme, senza raffiche.

#define Q16_UNO           65536L
// Se loop() smette di aggiornare la velocita' per piu' di ~200 ms il canale
// si ferma da solo: evita che un blocco del programma lasci il motore in fuga.
#define WATCHDOG_TICK     ((uint16_t)(F_TICK_HZ / 5))
// Larghezza dell'impulso di STEP e tempo di assestamento di DIR prima del
// fronte di salita: il TB6600 (ingressi opto-isolati) chiede tipicamente
// almeno 2.2 us su entrambi; 5 us da' margine anche ai cloni piu' lenti.
#define LARGHEZZA_IMPULSO_US 5
#define SETUP_DIR_US         5

struct CanaleIsr {
    volatile uint8_t* portStep;
    volatile uint8_t* portDir;
    uint8_t           maskStep;
    uint8_t           maskDir;
    volatile int32_t  velQ16;        // passi per tick, Q16, con segno
    volatile int32_t  acc;           // accumulatore DDA
    volatile long     posizione;     // posizione corrente in passi
    volatile uint16_t tickInattivo;  // tick dall'ultimo comando di velocita'
    volatile int8_t   dirCorrente;   // 0 = ancora ignota
};

static CanaleIsr       canali[N_MOTORI_ISR];
static volatile uint8_t nCanali      = 0;   // cresce in setup() a timer gia' avviato
static bool             timerAvviato = false;

ISR(TIMER1_COMPA_vect) {
    uint8_t impulsiAperti = 0;
    uint8_t n = nCanali;

    for (uint8_t i = 0; i < n; i++) {
        CanaleIsr* c = &canali[i];

        // Watchdog: senza aggiornamenti da loop() la velocita' viene azzerata.
        if (c->tickInattivo < WATCHDOG_TICK) {
            c->tickInattivo++;
        } else {
            c->velQ16 = 0;
        }

        int32_t v = c->velQ16;
        if (v == 0) continue;

        c->acc += v;

        int8_t dir = 0;
        if (c->acc >= Q16_UNO) {
            c->acc -= Q16_UNO;
            c->posizione++;
            dir = +1;
        } else if (c->acc <= -Q16_UNO) {
            c->acc += Q16_UNO;
            c->posizione--;
            dir = -1;
        }
        if (dir == 0) continue;

        // DIR va cambiato solo alle inversioni (due volte per oscillazione):
        // in quel caso serve un tempo di assestamento prima del fronte di STEP.
        if (dir != c->dirCorrente) {
            if (dir > 0) *(c->portDir) |=  c->maskDir;
            else         *(c->portDir) &= ~c->maskDir;
            c->dirCorrente = dir;
            _delay_us(SETUP_DIR_US);
        }

        *(c->portStep) |= c->maskStep;
        impulsiAperti |= (uint8_t)(1 << i);
    }

    // Un solo ritardo per tutti i motori che hanno appena fatto un passo.
    if (impulsiAperti) {
        _delay_us(LARGHEZZA_IMPULSO_US);
        for (uint8_t i = 0; i < n; i++) {
            if (impulsiAperti & (uint8_t)(1 << i)) {
                *(canali[i].portStep) &= ~canali[i].maskStep;
            }
        }
    }
}

static void avviaTimerPassi() {
    if (timerAvviato) return;
    timerAvviato = true;

    // Timer1 in CTC, prescaler 1. Timer0 (millis/micros) e Timer2 (tone)
    // restano liberi. Nessuna uscita OC1x collegata ai pin: i pin 11/12 del
    // Mega restano usabili come I/O digitali normali.
    noInterrupts();
    TCCR1A = 0;
    TCCR1B = (1 << WGM12) | (1 << CS10);
    TCNT1  = 0;
    OCR1A  = (uint16_t)((F_CPU / F_TICK_HZ) - 1);
    TIMSK1 = (1 << OCIE1A);
    interrupts();
}

static int8_t registraCanale(uint8_t pinStep, uint8_t pinDir) {
    if (nCanali >= N_MOTORI_ISR) return -1;

    pinMode(pinStep, OUTPUT);
    pinMode(pinDir,  OUTPUT);
    digitalWrite(pinStep, LOW);

    int8_t id = (int8_t)nCanali;
    CanaleIsr* c = &canali[id];
    c->portStep     = portOutputRegister(digitalPinToPort(pinStep));
    c->maskStep     = digitalPinToBitMask(pinStep);
    c->portDir      = portOutputRegister(digitalPinToPort(pinDir));
    c->maskDir      = digitalPinToBitMask(pinDir);
    c->velQ16       = 0;
    c->acc          = 0;
    c->posizione    = 0;
    c->tickInattivo = 0;
    c->dirCorrente  = 0;

    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { nCanali++; }
    return id;
}

// Comanda la velocita' del canale in passi/s (con segno).
static void isrImpostaVelocita(int8_t id, float passiAlSecondo) {
    if (id < 0) return;
    int32_t q = (int32_t)(passiAlSecondo * (float)Q16_UNO / (float)F_TICK_HZ);
    if (q >  Q16_UNO) q =  Q16_UNO;
    if (q < -Q16_UNO) q = -Q16_UNO;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        canali[id].velQ16       = q;
        canali[id].tickInattivo = 0;
    }
}

static long isrLeggiPosizione(int8_t id) {
    if (id < 0) return 0;
    long p = 0;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) { p = canali[id].posizione; }
    return p;
}

static void isrAzzeraPosizione(int8_t id) {
    if (id < 0) return;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        canali[id].posizione = 0;
        canali[id].acc       = 0;
        canali[id].velQ16    = 0;
    }
}

// Teleporta la posizione ISR a 'target' azzerando l'accumulatore DDA.
// Da usare dopo snapAlPicco() per eliminare l'errore di posizione residuo
// che altrimenti genera un picco di velocita' (termine Kp) al primo tick.
static void isrTeleportaPosizione(int8_t id, long target) {
    if (id < 0) return;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        canali[id].posizione = target;
        canali[id].acc       = 0;
    }
}

// ============================================================================
// HARDWARE — init e configurazione
// ============================================================================

void motoreStepperInit(IstanzaMotore* m, uint8_t pinStep, uint8_t pinDir, uint8_t pinEn) {
    m->pinStep = pinStep;
    m->pinDir  = pinDir;
    m->pinEn   = pinEn;
    pinMode(m->pinEn, OUTPUT);
    digitalWrite(m->pinEn, LOW);  // abilita driver

    m->idIsr = registraCanale(pinStep, pinDir);
    avviaTimerPassi();
}

void motoreFisicaConfigura(IstanzaMotore* m, const ConfigFisica& cfg) {
    m->cfg           = cfg;
    m->A             = cfg.aIniziale;
    m->faseAngolare  = -(float)M_PI / 2.0f;
    m->theta         = 0.0f;
    m->thetaPrec     = 0.0f;
    m->velTheta      = 0.0f;
    m->stepAttuale   = 0;
    m->stepTarget    = 0;
    m->faseOperativa = SPINTA;
    m->tPrec_us      = micros();

    // Invalida la cache dell'AGM: aCache irraggiungibile forza il ricalcolo.
    m->aCache        = -1.0f;
    m->omegaCache    = cfg.omega0;

    isrAzzeraPosizione(m->idIsr);
}

// ============================================================================
// HARDWARE — loop principale (Matematica Originale)
// ============================================================================

void aggiornaModelloFisico(IstanzaMotore* m) {
    unsigned long ora = micros();
    float dt = (ora - m->tPrec_us) / 1000000.0f;
    m->tPrec_us = ora;

    if (dt <= 0.0f || dt > 0.1f) return;

    m->thetaPrec = m->theta;

    // L'AGM costa un cosf + 5 sqrtf: si ricalcola solo quando l'ampiezza e'
    // cambiata in modo apprezzabile. In REGIME (concerto/distesa) A e'
    // costante e il calcolo non viene mai rifatto.
    if (fabsf(m->A - m->aCache) > 0.00087f) {   // ~0.05 gradi
        m->omegaCache = omegaDaAmpiezza(m->cfg.omega0, m->A);
        m->aCache     = m->A;
    }
    float omega = m->omegaCache;

    m->faseAngolare += omega * dt;
    if (m->faseAngolare > 2.0f * (float)M_PI) m->faseAngolare -= 2.0f * (float)M_PI;

    // sinf e' costoso: si calcola una volta sola e si riusa sia per il tratto
    // percorso nella zona di spinta sia per theta finale (l'argomento e' lo
    // stesso, il risultato e' identico).
    float sinPhi = sinf(m->faseAngolare);
    float cosPhi = cosf(m->faseAngolare);

    m->theta = m->A * sinPhi;

    if (m->faseOperativa != REGIME) {
        float k = m->cfg.kSmorzamentoNaturale;
        if (m->faseOperativa == SMORZAMENTO) k += m->cfg.kSmorzamentoForzato;
        // exp(-k·dt) con k·dt << 1: lo sviluppo al 2° ordine costa ~10 volte
        // meno di expf() con errore relativo sotto 1e-5 nel range d'uso.
        float x = k * dt;
        m->A *= (x < 0.05f) ? (1.0f - x + 0.5f * x * x) : expf(-x);
    }

    if (m->faseOperativa == SPINTA) {
        float tratto   = trattoPercorsoNellaZonaSpinta(m->thetaPrec, theta_provvisorio, m->cfg.angoloSpinta);
        float frazione = tratto / (2.0f * m->cfg.angoloSpinta);
        
        // Calcoliamo esattamente quanto A cresce in questo tick
        float deltaA = m->cfg.incrementoA * frazione;
        m->A += deltaA;
        dA_dt += deltaA / dt;
    }

    float aMinCorr = (m->faseOperativa == SMORZAMENTO) ? 0.0f : m->cfg.aMin;
    m->A     = constrainFloat(m->A, aMinCorr, m->cfg.aMax);
    m->theta = m->A * sinPhi;
    
    float sinPhi = sinf(m->faseAngolare);
    m->theta = m->A * sinPhi;

    // Velocita' istantanea del modello: derivata analitica di A·sin(φ).
    // E' questa la grandezza che rende il motore fedele alla traiettoria —
    // il termine dA/dt e' trascurabile e viene comunque assorbito dalla
    // correzione di posizione in aggiornaMotore().
    m->velTheta   = m->A * omega * cosPhi;
    m->stepTarget = lround(m->theta * m->cfg.passiPerRad);
}

void motoreModelloInPausa(IstanzaMotore* m) {
    m->velTheta = 0.0f;
    m->tPrec_us = micros();
}

// Guadagno della correzione di posizione [1/s]: l'errore residuo decade con
// costante di tempo 1/KP_POSIZIONE (~33 ms). Serve solo a togliere la deriva,
// il grosso del movimento lo fa il feed-forward di velocita'.
#define KP_POSIZIONE 30.0f

void aggiornaMotore(IstanzaMotore* m) {
    // 1. Se siamo già a destinazione, teniamo il cronometro sincronizzato al tempo reale.
    // Questo evita che si accumuli un ritardo "fantasma" mentre la campana è ferma.
    if (m->stepAttuale == m->stepTarget) {
        m->tUltimoStep = micros();
        return;
    }

    unsigned long ora = micros();
    unsigned long dt = ora - m->tUltimoStep; // Tempo trascorso dall'ultimo step

    // Se non è passato abbastanza tempo nemmeno per un passo, usciamo
    if (dt < m->cfg.intervalloMinStepUs) return;

    // 2. Calcoliamo quanti passi POTREMMO aver fatto in questo lasso di tempo
    long passiConsentiti = dt / m->cfg.intervalloMinStepUs;
    
    // Calcoliamo quanti passi dobbiamo EFFETTIVAMENTE fare per raggiungere il target
    long passiMancanti = abs(m->stepTarget - m->stepAttuale);
    
    // Scegliamo il valore minore: non facciamo più passi di quanti ne servono
    long passiDaFare = min(passiConsentiti, passiMancanti);

    // 3. LIMITE DI SICUREZZA (Antiblock)
    // Evita che un blocco anomalo della seriale causi un batch talmente 
    // lungo da bloccare Arduino per troppo tempo in questo ciclo for.
    if (passiDaFare > 50) passiDaFare = 50; 

    if (passiDaFare > 0) {
        // Impostiamo la direzione una volta sola
        int dir = (m->stepTarget > m->stepAttuale) ? 1 : -1;
        digitalWrite(m->pinDir, dir > 0 ? HIGH : LOW);

        // 4. ESECUZIONE IN BATCH
        // Inviamo tutti gli impulsi necessari uno dietro l'altro alla massima velocità
        for (long i = 0; i < passiDaFare; i++) {
            digitalWrite(m->pinStep, HIGH);
            delayMicroseconds(3); // Durata minima dell'impulso per farsi leggere dal driver
            digitalWrite(m->pinStep, LOW);
            
            // Brevissima pausa tra un impulso e l'altro all'interno del batch 
            if (i < passiDaFare - 1) {
                delayMicroseconds(3); 
            }
        }

        // Aggiorniamo la posizione reale della campana
        m->stepAttuale += dir * passiDaFare;
        
        // 5. RECUPERO DEL TEMPO
        // Non azzeriamo il cronometro con "ora", ma lo facciamo avanzare del tempo 
        // esatto che abbiamo "consumato". Così manteniamo una cadenza perfetta senza derive.
        m->tUltimoStep += passiDaFare * m->cfg.intervalloMinStepUs;
    }
}
// ============================================================================
// ACCESSORI
// ============================================================================

void setFaseOperativa(IstanzaMotore* m, FaseOperativa f) { m->faseOperativa = f; }
FaseOperativa getFaseOperativa(IstanzaMotore* m)         { return m->faseOperativa; }
void azzeraTarget(IstanzaMotore* m)                      { m->stepTarget = 0; }

void snapAlPicco(IstanzaMotore* m, int lato) {
    m->faseAngolare = (lato > 0) ? (float)M_PI / 2.0f : 3.0f * (float)M_PI / 2.0f;
    m->theta        = m->A * sinf(m->faseAngolare);
    m->velTheta     = 0.0f;   // al picco la campana e' ferma
    m->stepTarget   = lround(m->theta * m->cfg.passiPerRad);
    // Teleporta la posizione ISR al nuovo target: azzera l'errore Kp e
    // previene il picco di velocita' all'inizio del BICCHIERE/CONCERTO.
    isrTeleportaPosizione(m->idIsr, m->stepTarget);
}

float getAmpiezza(IstanzaMotore* m) { return m->A; }
float getTheta(IstanzaMotore* m)    { return m->theta; }

float getThetaReale(IstanzaMotore* m) {
    if (m->cfg.passiPerRad == 0) return 0.0f; 
    return (float)m->stepAttuale / m->cfg.passiPerRad;
}
