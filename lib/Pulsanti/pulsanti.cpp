#include "pulsanti.h"

static const unsigned long DEBOUNCE_MS = 50;

static PulsantiCallbacks _cb;
static GruppoPulsanti*   _g = nullptr;

// ------------------------------------------------------------------ init ---

void pulsantiInit(GruppoPulsanti* gruppo, PulsantiCallbacks cb) {
    _g  = gruppo;
    _cb = cb;

    for (int i = 0; i < 4; i++) {
        pinMode(_g->pinBtn[i], INPUT_PULLUP);
        pinMode(_g->pinLed[i], OUTPUT);
        digitalWrite(_g->pinLed[i], LOW);
        _g->statoPulsante[i] = {HIGH, HIGH, 0};
        _g->statoBlink[i]    = {false, false, false, PERIODO_BLINK_MS, 0, 0, false};
    }
}

// ----------------------------------------------------------------- LED API ---

void accendiLed(uint8_t i) {
    if (!_g || i >= 4) return;
    _g->statoBlink[i].attivo    = false;
    _g->statoBlink[i].infinito  = false;
    _g->statoBlink[i].riaccendi = false;
    digitalWrite(_g->pinLed[i], HIGH);
}

void avviaBlinkLed(uint8_t i) {
    if (!_g || i >= 4) return;
    unsigned long now = millis();
    _g->statoBlink[i] = {true, false, false, PERIODO_BLINK_MS, now + DURATA_BLINK_MS, now, true};
    digitalWrite(_g->pinLed[i], HIGH);
}

void avviaBlinkInfinito(uint8_t i) {
    if (!_g || i >= 4) return;
    unsigned long now = millis();
    _g->statoBlink[i] = {true, true, false, PERIODO_BLINK_MS, 0, now, true};
    digitalWrite(_g->pinLed[i], HIGH);
}

void avviaBlinkErrore(uint8_t i, bool riaccendiDopo) {
    if (!_g || i >= 4) return;
    unsigned long now = millis();
    _g->statoBlink[i] = {true, false, riaccendiDopo, PERIODO_ERRORE_MS, now + DURATA_ERRORE_MS, now, true};
    digitalWrite(_g->pinLed[i], HIGH);
}

void spegniLed(uint8_t i) {
    if (!_g || i >= 4) return;
    _g->statoBlink[i].attivo    = false;
    _g->statoBlink[i].infinito  = false;
    _g->statoBlink[i].riaccendi = false;
    digitalWrite(_g->pinLed[i], LOW);
}

// --------------------------------------------------------------- aggiorna ---

void aggiornaPulsanti() {
    if (!_g) return;
    unsigned long now = millis();

    for (int i = 0; i < 4; i++) {
        bool lettura = digitalRead(_g->pinBtn[i]);

        if (lettura != _g->statoPulsante[i].raw) {
            _g->statoPulsante[i].raw     = lettura;
            _g->statoPulsante[i].tCambio = now;
        }
        if ((now - _g->statoPulsante[i].tCambio) >= DEBOUNCE_MS &&
            _g->statoPulsante[i].raw != _g->statoPulsante[i].confermato) {
            _g->statoPulsante[i].confermato = _g->statoPulsante[i].raw;
            if (_g->statoPulsante[i].confermato == LOW) {
                if (i == 0 && _cb.onPulsante1) _cb.onPulsante1();
                if (i == 1 && _cb.onPulsante2) _cb.onPulsante2();
                if (i == 2 && _cb.onPulsante3) _cb.onPulsante3();
                if (i == 3 && _cb.onPulsante4) _cb.onPulsante4();
            }
        }
    }

    for (int i = 0; i < 4; i++) {
        StatoBlink& b = _g->statoBlink[i];
        if (!b.attivo) continue;

        if (!b.infinito && now >= b.fine) {
            b.attivo = false;
            digitalWrite(_g->pinLed[i], b.riaccendi ? HIGH : LOW);
        } else if ((now - b.ultimoToggle) >= b.periodo) {
            b.ledOn = !b.ledOn;
            digitalWrite(_g->pinLed[i], b.ledOn ? HIGH : LOW);
            b.ultimoToggle = now;
        }
    }
}
