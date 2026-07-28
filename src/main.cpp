// ============================================================================
// EBells26 - Controllo motorizzazione campanile in miniatura
// Motori stepper + CNC shield
// ============================================================================

#include <Arduino.h>
#include "motore_stepper.h"
#include "pulsanti.h"
#include "campane.h"

// ============================================================================
// HARDWARE E SELEZIONE BOARD (UNO vs MEGA)
// ============================================================================

static const uint8_t PIN_BUZZER           = 9;
static const uint8_t PIN_SWITCH_EMERGENZA = A4;  // toggle ON = sganciato, OFF = normale
static const uint8_t PIN_LED_SGANCIO     = A5;  // lampeggia quando motori sganciati

// Definiamo quanti gruppi di controllo fisici vogliamo attivare
#define N_GRUPPI_ATTIVI 2  // Cambia a 2 (o più) quando usi Arduino Mega

#if (N_GRUPPI_ATTIVI > 1)
    // ------------------------------------------------------------------------
    // CONFIGURAZIONE MULTI-CAMPANA (Arduino Mega)
    // ------------------------------------------------------------------------
    #if defined(__AVR_ATmega328P__)
        #error "ERRORE DI COMPILAZIONE: Arduino Uno non ha abbastanza pin analogici/digitali per gestire più di 1 campana. Imposta N_GRUPPI_ATTIVI a 1 oppure seleziona la scheda Arduino Mega."
    #endif

    // Pin Motori (Step, Dir, Enable) per ciascun asse/motore
    static const uint8_t PIN_STEP[] = { 2, 3 };
    static const uint8_t PIN_DIR[]  = { 5, 6 };
    static const uint8_t PIN_EN[]   = { 8, 11 };

    // Matrice dei gruppi di pulsanti (Richiede pin A6+ presenti solo su Mega)
    static GruppoPulsanti gruppi[] = {
        { {A0, A1, A2, A3}, {3, 4, 6, 7} },      // Gruppo 0
        { {A6, A7, A8, A9}, {22, 23, 24, 25} },   // Gruppo 1
        { {A10, A11, A12, A13}, {28, 29, 30, 31} }
    };

    static uint8_t campanaPerGruppo[] = { 0, 1 };

#else
    // ------------------------------------------------------------------------
    // CONFIGURAZIONE SINGOLA CAMPANA (Arduino Uno + CNC Shield)
    // ------------------------------------------------------------------------
    static const uint8_t PIN_STEP[] = { 2 };
    static const uint8_t PIN_DIR[]  = { 5 };
    static const uint8_t PIN_EN[]   = { 8 };

    // Pannello unico basato sui pin di default dell'Uno
    static GruppoPulsanti gruppi[] = {
        { {A0, A1, A2, A3}, {3, 4, 6, 7} }       // Gruppo 0
    };

    static uint8_t campanaPerGruppo[] = { 0 };

#endif

static constexpr uint8_t MICROSTEPPING = 32;

static uint8_t microstepping = MICROSTEPPING;  // Variabile che può cambiare a runtime

static constexpr uint8_t N_MAX_CAMPANE = sizeof(campane) / sizeof(campane[0]);

static IstanzaMotore motori[N_MAX_CAMPANE];

// Legge le proprietà fisiche della campana specificata dall'indice ic 
// (frequenza naturale $\omega_0$, ampiezza massima/minima, costante di riduzione, 
// microstepping) e le converte in parametri di controllo per la fisica del motore
// stepper (come passi/rad).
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
    
    // Calcolo passi per radiante
    cfg.passiPerRad          = cc.passiGiroMotore * microstepping * cc.rapportoRiduzione / (2.0f * PI);
    
    // Riduci l'intervallo con il microstepping, MA metti un limite minimo di sicurezza (es. 40 us)
    // per evitare che Arduino perda passi durante il loop
    unsigned long intervalloCalcolato = cc.intervalloMinStepUs / microstepping;
    if (intervalloCalcolato < 40UL) {
        intervalloCalcolato = 40UL; 
    }
    cfg.intervalloMinStepUs  = intervalloCalcolato;
    
    motoreFisicaConfigura(&motori[ic], cfg);
}

enum StatoCampana { // Macchina a stati per ciascuna campana
    RIPOSO, SALITA, BICCHIERE, CONCERTO, CALATA, 
    DISTESA_SALITA, DISTESA_DISCESA, DISTESA_REGIME
};

struct IstanzaCampana {
    StatoCampana stato               = RIPOSO;
    int          latoBicchiere       = +1;
    bool         concertoPassatoZero = false;
};

static IstanzaCampana istanze[N_MAX_CAMPANE];

static const float SOGLIA_PICCO = 0.97f;
static const float SOGLIA_ZERO  = 0.08f;

#define DURATA_TOCCO_MS 50 // Durata del suono di tocco in millisecondi

// Monitora la posizione angolare $\theta$ della campana. Quando supera l'angolo di tocco
// prescelto (aTocco) sia a destra che a sinistra, attiva un segnale acustico via buzzer e 
// invia un messaggio sulla porta seriale (TOCCO:ic) per notificarlo all'interfaccia Python. 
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
        Serial.print("TOCCO:");
        Serial.println(ic);
        giaDestro[ic] = true;
    }
    if (theta < -cc.aTocco && !giaSinistro[ic]) {
        tone(PIN_BUZZER, cc.freqToccoHz, DURATA_TOCCO_MS);
        Serial.print("TOCCO:");
        Serial.println(ic);
        giaSinistro[ic] = true;
    }

    prevTheta[ic] = theta;
}

static constexpr unsigned long ATTESA_SGANCIO_MS = 5000UL;
static bool          motoreSganciato      = false;
static unsigned long tSgancio             = 0;
static bool          ledSgancioErrore     = false;
static unsigned long ledSgancioErroreFine = 0;

// disabilita la coppia dei motori impostando il pin ENABLE su HIGH, 
// spegne i LED di stato, ed emette un suono d'allarme.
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

// riabilita i motori (ENABLE su LOW) e ripristina le configurazioni iniziali.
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

// Controlla la frequenza di lampeggio del LED di emergenza: lampeggia lentamente se lo
// sgancio è recente, rimane fisso se il sistema è pronto per il riaggancio, oppure
// lampeggia rapidamente in caso di errore.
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
        digitalWrite(PIN_LED_SGANCIO, HIGH);
    } else {
        if (now - ultimo >= 400UL) {
            digitalWrite(PIN_LED_SGANCIO, !digitalRead(PIN_LED_SGANCIO));
            ultimo = now;
        }
    }
}

// Gestisce la lettura dello switch fisico di emergenza applicando un filtro antirimbalzo
// software (debounce di 50 ms). Se azionato, attiva lo sgancio immediato o gestisce il
// riaggancio con timer di sicurezza di 5 secondi (ATTESA_SGANCIO_MS).
static void aggiornaSwitchEmergenza() {
    static bool          raw        = HIGH;
    static bool          confermato = HIGH;
    static unsigned long tCambio    = 0;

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

// SALITA: Avvia la fase di spinta fino a portare la campana in posizione "a bicchiere".
void onPulsante1(uint8_t ig) { 
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig];
    IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO: case DISTESA_SALITA: case DISTESA_REGIME:
            setFaseOperativa(&motori[ic], SPINTA);
            ist.stato = SALITA; spegniLed(ig, 3); accendiLed(ig, 0); break;
        case SALITA: avviaBlinkErrore(ig, 0, true); break;
        default: avviaBlinkErrore(ig, 0, false); break;
    }
}
    
// CONCERTO: Fa ribaltare la campana dall'altro lato quando si trova in equilibrio.
void onPulsante2(uint8_t ig) {
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig];
    IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case BICCHIERE:
            setFaseOperativa(&motori[ic], REGIME);
            ist.concertoPassatoZero = false; ist.stato = CONCERTO; accendiLed(ig, 1); break;
        case CONCERTO: avviaBlinkErrore(ig, 1, true); break;
        default: avviaBlinkErrore(ig, 1, false); break;
    }
}

// CALATA: Attiva lo smorzamento forzato per fermare la campana a riposo.
void onPulsante3(uint8_t ig) {
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig];
    IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO: break;
        case SALITA: case BICCHIERE: case DISTESA_SALITA: case DISTESA_DISCESA: case DISTESA_REGIME:
            setFaseOperativa(&motori[ic], SMORZAMENTO);
            ist.stato = CALATA; spegniLed(ig, 0); spegniLed(ig, 1); spegniLed(ig, 3); accendiLed(ig, 2); break;
        case CALATA: avviaBlinkErrore(ig, 2, true); break;
        default: break;
    }
}

// DISTESA: Avvia il movimento ad ampiezza costante per la suonata a distesa.
void onPulsante4(uint8_t ig) {
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig];
    IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO:
            setFaseOperativa(&motori[ic], SPINTA); ist.stato = DISTESA_SALITA; accendiLed(ig, 3); break;
        case BICCHIERE:
            setFaseOperativa(&motori[ic], SMORZAMENTO); ist.stato = DISTESA_DISCESA; accendiLed(ig, 3); break;
        case DISTESA_SALITA: case DISTESA_DISCESA: case DISTESA_REGIME:
            avviaBlinkErrore(ig, 3, true); break;
        default: avviaBlinkErrore(ig, 3, false); break;
    }
}

// ============================================================================
// AGGIORNAMENTO MACCHINA A STATI
// ============================================================================

void aggiornaStateMachine(uint8_t ig) {
    uint8_t ic = campanaPerGruppo[ig];
    IstanzaCampana& ist = istanze[ic];
    const ConfigCampana& cc = campane[ic];
    float theta = getTheta(&motori[ic]);
    float A     = getAmpiezza(&motori[ic]);

    switch (ist.stato) {

        case SALITA:
            if (A > cc.aMinBicchiere && fabsf(theta) > A * SOGLIA_PICCO) {
                ist.latoBicchiere = (theta > 0.0f) ? +1 : -1;
                snapAlPicco(&motori[ic], ist.latoBicchiere);
                ist.stato = BICCHIERE; spegniLed(ig, 0);
            }
            break;

        case CONCERTO:
            if (!ist.concertoPassatoZero && fabsf(theta) < A * SOGLIA_ZERO) ist.concertoPassatoZero = true;
            if (ist.concertoPassatoZero && fabsf(theta) > A * SOGLIA_PICCO) {
                int latoAttuale = (theta > 0.0f) ? +1 : -1;
                if (latoAttuale != ist.latoBicchiere) {
                    ist.latoBicchiere = latoAttuale;
                    snapAlPicco(&motori[ic], ist.latoBicchiere);
                    ist.stato = BICCHIERE; spegniLed(ig, 1);
                }
            }
            break;

        case CALATA:
            if (A < cc.aMin) { azzeraTarget(&motori[ic]); ist.stato = RIPOSO; spegniLed(ig, 2); }
            break;

        case DISTESA_SALITA:
            if (A >= cc.aMaxDistesa) { setFaseOperativa(&motori[ic], REGIME); ist.stato = DISTESA_REGIME; }
            break;

        case DISTESA_DISCESA:
            if (A <= cc.aMaxDistesa) { setFaseOperativa(&motori[ic], REGIME); ist.stato = DISTESA_REGIME; }
            break;
        default: break;
    }
}

// ============================================================================
// SETUP / LOOP
// ============================================================================
// Configura i pin di I/O (buzzer, switch di emergenza, LED), inizializza i driver stepper
// e carica la configurazione fisica per ogni campana attiva. Inoltre, attiva la libreria 
// dei pulsanti e apre la comunicazione seriale a 115200 baud.
void setup() {
    pinMode(PIN_BUZZER, OUTPUT);
    pinMode(PIN_SWITCH_EMERGENZA, INPUT_PULLUP);
    pinMode(PIN_LED_SGANCIO, OUTPUT);

    for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
        uint8_t ic = campanaPerGruppo[ig];
        motoreStepperInit(&motori[ic], PIN_STEP[ig], PIN_DIR[ig], PIN_EN[ig]);
        configuraMotore(ic);
    }

    pulsantiInit(gruppi, N_GRUPPI_ATTIVI, {onPulsante1, onPulsante2, onPulsante3, onPulsante4});
    Serial.begin(115200);
    
    // Comunica il numero di campane alla GUI
    Serial.print("NUM_CAMPANES:");
    Serial.println(N_GRUPPI_ATTIVI);
}

void inviaStatoSeriale() {
    static unsigned long ultimoInvio = 0;
    if (millis() - ultimoInvio >= 20) {
        ultimoInvio = millis();
        Serial.print("DATA:");
        for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
            uint8_t ic = campanaPerGruppo[ig];
            Serial.print(ic); Serial.print(",");
            Serial.print(getTheta(&motori[ic]), 4); Serial.print(",");
            // --- NUOVA RIGA: Invia l'angolo reale ---
            Serial.print(getThetaReale(&motori[ic]), 4); Serial.print(",");
            Serial.print(getAmpiezza(&motori[ic]), 4); Serial.print(",");
            Serial.print(istanze[ic].stato);
            if (ig < N_GRUPPI_ATTIVI - 1) Serial.print(";");
        }
        Serial.print("|SGANCIATO:");
        Serial.println(motoreSganciato ? 1 : 0);
    }
}

void leggiComandiSeriali() {
    if (Serial.available() > 0) {
        String cmd = Serial.readStringUntil('\n');
        cmd.trim();
        
        if (cmd.startsWith("CMD:")) {
            int commaIndex = cmd.indexOf(',');
            if (commaIndex > 0) {
                uint8_t ig = cmd.substring(4, commaIndex).toInt();
                String p = cmd.substring(commaIndex + 1);
                
                if (p == "P1") onPulsante1(ig);
                else if (p == "P2") onPulsante2(ig);
                else if (p == "P3") onPulsante3(ig);
                else if (p == "P4") onPulsante4(ig);
                // --- NUOVO COMANDO DA PYTHON ---
                else if (p == "SGANCIOTOGGLE") {
                    if (!motoreSganciato) {
                        // Se i motori sono attivi, li sganciamo
                        eseguiSgancio();
                    } else if (millis() - tSgancio >= ATTESA_SGANCIO_MS) {
                        // Se sono sganciati ed è passato il tempo di sicurezza, riagganciamo
                        eseguiRiagancio();
                    } else {
                        // Se l'utente cerca di riagganciare troppo presto, segnaliamo errore
                        ledSgancioErrore = true;
                        ledSgancioErroreFine = millis() + 1800UL;
                    }
                }
            }
        }
        
        if (cmd.startsWith("MICROSTEPPING:")) {
            uint8_t ms = cmd.substring(14).toInt();
            if (ms > 0 && ms <= 16) {
                microstepping = ms;  // Aggiorna la variabile
                // Riconfigura tutti i motori con il nuovo microstepping
                for (uint8_t ic = 0; ic < N_MAX_CAMPANE; ic++) {
                    configuraMotore(ic);
                }
                Serial.print("MICROSTEPPING_UPDATED:");
                Serial.println(microstepping);
            }
        }
    }
}

void loop() {
    aggiornaSwitchEmergenza();
    aggiornaLedSgancio();
    aggiornaPulsanti();
    leggiComandiSeriali();
    inviaStatoSeriale();

    for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
        uint8_t ic = campanaPerGruppo[ig];
        if (istanze[ic].stato != RIPOSO && istanze[ic].stato != BICCHIERE) {
            aggiornaModelloFisico(&motori[ic]);
            verificaTocco(ic);
        }
        // Esegui il gestore dello stepper
        aggiornaMotore(&motori[ic]);
        aggiornaStateMachine(ig);
    }
}