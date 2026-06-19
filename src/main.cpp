// ============================================================================
// EBells26 - Controllo motorizzazione campanile in miniatura
// Motori stepper + CNC shield
//
// La configurazione geometrica (campane grandi / piccole) si seleziona in
// platformio.ini tramite build_flags, NON commentando righe qui dentro.
// Vedi: -D CONFIG_CAMPANE_GRANDI oppure -D CONFIG_CAMPANE_PICCOLE
// ============================================================================

#include <Arduino.h>
#include "motore_stepper.h"
#include "pulsanti.h"

#if defined(CONFIG_CAMPANE_GRANDI)
  #include "config_campane_grandi.h"
#elif defined(CONFIG_CAMPANE_PICCOLE)
  #include "config_campane_piccole.h"
#else
  #error "Nessuna configurazione campane selezionata."
#endif

// ============================================================================
// MACCHINA A STATI
// ============================================================================

enum StatoCampana {
    RIPOSO,            // campana ferma in basso (theta ≈ 0)
    SALITA,            // SPINTA progressiva fino a A > A_MIN_BICCHIERE
    BICCHIERE,         // campana ferma nel punto morto in alto
    CONCERTO,          // oscillazione a ampiezza costante (REGIME)
    CALATA,            // SMORZAMENTO fino a theta ≈ 0
    DISTESA_SALITA,    // SPINTA da RIPOSO fino a A_MAX_DISTESA (P4)
    DISTESA_DISCESA,   // SMORZAMENTO da BICCHIERE fino a A_MAX_DISTESA (P4)
    DISTESA_REGIME     // oscillazione a A_MAX_DISTESA (P4)
};

static StatoCampana stato = RIPOSO;
static int latoBicchiere  = +1;
static bool concertoPassatoZero = false;

static const float SOGLIA_PICCO = 0.97f;
static const float SOGLIA_ZERO  = 0.08f;

// ============================================================================
// BUZZER
// ============================================================================

#define DURATA_TOCCO_MS 50

void verificaTocco() {
    static float prevTheta   = 0.0f;
    static bool  giaDestro   = false;
    static bool  giaSinistro = false;

    float theta = getTheta();

    // Reset flag al passaggio per lo zero (la campana ha lasciato il lato)
    if (prevTheta >= 0.0f && theta < 0.0f) giaDestro   = false;
    if (prevTheta <= 0.0f && theta > 0.0f) giaSinistro = false;

    if (theta >  A_TOCCO && !giaDestro) {
        tone(PIN_BUZZER, FREQ_TOCCO_HZ, DURATA_TOCCO_MS);
        giaDestro = true;
    }
    if (theta < -A_TOCCO && !giaSinistro) {
        tone(PIN_BUZZER, FREQ_TOCCO_HZ, DURATA_TOCCO_MS);
        giaSinistro = true;
    }

    prevTheta = theta;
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
// DISTESA_SALITA   errore      errore        valido      err-own
// DISTESA_DISCESA  errore      errore        valido      err-own
// DISTESA_REGIME   errore      errore        valido      err-own
// ============================================================================

void onPulsante1() {
    switch (stato) {
        case RIPOSO:
            setFaseOperativa(SPINTA);
            stato = SALITA;
            accendiLed(0);
            break;
        case SALITA:
            avviaBlinkErrore(0, true);   // azione propria in corso
            break;
        default:
            avviaBlinkErrore(0, false);  // stato incompatibile
            break;
    }
}

void onPulsante2() {
    switch (stato) {
        case BICCHIERE:
            setFaseOperativa(REGIME);
            concertoPassatoZero = false;
            stato = CONCERTO;
            accendiLed(1);
            break;
        case CONCERTO:
            avviaBlinkErrore(1, true);   // azione propria in corso
            break;
        case RIPOSO:
            avviaBlinkErrore(1, false);  // campana ferma, nulla da concertare
            break;
        default:
            avviaBlinkErrore(1, false);  // stato incompatibile
            break;
    }
}

void onPulsante3() {
    switch (stato) {
        case RIPOSO:
            break;                       // no-op silenzioso
        case SALITA:
        case BICCHIERE:
        case DISTESA_SALITA:
        case DISTESA_DISCESA:
        case DISTESA_REGIME:
            setFaseOperativa(SMORZAMENTO);
            stato = CALATA;
            spegniLed(0);
            spegniLed(1);
            spegniLed(3);
            accendiLed(2);
            break;
        case CALATA:
            avviaBlinkErrore(2, true);   // azione propria in corso
            break;
        case CONCERTO:
            avviaBlinkErrore(2, false);  // stato incompatibile
            break;
        default:
            break;
    }
}

void onPulsante4() {
    switch (stato) {
        case RIPOSO:
            setFaseOperativa(SPINTA);
            stato = DISTESA_SALITA;
            accendiLed(3);
            break;
        case BICCHIERE:
            // smorzamento da bicchiere fino ad A_MAX_DISTESA, poi regime
            setFaseOperativa(SMORZAMENTO);
            stato = DISTESA_DISCESA;
            accendiLed(3);
            break;
        case DISTESA_SALITA:
        case DISTESA_DISCESA:
        case DISTESA_REGIME:
            avviaBlinkErrore(3, true);   // azione propria in corso
            break;
        default:
            avviaBlinkErrore(3, false);  // stato incompatibile
            break;
    }
}

// ============================================================================
// AGGIORNAMENTO MACCHINA A STATI  (chiamato ogni loop)
// ============================================================================

void aggiornaStateMachine() {
    float theta = getTheta();
    float A     = getAmpiezza();

    switch (stato) {

        case SALITA:
            if (A > A_MIN_BICCHIERE && fabsf(theta) > A * SOGLIA_PICCO) {
                latoBicchiere = (theta > 0.0f) ? +1 : -1;
                snapAlPicco(latoBicchiere);
                stato = BICCHIERE;
                spegniLed(0);
            }
            break;

        case CONCERTO:
            if (!concertoPassatoZero && fabsf(theta) < A * SOGLIA_ZERO) {
                concertoPassatoZero = true;
            }
            if (concertoPassatoZero && fabsf(theta) > A * SOGLIA_PICCO) {
                int latoAttuale = (theta > 0.0f) ? +1 : -1;
                if (latoAttuale != latoBicchiere) {
                    latoBicchiere = latoAttuale;
                    snapAlPicco(latoBicchiere);
                    stato = BICCHIERE;
                    spegniLed(1);
                }
            }
            break;

        case CALATA:
            if (A < A_MIN) {
                azzeraTarget();
                stato = RIPOSO;
                spegniLed(2);
            }
            break;

        case DISTESA_SALITA:
            if (A >= A_MAX_DISTESA) {
                setFaseOperativa(REGIME);
                stato = DISTESA_REGIME;
            }
            break;

        case DISTESA_DISCESA:
            if (A <= A_MAX_DISTESA) {
                setFaseOperativa(REGIME);
                stato = DISTESA_REGIME;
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
    motoreStepperInit();
    pinMode(PIN_BUZZER, OUTPUT);

    ConfigFisica cfg;
    cfg.omega0               = OMEGA_0;
    cfg.aIniziale            = A_INIZIALE;
    cfg.aMax                 = A_MAX;
    cfg.aMin                 = A_MIN;
    cfg.angoloSpinta         = ANGOLO_SPINTA;
    cfg.incrementoA          = INCREMENTO_A;
    cfg.kSmorzamentoNaturale = K_SMORZAMENTO_NATURALE;
    cfg.kSmorzamentoForzato  = K_SMORZAMENTO_FORZATO;
    cfg.passiPerRad          = PASSI_GIRO_MOTORE * RAPPORTO_RIDUZIONE / (2.0f * PI);
    cfg.intervalloMinStepUs  = INTERVALLO_MIN_STEP_US;
    motoreFisicaConfigura(cfg);

    pulsantiInit({onPulsante1, onPulsante2, onPulsante3, onPulsante4});
}

void loop() {
    aggiornaPulsanti();

    if (stato != RIPOSO && stato != BICCHIERE) {
        aggiornaModelloFisico();
        verificaTocco();
    }

    aggiornaMotore();
    aggiornaStateMachine();
}
