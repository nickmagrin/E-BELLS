#ifndef MOTORE_STEPPER_H
#define MOTORE_STEPPER_H

#include <Arduino.h>

// ============================================================================
// STRUTTURE E TIPI
// ============================================================================

enum FaseOperativa {
    SPINTA,       // aumenta A nella zona centrale
    SMORZAMENTO,  // riduce A (naturale + forzato)
    REGIME        // A costante: nessuna spinta, nessuno smorzamento (CONCERTO)
};

// Parametri fisici e geometrici passati una sola volta in setup().
struct ConfigFisica {
    float         omega0;
    float         aIniziale;
    float         aMax;
    float         aMin;
    float         angoloSpinta;
    float         incrementoA;
    float         kSmorzamentoNaturale;
    float         kSmorzamentoForzato;
    float         passiPerRad;          // = PASSI_GIRO * RAPPORTO / (2*PI)
    unsigned long intervalloMinStepUs;
};

// ============================================================================
// LOGICA PURA — nessuna dipendenza da pin/delay, testabile senza hardware
// ============================================================================

// Frequenza angolare del pendolo in funzione dell'ampiezza (serie di Lindstedt).
float omegaDaAmpiezza(float omega0, float ampiezza);

// Tratto di percorso coperto all'interno della zona [-limite, +limite].
float trattoPercorsoNellaZonaSpinta(float theta1, float theta2, float limite);

// Clamp in virgola mobile.
float constrainFloat(float x, float minimo, float massimo);

// ============================================================================
// LOGICA HARDWARE — richiede pin configurati e Arduino runtime
// ============================================================================

void motoreStepperInit();
void motoreFisicaConfigura(const ConfigFisica& cfg);

// Da chiamare ogni iterazione di loop().
void aggiornaModelloFisico();
void aggiornaMotore();

// Controllo della fase operativa (usato dai pulsanti).
void           setFaseOperativa(FaseOperativa f);
FaseOperativa  getFaseOperativa();

// Porta il target motore a zero (usare alla fine di CALATA).
// aggiornaMotore() completa il movimento residuo senza fisica attiva.
void azzeraTarget();

// Scatta la fase angolare al vero picco (+1 = destra, -1 = sinistra).
// Chiamare quando si entra in BICCHIERE per evitare la piccola salita residua
// dovuta al rilevamento anticipato del punto morto (SOGLIA_PICCO < 1).
void snapAlPicco(int lato);

// Lettura dello stato corrente (debug / display / state machine).
float getAmpiezza();
float getTheta();

#endif // MOTORE_STEPPER_H
