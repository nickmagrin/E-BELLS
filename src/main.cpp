#include <Arduino.h>
#include <EEPROM.h>
#include <Wire.h>
#include <SPI.h>
#include <SD.h>
#include <U8g2lib.h>
#include "motore_stepper.h"
#include "pulsanti.h"
#include "campane.h"

static const uint8_t PIN_BUZZER           = 9;
static const uint8_t PIN_SWITCH_EMERGENZA = A4;  
static const uint8_t PIN_LED_SGANCIO     = A5;  

// Interfaccia OLED I2C (D20=SDA, D21=SCL) + 4 Pulsanti Menu + Modulo SD SPI (D50-D53)
static const uint8_t PIN_OLED_SDA            = 20;
static const uint8_t PIN_OLED_SCL            = 21;
static const uint8_t PIN_SD_CS               = 53;
static const uint8_t PIN_OLED_BTN_DEFAULT[4] = { 18, 19, 22, 23 };
static uint8_t       PIN_OLED_BTN[4]         = { 18, 19, 22, 23 };

#define N_GRUPPI_ATTIVI 6  

#if (N_GRUPPI_ATTIVI > 1)
    #if defined(__AVR_ATmega328P__)
        #error "ERRORE DI COMPILAZIONE: Arduino Uno non ha abbastanza pin."
    #endif

    // Pin Motori predefiniti di fabbrica (fallback se la EEPROM non è inizializzata)
    static const uint8_t PIN_STEP_DEFAULT[] = { 2, 10, 3, 44, 26, 33 };
    static const uint8_t PIN_DIR_DEFAULT[]  = { 5, 12, 4, 45, 27, 49 };
    static const uint8_t PIN_EN_DEFAULT[]   = { 8, 11, 6, 46, 32, 7 };

    static const uint8_t GRUPPI_DEFAULT[N_GRUPPI_ATTIVI][4] = {
        { A0, A1, A2, A3 },
        { A6, A7, A8, A9 },
        { A10, A11, A12, A13 },
        { 38, 39, 40, 41 },
        { 14, 15, 16, 17 },
        { 24, 25, 28, 29 }
    };

    // Array dinamici attivi (inizializzati con i default, aggiornabili da EEPROM / seriale)
    static uint8_t PIN_STEP[] = { 2, 10, 3, 44, 26, 33 };
    static uint8_t PIN_DIR[]  = { 5, 12, 4, 45, 27, 49 };
    static uint8_t PIN_EN[]   = { 8, 11, 6, 46, 32, 7 };

    static GruppoPulsanti gruppi[] = {
        { {A0, A1, A2, A3} },
        { {A6, A7, A8, A9} },
        { {A10, A11, A12, A13} },
        { {38, 39, 40, 41} },
        { {14, 15, 16, 17} },
        { {24, 25, 28, 29} }
    };

    static uint8_t campanaPerGruppo[] = { 0, 1, 2, 3, 4, 5 };
#else
    static const uint8_t PIN_STEP_DEFAULT[] = { 2 };
    static const uint8_t PIN_DIR_DEFAULT[]  = { 5 };
    static const uint8_t PIN_EN_DEFAULT[]   = { 8 };
    static const uint8_t GRUPPI_DEFAULT[1][4] = { {A0, A1, A2, A3} };

    static uint8_t PIN_STEP[] = { 2 };
    static uint8_t PIN_DIR[]  = { 5 };
    static uint8_t PIN_EN[]   = { 8 };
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

static constexpr uint8_t N_MAX_CAMPANE = sizeof(campane_default) / sizeof(campane_default[0]);
static ConfigCampana campane[N_MAX_CAMPANE];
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
    MSG_CONFIG = 0x03,  // Configurazione (num_campane, microstepping)
    MSG_PULSANTE = 0x04, // Evento pressione pulsante fisico
    MSG_OLED     = 0x05  // Stato/testo display OLED + etichette softkey
};

// Invia un frame binario con header sincrono, tipo, lunghezza, payload e checksum XOR.
static void inviaPacchettoBinario(uint8_t tipo, const uint8_t* payload, uint8_t len) {
    uint8_t frame[128];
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

// Invia l'evento di pressione pulsante fisico tramite pacchetto binario MSG_PULSANTE.
static void inviaPulsanteSeriale(uint8_t ig, uint8_t btn) {
    uint8_t payload[2] = { ig, btn };
    inviaPacchettoBinario(MSG_PULSANTE, payload, 2);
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
    extern void segnaOledDirty();
    segnaOledDirty();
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
    extern void segnaOledDirty();
    segnaOledDirty();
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

static bool bellsLocked = false;
static bool oledPresent = false;
static void sdLogEvento(uint8_t ig, const char* cmdStr);

// Gestisce la pressione del pulsante P1: avvia o interrompe la sonata a distesa.
void onPulsante1(uint8_t ig) { // P1 - DISTESA
    inviaPulsanteSeriale(ig, 1);
    if (motoreSganciato || bellsLocked) return;
    sdLogEvento(ig, "P1");
    uint8_t ic = campanaPerGruppo[ig]; IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO: setFaseOperativa(&motori[ic], SPINTA); ist.stato = DISTESA_SALITA; break;
        case BICCHIERE: setFaseOperativa(&motori[ic], SMORZAMENTO); ist.stato = DISTESA_DISCESA; break;
        default: break;
    }
}
    
// Gestisce la pressione del pulsante P2: avvia la salita della campana verso il bicchiere.
void onPulsante2(uint8_t ig) { // P2 - SALITA
    inviaPulsanteSeriale(ig, 2);
    if (motoreSganciato || bellsLocked) return;
    sdLogEvento(ig, "P2");
    uint8_t ic = campanaPerGruppo[ig]; IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case RIPOSO: case DISTESA_SALITA: case DISTESA_REGIME:
            setFaseOperativa(&motori[ic], SPINTA); ist.stato = SALITA; break;
        default: break;
    }
}

// Gestisce la pressione del pulsante P3: avvia la sonata a concerto tra i due picchi.
void onPulsante3(uint8_t ig) { // P3 - CONCERTO
    inviaPulsanteSeriale(ig, 3);
    if (motoreSganciato || bellsLocked) return;
    sdLogEvento(ig, "P3");
    uint8_t ic = campanaPerGruppo[ig]; IstanzaCampana& ist = istanze[ic];
    switch (ist.stato) {
        case BICCHIERE: setFaseOperativa(&motori[ic], REGIME); ist.concertoPassatoZero = false; ist.stato = CONCERTO; break;
        default: break;
    }
}

// Gestisce la pressione del pulsante P4: avvia la calata e la frenata della campana fino al riposo.
void onPulsante4(uint8_t ig) { // P4 - CALATA
    inviaPulsanteSeriale(ig, 4);
    if (motoreSganciato || bellsLocked) return;
    sdLogEvento(ig, "P4");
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

// ============================================================================
// DISPLAY OLED 0.96" (U8G2 PAGE-BUFFER) & 4 SOFTKEY CONTESTUALI (FASE 3 + 4)
// ============================================================================
static U8G2_SSD1306_128X64_NONAME_1_HW_I2C u8g2(U8G2_R0, U8X8_PIN_NONE);

static void salvaPinSuEEPROM();
static void salvaParametriSuEEPROM();
static void resetParamEEPROM();

enum SchermoOledId : uint8_t {
    OLED_HOME        = 0,
    OLED_BELLS       = 1,
    OLED_DIAG        = 2,
    OLED_SD          = 3,
    OLED_MOTOR_TEST  = 4,
    OLED_BOOT_CHECK  = 5,
    OLED_SYS         = 6,
    OLED_MODE_SELECT = 7
};

static bool tutteCampaneARiposo() {
    for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
        if (istanze[campanaPerGruppo[ig]].stato != RIPOSO) return false;
    }
    return true;
}
static uint8_t oledScreenId = OLED_BOOT_CHECK;
static int8_t  oledCursor   = 0;
static uint8_t oledBellCmd  = 0;  // 0=P1(Dis), 1=P2(Sal), 2=P3(Con), 3=P4(Cal)
static bool    oledDirty    = true;

// Stato diagnostica boot / on-demand e test guidato motori
static bool          diagEepromOk     = false;
static bool          diagTimer1Ok     = false;
static uint8_t       diagButtonsStuck = 0;
static bool          bootAutoAdvance  = true;
static unsigned long bootCheckStartMs = 0;

static uint8_t       motorTestBell    = 0;
static uint8_t       motorTestPhase   = 0;  // 1=NUDGE+, 2=NUDGE-, 3=ZERO, 4=CONFIRM, 5=DONE
static unsigned long motorTestTimerMs = 0;
static uint8_t       motorTestPassed  = 0;
static uint8_t       motorTestSkipped = 0;

static char          sysStatusMsg[22] = "EEPROM: Pronta";

// ============================================================================
// GESTIONE SD CARD (D50-D53) — RIPRODUZIONE & REGISTRAZIONE AUTONOMA .EBC
// ============================================================================
static const uint8_t SD_MAX_ENTRIES = 24;
static bool          sdPresent      = false;
static char          sdCurrentDir[40] = "/";
static char          sdEntries[SD_MAX_ENTRIES][13];
static uint8_t       sdEntryType[SD_MAX_ENTRIES];  // 0=file, 1=dir, 2=parent(..), 3=rec(<REC>)
static uint8_t       sdEntryCount   = 0;

static bool          sdPlaying      = false;
static File          sdPlayFile;
static unsigned long sdPlayStartMs  = 0;
static unsigned long sdNextEventMs  = 0;
static int8_t        sdNextBell     = -1;  // -1 = ALL
static char          sdNextCmd[8]   = "";
static bool          sdHasNextEvent = false;
static char          sdActiveFile[13] = "";

static bool          sdRecording    = false;
static File          sdRecFile;
static unsigned long sdRecStartMs   = 0;
static char          sdRecName[13]  = "";

static File          sdWriteFile;
void segnaOledDirty();

static void sdBuildPath(const char* name, char* out, size_t outSz) {
    if (strcmp(sdCurrentDir, "/") == 0) {
        snprintf(out, outSz, "/%s", name);
    } else {
        snprintf(out, outSz, "%s/%s", sdCurrentDir, name);
    }
}

static bool sdIsEbcFile(const char* name) {
    size_t len = strlen(name);
    if (len < 4) return false;
    const char* ext = name + len - 4;
    return (strcasecmp(ext, ".ebc") == 0);
}

static void sdScansionaDir() {
    sdEntryCount = 0;
    if (!sdPresent) {
        sdPresent = SD.begin(PIN_SD_CS);
    }
    if (!sdPresent) return;

    if (strcmp(sdCurrentDir, "/") != 0) {
        snprintf(sdEntries[sdEntryCount], 13, "..");
        sdEntryType[sdEntryCount++] = 2;
    }
    snprintf(sdEntries[sdEntryCount], 13, "+ REGISTRA");
    sdEntryType[sdEntryCount++] = 3;

    File dir = SD.open(sdCurrentDir);
    if (!dir) return;
    while (sdEntryCount < SD_MAX_ENTRIES) {
        File entry = dir.openNextFile();
        if (!entry) break;
        const char* nm = entry.name();
        if (nm && nm[0] != '.') {
            if (entry.isDirectory()) {
                snprintf(sdEntries[sdEntryCount], 13, "%s", nm);
                sdEntryType[sdEntryCount++] = 1;
            } else if (sdIsEbcFile(nm)) {
                snprintf(sdEntries[sdEntryCount], 13, "%s", nm);
                sdEntryType[sdEntryCount++] = 0;
            }
        }
        entry.close();
    }
    dir.close();
}

static bool sdCaricaProssimoEvento() {
    sdHasNextEvent = false;
    if (!sdPlayFile) return false;
    char line[36];
    while (sdPlayFile.available()) {
        uint8_t pos = 0;
        while (sdPlayFile.available() && pos < sizeof(line) - 1) {
            char c = (char)sdPlayFile.read();
            if (c == '\r') continue;
            if (c == '\n') break;
            line[pos++] = c;
        }
        line[pos] = '\0';
        char* p = line;
        while (*p == ' ' || *p == '\t') p++;
        if (*p == '\0' || *p == '#') continue;

        char* c1 = strchr(p, ',');
        if (!c1) continue;
        *c1 = '\0';
        char* pBell = c1 + 1;
        char* c2 = strchr(pBell, ',');
        if (!c2) continue;
        *c2 = '\0';
        char* pCmd = c2 + 1;

        sdNextEventMs = (unsigned long)atol(p);
        sdNextBell = (strcasecmp(pBell, "ALL") == 0) ? -1 : (int8_t)atoi(pBell);
        snprintf(sdNextCmd, sizeof(sdNextCmd), "%s", pCmd);
        sdHasNextEvent = true;
        return true;
    }
    return false;
}

static void sdFermaPlay(bool fermaCampane = true) {
    if (sdPlayFile) sdPlayFile.close();
    sdPlaying = false;
    sdHasNextEvent = false;
    sdActiveFile[0] = '\0';
    if (fermaCampane && !motoreSganciato) {
        bool prevLock = bellsLocked;
        bellsLocked = false;
        for (uint8_t i = 0; i < N_GRUPPI_ATTIVI; i++) onPulsante4(i);
        bellsLocked = prevLock;
    }
    segnaOledDirty();
}

static bool sdAvviaPlay(const char* fullPath, const char* shortName) {
    if (!sdPresent) return false;
    if (sdPlaying) sdFermaPlay(false);
    sdPlayFile = SD.open(fullPath, FILE_READ);
    if (!sdPlayFile) return false;
    snprintf(sdActiveFile, sizeof(sdActiveFile), "%s", shortName);
    sdPlaying = true;
    bellsLocked = false;
    sdPlayStartMs = millis();
    if (!sdCaricaProssimoEvento()) {
        sdFermaPlay(false);
        return false;
    }
    segnaOledDirty();
    return true;
}

static void sdAvviaRec() {
    if (!sdPresent) return;
    if (sdPlaying) sdFermaPlay(false);
    char path[56];
    for (uint16_t n = 1; n <= 999; n++) {
        snprintf(sdRecName, sizeof(sdRecName), "REC_%03u.EBC", n);
        sdBuildPath(sdRecName, path, sizeof(path));
        if (!SD.exists(path)) break;
    }
    sdRecFile = SD.open(path, FILE_WRITE);
    if (!sdRecFile) return;
    sdRecFile.println("# EBells26 EBC v1");
    sdRecStartMs = millis();
    sdRecording = true;
    bellsLocked = false;
    segnaOledDirty();
}

static void sdFermaRec() {
    if (sdRecFile) {
        sdRecFile.flush();
        sdRecFile.close();
    }
    sdRecording = false;
    bellsLocked = true;
    sdScansionaDir();
    segnaOledDirty();
}

static void sdLogEvento(uint8_t ig, const char* cmdStr) {
    if (!sdRecording || !sdRecFile) return;
    unsigned long tMs = millis() - sdRecStartMs;
    sdRecFile.print(tMs);
    sdRecFile.print(',');
    sdRecFile.print(ig);
    sdRecFile.print(',');
    sdRecFile.println(cmdStr);
}

static void aggiornaSdPlayback() {
    if (!sdPlaying) return;
    if (motoreSganciato) {
        sdFermaPlay(false);
        return;
    }
    unsigned long elapsed = millis() - sdPlayStartMs;
    while (sdHasNextEvent && elapsed >= sdNextEventMs) {
        if (sdNextBell < 0) {
            for (uint8_t i = 0; i < N_GRUPPI_ATTIVI; i++) onPulsante4(i);
        } else if ((uint8_t)sdNextBell < N_GRUPPI_ATTIVI) {
            uint8_t ig = (uint8_t)sdNextBell;
            if (strcmp(sdNextCmd, "P1") == 0) onPulsante1(ig);
            else if (strcmp(sdNextCmd, "P2") == 0) onPulsante2(ig);
            else if (strcmp(sdNextCmd, "P3") == 0) onPulsante3(ig);
            else if (strcmp(sdNextCmd, "P4") == 0) onPulsante4(ig);
        }
        if (!sdCaricaProssimoEvento()) {
            sdFermaPlay(false);
            break;
        }
    }
}

static const char* statoCampanaSigla(StatoCampana s) {
    switch (s) {
        case RIPOSO:          return "RIP";
        case SALITA:          return "SAL";
        case BICCHIERE:       return "BIC";
        case CONCERTO:        return "CON";
        case CALATA:          return "CAL";
        case DISTESA_SALITA:
        case DISTESA_DISCESA:
        case DISTESA_REGIME:  return "DIS";
        default:              return "---";
    }
}

static void eseguiScanDiagnostica() {
    diagTimer1Ok = ((TCCR1B & 0x07) != 0) && ((TIMSK1 & (1 << OCIE1A)) != 0);
    uint8_t stuck = 0;
    for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
        for (uint8_t b = 0; b < 4; b++) {
            if (digitalRead(gruppi[ig].pinBtn[b]) == LOW) stuck++;
        }
    }
    for (uint8_t b = 0; b < 4; b++) {
        if (digitalRead(PIN_OLED_BTN[b]) == LOW) stuck++;
    }
    diagButtonsStuck = stuck;
}

static void avviaTestMotoreBell(uint8_t bellIdx) {
    if (bellIdx >= N_GRUPPI_ATTIVI) {
        motorTestPhase = 5;
        return;
    }
    motorTestBell = bellIdx;
    uint8_t ic = campanaPerGruppo[bellIdx];
    if (motoreSganciato || istanze[ic].stato != RIPOSO) {
        motorTestPhase = 4;
        return;
    }
    motori[ic].stepTarget = 16;
    motorTestPhase = 1;
    motorTestTimerMs = millis();
}

static void fermaTestMotoreCorrente() {
    if (motorTestBell < N_GRUPPI_ATTIVI) {
        uint8_t ic = campanaPerGruppo[motorTestBell];
        if (istanze[ic].stato == RIPOSO) {
            motori[ic].stepTarget = 0;
        }
    }
}

static void compilaSchermoOled(char* title, char lines[3][22], char btns[4][8], int8_t& cursorOut) {
    cursorOut = -1;
    if (motoreSganciato && oledScreenId != OLED_BOOT_CHECK && oledScreenId != OLED_DIAG) {
        snprintf(title, 22, "EMERGENZA");
        snprintf(lines[0], 22, "Motori sganciati");
        snprintf(lines[1], 22, "Premi switch A4");
        snprintf(lines[2], 22, "per riaggancio");
        snprintf(btns[0], 8, "---");
        snprintf(btns[1], 8, "---");
        snprintf(btns[2], 8, "DIAG");
        snprintf(btns[3], 8, "HOME");
    } else if (oledScreenId == OLED_BOOT_CHECK) {
        snprintf(title, 22, "BOOT AUTO-CHECK");
        snprintf(lines[0], 22, "EEP:%s  T1:%s", diagEepromOk ? "OK" : "DEF", diagTimer1Ok ? "OK" : "ERR");
        if (diagButtonsStuck > 0) {
            snprintf(lines[1], 22, "Pulsanti: BLK(%u)", diagButtonsStuck);
        } else {
            snprintf(lines[1], 22, "Pulsanti: OK");
        }
        snprintf(lines[2], 22, "E-Stop:%s (Blocc.)", motoreSganciato ? "SGANC" : "OK");
        snprintf(btns[0], 8, "DEEP");
        snprintf(btns[1], 8, "SKIP");
        snprintf(btns[2], 8, "RETRY");
        snprintf(btns[3], 8, "---");
    } else if (oledScreenId == OLED_MODE_SELECT) {
        snprintf(title, 22, "SELEZIONA MODO");
        snprintf(lines[0], 22, "1: Musica Libera");
        snprintf(lines[1], 22, "2: Brani SD (Fase5)");
        snprintf(lines[2], 22, "Campane bloccate");
        snprintf(btns[0], 8, "LIBERA");
        snprintf(btns[1], 8, "BRANI");
        snprintf(btns[2], 8, "---");
        snprintf(btns[3], 8, "BACK");
    } else if (oledScreenId == OLED_HOME) {
        snprintf(title, 22, "EBells26 [%d] %s", N_GRUPPI_ATTIVI, motoreSganciato ? "SGAN" : "OK");
        char buf0[22] = "";
        char buf1[22] = "";
        for (uint8_t i = 0; i < N_GRUPPI_ATTIVI && i < 3; i++) {
            char item[8];
            snprintf(item, sizeof(item), "%u:%s ", i + 1, statoCampanaSigla(istanze[campanaPerGruppo[i]].stato));
            strncat(buf0, item, sizeof(buf0) - strlen(buf0) - 1);
        }
        for (uint8_t i = 3; i < N_GRUPPI_ATTIVI && i < 6; i++) {
            char item[8];
            snprintf(item, sizeof(item), "%u:%s ", i + 1, statoCampanaSigla(istanze[campanaPerGruppo[i]].stato));
            strncat(buf1, item, sizeof(buf1) - strlen(buf1) - 1);
        }
        snprintf(lines[0], 22, "%s", buf0);
        snprintf(lines[1], 22, "%s", buf1[0] ? buf1 : "Musica Libera");
        snprintf(lines[2], 22, "uStep:1/%u  E:%s", microstepping, motoreSganciato ? "SGAN" : "OK");
        snprintf(btns[0], 8, "BELL");
        snprintf(btns[1], 8, "DIAG");
        snprintf(btns[2], 8, "MODE");
        snprintf(btns[3], 8, "SYS");
    } else if (oledScreenId == OLED_BELLS) {
        static const char* const cmdNames[4] = { "P1:Distesa", "P2:Salita", "P3:Concerto", "P4:Calata" };
        cursorOut = 0;
        snprintf(title, 22, "CONTROLLO CAMPANE");
        uint8_t maxTarget = N_GRUPPI_ATTIVI + 1;
        uint8_t sel = (uint8_t)((oledCursor % maxTarget + maxTarget) % maxTarget);
        if (sel < N_GRUPPI_ATTIVI) {
            snprintf(lines[0], 22, "> Campana %u [%s]", sel + 1, statoCampanaSigla(istanze[campanaPerGruppo[sel]].stato));
        } else {
            snprintf(lines[0], 22, "> TUTTE (%u camp.)", N_GRUPPI_ATTIVI);
        }
        snprintf(lines[1], 22, "Cmd: %s", cmdNames[oledBellCmd % 4]);
        snprintf(lines[2], 22, "INVIA per eseguire");
        snprintf(btns[0], 8, "BELL+");
        snprintf(btns[1], 8, "CMD+");
        snprintf(btns[2], 8, "INVIA");
        snprintf(btns[3], 8, "BACK");
    } else if (oledScreenId == OLED_DIAG) {
        snprintf(title, 22, "DIAGNOSTICA");
        snprintf(lines[0], 22, "EEP:%s  T1:%s", diagEepromOk ? "OK" : "DEF", diagTimer1Ok ? "OK" : "ERR");
        if (diagButtonsStuck > 0) {
            snprintf(lines[1], 22, "Pulsanti: BLK(%u)", diagButtonsStuck);
        } else {
            snprintf(lines[1], 22, "Pulsanti: OK");
        }
        snprintf(lines[2], 22, "E-Stop: %s", motoreSganciato ? "SGANC" : "OK");
        snprintf(btns[0], 8, "SCAN");
        snprintf(btns[1], 8, "MOTORI");
        snprintf(btns[2], 8, "BOOT");
        snprintf(btns[3], 8, "BACK");
    } else if (oledScreenId == OLED_MOTOR_TEST) {
        snprintf(title, 22, "TEST MOTORI");
        if (motorTestPhase == 5) {
            snprintf(lines[0], 22, "Test completato!");
            snprintf(lines[1], 22, "OK:%u  Saltati:%u", motorTestPassed, motorTestSkipped);
            snprintf(lines[2], 22, "Totale: %u motori", N_GRUPPI_ATTIVI);
            snprintf(btns[0], 8, "---");
            snprintf(btns[1], 8, "RETRY");
            snprintf(btns[2], 8, "OK");
            snprintf(btns[3], 8, "BACK");
        } else {
            uint8_t ic = campanaPerGruppo[motorTestBell];
            snprintf(lines[0], 22, "Motore %u / %u", motorTestBell + 1, N_GRUPPI_ATTIVI);
            if (motoreSganciato) {
                snprintf(lines[1], 22, "Motori sganciati!");
                snprintf(lines[2], 22, "Riaggancia o SKIP");
            } else if (istanze[ic].stato != RIPOSO) {
                snprintf(lines[1], 22, "Campana in moto");
                snprintf(lines[2], 22, "Attendi o SKIP");
            } else if (motorTestPhase < 4) {
                snprintf(lines[1], 22, "Impulso +/-16 step");
                snprintf(lines[2], 22, "Verifica movimento");
            } else {
                snprintf(lines[1], 22, "Motore %u si muove?", motorTestBell + 1);
                snprintf(lines[2], 22, "Conferma OK o SKIP");
            }
            snprintf(btns[0], 8, "SKIP");
            snprintf(btns[1], 8, "RETRY");
            snprintf(btns[2], 8, "OK");
            snprintf(btns[3], 8, "BACK");
        }
    } else if (oledScreenId == OLED_SYS) {
        snprintf(title, 22, "SISTEMA & CONFIG");
        snprintf(lines[0], 22, "FW: EBells26 v2.0");
        snprintf(lines[1], 22, "uStep:1/%u Camp:%u", microstepping, N_GRUPPI_ATTIVI);
        snprintf(lines[2], 22, "%s", sysStatusMsg);
        snprintf(btns[0], 8, "SAVE");
        snprintf(btns[1], 8, "RST_P");
        snprintf(btns[2], 8, "BOOT");
        snprintf(btns[3], 8, "BACK");
    } else {
        snprintf(title, 22, "ARCHIVIO SD");
        if (!sdPresent) {
            snprintf(lines[0], 22, "Nessuna SD rilevata");
            snprintf(lines[1], 22, "Inserisci scheda FAT");
            snprintf(lines[2], 22, "SPI: D50-D53 (CS 53)");
            snprintf(btns[0], 8, "---");
            snprintf(btns[1], 8, "RETRY");
            snprintf(btns[2], 8, "---");
            snprintf(btns[3], 8, "BACK");
        } else if (sdPlaying) {
            snprintf(lines[0], 22, "Riproduzione:");
            snprintf(lines[1], 22, "> %s", sdActiveFile);
            snprintf(lines[2], 22, "Premi STOP per ferm.");
            snprintf(btns[0], 8, "---");
            snprintf(btns[1], 8, "---");
            snprintf(btns[2], 8, "STOP");
            snprintf(btns[3], 8, "BACK");
        } else if (sdRecording) {
            snprintf(lines[0], 22, "Registrazione:");
            snprintf(lines[1], 22, "> %s", sdRecName);
            snprintf(lines[2], 22, "Usa i tasti campane");
            snprintf(btns[0], 8, "---");
            snprintf(btns[1], 8, "---");
            snprintf(btns[2], 8, "STOP");
            snprintf(btns[3], 8, "BACK");
        } else if (sdEntryCount == 0) {
            snprintf(lines[0], 22, "Dir: %s", sdCurrentDir);
            snprintf(lines[1], 22, "Nessun file .EBC");
            snprintf(lines[2], 22, "Esporta da PC GUI");
            snprintf(btns[0], 8, "---");
            snprintf(btns[1], 8, "RETRY");
            snprintf(btns[2], 8, "---");
            snprintf(btns[3], 8, "BACK");
        } else {
            uint8_t idx = (uint8_t)((oledCursor % sdEntryCount + sdEntryCount) % sdEntryCount);
            cursorOut = 0;
            if (sdEntryType[idx] == 1) snprintf(lines[0], 22, "> [%s]", sdEntries[idx]);
            else snprintf(lines[0], 22, "> %s", sdEntries[idx]);
            snprintf(lines[1], 22, "Dir: %s", sdCurrentDir);
            snprintf(lines[2], 22, "Elemento %u/%u", idx + 1, sdEntryCount);
            snprintf(btns[0], 8, "UP");
            snprintf(btns[1], 8, "DOWN");
            if (sdEntryType[idx] == 3) snprintf(btns[2], 8, "REC");
            else if (sdEntryType[idx] == 1 || sdEntryType[idx] == 2) snprintf(btns[2], 8, "OPEN");
            else snprintf(btns[2], 8, "PLAY");
            snprintf(btns[3], 8, "BACK");
        }
    }
}

static void inviaOledSeriale() {
    char title[22];
    char lines[3][22];
    char btns[4][8];
    int8_t cursorOut = -1;
    compilaSchermoOled(title, lines, btns, cursorOut);

    uint8_t payload[120];
    payload[0] = oledScreenId;
    payload[1] = (uint8_t)cursorOut;
    payload[2] = motoreSganciato ? 0x01 : 0x00;
    char textBuf[116];
    snprintf(textBuf, sizeof(textBuf), "%s\n%s\n%s\n%s\n%s|%s|%s|%s",
        title, lines[0], lines[1], lines[2], btns[0], btns[1], btns[2], btns[3]);
    size_t tlen = strlen(textBuf);
    if (tlen > sizeof(payload) - 3) tlen = sizeof(payload) - 3;
    memcpy(payload + 3, textBuf, tlen);
    inviaPacchettoBinario(MSG_OLED, payload, (uint8_t)(3 + tlen));
}

void segnaOledDirty() {
    oledDirty = true;
    inviaOledSeriale();
}

static void aggiornaOledFisico() {
    if (!oledPresent) { oledDirty = false; return; }
    static unsigned long ultimoRedraw = 0;
    unsigned long now = millis();
    if (!oledDirty || (now - ultimoRedraw < 100UL)) return;
    ultimoRedraw = now;
    oledDirty = false;

    char title[22];
    char lines[3][22];
    char btns[4][8];
    int8_t cursorOut = -1;
    compilaSchermoOled(title, lines, btns, cursorOut);

    u8g2.firstPage();
    do {
        u8g2.setFont(u8g2_font_6x10_tf);
        u8g2.setDrawColor(1);
        u8g2.drawStr(2, 11, title);
        u8g2.drawHLine(0, 14, 128);

        u8g2.setFont(u8g2_font_5x8_tf);
        for (uint8_t i = 0; i < 3; i++) {
            uint8_t y = 25 + i * 11;
            if ((int8_t)i == cursorOut && lines[i][0] != '\0') {
                u8g2.drawBox(0, y - 8, 128, 10);
                u8g2.setDrawColor(0);
                u8g2.drawStr(2, y, lines[i]);
                u8g2.setDrawColor(1);
            } else {
                u8g2.drawStr(2, y, lines[i]);
            }
        }

        u8g2.drawHLine(0, 52, 128);
        u8g2.setFont(u8g2_font_5x7_tf);
        for (uint8_t b = 0; b < 4; b++) {
            if (btns[b][0] != '\0' && strcmp(btns[b], "---") != 0) {
                uint8_t x = b * 32;
                u8g2.drawFrame(x + 1, 54, 30, 10);
                u8g2.drawStr(x + 3, 62, btns[b]);
            }
        }
    } while (u8g2.nextPage());
}

static void gestisciPulsanteOled(uint8_t btn) {
    if (btn >= 4) return;
    if (motoreSganciato && oledScreenId != OLED_BOOT_CHECK && oledScreenId != OLED_DIAG) {
        if (btn == 2) {
            eseguiScanDiagnostica();
            oledScreenId = OLED_DIAG;
        } else if (btn == 3) {
            oledScreenId = OLED_HOME;
        }
        segnaOledDirty();
        return;
    }

    if (oledScreenId == OLED_BOOT_CHECK) {
        bootAutoAdvance = false;
        if (btn == 0) {
            if (!motoreSganciato && tutteCampaneARiposo()) {
                motorTestPassed = 0;
                motorTestSkipped = 0;
                oledScreenId = OLED_MOTOR_TEST;
                avviaTestMotoreBell(0);
            } else {
                eseguiScanDiagnostica();
            }
        } else if (btn == 1) {
            bellsLocked = true;
            oledScreenId = OLED_MODE_SELECT;
            oledCursor = 0;
        } else if (btn == 2) {
            eseguiScanDiagnostica();
            bootCheckStartMs = millis();
        }
    } else if (oledScreenId == OLED_MODE_SELECT) {
        if (btn == 0) {
            bellsLocked = false;
            oledScreenId = OLED_HOME;
            oledCursor = 0;
        } else if (btn == 1) {
            bellsLocked = true;
            sdScansionaDir();
            oledScreenId = OLED_SD;
            oledCursor = 0;
        } else if (btn == 3) {
            eseguiScanDiagnostica();
            bellsLocked = true;
            oledScreenId = OLED_BOOT_CHECK;
            oledCursor = 0;
        }
    } else if (oledScreenId == OLED_HOME) {
        if (btn == 0) { oledScreenId = OLED_BELLS; oledCursor = 0; }
        else if (btn == 1) { eseguiScanDiagnostica(); oledScreenId = OLED_DIAG; oledCursor = 0; }
        else if (btn == 2) {
            if (tutteCampaneARiposo()) {
                bellsLocked = true;
                oledScreenId = OLED_MODE_SELECT;
                oledCursor = 0;
            }
        }
        else if (btn == 3) { oledScreenId = OLED_SYS; oledCursor = 0; }
    } else if (oledScreenId == OLED_BELLS) {
        uint8_t maxTarget = N_GRUPPI_ATTIVI + 1;
        if (btn == 0) {
            oledCursor = (oledCursor + 1) % maxTarget;
        } else if (btn == 1) {
            oledBellCmd = (oledBellCmd + 1) % 4;
        } else if (btn == 2) {
            uint8_t sel = (uint8_t)(oledCursor % maxTarget);
            uint8_t startIdx = (sel < N_GRUPPI_ATTIVI) ? sel : 0;
            uint8_t endIdx   = (sel < N_GRUPPI_ATTIVI) ? (sel + 1) : N_GRUPPI_ATTIVI;
            for (uint8_t i = startIdx; i < endIdx; i++) {
                switch (oledBellCmd % 4) {
                    case 0: onPulsante1(i); break;
                    case 1: onPulsante2(i); break;
                    case 2: onPulsante3(i); break;
                    case 3: onPulsante4(i); break;
                }
            }
        } else if (btn == 3) {
            oledScreenId = OLED_HOME;
            oledCursor = 0;
        }
    } else if (oledScreenId == OLED_DIAG) {
        if (btn == 0) {
            eseguiScanDiagnostica();
        } else if (btn == 1) {
            if (!motoreSganciato && tutteCampaneARiposo()) {
                motorTestPassed = 0;
                motorTestSkipped = 0;
                oledScreenId = OLED_MOTOR_TEST;
                avviaTestMotoreBell(0);
            }
        } else if (btn == 2) {
            eseguiScanDiagnostica();
            bootAutoAdvance = false;
            bootCheckStartMs = millis();
            oledScreenId = OLED_BOOT_CHECK;
        } else if (btn == 3) {
            oledScreenId = OLED_HOME;
            oledCursor = 0;
        }
    } else if (oledScreenId == OLED_MOTOR_TEST) {
        if (motorTestPhase == 5) {
            if (btn == 1) {
                motorTestPassed = 0;
                motorTestSkipped = 0;
                avviaTestMotoreBell(0);
            } else if (btn == 2 || btn == 3) {
                bellsLocked = true;
                oledScreenId = OLED_MODE_SELECT;
            }
        } else {
            if (btn == 0) {
                fermaTestMotoreCorrente();
                motorTestSkipped++;
                avviaTestMotoreBell(motorTestBell + 1);
            } else if (btn == 1) {
                avviaTestMotoreBell(motorTestBell);
            } else if (btn == 2) {
                fermaTestMotoreCorrente();
                motorTestPassed++;
                avviaTestMotoreBell(motorTestBell + 1);
            } else if (btn == 3) {
                fermaTestMotoreCorrente();
                oledScreenId = OLED_MODE_SELECT;
            }
        }
    } else if (oledScreenId == OLED_SYS) {
        if (btn == 0) {
            salvaPinSuEEPROM();
            salvaParametriSuEEPROM();
            diagEepromOk = true;
            snprintf(sysStatusMsg, 22, "EEPROM: Salvata!");
        } else if (btn == 1) {
            resetParamEEPROM();
            for (uint8_t i = 0; i < N_MAX_CAMPANE; i++) {
                campane[i] = campane_default[i];
                configuraMotore(i);
            }
            snprintf(sysStatusMsg, 22, "Param: Default!");
        } else if (btn == 2) {
            eseguiScanDiagnostica();
            bootAutoAdvance = false;
            bootCheckStartMs = millis();
            oledScreenId = OLED_BOOT_CHECK;
        } else if (btn == 3) {
            oledScreenId = OLED_HOME;
            oledCursor = 0;
        }
    } else {
        if (!sdPresent) {
            if (btn == 1) sdScansionaDir();
            else if (btn == 3) { bellsLocked = true; oledScreenId = OLED_MODE_SELECT; oledCursor = 0; }
        } else if (sdPlaying) {
            if (btn == 2) sdFermaPlay(true);
            else if (btn == 3) { sdFermaPlay(true); bellsLocked = true; oledScreenId = OLED_MODE_SELECT; oledCursor = 0; }
        } else if (sdRecording) {
            if (btn == 2) sdFermaRec();
            else if (btn == 3) { sdFermaRec(); oledScreenId = OLED_MODE_SELECT; oledCursor = 0; }
        } else if (sdEntryCount == 0) {
            if (btn == 1) sdScansionaDir();
            else if (btn == 3) { bellsLocked = true; oledScreenId = OLED_MODE_SELECT; oledCursor = 0; }
        } else {
            if (btn == 0) oledCursor = (oledCursor + sdEntryCount - 1) % sdEntryCount;
            else if (btn == 1) oledCursor = (oledCursor + 1) % sdEntryCount;
            else if (btn == 2) {
                uint8_t idx = (uint8_t)(oledCursor % sdEntryCount);
                if (sdEntryType[idx] == 3) {
                    sdAvviaRec();
                } else if (sdEntryType[idx] == 2) {
                    char* slash = strrchr(sdCurrentDir, '/');
                    if (slash && slash != sdCurrentDir) *slash = '\0';
                    else strcpy(sdCurrentDir, "/");
                    oledCursor = 0;
                    sdScansionaDir();
                } else if (sdEntryType[idx] == 1) {
                    char nextDir[40];
                    sdBuildPath(sdEntries[idx], nextDir, sizeof(nextDir));
                    snprintf(sdCurrentDir, sizeof(sdCurrentDir), "%s", nextDir);
                    oledCursor = 0;
                    sdScansionaDir();
                } else {
                    char fullPath[56];
                    sdBuildPath(sdEntries[idx], fullPath, sizeof(fullPath));
                    sdAvviaPlay(fullPath, sdEntries[idx]);
                }
            } else if (btn == 3) {
                bellsLocked = true;
                oledScreenId = OLED_MODE_SELECT;
                oledCursor = 0;
            }
        }
    }
    segnaOledDirty();
}

static void aggiornaMacchinaDiagnosticaOled() {
    unsigned long now = millis();
    if (oledScreenId == OLED_BOOT_CHECK && bootAutoAdvance) {
        bootAutoAdvance = false;
    } else if (oledScreenId == OLED_MOTOR_TEST && motorTestBell < N_GRUPPI_ATTIVI) {
        uint8_t ic = campanaPerGruppo[motorTestBell];
        if (motorTestPhase == 1 && (now - motorTestTimerMs >= 250UL)) {
            motorTestPhase = 2;
            motorTestTimerMs = now;
            if (istanze[ic].stato == RIPOSO && !motoreSganciato) motori[ic].stepTarget = -16;
        } else if (motorTestPhase == 2 && (now - motorTestTimerMs >= 250UL)) {
            motorTestPhase = 3;
            motorTestTimerMs = now;
            if (istanze[ic].stato == RIPOSO) motori[ic].stepTarget = 0;
        } else if (motorTestPhase == 3 && (now - motorTestTimerMs >= 200UL)) {
            motorTestPhase = 4;
            segnaOledDirty();
        }
    }

    static StatoCampana prevStati[N_MAX_CAMPANE] = {};
    static bool prevInit = false;
    bool statoCambiato = false;
    for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
        uint8_t ic = campanaPerGruppo[ig];
        if (!prevInit || prevStati[ic] != istanze[ic].stato) {
            prevStati[ic] = istanze[ic].stato;
            statoCambiato = true;
        }
    }
    prevInit = true;
    if (statoCambiato && (oledScreenId == OLED_HOME || oledScreenId == OLED_BELLS)) {
        segnaOledDirty();
    }
}

static void aggiornaPulsantiOled() {
    static bool          raw[4]        = { HIGH, HIGH, HIGH, HIGH };
    static bool          confermato[4] = { HIGH, HIGH, HIGH, HIGH };
    static unsigned long tCambio[4]    = { 0, 0, 0, 0 };
    unsigned long now = millis();
    for (uint8_t i = 0; i < 4; i++) {
        bool lettura = digitalRead(PIN_OLED_BTN[i]);
        if (lettura != raw[i]) { raw[i] = lettura; tCambio[i] = now; }
        if ((now - tCambio[i]) >= 50UL && raw[i] != confermato[i]) {
            confermato[i] = raw[i];
            if (confermato[i] == LOW) {
                gestisciPulsanteOled(i);
            }
        }
    }
}

// ============================================================================
// GESTIONE MEMORIZZAZIONE PIN E PARAMETRI SU EEPROM
// ============================================================================
#define EEPROM_MAGIC_0 0xEB
#define EEPROM_MAGIC_1 0x26
#define EEPROM_VERSION 3
#define EEPROM_START_ADDR 0

struct PinCampanaEEPROM {
    uint8_t step;
    uint8_t dir;
    uint8_t en;
    uint8_t p1;
    uint8_t p2;
    uint8_t p3;
    uint8_t p4;
};

struct ParamCampanaEEPROM {
    uint16_t rSalita;
    uint16_t rCalata;
    float    aDistesaDeg;
    float    aBicchiereDeg;
    float    periodoT;
    float    riduzione;
    uint16_t freqHz;
};

struct ConfigEEPROM {
    uint8_t magic0;
    uint8_t magic1;
    uint8_t version;
    uint8_t nCampane;
    uint8_t hasPins;
    PinCampanaEEPROM pinCampane[N_GRUPPI_ATTIVI];
    uint8_t hasOledPins;
    uint8_t oledBtnPins[4];
    uint8_t hasParams;
    ParamCampanaEEPROM paramCampane[N_MAX_CAMPANE];
    uint8_t checksum;
};

static ParamCampanaEEPROM paramsAttivi[N_MAX_CAMPANE];

// Aggiorna a caldo i parametri fisici e cinematici di una campana e ricalcola i limiti motore
static void applicaParametriCampana(uint8_t ic, uint16_t rSalita, uint16_t rCalata,
                                    float aDistesaDeg, float aBicchiereDeg,
                                    float periodoT, float riduzione, uint16_t freqHz) {
    if (ic >= N_MAX_CAMPANE) return;
    ConfigCampana& cc = campane[ic];

    if (rSalita < 1) rSalita = 1;
    if (rCalata < 1) rCalata = 1;
    if (periodoT < 0.2f) periodoT = 0.2f;

    paramsAttivi[ic].rSalita       = rSalita;
    paramsAttivi[ic].rCalata       = rCalata;
    paramsAttivi[ic].aDistesaDeg   = aDistesaDeg;
    paramsAttivi[ic].aBicchiereDeg = aBicchiereDeg;
    paramsAttivi[ic].periodoT      = periodoT;
    paramsAttivi[ic].riduzione     = riduzione;
    paramsAttivi[ic].freqHz        = freqHz;

    float a_bicchiere = aBicchiereDeg * PI / 180.0f;
    cc.aMinBicchiere = a_bicchiere;
    cc.aMaxDistesa   = aDistesaDeg * PI / 180.0f;
    cc.incrementoA   = (a_bicchiere - cc.aIniziale) / (float)rSalita;

    cc.rapportoRiduzione = riduzione;
    float fattore_w = (riduzione > 3.0f) ? 1.5f : 2.0f;
    cc.omega0 = fattore_w * PI / periodoT;

    float semi_t = periodoT / 2.0f;
    cc.kSmorzamentoForzato  = 5.8f / ((float)rCalata * semi_t);
    cc.kSmorzamentoNaturale = (riduzione > 3.0f) ? 0.010f : 0.015f;
    cc.freqToccoHz          = freqHz;

    configuraMotore(ic);
}

static uint8_t calcolaChecksumEEPROM(const ConfigEEPROM& cfg) {
    uint8_t chk = 0x5A;
    const uint8_t* p = (const uint8_t*)&cfg;
    for (size_t i = 0; i < sizeof(ConfigEEPROM) - 1; i++) {
        chk ^= p[i];
    }
    return chk;
}

static bool caricaDatiDaEEPROM() {
    ConfigEEPROM cfg;
    EEPROM.get(EEPROM_START_ADDR, cfg);

    if (cfg.magic0 != EEPROM_MAGIC_0 || cfg.magic1 != EEPROM_MAGIC_1) {
        return false;
    }
    if (cfg.version == EEPROM_VERSION) {
        if (cfg.checksum != calcolaChecksumEEPROM(cfg)) {
            return false;
        }
        if (cfg.hasPins && cfg.nCampane == N_GRUPPI_ATTIVI) {
            for (uint8_t i = 0; i < N_GRUPPI_ATTIVI; i++) {
                PIN_STEP[i] = cfg.pinCampane[i].step;
                PIN_DIR[i]  = cfg.pinCampane[i].dir;
                PIN_EN[i]   = cfg.pinCampane[i].en;
                gruppi[i].pinBtn[0] = cfg.pinCampane[i].p1;
                gruppi[i].pinBtn[1] = cfg.pinCampane[i].p2;
                gruppi[i].pinBtn[2] = cfg.pinCampane[i].p3;
                gruppi[i].pinBtn[3] = cfg.pinCampane[i].p4;
            }
        }
        if (cfg.hasOledPins) {
            for (uint8_t i = 0; i < 4; i++) {
                PIN_OLED_BTN[i] = cfg.oledBtnPins[i];
            }
        }
        if (cfg.hasParams) {
            for (uint8_t i = 0; i < N_MAX_CAMPANE; i++) {
                applicaParametriCampana(i,
                    cfg.paramCampane[i].rSalita,
                    cfg.paramCampane[i].rCalata,
                    cfg.paramCampane[i].aDistesaDeg,
                    cfg.paramCampane[i].aBicchiereDeg,
                    cfg.paramCampane[i].periodoT,
                    cfg.paramCampane[i].riduzione,
                    cfg.paramCampane[i].freqHz
                );
            }
        }
        return true;
    }
    return false;
}

static void salvaPinSuEEPROM() {
    ConfigEEPROM cfg;
    EEPROM.get(EEPROM_START_ADDR, cfg);
    if (cfg.magic0 != EEPROM_MAGIC_0 || cfg.magic1 != EEPROM_MAGIC_1 || cfg.version != EEPROM_VERSION) {
        memset(&cfg, 0, sizeof(cfg));
        cfg.magic0 = EEPROM_MAGIC_0;
        cfg.magic1 = EEPROM_MAGIC_1;
        cfg.version = EEPROM_VERSION;
        cfg.nCampane = N_GRUPPI_ATTIVI;
        cfg.hasParams = 0;
    }
    cfg.hasPins = 1;
    for (uint8_t i = 0; i < N_GRUPPI_ATTIVI; i++) {
        cfg.pinCampane[i].step = PIN_STEP[i];
        cfg.pinCampane[i].dir  = PIN_DIR[i];
        cfg.pinCampane[i].en   = PIN_EN[i];
        cfg.pinCampane[i].p1   = gruppi[i].pinBtn[0];
        cfg.pinCampane[i].p2   = gruppi[i].pinBtn[1];
        cfg.pinCampane[i].p3   = gruppi[i].pinBtn[2];
        cfg.pinCampane[i].p4   = gruppi[i].pinBtn[3];
    }
    cfg.hasOledPins = 1;
    for (uint8_t i = 0; i < 4; i++) {
        cfg.oledBtnPins[i] = PIN_OLED_BTN[i];
    }
    cfg.checksum = calcolaChecksumEEPROM(cfg);
    EEPROM.put(EEPROM_START_ADDR, cfg);
}

static void salvaParametriSuEEPROM() {
    ConfigEEPROM cfg;
    EEPROM.get(EEPROM_START_ADDR, cfg);
    if (cfg.magic0 != EEPROM_MAGIC_0 || cfg.magic1 != EEPROM_MAGIC_1 || cfg.version != EEPROM_VERSION) {
        memset(&cfg, 0, sizeof(cfg));
        cfg.magic0 = EEPROM_MAGIC_0;
        cfg.magic1 = EEPROM_MAGIC_1;
        cfg.version = EEPROM_VERSION;
        cfg.nCampane = N_GRUPPI_ATTIVI;
        cfg.hasPins = 0;
    }
    cfg.hasParams = 1;
    for (uint8_t i = 0; i < N_MAX_CAMPANE; i++) {
        cfg.paramCampane[i] = paramsAttivi[i];
    }
    cfg.checksum = calcolaChecksumEEPROM(cfg);
    EEPROM.put(EEPROM_START_ADDR, cfg);
}

static void resetPinEEPROM() {
    ConfigEEPROM cfg;
    EEPROM.get(EEPROM_START_ADDR, cfg);
    if (cfg.magic0 == EEPROM_MAGIC_0 && cfg.magic1 == EEPROM_MAGIC_1 && cfg.version == EEPROM_VERSION) {
        cfg.hasPins = 0;
        cfg.hasOledPins = 0;
        cfg.checksum = calcolaChecksumEEPROM(cfg);
        EEPROM.put(EEPROM_START_ADDR, cfg);
    }
}

static void resetParamEEPROM() {
    ConfigEEPROM cfg;
    EEPROM.get(EEPROM_START_ADDR, cfg);
    if (cfg.magic0 == EEPROM_MAGIC_0 && cfg.magic1 == EEPROM_MAGIC_1 && cfg.version == EEPROM_VERSION) {
        cfg.hasParams = 0;
        cfg.checksum = calcolaChecksumEEPROM(cfg);
        EEPROM.put(EEPROM_START_ADDR, cfg);
    }
}

static void applicaPinHardware() {
    for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
        uint8_t ic = campanaPerGruppo[ig];
        motoreAggiornaPin(&motori[ic], PIN_STEP[ig], PIN_DIR[ig], PIN_EN[ig]);
    }
    for (uint8_t i = 0; i < 4; i++) {
        pinMode(PIN_OLED_BTN[i], INPUT_PULLUP);
    }
    pulsantiInit(gruppi, N_GRUPPI_ATTIVI, {onPulsante1, onPulsante2, onPulsante3, onPulsante4});
}

static uint8_t decodificaPin(const char* s) {
    while (*s == ' ' || *s == '\t') s++;
    if (*s == 'D' || *s == 'd') s++;
    if (*s == 'A' || *s == 'a') {
        int a_idx = atoi(s + 1);
        return 54 + (uint8_t)a_idx;
    }
    return (uint8_t)atoi(s);
}

// Inizializza i pin di I/O, i motori, i pulsanti e la comunicazione seriale verso la GUI.
void setup() {
    pinMode(PIN_BUZZER, OUTPUT);
    pinMode(PIN_SWITCH_EMERGENZA, INPUT_PULLUP);
    pinMode(PIN_LED_SGANCIO, OUTPUT);

    // Inizializza i parametri con i valori di fabbrica da campane_default
    for (uint8_t i = 0; i < N_MAX_CAMPANE; i++) {
        campane[i] = campane_default[i];
    }
    // Inizializza paramsAttivi con i valori di fabbrica
    paramsAttivi[0] = { 24, 72, 150.0f, 170.0f, 2.00f, 2.0f, 440 };
    if (N_MAX_CAMPANE > 1) paramsAttivi[1] = { 8, 21, 70.0f, 165.0f, 1.40f, 4.0f, 880 };
    if (N_MAX_CAMPANE > 2) paramsAttivi[2] = { 16, 64, 150.0f, 165.0f, 1.80f, 2.0f, 523 };
    if (N_MAX_CAMPANE > 3) paramsAttivi[3] = { 18, 81, 150.0f, 165.0f, 1.60f, 2.0f, 587 };
    if (N_MAX_CAMPANE > 4) paramsAttivi[4] = { 9, 24, 70.0f, 165.0f, 1.20f, 4.0f, 784 };
    if (N_MAX_CAMPANE > 5) paramsAttivi[5] = { 8, 20, 70.0f, 165.0f, 1.00f, 4.0f, 988 };

    // Carica mappatura personalizzata e parametri dalla EEPROM se presenti
    diagEepromOk = caricaDatiDaEEPROM();

    for (uint8_t ig = 0; ig < N_GRUPPI_ATTIVI; ig++) {
        uint8_t ic = campanaPerGruppo[ig];
        motoreStepperInit(&motori[ic], PIN_STEP[ig], PIN_DIR[ig], PIN_EN[ig]);
        configuraMotore(ic);
    }
    for (uint8_t i = 0; i < 4; i++) {
        pinMode(PIN_OLED_BTN[i], INPUT_PULLUP);
    }
    pulsantiInit(gruppi, N_GRUPPI_ATTIVI, {onPulsante1, onPulsante2, onPulsante3, onPulsante4});
    Wire.begin();
    Wire.setClock(400000UL);
    Wire.setWireTimeout(3000, true);
    Wire.beginTransmission(0x3C);
    oledPresent = (Wire.endTransmission() == 0);
    if (!oledPresent) {
        Wire.beginTransmission(0x3D);
        oledPresent = (Wire.endTransmission() == 0);
    }
    if (oledPresent) {
        u8g2.begin();
    }
    sdPresent = SD.begin(PIN_SD_CS);
    eseguiScanDiagnostica();
    bootCheckStartMs = millis();
    bootAutoAdvance = false;
    if (oledPresent) {
        bellsLocked = true;
        oledScreenId = OLED_BOOT_CHECK;
    } else {
        bellsLocked = false;
        oledScreenId = OLED_HOME;
    }
    oledDirty = true;
    Serial.begin(115200);
    inviaConfigSeriale();
    inviaOledSeriale();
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
    static char    buf[128];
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

// Decodifica ed esegue i comandi ricevuti via seriale dalla GUI (pulsanti, sgancio, microstepping, pin EEPROM).
void eseguiComandoSeriale(const char* cmd) {
    while (*cmd == ' ' || *cmd == '\t') cmd++;

    if (strncmp(cmd, "CMD:", 4) == 0) {
        cmd += 4;
        // Bypass PC: sblocca sempre le campane e torna a Musica Libera per permettere il test da PC
        if (bellsLocked || oledScreenId != OLED_HOME) {
            fermaTestMotoreCorrente();
            bellsLocked = false;
            if (oledScreenId != OLED_HOME && oledScreenId != OLED_BELLS) {
                oledScreenId = OLED_HOME;
                segnaOledDirty();
            }
        }
        if (strncmp(cmd, "ALL,P4", 6) == 0 || strncmp(cmd, "ALL,STOP", 8) == 0) {
            for (uint8_t i = 0; i < N_GRUPPI_ATTIVI; i++) {
                onPulsante4(i);
            }
            return;
        }
        if (strncmp(cmd, "REARM", 5) == 0) {
            if (motoreSganciato) eseguiRiagancio();
            return;
        }
        const char* virgola = strchr(cmd, ',');
        if (virgola != nullptr) {
            uint8_t ig = (uint8_t)atoi(cmd);
            const char* p = virgola + 1;
            while (*p == ' ' || *p == '\t') p++;
            char token_p[16];
            uint8_t tp_len = 0;
            while (*p && *p != ' ' && *p != '\t' && *p != '\r' && *p != '\n' && tp_len < sizeof(token_p) - 1) {
                token_p[tp_len++] = *p++;
            }
            token_p[tp_len] = '\0';

            if (ig >= N_GRUPPI_ATTIVI) return;   // indice fuori range dalla GUI

            if (strcmp(token_p, "P1") == 0) onPulsante1(ig);
            else if (strcmp(token_p, "P2") == 0) onPulsante2(ig);
            else if (strcmp(token_p, "P3") == 0) onPulsante3(ig);
            else if (strcmp(token_p, "P4") == 0) onPulsante4(ig);
            else if (strcmp(token_p, "SGANCIOTOGGLE") == 0) {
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
    } else if (strncmp(cmd, "SETPIN:", 7) == 0) {
        // Formato: SETPIN:<idx>,<step>,<dir>,<en>,<p1>,<p2>,<p3>,<p4>
        char temp[64];
        strncpy(temp, cmd + 7, sizeof(temp) - 1);
        temp[sizeof(temp) - 1] = '\0';

        char* tokens[8];
        uint8_t n_tokens = 0;
        char* token = strtok(temp, ",");
        while (token != nullptr && n_tokens < 8) {
            tokens[n_tokens++] = token;
            token = strtok(nullptr, ",");
        }

        if (n_tokens == 8) {
            uint8_t idx = (uint8_t)atoi(tokens[0]);
            if (idx < N_GRUPPI_ATTIVI) {
                PIN_STEP[idx] = decodificaPin(tokens[1]);
                PIN_DIR[idx]  = decodificaPin(tokens[2]);
                PIN_EN[idx]   = decodificaPin(tokens[3]);
                gruppi[idx].pinBtn[0] = decodificaPin(tokens[4]);
                gruppi[idx].pinBtn[1] = decodificaPin(tokens[5]);
                gruppi[idx].pinBtn[2] = decodificaPin(tokens[6]);
                gruppi[idx].pinBtn[3] = decodificaPin(tokens[7]);
            }
        }
    } else if (strncmp(cmd, "SD:", 3) == 0) {
        const char* sub = cmd + 3;
        if (!sdPresent) sdPresent = SD.begin(PIN_SD_CS);
        if (strcmp(sub, "STATUS") == 0) {
            Serial.print("SDSTATUS:");
            Serial.print(sdPresent ? 1 : 0);
            Serial.print(',');
            Serial.println(sdCurrentDir);
        } else if (strcmp(sub, "LS") == 0 || strncmp(sub, "LS:", 3) == 0) {
            const char* pDir = (strncmp(sub, "LS:", 3) == 0) ? (sub + 3) : sdCurrentDir;
            Serial.print("SDLIST:");
            Serial.println(pDir);
            if (sdPresent) {
                File dir = SD.open(pDir);
                if (dir) {
                    while (true) {
                        File entry = dir.openNextFile();
                        if (!entry) break;
                        const char* nm = entry.name();
                        if (nm && nm[0] != '.') {
                            Serial.print("SDITEM:");
                            Serial.print(entry.isDirectory() ? 'D' : 'F');
                            Serial.print(',');
                            Serial.print(nm);
                            Serial.print(',');
                            Serial.println(entry.isDirectory() ? 0UL : (unsigned long)entry.size());
                        }
                        entry.close();
                    }
                    dir.close();
                }
            }
            Serial.println("SDEND");
        } else if (strncmp(sub, "MKDIR:", 6) == 0) {
            bool ok = sdPresent && SD.mkdir(sub + 6);
            Serial.println(ok ? "SDOK:MKDIR" : "SDERR:MKDIR");
        } else if (strncmp(sub, "RM:", 3) == 0) {
            const char* target = sub + 3;
            bool ok = false;
            if (sdPresent) {
                File f = SD.open(target);
                if (f) {
                    bool isD = f.isDirectory();
                    f.close();
                    ok = isD ? SD.rmdir(target) : SD.remove(target);
                }
            }
            Serial.println(ok ? "SDOK:RM" : "SDERR:RM");
        } else if (strncmp(sub, "RENAME:", 7) == 0) {
            char tmp[80];
            snprintf(tmp, sizeof(tmp), "%s", sub + 7);
            char* comma = strchr(tmp, ',');
            bool ok = false;
            if (sdPresent && comma) {
                *comma = '\0';
                const char* srcPath = tmp;
                const char* dstPath = comma + 1;
                File srcF = SD.open(srcPath, FILE_READ);
                if (srcF && !srcF.isDirectory()) {
                    if (SD.exists(dstPath)) SD.remove(dstPath);
                    File dstF = SD.open(dstPath, FILE_WRITE);
                    if (dstF) {
                        uint8_t buf[64];
                        int n;
                        while ((n = srcF.read(buf, sizeof(buf))) > 0) dstF.write(buf, (size_t)n);
                        dstF.close();
                        ok = true;
                    }
                    srcF.close();
                    if (ok) SD.remove(srcPath);
                } else if (srcF) {
                    srcF.close();
                }
            }
            Serial.println(ok ? "SDOK:RENAME" : "SDERR:RENAME");
        } else if (strncmp(sub, "READ:", 5) == 0) {
            if (sdPresent) {
                File f = SD.open(sub + 5, FILE_READ);
                if (f) {
                    char lbuf[48];
                    while (f.available()) {
                        uint8_t p = 0;
                        while (f.available() && p < sizeof(lbuf) - 1) {
                            char ch = (char)f.read();
                            if (ch == '\r') continue;
                            if (ch == '\n') break;
                            lbuf[p++] = ch;
                        }
                        lbuf[p] = '\0';
                        Serial.print("SDDATA:");
                        Serial.println(lbuf);
                    }
                    f.close();
                }
            }
            Serial.println("SDDATAEND");
        } else if (strncmp(sub, "WRITE_START:", 12) == 0) {
            if (sdWriteFile) sdWriteFile.close();
            if (sdPresent) {
                if (SD.exists(sub + 12)) SD.remove(sub + 12);
                sdWriteFile = SD.open(sub + 12, FILE_WRITE);
            }
            Serial.println(sdWriteFile ? "SDOK:WRITE_START" : "SDERR:WRITE_START");
        } else if (strncmp(sub, "WRITE_LINE:", 11) == 0) {
            if (sdWriteFile) sdWriteFile.println(sub + 11);
        } else if (strcmp(sub, "WRITE_END") == 0) {
            if (sdWriteFile) { sdWriteFile.flush(); sdWriteFile.close(); }
            Serial.println("SDOK:WRITE_END");
        } else if (strncmp(sub, "PLAY:", 5) == 0) {
            const char* p = sub + 5;
            const char* slash = strrchr(p, '/');
            const char* shortN = slash ? (slash + 1) : p;
            bool ok = sdAvviaPlay(p, shortN);
            Serial.println(ok ? "SDOK:PLAY" : "SDERR:PLAY");
        } else if (strcmp(sub, "STOP") == 0) {
            sdFermaPlay(true);
            Serial.println("SDOK:STOP");
        }
    } else if (strncmp(cmd, "SETOLEDPINS:", 12) == 0) {
        // Formato: SETOLEDPINS:<b1>,<b2>,<b3>,<b4>
        char temp[40];
        strncpy(temp, cmd + 12, sizeof(temp) - 1);
        temp[sizeof(temp) - 1] = '\0';
        char* tokens[4];
        uint8_t n_tokens = 0;
        char* token = strtok(temp, ",");
        while (token != nullptr && n_tokens < 4) {
            tokens[n_tokens++] = token;
            token = strtok(nullptr, ",");
        }
        if (n_tokens == 4) {
            for (uint8_t i = 0; i < 4; i++) {
                PIN_OLED_BTN[i] = decodificaPin(tokens[i]);
            }
        }
    } else if (strcmp(cmd, "GETOLEDPINS") == 0) {
        Serial.print("OLEDPININFO:");
        for (uint8_t i = 0; i < 4; i++) {
            Serial.print(PIN_OLED_BTN[i]);
            if (i < 3) Serial.print(',');
        }
        Serial.println();
    } else if (strcmp(cmd, "SAVEPINS") == 0) {
        salvaPinSuEEPROM();
        applicaPinHardware();
        Serial.println("PINS:SAVED");
    } else if (strcmp(cmd, "RESETPINS") == 0) {
        resetPinEEPROM();
        for (uint8_t i = 0; i < N_GRUPPI_ATTIVI; i++) {
            PIN_STEP[i] = PIN_STEP_DEFAULT[i];
            PIN_DIR[i]  = PIN_DIR_DEFAULT[i];
            PIN_EN[i]   = PIN_EN_DEFAULT[i];
            gruppi[i].pinBtn[0] = GRUPPI_DEFAULT[i][0];
            gruppi[i].pinBtn[1] = GRUPPI_DEFAULT[i][1];
            gruppi[i].pinBtn[2] = GRUPPI_DEFAULT[i][2];
            gruppi[i].pinBtn[3] = GRUPPI_DEFAULT[i][3];
        }
        for (uint8_t i = 0; i < 4; i++) {
            PIN_OLED_BTN[i] = PIN_OLED_BTN_DEFAULT[i];
        }
        applicaPinHardware();
        Serial.println("PINS:RESET");
    } else if (strncmp(cmd, "OLEDBTN:", 8) == 0) {
        gestisciPulsanteOled((uint8_t)atoi(cmd + 8));
    } else if (strcmp(cmd, "GETOLED") == 0) {
        inviaOledSeriale();
    } else if (strcmp(cmd, "GETPINS") == 0) {
        for (uint8_t i = 0; i < N_GRUPPI_ATTIVI; i++) {
            Serial.print("PININFO:");
            Serial.print(i);
            Serial.print(',');
            Serial.print(PIN_STEP[i]);
            Serial.print(',');
            Serial.print(PIN_DIR[i]);
            Serial.print(',');
            Serial.print(PIN_EN[i]);
            Serial.print(',');
            Serial.print(gruppi[i].pinBtn[0]);
            Serial.print(',');
            Serial.print(gruppi[i].pinBtn[1]);
            Serial.print(',');
            Serial.print(gruppi[i].pinBtn[2]);
            Serial.print(',');
            Serial.println(gruppi[i].pinBtn[3]);
        }
    } else if (strncmp(cmd, "SETPARAM:", 9) == 0) {
        // Formato: SETPARAM:<idx>,<rSalita>,<rCalata>,<aDistesaDeg>,<aBicchiereDeg>,<periodoT>,<riduzione>,<freqHz>
        char temp[64];
        strncpy(temp, cmd + 9, sizeof(temp) - 1);
        temp[sizeof(temp) - 1] = '\0';

        char* tokens[8];
        uint8_t n_tokens = 0;
        char* token = strtok(temp, ",");
        while (token != nullptr && n_tokens < 8) {
            tokens[n_tokens++] = token;
            token = strtok(nullptr, ",");
        }

        if (n_tokens == 8) {
            uint8_t idx = (uint8_t)atoi(tokens[0]);
            if (idx < N_MAX_CAMPANE) {
                uint16_t rSalita    = (uint16_t)atoi(tokens[1]);
                uint16_t rCalata    = (uint16_t)atoi(tokens[2]);
                float aDistesaDeg   = (float)atof(tokens[3]);
                float aBicchiereDeg = (float)atof(tokens[4]);
                float periodoT      = (float)atof(tokens[5]);
                float riduzione     = (float)atof(tokens[6]);
                uint16_t freqHz     = (uint16_t)atoi(tokens[7]);
                applicaParametriCampana(idx, rSalita, rCalata, aDistesaDeg, aBicchiereDeg, periodoT, riduzione, freqHz);
            }
        }
    } else if (strcmp(cmd, "SAVEPARAMS") == 0) {
        salvaParametriSuEEPROM();
        Serial.println("PARAMS:SAVED");
    } else if (strcmp(cmd, "RESETPARAMS") == 0) {
        resetParamEEPROM();
        for (uint8_t i = 0; i < N_MAX_CAMPANE; i++) {
            campane[i] = campane_default[i];
            configuraMotore(i);
        }
        Serial.println("PARAMS:RESET");
    } else if (strcmp(cmd, "GETPARAMS") == 0) {
        for (uint8_t i = 0; i < N_MAX_CAMPANE; i++) {
            Serial.print("PARAMINFO:");
            Serial.print(i);
            Serial.print(',');
            Serial.print(paramsAttivi[i].rSalita);
            Serial.print(',');
            Serial.print(paramsAttivi[i].rCalata);
            Serial.print(',');
            Serial.print(paramsAttivi[i].aDistesaDeg, 1);
            Serial.print(',');
            Serial.print(paramsAttivi[i].aBicchiereDeg, 1);
            Serial.print(',');
            Serial.print(paramsAttivi[i].periodoT, 2);
            Serial.print(',');
            Serial.print(paramsAttivi[i].riduzione, 1);
            Serial.print(',');
            Serial.println(paramsAttivi[i].freqHz);
        }
    }
}

// Ciclo principale: aggiorna I/O fisici, telemetria seriale, modelli fisici e macchine a stati.
void loop() {
    aggiornaSwitchEmergenza();
    aggiornaLedSgancio();
    aggiornaPulsanti();
    aggiornaPulsantiOled();
    aggiornaMacchinaDiagnosticaOled();
    aggiornaSdPlayback();
    aggiornaOledFisico();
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