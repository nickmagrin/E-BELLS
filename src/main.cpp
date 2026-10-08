#include <Arduino.h>
#include "motore_stepper.h"
#include "pulsanti.h"
#include "campane.h"

static const uint8_t PIN_BUZZER           = 9;
static const uint8_t PIN_SWITCH_EMERGENZA = A4;  
static const uint8_t PIN_LED_SGANCIO     = A5;  

#define N_GRUPPI_ATTIVI 6  

#if (N_GRUPPI_ATTIVI > 1)
    #if defined(__AVR_ATmega328P__)
        #error "ERRORE DI COMPILAZIONE: Arduino Uno non ha abbastanza pin."
    #endif

    // Pin Motori (Step, Dir, Enable) per ciascun asse/motore.
    //
    // I LED del gruppo 0 sono su D34-D37 (non piu' D3/D4/D6/D7), quindi
    // D3/D4/D6 sono ora liberi e riutilizzati per il motore 2.
    // D7 riutilizzato per EN del motore 5.
    // D50-D53 (SPI) usati come GPIO per i pulsanti del gruppo 5:
    // nessuna libreria SPI e' attiva in questo firmware.
    static const uint8_t PIN_STEP[] = { 2, 10, 3, 44, 26, 33 };
    static const uint8_t PIN_DIR[]  = { 5, 12, 4, 45, 27, 49 };
    static const uint8_t PIN_EN[]   = { 8, 11, 6, 46, 32,  7 };

    // I LED delle campane sono gestiti esclusivamente via GUI per risparmiare
    // calcoli e pin su Arduino Mega. Solo il LED di sgancio (A5) e' fisico.
    static GruppoPulsanti gruppi[] = {
        { {A0, A1, A2, A3} },          // Gruppo 0 — Campana piccola (NEMA 17, TB6600)
        { {A6, A7, A8, A9} },          // Gruppo 1 — Campana grande (NEMA 23, DM556T)
        { {A10, A11, A12, A13} },      // Gruppo 2 — NEMA 23 3 Nm (DM556T)
        { {38, 39, 40, 41} },          // Gruppo 3 — NEMA 23 1.9 Nm
        { {14, 15, 16, 17} },          // Gruppo 4 — NEMA 17 (TB6600)
        { {50, 51, 52, 53} }           // Gruppo 5 — NEMA 17 (TB6600)
    };

    //static uint8_t campanaPerGruppo[] = { 1, 0, 2, 3, 4, 5 };
    static uint8_t campanaPerGruppo[] = { 0, 1, 2, 3, 4, 5 };
#else
    static const uint8_t PIN_STEP[] = { 2 };
    static const uint8_t PIN_DIR[]  = { 5 };
    static const uint8_t PIN_EN[]   = { 8 };
    static GruppoPulsanti gruppi[] = {
        { {A0, A1, A2, A3} }       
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

// Configura i parametri fisici (inerzia, smorzamento, spinta) e i limiti di velocita' passi per una campana.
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

// ============================================================================
// PROTOCOLLO SERIALE BINARIO
// ============================================================================
// Header frame: 2 byte sincro (0xAA, 0x55)
// Struttura pacchetto: [0xAA] [0x55] [MSG_TYPE] [PAYLOAD_LEN] [PAYLOAD...] [CHECKSUM]
// CHECKSUM = XOR di tutti i byte da MSG_TYPE a fine PAYLOAD inclusa.
static const uint8_t SYNC1 = 0xAA;
static const uint8_t SYNC2 = 0x55;

enum TipoMessaggio : uint8_t {
    MSG_DATA   = 0x01,  // Telemetria campane
    MSG_TOCCO  = 0x02,  // Evento tocco campana
    MSG_CONFIG = 0x03   // Configurazione (num_campane, microstepping)
};

// Invia un frame binario con header sincrono, tipo, lunghezza, payload e checksum XOR.
static void inviaPacchettoBinario(uint8_t tipo, const uint8_t* payload, uint8_t len) {
    uint8_t frame[64];
    if ((uint16_t)(4 + len + 1) > sizeof(frame)) return;
    frame[0] = SYNC1;
    frame[1] = SYNC2;
    frame[2] = tipo;
    frame[3] = len;
    uint8_t chk = tipo ^ len;
    for (uint8_t i = 0; i < len; i++) {
        frame[4 + i] = payload[i];
        chk ^= payload[i];
    }
    frame[4 + len] = chk;
    Serial.write(frame, 4 + len + 1);
}

// Invia l'evento di tocco della campana (battacchio) tramite pacchetto binario MSG_TOCCO.
static void inviaToccoSeriale(uint8_t ic) {
    uint8_t payload[1] = { ic };
    inviaPacchettoBinario(MSG_TOCCO, payload, 1);
}

void inviaConfigSeriale();

// Rileva il punto di tocco del battacchio, attiva il buzzer e invia l'evento alla GUI.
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
        inviaToccoSeriale(ic);
        giaDestro[ic] = true;
    }
    if (theta < -cc.aTocco && !giaSinistro[ic]) {
        tone(PIN_BUZZER, cc.freqToccoHz, DURATA_TOCCO_MS);
        inviaToccoSeriale(ic);
        giaSinistro[ic] = true;
    }
    prevTheta[ic] = theta;
}

static constexpr unsigned long ATTESA_SGANCIO_MS = 5000UL;
static bool          motoreSganciato      = false;
static unsigned long tSgancio             = 0;
static bool          ledSgancioErrore     = false;
static unsigned long ledSgancioErroreFine = 0;

// Disabilita i driver motore, resetta le istanze delle campane e attiva lo sgancio di emergenza.
static void eseguiSgancio() {
    for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
        uint8_t ic = campanaPerGruppo[ig];
        configuraMotore(ic);
        istanze[ic] = IstanzaCampana{};
        digitalWrite(motori[ic].pinEn, HIGH);
    }
    tone(PIN_BUZZER, 250, 800); 
    tSgancio         = millis();
    motoreSganciato  = true;
    ledSgancioErrore = false;
}

// Riabilita i driver motore e riaggancia le campane allo stato operativo normale.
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

// Gestisce l'accensione e il lampeggio del LED di sgancio per indicare stato o errori di manovra.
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

// Legge l'interruttore fisico di emergenza con antirimbalzo ed esegue sgancio o riaggancio.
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

// Gestisce la pressione del pulsante P1: avvia o interrompe la sonata a distesa.
void onPulsante1(uint8_t ig) { // P1 - DISTESA
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig]; IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO: setFaseOperativa(&motori[ic], SPINTA); ist.stato = DISTESA_SALITA; break;
        case BICCHIERE: setFaseOperativa(&motori[ic], SMORZAMENTO); ist.stato = DISTESA_DISCESA; break;
        default: break;
    }
}
    
// Gestisce la pressione del pulsante P2: avvia la salita della campana verso il bicchiere.
void onPulsante2(uint8_t ig) { // P2 - SALITA
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig]; IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO: case DISTESA_SALITA: case DISTESA_REGIME:
            setFaseOperativa(&motori[ic], SPINTA); ist.stato = SALITA; break;
        default: break;
    }
}

// Gestisce la pressione del pulsante P3: avvia la sonata a concerto tra i due picchi.
void onPulsante3(uint8_t ig) { // P3 - CONCERTO
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig]; IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case BICCHIERE: setFaseOperativa(&motori[ic], REGIME); ist.concertoPassatoZero = false; ist.stato = CONCERTO; break;
        default: break;
    }
}

// Gestisce la pressione del pulsante P4: avvia la calata e la frenata della campana fino al riposo.
void onPulsante4(uint8_t ig) { // P4 - CALATA
    if (motoreSganciato) return;
    uint8_t ic = campanaPerGruppo[ig]; IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO: break;
        case SALITA: case BICCHIERE: case DISTESA_SALITA: case DISTESA_DISCESA: case DISTESA_REGIME:
            setFaseOperativa(&motori[ic], SMORZAMENTO); ist.stato = CALATA; break;
        default: break;
    }
}

// Aggiorna la macchina a stati finiti della campana rilevando picchi, zero-crossing e finecorsa.
void aggiornaStateMachine(uint8_t ig) {
    uint8_t ic = campanaPerGruppo[ig];
    IstanzaCampana& ist = istanze[ic];
    const ConfigCampana& cc = campane[ic];
    float theta = getTheta(&motori[ic]);
    float A     = getAmpiezza(&motori[ic]);

    switch (ist.stato) {
        case SALITA:
            if (A > cc.aMinBicchiere && fabsf(theta) > A * SOGLIA_PICCO) {
                ist.latoBicchiere = (theta > 0.0f) ? +1 : -1; snapAlPicco(&motori[ic], ist.latoBicchiere); ist.stato = BICCHIERE;
            } break;
        case CONCERTO:
            if (!ist.concertoPassatoZero && fabsf(theta) < A * SOGLIA_ZERO) ist.concertoPassatoZero = true;
            if (ist.concertoPassatoZero && fabsf(theta) > A * SOGLIA_PICCO) {
                int latoAttuale = (theta > 0.0f) ? +1 : -1;
                if (latoAttuale != ist.latoBicchiere) {
                    ist.latoBicchiere = latoAttuale; snapAlPicco(&motori[ic], ist.latoBicchiere); ist.stato = BICCHIERE;
                }
            } break;
        case CALATA: if (A < cc.aMin) { azzeraTarget(&motori[ic]); ist.stato = RIPOSO; } break;
        case DISTESA_SALITA: if (A >= cc.aMaxDistesa) { setFaseOperativa(&motori[ic], REGIME); ist.stato = DISTESA_REGIME; } break;
        case DISTESA_DISCESA: if (A <= cc.aMaxDistesa) { setFaseOperativa(&motori[ic], REGIME); ist.stato = DISTESA_REGIME; } break;
        default: break;
    }
}

// Inizializza i pin di I/O, i motori, i pulsanti e la comunicazione seriale verso la GUI.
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
    inviaConfigSeriale();
}

// Invia alla GUI il pacchetto di configurazione (numero campane attive e microstepping).
void inviaConfigSeriale() {
    uint8_t payload[2];
    payload[0] = N_GRUPPI_ATTIVI;
    payload[1] = microstepping;
    inviaPacchettoBinario(MSG_CONFIG, payload, 2);
}

// Invia periodicamente la telemetria completa delle campane in formato binario compatto.
void inviaStatoSeriale() {
    static unsigned long ultimoInvio       = 0;
    static unsigned long ultimoInvioConfig = 0;
    unsigned long now = millis();

    // Ri-invia configurazione ogni 5 s: la GUI puo' connettersi dopo il boot
    if (now - ultimoInvioConfig >= 5000UL) {
        ultimoInvioConfig = now;
        inviaConfigSeriale();
    }

    if (now - ultimoInvio >= 35) {
        ultimoInvio = now;

        // Payload compatto (1 + N*8 + 1 byte) per massima efficienza:
        // [N_CAMPANE] + N x [ic (1), th (2), thr (2), amp (2), stato (1)] + [sganciato (1)]
        // Per 6 campane: 1 + 48 + 1 = 50 byte.
        uint8_t payload[1 + N_GRUPPI_ATTIVI * 8 + 1];
        payload[0] = N_GRUPPI_ATTIVI;
        uint8_t idx = 1;

        for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
            uint8_t ic = campanaPerGruppo[ig];
            //payload[idx++] = ig;
            payload[idx++] = ic;
            int16_t th  = (int16_t)roundf(getTheta(&motori[ic]) * 1000.0f);
            int16_t thr = (int16_t)roundf(getThetaReale(&motori[ic]) * 1000.0f);
            int16_t amp = (int16_t)roundf(getAmpiezza(&motori[ic]) * 1000.0f);

            payload[idx++] = (uint8_t)(th & 0xFF);
            payload[idx++] = (uint8_t)((th >> 8) & 0xFF);

            payload[idx++] = (uint8_t)(thr & 0xFF);
            payload[idx++] = (uint8_t)((thr >> 8) & 0xFF);

            payload[idx++] = (uint8_t)(amp & 0xFF);
            payload[idx++] = (uint8_t)((amp >> 8) & 0xFF);

            payload[idx++] = (uint8_t)istanze[ic].stato;
        }
        payload[idx++] = (uint8_t)(motoreSganciato ? 1 : 0);

        inviaPacchettoBinario(MSG_DATA, payload, idx);
    }
}

void eseguiComandoSeriale(const char* cmd);

// Assembla i comandi carattere per carattere senza mai bloccare
// ed elabora stringhe C fisse senza ricorrere alla classe String (zero heap).
void leggiComandiSeriali() {
    static char    buf[48];
    static uint8_t len = 0;

    while (Serial.available() > 0) {
        char c = (char)Serial.read();
        if (c == '\n' || c == '\r') {
            if (len > 0) {
                buf[len] = '\0';
                len = 0;
                eseguiComandoSeriale(buf);
            }
        } else if (len < sizeof(buf) - 1) {
            buf[len++] = c;
        } else {
            len = 0;  // riga troppo lunga: scarta e risincronizza
        }
    }
}

// Decodifica ed esegue i comandi ricevuti via seriale dalla GUI (pulsanti, sgancio, microstepping).
void eseguiComandoSeriale(const char* cmd) {
    while (*cmd == ' ' || *cmd == '\t') cmd++;

    if (strncmp(cmd, "CMD:", 4) == 0) {
        cmd += 4;
        const char* virgola = strchr(cmd, ',');
        if (virgola != nullptr) {
            uint8_t ig = (uint8_t)atoi(cmd);
            const char* p = virgola + 1;

            if (ig >= N_GRUPPI_ATTIVI) return;   // indice fuori range dalla GUI

            if (strcmp(p, "P1") == 0) onPulsante1(ig);
            else if (strcmp(p, "P2") == 0) onPulsante2(ig);
            else if (strcmp(p, "P3") == 0) onPulsante3(ig);
            else if (strcmp(p, "P4") == 0) onPulsante4(ig);
            else if (strcmp(p, "SGANCIOTOGGLE") == 0) {
                if (!motoreSganciato) {
                    eseguiSgancio();
                } else if (millis() - tSgancio >= ATTESA_SGANCIO_MS) {
                    eseguiRiagancio();
                } else {
                    ledSgancioErrore = true;
                    ledSgancioErroreFine = millis() + 1800UL;
                }
            }
        }
    } else if (strncmp(cmd, "MICROSTEPPING:", 14) == 0) {
        uint8_t ms = (uint8_t)atoi(cmd + 14);
        if (ms > 0 && ms <= 16) {
            microstepping = ms;
            for (uint8_t ic = 0; ic < N_MAX_CAMPANE; ic++) {
                configuraMotore(ic);
            }
            inviaConfigSeriale();
        }
    }
}

// Ciclo principale: aggiorna I/O fisici, telemetria seriale, modelli fisici e macchine a stati.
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