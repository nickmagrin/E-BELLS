#include "pulsanti.h"

static const unsigned long DEBOUNCE_MS = 50;

static PulsantiCallbacks _cb;
static GruppoPulsanti*   _gruppi   = nullptr;
static uint8_t           _nGruppi  = 0;

// ------------------------------------------------------------------ init ---

void pulsantiInit(GruppoPulsanti* gruppi, uint8_t nGruppi, PulsantiCallbacks cb) {
    _gruppi  = gruppi;
    _nGruppi = nGruppi;
    _cb      = cb;

    for (uint8_t ig = 0; ig < _nGruppi; ig++) {
        GruppoPulsanti& g = _gruppi[ig];
        for (int i = 0; i < 4; i++) {
            pinMode(g.pinBtn[i], INPUT_PULLUP);
            pinMode(g.pinLed[i], OUTPUT);
            digitalWrite(g.pinLed[i], LOW);
            g.statoPulsante[i] = {HIGH, HIGH, 0};
            g.statoBlink[i]    = {false, false, false, PERIODO_BLINK_MS, 0, 0, false};
        }
    }
}

// ----------------------------------------------------------------- LED API ---

void accendiLed(uint8_t ig, uint8_t i) {
    if (!_gruppi || ig >= _nGruppi || i >= 4) return;
    GruppoPulsanti& g = _gruppi[ig];
    g.statoBlink[i].attivo    = false;
    g.statoBlink[i].infinito  = false;
    g.statoBlink[i].riaccendi = false;
    digitalWrite(g.pinLed[i], HIGH);
}

void avviaBlinkLed(uint8_t ig, uint8_t i) {
    if (!_gruppi || ig >= _nGruppi || i >= 4) return;
    GruppoPulsanti& g = _gruppi[ig];
    unsigned long now = millis();
    g.statoBlink[i] = {true, false, false, PERIODO_BLINK_MS, now + DURATA_BLINK_MS, now, true};
    digitalWrite(g.pinLed[i], HIGH);
}

void avviaBlinkInfinito(uint8_t ig, uint8_t i) {
    if (!_gruppi || ig >= _nGruppi || i >= 4) return;
    GruppoPulsanti& g = _gruppi[ig];
    unsigned long now = millis();
    g.statoBlink[i] = {true, true, false, PERIODO_BLINK_MS, 0, now, true};
    digitalWrite(g.pinLed[i], HIGH);
}

void avviaBlinkErrore(uint8_t ig, uint8_t i, bool riaccendiDopo) {
    if (!_gruppi || ig >= _nGruppi || i >= 4) return;
    GruppoPulsanti& g = _gruppi[ig];
    unsigned long now = millis();
    g.statoBlink[i] = {true, false, riaccendiDopo, PERIODO_ERRORE_MS, now + DURATA_ERRORE_MS, now, true};
    digitalWrite(g.pinLed[i], HIGH);
}

void spegniLed(uint8_t ig, uint8_t i) {
    if (!_gruppi || ig >= _nGruppi || i >= 4) return;
    GruppoPulsanti& g = _gruppi[ig];
    g.statoBlink[i].attivo    = false;
    g.statoBlink[i].infinito  = false;
    g.statoBlink[i].riaccendi = false;
    digitalWrite(g.pinLed[i], LOW);
}

// --------------------------------------------------------------- aggiorna ---

void aggiornaPulsanti() {
    if (!_gruppi) return;
    unsigned long now = millis();

    for (uint8_t ig = 0; ig < _nGruppi; ig++) {
        GruppoPulsanti& g = _gruppi[ig];

        for (int i = 0; i < 4; i++) {
            bool lettura = digitalRead(g.pinBtn[i]);

            if (lettura != g.statoPulsante[i].raw) {
                g.statoPulsante[i].raw     = lettura;
                g.statoPulsante[i].tCambio = now;
            }
            if ((now - g.statoPulsante[i].tCambio) >= DEBOUNCE_MS &&
                g.statoPulsante[i].raw != g.statoPulsante[i].confermato) {
                g.statoPulsante[i].confermato = g.statoPulsante[i].raw;
                if (g.statoPulsante[i].confermato == LOW) {
                    if (i == 0 && _cb.onPulsante1) _cb.onPulsante1(ig);
                    if (i == 1 && _cb.onPulsante2) _cb.onPulsante2(ig);
                    if (i == 2 && _cb.onPulsante3) _cb.onPulsante3(ig);
                    if (i == 3 && _cb.onPulsante4) _cb.onPulsante4(ig);
                }
            }
        }

        for (int i = 0; i < 4; i++) {
            StatoBlink& b = g.statoBlink[i];
            if (!b.attivo) continue;

            if (!b.infinito && now >= b.fine) {
                b.attivo = false;
                digitalWrite(g.pinLed[i], b.riaccendi ? HIGH : LOW);
            } else if ((now - b.ultimoToggle) >= b.periodo) {
                b.ledOn = !b.ledOn;
                digitalWrite(g.pinLed[i], b.ledOn ? HIGH : LOW);
                b.ultimoToggle = now;
            }
        }
    }
}
