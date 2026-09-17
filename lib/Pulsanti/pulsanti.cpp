#include "pulsanti.h"

static const unsigned long DEBOUNCE_MS = 50;

static PulsantiCallbacks _cb;
static GruppoPulsanti*   _gruppi   = nullptr;
static uint8_t           _nGruppi  = 0;

void pulsantiInit(GruppoPulsanti* gruppi, uint8_t nGruppi, PulsantiCallbacks cb) {
    _gruppi  = gruppi;
    _nGruppi = nGruppi;
    _cb      = cb;

    for (uint8_t ig = 0; ig < _nGruppi; ig++) {
        GruppoPulsanti& g = _gruppi[ig];
        for (int i = 0; i < 4; i++) {
            pinMode(g.pinBtn[i], INPUT_PULLUP);
            g.statoPulsante[i] = {HIGH, HIGH, 0};
        }
    }
}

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
    }
}
