#include "pulsanti.h"

static const unsigned long DEBOUNCE_MS = 50;
static PulsantiCallbacks _cb;

static const uint8_t PIN_BTN[4] = {PIN_BTN_1, PIN_BTN_2, PIN_BTN_3, PIN_BTN_4};
static const uint8_t PIN_LED[4] = {PIN_LED_1, PIN_LED_2, PIN_LED_3, PIN_LED_4};

struct StatoPulsante {
    bool raw;
    bool confermato;
    unsigned long tCambio;
};

struct StatoBlink {
    bool attivo;
    bool infinito;         // se true, non scade mai (spento solo da spegniLed)
    bool riaccendi;        // se true, al termine del blink il LED torna acceso fisso
    unsigned long periodo; // semi-periodo in ms
    unsigned long fine;
    unsigned long ultimoToggle;
    bool ledOn;
};

static StatoPulsante btn[4];
static StatoBlink    blink[4];

// ------------------------------------------------------------------ init ---

void pulsantiInit(PulsantiCallbacks cb) {
    _cb = cb;

    for (int i = 0; i < 4; i++) {
        pinMode(PIN_BTN[i], INPUT_PULLUP);
        pinMode(PIN_LED[i], OUTPUT);
        digitalWrite(PIN_LED[i], LOW);
        btn[i]   = {HIGH, HIGH, 0};
        blink[i] = {false, false, false, PERIODO_BLINK_MS, 0, 0, false};
    }
}

// ----------------------------------------------------------------- LED API ---

void accendiLed(uint8_t i) {
    if (i >= 4) return;
    blink[i].attivo   = false;
    blink[i].infinito = false;
    blink[i].riaccendi = false;
    digitalWrite(PIN_LED[i], HIGH);
}

void avviaBlinkLed(uint8_t i) {
    if (i >= 4) return;
    unsigned long now = millis();
    blink[i] = {true, false, false, PERIODO_BLINK_MS, now + DURATA_BLINK_MS, now, true};
    digitalWrite(PIN_LED[i], HIGH);
}

void avviaBlinkInfinito(uint8_t i) {
    if (i >= 4) return;
    unsigned long now = millis();
    blink[i] = {true, true, false, PERIODO_BLINK_MS, 0, now, true};
    digitalWrite(PIN_LED[i], HIGH);
}

void avviaBlinkErrore(uint8_t i, bool riaccendiDopo) {
    if (i >= 4) return;
    unsigned long now = millis();
    blink[i] = {true, false, riaccendiDopo, PERIODO_ERRORE_MS, now + DURATA_ERRORE_MS, now, true};
    digitalWrite(PIN_LED[i], HIGH);
}

void spegniLed(uint8_t i) {
    if (i >= 4) return;
    blink[i].attivo    = false;
    blink[i].infinito  = false;
    blink[i].riaccendi = false;
    digitalWrite(PIN_LED[i], LOW);
}

// --------------------------------------------------------------- aggiorna ---

void aggiornaPulsanti() {
    unsigned long now = millis();

    for (int i = 0; i < 4; i++) {
        bool lettura = digitalRead(PIN_BTN[i]);

        if (lettura != btn[i].raw) {
            btn[i].raw     = lettura;
            btn[i].tCambio = now;
        }
        if ((now - btn[i].tCambio) >= DEBOUNCE_MS && btn[i].raw != btn[i].confermato) {
            btn[i].confermato = btn[i].raw;
            if (btn[i].confermato == LOW) {
                if (i == 0 && _cb.onPulsante1) _cb.onPulsante1();
                if (i == 1 && _cb.onPulsante2) _cb.onPulsante2();
                if (i == 2 && _cb.onPulsante3) _cb.onPulsante3();
                if (i == 3 && _cb.onPulsante4) _cb.onPulsante4();
            }
        }
    }

    // Aggiornamento blink non-bloccante
    for (int i = 0; i < 4; i++) {
        if (!blink[i].attivo) continue;

        if (!blink[i].infinito && now >= blink[i].fine) {
            blink[i].attivo = false;
            // Dopo il blink: LED torna acceso se era in corso un'azione, spento altrimenti
            digitalWrite(PIN_LED[i], blink[i].riaccendi ? HIGH : LOW);
        } else if ((now - blink[i].ultimoToggle) >= blink[i].periodo) {
            blink[i].ledOn = !blink[i].ledOn;
            digitalWrite(PIN_LED[i], blink[i].ledOn ? HIGH : LOW);
            blink[i].ultimoToggle = now;
        }
    }
}
