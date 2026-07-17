// ============================================================================
// EBells26 - Controllo motorizzazione campanile in miniatura
// Motori stepper + CNC shield
// ============================================================================

#include <Arduino.h>
#include "motore_stepper.h"
#include "pulsanti.h"
#include "campane.h"

// ============================================================================
// HARDWARE FISSO
// ============================================================================

static const uint8_t PIN_BUZZER = 9;

// Pin CNC Shield asse X (unico motore su Uno).
// Su Mega definire una terna per ogni asse aggiuntivo.
static const uint8_t PIN_STEP_0 = 2;
static const uint8_t PIN_DIR_0  = 5;
static const uint8_t PIN_EN_0   = 8;
static const uint8_t PIN_SWITCH_EMERGENZA = A4;  // toggle ON = sganciato, OFF = normale
static const uint8_t PIN_LED_SGANCIO     = A5;  // lampeggia quando motori sganciati

// Fattore microstepping — deve corrispondere ai jumper MS1/MS2/MS3 sul CNC Shield.
// Socket vuoto = LOW (—); jumper installato = HIGH (J).
//
//   MS1  MS2  MS3 │ MICROSTEPPING
//   ─────────────────────────────
//    —    —    —  │   1   (full step)
//    J    —    —  │   2   (half step)
//    —    J    —  │   4   (quarter step)
//    J    J    —  │   8   (eighth step)
//    J    J    J  │  16   (sixteenth step)
static constexpr uint8_t MICROSTEPPING = 2;

// ============================================================================
// GRUPPI PULSANTI / LED
// Ogni elemento rappresenta un pannello fisico (4 pulsanti + 4 LED).
// ============================================================================

static GruppoPulsanti gruppi[] = {
    // [0] pannello unico (Arduino Uno + CNC Shield)
    { {A0, A1, A2, A3}, {3, 4, 6, 7} }
};

// ============================================================================
// ASSOCIAZIONE: campanaPerGruppo[i] = indice della campana per il gruppo i
//
// Modificare questo array per cambiare l'abbinamento campana <-> controlli.
// Esempio attuale (Uno, singola campana):
//   campanaPerGruppo[0] = 0   →  gruppo 0 controlla campana piccola
//   campanaPerGruppo[0] = 1   →  gruppo 0 controlla campana grande
//
// Esempio futuro (Mega, sei campane):
//   campanaPerGruppo[] = { 0, 1, 2, 3, 4, 5 }
// ============================================================================

static uint8_t campanaPerGruppo[] = {
    0    // gruppo 0 → campana [0] piccola
};

// ============================================================================
// ARRAY RUNTIME — paralleli e separati per funzione
//
//   campane[]  (in campane.h)  = configurazione statica (fisica, soglie, buzzer)
//   motori[]                   = stato hardware + fisica (IstanzaMotore)
//   istanze[]                  = stato macchina a stati (IstanzaCampana)
//
// Tutti e tre indicizzati allo stesso modo: l'indice è il numero di campana.
// Per le campane non collegate le variabili rimangono inutilizzate.
// ============================================================================

static constexpr uint8_t N_MAX_CAMPANE   = sizeof(campane) / sizeof(campane[0]);
static constexpr uint8_t N_GRUPPI_ATTIVI = sizeof(gruppi)  / sizeof(gruppi[0]);

static IstanzaMotore motori[N_MAX_CAMPANE];

static void configuraMotore(uint8_t ic) {
    const ConfigCampana& cc = campane[ic];
    ConfigFisica cfg;
    cfg.omega0               = cc.omega0;
    cfg.aIniziale            = cc.aIniziale;
    cfg.aMax                 = cc.aMax;
    cfg.aMin                 = cc.aMin;
    cfg.angoloSpinta         = cc.angoloSpinta;
    cfg.incrementoA          = cc.incrementoA;
    cfg.kSmorzamentoNaturale = cc.kSmorzamentoNaturale;
    cfg.kSmorzamentoForzato  = cc.kSmorzamentoForzato;
    cfg.passiPerRad          = cc.passiGiroMotore * MICROSTEPPING * cc.rapportoRiduzione / (2.0f * PI);
    cfg.intervalloMinStepUs  = cc.intervalloMinStepUs / MICROSTEPPING;
    motoreFisicaConfigura(&motori[ic], cfg);
}

// ============================================================================
// MACCHINA A STATI
// ============================================================================

enum StatoCampana {
    RIPOSO,            // campana ferma in basso (theta ≈ 0)
    SALITA,            // SPINTA progressiva fino a A > aMinBicchiere
    BICCHIERE,         // campana ferma nel punto morto in alto
    CONCERTO,          // oscillazione a ampiezza costante (REGIME)
    CALATA,            // SMORZAMENTO fino a theta ≈ 0
    DISTESA_SALITA,    // SPINTA da RIPOSO fino ad aMaxDistesa (P4)
    DISTESA_DISCESA,   // SMORZAMENTO da BICCHIERE fino ad aMaxDistesa (P4)
    DISTESA_REGIME     // oscillazione ad aMaxDistesa (P4)
};

struct IstanzaCampana {
    StatoCampana stato               = RIPOSO;
    int          latoBicchiere       = +1;
    bool         concertoPassatoZero = false;
};

static IstanzaCampana istanze[N_MAX_CAMPANE];

static const float SOGLIA_PICCO = 0.97f;
static const float SOGLIA_ZERO  = 0.08f;

// ============================================================================
// BUZZER
// ============================================================================

#define DURATA_TOCCO_MS 50

void verificaTocco(uint8_t ic) {
    static float prevTheta[N_MAX_CAMPANE]   = {};
    static bool  giaDestro[N_MAX_CAMPANE]   = {};
    static bool  giaSinistro[N_MAX_CAMPANE] = {};

    float theta = getTheta(&motori[ic]);
    const ConfigCampana& cc = campane[ic];

    // Reset flag al passaggio per lo zero
    if (prevTheta[ic] >= 0.0f && theta < 0.0f) giaDestro[ic]   = false;
    if (prevTheta[ic] <= 0.0f && theta > 0.0f) giaSinistro[ic] = false;

    if (theta >  cc.aTocco && !giaDestro[ic]) {
        tone(PIN_BUZZER, cc.freqToccoHz, DURATA_TOCCO_MS);
        giaDestro[ic] = true;
    }
    if (theta < -cc.aTocco && !giaSinistro[ic]) {
        tone(PIN_BUZZER, cc.freqToccoHz, DURATA_TOCCO_MS);
        giaSinistro[ic] = true;
    }

    prevTheta[ic] = theta;
}

// ============================================================================
// SWITCH EMERGENZA
//
// Toggle fisico su PIN_SWITCH_EMERGENZA (A4): un pin al pin, l'altro a GND.
//   Switch aperto  (HIGH, INPUT_PULLUP) → funzionamento normale
//   Switch chiuso  (LOW)               → motori sganciati, fisica azzerata
//
// Alla chiusura: bobine off (EN HIGH), stato → RIPOSO, fisica reinizializzata.
// Riapertura: bobine on (EN LOW), sistema pronto in RIPOSO per il normale uso.
// ============================================================================

static constexpr unsigned long ATTESA_SGANCIO_MS = 5000UL;  // attesa minima prima del riagancio

static bool          motoreSganciato      = false;
static unsigned long tSgancio             = 0;
static bool          ledSgancioErrore     = false;
static unsigned long ledSgancioErroreFine = 0;

static void eseguiSgancio() {
    for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
        uint8_t ic = campanaPerGruppo[ig];
        configuraMotore(ic);
        istanze[ic] = IstanzaCampana{};
        digitalWrite(motori[ic].pinEn, HIGH);
        for (uint8_t i = 0; i < 4; i++) spegniLed(ig, i);
    }
    tone(PIN_BUZZER, 250, 800); // previously 200
    tSgancio         = millis();
    motoreSganciato  = true;
    ledSgancioErrore = false;
}

static void eseguiRiagancio() {
    for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
        uint8_t ic = campanaPerGruppo[ig];
        configuraMotore(ic);
        istanze[ic] = IstanzaCampana{};
        digitalWrite(motori[ic].pinEn, LOW);
    }
    tone(PIN_BUZZER, 880, 150);
    motoreSganciato = false;
}

static void aggiornaLedSgancio() {
    static unsigned long ultimo = 0;
    unsigned long now = millis();

    if (!motoreSganciato) {
        digitalWrite(PIN_LED_SGANCIO, LOW);
        ledSgancioErrore = false;
        ultimo = now;
        return;
    }

    if (ledSgancioErrore) {
        if (now >= ledSgancioErroreFine) {
            ledSgancioErrore = false;
        } else {
            if (now - ultimo >= 110UL) {
                digitalWrite(PIN_LED_SGANCIO, !digitalRead(PIN_LED_SGANCIO));
                ultimo = now;
            }
            return;
        }
    }

    bool pronto = (now - tSgancio >= ATTESA_SGANCIO_MS);
    if (pronto) {
        digitalWrite(PIN_LED_SGANCIO, HIGH);  // fisso: pronto per riagancio
    } else {
        if (now - ultimo >= 400UL) {           // blink lento: azzeramento in corso
            digitalWrite(PIN_LED_SGANCIO, !digitalRead(PIN_LED_SGANCIO));
            ultimo = now;
        }
    }
}

static void aggiornaSwitchEmergenza() {
    static bool          raw       = HIGH;
    static bool          confermato = HIGH;
    static unsigned long tCambio   = 0;

    bool lettura = digitalRead(PIN_SWITCH_EMERGENZA);
    unsigned long now = millis();
    if (lettura != raw) { raw = lettura; tCambio = now; }
    if ((now - tCambio) >= 50UL && raw != confermato) {
        confermato = raw;
        if (confermato == LOW) {
            if (!motoreSganciato) {
                eseguiSgancio();
            } else if (millis() - tSgancio >= ATTESA_SGANCIO_MS) {
                eseguiRiagancio();
            } else {
                ledSgancioErrore    = true;
                ledSgancioErroreFine = millis() + 1800UL;
            }
        }
    }
}

// ============================================================================
// CALLBACKS PULSANTI
//
// Matrice errori/validità per stato:
//
//                  P1-SALITA   P2-CONCERTO   P3-CALATA   P4-DISTESA
// RIPOSO           valido      errore        no-op       valido
// SALITA           err-own     errore        valido      errore
// BICCHIERE        errore      valido        valido      valido
// CONCERTO         errore      err-own       errore      errore
// CALATA           errore      errore        err-own     errore
// DISTESA_SALITA   valido      errore        valido      err-own
// DISTESA_DISCESA  errore      errore        valido      err-own
// DISTESA_REGIME   valido      errore        valido      err-own
// ============================================================================

void onPulsante1(uint8_t ig) {
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig];
    IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO:
        case DISTESA_SALITA:
        case DISTESA_REGIME:
            setFaseOperativa(&motori[ic], SPINTA);
            ist.stato = SALITA;
            spegniLed(ig, 3);
            accendiLed(ig, 0);
            break;
        case SALITA:
            avviaBlinkErrore(ig, 0, true);
            break;
        default:
            avviaBlinkErrore(ig, 0, false);
            break;
    }
}

void onPulsante2(uint8_t ig) {
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig];
    IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case BICCHIERE:
            setFaseOperativa(&motori[ic], REGIME);
            ist.concertoPassatoZero = false;
            ist.stato = CONCERTO;
            accendiLed(ig, 1);
            break;
        case CONCERTO:
            avviaBlinkErrore(ig, 1, true);
            break;
        case RIPOSO:
            avviaBlinkErrore(ig, 1, false);
            break;
        default:
            avviaBlinkErrore(ig, 1, false);
            break;
    }
}

void onPulsante3(uint8_t ig) {
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig];
    IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO:
            break;
        case SALITA:
        case BICCHIERE:
        case DISTESA_SALITA:
        case DISTESA_DISCESA:
        case DISTESA_REGIME:
            setFaseOperativa(&motori[ic], SMORZAMENTO);
            ist.stato = CALATA;
            spegniLed(ig, 0);
            spegniLed(ig, 1);
            spegniLed(ig, 3);
            accendiLed(ig, 2);
            break;
        case CALATA:
            avviaBlinkErrore(ig, 2, true);
            break;
        case CONCERTO:
            avviaBlinkErrore(ig, 2, false);
            break;
        default:
            break;
    }
}

void onPulsante4(uint8_t ig) {
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig];
    IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO:
            setFaseOperativa(&motori[ic], SPINTA);
            ist.stato = DISTESA_SALITA;
            accendiLed(ig, 3);
            break;
        case BICCHIERE:
            setFaseOperativa(&motori[ic], SMORZAMENTO);
            ist.stato = DISTESA_DISCESA;
            accendiLed(ig, 3);
            break;
        case DISTESA_SALITA:
        case DISTESA_DISCESA:
        case DISTESA_REGIME:
            avviaBlinkErrore(ig, 3, true);
            break;
        default:
            avviaBlinkErrore(ig, 3, false);
            break;
    }
}

// ============================================================================
// AGGIORNAMENTO MACCHINA A STATI
// ============================================================================

void aggiornaStateMachine(uint8_t ig) {
    uint8_t               ic  = campanaPerGruppo[ig];
    IstanzaCampana&      ist = istanze[ic];
    const ConfigCampana& cc  = campane[ic];
    float theta = getTheta(&motori[ic]);
    float A     = getAmpiezza(&motori[ic]);

    switch (ist.stato) {

        case SALITA:
            if (A > cc.aMinBicchiere && fabsf(theta) > A * SOGLIA_PICCO) {
                ist.latoBicchiere = (theta > 0.0f) ? +1 : -1;
                snapAlPicco(&motori[ic], ist.latoBicchiere);
                ist.stato = BICCHIERE;
                spegniLed(ig, 0);
            }
            break;

        case CONCERTO:
            if (!ist.concertoPassatoZero && fabsf(theta) < A * SOGLIA_ZERO) {
                ist.concertoPassatoZero = true;
            }
            if (ist.concertoPassatoZero && fabsf(theta) > A * SOGLIA_PICCO) {
                int latoAttuale = (theta > 0.0f) ? +1 : -1;
                if (latoAttuale != ist.latoBicchiere) {
                    ist.latoBicchiere = latoAttuale;
                    snapAlPicco(&motori[ic], ist.latoBicchiere);
                    ist.stato = BICCHIERE;
                    spegniLed(ig, 1);
                }
            }
            break;

        case CALATA:
            if (A < cc.aMin) {
                azzeraTarget(&motori[ic]);
                ist.stato = RIPOSO;
                spegniLed(ig, 2);
            }
            break;

        case DISTESA_SALITA:
            if (A >= cc.aMaxDistesa) {
                setFaseOperativa(&motori[ic], REGIME);
                ist.stato = DISTESA_REGIME;
            }
            break;

        case DISTESA_DISCESA:
            if (A <= cc.aMaxDistesa) {
                setFaseOperativa(&motori[ic], REGIME);
                ist.stato = DISTESA_REGIME;
            }
            break;

        case DISTESA_REGIME:
            break;

        default:
            break;
    }
}

// ============================================================================
// SETUP / LOOP
// ============================================================================

void setup() {
    pinMode(PIN_BUZZER, OUTPUT);
    pinMode(PIN_SWITCH_EMERGENZA, INPUT_PULLUP);
    pinMode(PIN_LED_SGANCIO, OUTPUT);

    // Inizializza il motore del gruppo 0 sui pin fisici dell'Uno.
    // Su Mega: aggiungere motoreStepperInit(&motori[1], PIN_STEP_1, ...) ecc.
    uint8_t ic0 = campanaPerGruppo[0];
    motoreStepperInit(&motori[ic0], PIN_STEP_0, PIN_DIR_0, PIN_EN_0);
    configuraMotore(ic0);

    pulsantiInit(gruppi, N_GRUPPI_ATTIVI, {onPulsante1, onPulsante2, onPulsante3, onPulsante4});
}

void loop() {
    aggiornaSwitchEmergenza();
    aggiornaLedSgancio();
    aggiornaPulsanti();

    for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
        uint8_t ic = campanaPerGruppo[ig];
        if (istanze[ic].stato != RIPOSO && istanze[ic].stato != BICCHIERE) {
            aggiornaModelloFisico(&motori[ic]);
            verificaTocco(ic);
        }
        aggiornaMotore(&motori[ic]);
        aggiornaStateMachine(ig);
    }
}
