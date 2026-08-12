#include <Arduino.h>
#include "motore_stepper.h"
#include "pulsanti.h"
#include "campane.h"

static const uint8_t PIN_BUZZER           = 9;
static const uint8_t PIN_SWITCH_EMERGENZA = A4;  
static const uint8_t PIN_LED_SGANCIO     = A5;  

#define N_GRUPPI_ATTIVI 2  

#if (N_GRUPPI_ATTIVI > 1)
    #if defined(__AVR_ATmega328P__)
        #error "ERRORE DI COMPILAZIONE: Arduino Uno non ha abbastanza pin."
    #endif

    // Pin Motori (Step, Dir, Enable) per ciascun asse/motore.
    //
    // ATTENZIONE ai conflitti con i LED del pannello: il gruppo 0 usa i LED
    // D3/D4/D6/D7, quindi il motore 1 NON puo' usare D3 come STEP ne' D6 come
    // DIR (era il caso prima: ogni lampeggio del LED SALITA/CALATA iniettava
    // impulsi di passo nel secondo driver, e ogni passo faceva sfarfallare i
    // LED). Il motore 1 e' spostato su pin liberi del Mega.
    static const uint8_t PIN_STEP[] = { 2, 10 };
    static const uint8_t PIN_DIR[]  = { 5, 12 };
    static const uint8_t PIN_EN[]   = { 8, 11 };

    // I LED del gruppo 0 sono stati spostati su 34, 35, 36, 37 per non andare 
    // in conflitto hardware con i pin 3 e 6 usati dalla CNC shield.
    static GruppoPulsanti gruppi[] = {
        { {A0, A1, A2, A3}, {34, 35, 36, 37} },   // Gruppo 0
        { {A6, A7, A8, A9}, {22, 23, 24, 25} },   // Gruppo 1
        { {A10, A11, A12, A13}, {28, 29, 30, 31} }
    };

    static uint8_t campanaPerGruppo[] = { 0, 1 };
#else
    static const uint8_t PIN_STEP[] = { 2 };
    static const uint8_t PIN_DIR[]  = { 5 };
    static const uint8_t PIN_EN[]   = { 8 };
    static GruppoPulsanti gruppi[] = {
        { {A0, A1, A2, A3}, {34, 35, 36, 37} }       
    };
    static uint8_t campanaPerGruppo[] = { 0 };
#endif

// IMPORTANTE: questo valore deve coincidere con i DIP switch SW1/SW2/SW3 del
// TB6600. Se il driver e' impostato su 1/2 e qui c'e' 8, il firmware manda 4
// volte i passi necessari e la campana oscilla 4 volte piu' del modello
// (o viceversa): e' la prima cosa da verificare se il movimento reale non
// corrisponde a quello teorico. Vedi CABLAGGIO_MEGA.md §3.
static constexpr uint8_t MICROSTEPPING = 8;

static uint8_t microstepping = MICROSTEPPING;  // Variabile che può cambiare a runtime

static constexpr uint8_t N_MAX_CAMPANE = sizeof(campane) / sizeof(campane[0]);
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
    cfg.passiPerRad          = cc.passiGiroMotore * microstepping * cc.rapportoRiduzione / (2.0f * PI);
    
    unsigned long intervalloCalcolato = cc.intervalloMinStepUs / microstepping;
    if (intervalloCalcolato < 40UL) {
        intervalloCalcolato = 40UL;
    }
    cfg.intervalloMinStepUs  = intervalloCalcolato;

    // Tetto di velocita' passato al generatore di passi. Non e' piu' un valore
    // fisso cablato nel driver software (prima setMaxSpeed(4000), che tagliava
    // gia' a microstepping 8 dove servono ~5200 passi/s): deriva dal limite
    // meccanico dichiarato in campane.h, saturato alla frequenza del tick ISR.
    cfg.maxStepRate = 1000000.0f / (float)intervalloCalcolato;
    if (cfg.maxStepRate > (float)F_TICK_HZ) cfg.maxStepRate = (float)F_TICK_HZ;


    motoreFisicaConfigura(&motori[ic], cfg);
}

enum StatoCampana { RIPOSO, SALITA, BICCHIERE, CONCERTO, CALATA, DISTESA_SALITA, DISTESA_DISCESA, DISTESA_REGIME };

struct IstanzaCampana {
    StatoCampana stato               = RIPOSO;
    int          latoBicchiere       = +1;
    bool         concertoPassatoZero = false;
};

static IstanzaCampana istanze[N_MAX_CAMPANE];
static const float SOGLIA_PICCO = 0.97f;
static const float SOGLIA_ZERO  = 0.08f;
#define DURATA_TOCCO_MS 50 

void verificaTocco(uint8_t ic) {
    static float prevTheta[N_MAX_CAMPANE]   = {};
    static bool  giaDestro[N_MAX_CAMPANE]   = {};
    static bool  giaSinistro[N_MAX_CAMPANE] = {};
    float theta = getTheta(&motori[ic]);
    const ConfigCampana& cc = campane[ic];

    if (prevTheta[ic] >= 0.0f && theta < 0.0f) giaDestro[ic]   = false;
    if (prevTheta[ic] <= 0.0f && theta > 0.0f) giaSinistro[ic] = false;

    if (theta >  cc.aTocco && !giaDestro[ic]) {
        tone(PIN_BUZZER, cc.freqToccoHz, DURATA_TOCCO_MS);
        Serial.print("TOCCO:"); Serial.println(ic);
        giaDestro[ic] = true;
    }
    if (theta < -cc.aTocco && !giaSinistro[ic]) {
        tone(PIN_BUZZER, cc.freqToccoHz, DURATA_TOCCO_MS);
        Serial.print("TOCCO:"); Serial.println(ic);
        giaSinistro[ic] = true;
    }
    prevTheta[ic] = theta;
}

static constexpr unsigned long ATTESA_SGANCIO_MS = 5000UL;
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
    tone(PIN_BUZZER, 250, 800); 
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
        if (now >= ledSgancioErroreFine) ledSgancioErrore = false;
        else {
            if (now - ultimo >= 110UL) { digitalWrite(PIN_LED_SGANCIO, !digitalRead(PIN_LED_SGANCIO)); ultimo = now; }
            return;
        }
    }
    bool pronto = (now - tSgancio >= ATTESA_SGANCIO_MS);
    if (pronto) digitalWrite(PIN_LED_SGANCIO, HIGH);
    else if (now - ultimo >= 400UL) { digitalWrite(PIN_LED_SGANCIO, !digitalRead(PIN_LED_SGANCIO)); ultimo = now; }
}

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
            if (!motoreSganciato) eseguiSgancio();
            else if (millis() - tSgancio >= ATTESA_SGANCIO_MS) eseguiRiagancio();
            else { ledSgancioErrore = true; ledSgancioErroreFine = millis() + 1800UL; }
        }
    }
}

void onPulsante1(uint8_t ig) { 
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig]; IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO: case DISTESA_SALITA: case DISTESA_REGIME:
            setFaseOperativa(&motori[ic], SPINTA); ist.stato = SALITA; spegniLed(ig, 3); accendiLed(ig, 0); break;
        case SALITA: avviaBlinkErrore(ig, 0, true); break;
        default: avviaBlinkErrore(ig, 0, false); break;
    }
}
    
void onPulsante2(uint8_t ig) {
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig]; IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case BICCHIERE: setFaseOperativa(&motori[ic], REGIME); ist.concertoPassatoZero = false; ist.stato = CONCERTO; accendiLed(ig, 1); break;
        case CONCERTO: avviaBlinkErrore(ig, 1, true); break;
        default: avviaBlinkErrore(ig, 1, false); break;
    }
}

void onPulsante3(uint8_t ig) {
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig]; IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO: break;
        case SALITA: case BICCHIERE: case DISTESA_SALITA: case DISTESA_DISCESA: case DISTESA_REGIME:
            setFaseOperativa(&motori[ic], SMORZAMENTO); ist.stato = CALATA; spegniLed(ig, 0); spegniLed(ig, 1); spegniLed(ig, 3); accendiLed(ig, 2); break;
        case CALATA: avviaBlinkErrore(ig, 2, true); break;
        default: break;
    }
}

void onPulsante4(uint8_t ig) {
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig]; IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO: setFaseOperativa(&motori[ic], SPINTA); ist.stato = DISTESA_SALITA; accendiLed(ig, 3); break;
        case BICCHIERE: setFaseOperativa(&motori[ic], SMORZAMENTO); ist.stato = DISTESA_DISCESA; accendiLed(ig, 3); break;
        case DISTESA_SALITA: case DISTESA_DISCESA: case DISTESA_REGIME: avviaBlinkErrore(ig, 3, true); break;
        default: avviaBlinkErrore(ig, 3, false); break;
    }
}

void aggiornaStateMachine(uint8_t ig) {
    uint8_t ic = campanaPerGruppo[ig];
    IstanzaCampana& ist = istanze[ic];
    const ConfigCampana& cc = campane[ic];
    float theta = getTheta(&motori[ic]);
    float A     = getAmpiezza(&motori[ic]);

    switch (ist.stato) {
        case SALITA:
            if (A > cc.aMinBicchiere && fabsf(theta) > A * SOGLIA_PICCO) {
                ist.latoBicchiere = (theta > 0.0f) ? +1 : -1; snapAlPicco(&motori[ic], ist.latoBicchiere); ist.stato = BICCHIERE; spegniLed(ig, 0);
            } break;
        case CONCERTO:
            if (!ist.concertoPassatoZero && fabsf(theta) < A * SOGLIA_ZERO) ist.concertoPassatoZero = true;
            if (ist.concertoPassatoZero && fabsf(theta) > A * SOGLIA_PICCO) {
                int latoAttuale = (theta > 0.0f) ? +1 : -1;
                if (latoAttuale != ist.latoBicchiere) {
                    ist.latoBicchiere = latoAttuale; snapAlPicco(&motori[ic], ist.latoBicchiere); ist.stato = BICCHIERE; spegniLed(ig, 1);
                }
            } break;
        case CALATA: if (A < cc.aMin) { azzeraTarget(&motori[ic]); ist.stato = RIPOSO; spegniLed(ig, 2); } break;
        case DISTESA_SALITA: if (A >= cc.aMaxDistesa) { setFaseOperativa(&motori[ic], REGIME); ist.stato = DISTESA_REGIME; } break;
        case DISTESA_DISCESA: if (A <= cc.aMaxDistesa) { setFaseOperativa(&motori[ic], REGIME); ist.stato = DISTESA_REGIME; } break;
        default: break;
    }
}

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
    Serial.print("NUM_CAMPANES:"); Serial.println(N_GRUPPI_ATTIVI);
}

void inviaStatoSeriale() {
    static unsigned long ultimoInvio       = 0;
    static unsigned long ultimoInvioConfig = 0;
    unsigned long now = millis();

    // Ri-invia NUM_CAMPANES ogni 5 s: la GUI puo' connettersi dopo il boot
    // e non perdera' il messaggio di configurazione iniziale.
    if (now - ultimoInvioConfig >= 5000UL) {
        ultimoInvioConfig = now;
        Serial.print("NUM_CAMPANES:");
        Serial.println(N_GRUPPI_ATTIVI);
    }

    if (now - ultimoInvio >= 20) {
        ultimoInvio = now;
        Serial.print("DATA:");
        for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
            uint8_t ic = campanaPerGruppo[ig];
            Serial.print(ic); Serial.print(",");
            Serial.print(getTheta(&motori[ic]), 4); Serial.print(",");
            Serial.print(getThetaReale(&motori[ic]), 4); Serial.print(",");
            Serial.print(getAmpiezza(&motori[ic]), 4); Serial.print(",");
            Serial.print(istanze[ic].stato);
            if (ig < N_GRUPPI_ATTIVI - 1) Serial.print(";");
        }
        Serial.print("|SGANCIATO:"); Serial.println(motoreSganciato ? 1 : 0);
    }
}

void eseguiComandoSeriale(String cmd);

// Assembla i comandi carattere per carattere senza mai bloccare.
//
// Prima si usava Serial.readStringUntil('\n'), che ha un timeout di 1 secondo:
// bastava un comando troncato o un byte di rumore senza newline per congelare
// il loop per un secondo intero. Con la generazione dei passi su interrupt un
// blocco del genere e' anche pericoloso (il motore continuerebbe all'ultima
// velocita' comandata), per questo il generatore ha comunque un watchdog.
void leggiComandiSeriali() {
    static char    buf[48];
    static uint8_t len = 0;

    while (Serial.available() > 0) {
        char c = (char)Serial.read();
        if (c == '\n' || c == '\r') {
            if (len > 0) {
                buf[len] = '\0';
                len = 0;
                eseguiComandoSeriale(String(buf));
            }
        } else if (len < sizeof(buf) - 1) {
            buf[len++] = c;
        } else {
            len = 0;  // riga troppo lunga: si scarta e si risincronizza
        }
    }
}

void eseguiComandoSeriale(String cmd) {
    cmd.trim();

    if (cmd.startsWith("CMD:")) {
        int commaIndex = cmd.indexOf(',');
        if (commaIndex > 0) {
            uint8_t ig = cmd.substring(4, commaIndex).toInt();
            String p = cmd.substring(commaIndex + 1);

            if (ig >= N_GRUPPI_ATTIVI) return;   // indice fuori range dalla GUI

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
        } else {
            // Il modello non evolve: azzera il feed-forward e tieni allineato il
            // cronometro, altrimenti alla ripresa dt risulta enorme e il primo
            // ciclo di integrazione viene scartato (scalino di posizione).
            motoreModelloInPausa(&motori[ic]);
        }
        // Aggiorna il comando di velocita' del generatore di passi.
        // I passi veri li emette l'ISR del Timer1, non questo loop.
        aggiornaMotore(&motori[ic]);
        aggiornaStateMachine(ig);
    }
}