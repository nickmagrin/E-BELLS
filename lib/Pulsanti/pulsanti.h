#pragma once
#include <Arduino.h>

// --- Pin ---
#define PIN_BTN_1   A0
#define PIN_BTN_2   A1
#define PIN_BTN_3   A2
#define PIN_BTN_4   A3
#define PIN_LED_1   3
#define PIN_LED_2   4
#define PIN_LED_3   6
#define PIN_LED_4   7

// --- Tempi ---
#define DURATA_BLINK_MS    3000UL  // blink temporaneo generico
#define PERIODO_BLINK_MS    300UL  // semi-periodo blink generico
#define DURATA_ERRORE_MS   1800UL  // durata segnalazione errore
#define PERIODO_ERRORE_MS   110UL  // semi-periodo blink errore (più veloce, si nota)

struct PulsantiCallbacks {
    void (*onPulsante1)();
    void (*onPulsante2)();
    void (*onPulsante3)();
    void (*onPulsante4)();
};

void pulsantiInit(PulsantiCallbacks cb);
void aggiornaPulsanti();

// LED API — indici 0..3 corrispondono a LED_1..LED_4
void accendiLed(uint8_t indice);
void avviaBlinkLed(uint8_t indice);
void avviaBlinkInfinito(uint8_t indice);
// Segnalazione errore: blink per DURATA_ERRORE_MS, poi LED torna acceso
// se riaccendi=true (azione era in corso), spento se riaccendi=false.
void avviaBlinkErrore(uint8_t indice, bool riaccendi);
void spegniLed(uint8_t indice);
