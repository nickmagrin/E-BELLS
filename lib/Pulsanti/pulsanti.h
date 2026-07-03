#pragma once
#include <Arduino.h>

// --- Tempi ---
#define DURATA_BLINK_MS    3000UL
#define PERIODO_BLINK_MS    300UL
#define DURATA_ERRORE_MS   1800UL
#define PERIODO_ERRORE_MS   110UL

struct StatoPulsante {
    bool          raw;
    bool          confermato;
    unsigned long tCambio;
};

struct StatoBlink {
    bool          attivo;
    bool          infinito;
    bool          riaccendi;
    unsigned long periodo;
    unsigned long fine;
    unsigned long ultimoToggle;
    bool          ledOn;
};

// Un gruppo raccoglie 4 pulsanti + 4 LED con i relativi pin e variabili di
// stato. Ogni elemento dell'array gruppi[] in main.cpp è un'istanza autonoma.
struct GruppoPulsanti {
    uint8_t       pinBtn[4];
    uint8_t       pinLed[4];
    StatoPulsante statoPulsante[4];  // gestito dalla libreria
    StatoBlink    statoBlink[4];     // gestito dalla libreria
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

// LED API — ig = indice del gruppo/pannello, indice = 0..3 per i quattro LED
void accendiLed(uint8_t ig, uint8_t indice);
void avviaBlinkLed(uint8_t ig, uint8_t indice);
void avviaBlinkInfinito(uint8_t ig, uint8_t indice);
void avviaBlinkErrore(uint8_t ig, uint8_t indice, bool riaccendi);
void spegniLed(uint8_t ig, uint8_t indice);
