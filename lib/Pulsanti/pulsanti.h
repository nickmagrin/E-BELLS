#pragma once
#include <Arduino.h>

struct StatoPulsante {
    bool          raw;
    bool          confermato;
    unsigned long tCambio;
};

// Un gruppo raccoglie i 4 pulsanti di un pannello (i LED sono gestiti solo via GUI).
struct GruppoPulsanti {
    uint8_t       pinBtn[4];
    StatoPulsante statoPulsante[4];  // gestito dalla libreria
};

// Le callback ricevono l'indice del gruppo (pannello) che ha generato
// l'evento, cosi' lo stesso handler serve per tutti i pannelli.
struct PulsantiCallbacks {
    void (*onPulsante1)(uint8_t ig);
    void (*onPulsante2)(uint8_t ig);
    void (*onPulsante3)(uint8_t ig);
    void (*onPulsante4)(uint8_t ig);
};

// gruppi: array di nGruppi elementi, di proprieta' del chiamante (main.cpp).
void pulsantiInit(GruppoPulsanti* gruppi, uint8_t nGruppi, PulsantiCallbacks cb);
void aggiornaPulsanti();
