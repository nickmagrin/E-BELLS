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

struct PulsantiCallbacks {
    void (*onPulsante1)();
    void (*onPulsante2)();
    void (*onPulsante3)();
    void (*onPulsante4)();
};

void pulsantiInit(GruppoPulsanti* gruppo, PulsantiCallbacks cb);
void aggiornaPulsanti();

// LED API — indici 0..3 corrispondono ai quattro LED del gruppo attivo
void accendiLed(uint8_t indice);
void avviaBlinkLed(uint8_t indice);
void avviaBlinkInfinito(uint8_t indice);
void avviaBlinkErrore(uint8_t indice, bool riaccendi);
void spegniLed(uint8_t indice);
