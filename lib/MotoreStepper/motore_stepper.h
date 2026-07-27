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

// Parametri fisici e geometrici derivati da ConfigCampana in setup().
struct ConfigFisica {
    float         omega0;
    float         aIniziale;
    float         aMax;
    float         aMin;
    float         angoloSpinta;
    float         incrementoA;
    float         kSmorzamentoNaturale;
    float         kSmorzamentoForzato;
    float         passiPerRad;          // = passiGiroMotore * MICROSTEPPING * rapportoRiduzione / (2*PI)
    unsigned long intervalloMinStepUs;
};

// Stato runtime completo di un motore stepper + fisica associata.
// Un'istanza per ogni campana: motori[] in main.cpp.
struct IstanzaMotore {
    // Hardware (pin CNC shield per questa campana)
    uint8_t       pinStep;
    uint8_t       pinDir;
    uint8_t       pinEn;
    // Configurazione fisica (copiata da ConfigCampana in setup)
    ConfigFisica  cfg;
    // Stato runtime
    FaseOperativa faseOperativa;
    float         A;
    float         faseAngolare;
    float         theta;
    float         thetaPrec;
    long          stepAttuale;
    long          stepTarget;
    unsigned long tPrec_us;
    unsigned long tUltimoStep;
};

// ============================================================================
// LOGICA PURA — nessuna dipendenza da pin/delay, testabile senza hardware
// ============================================================================

float omegaDaAmpiezza(float omega0, float ampiezza);
float trattoPercorsoNellaZonaSpinta(float theta1, float theta2, float limite);
float constrainFloat(float x, float minimo, float massimo);

// ============================================================================
// LOGICA HARDWARE — richiede pin configurati e Arduino runtime
// ============================================================================

// Inizializza i pin dell'istanza e abilita il driver.
void motoreStepperInit(IstanzaMotore* m, uint8_t pinStep, uint8_t pinDir, uint8_t pinEn);

// Carica la configurazione fisica e azzera lo stato dinamico.
void motoreFisicaConfigura(IstanzaMotore* m, const ConfigFisica& cfg);

// Da chiamare ogni iterazione di loop().
void aggiornaModelloFisico(IstanzaMotore* m);
void aggiornaMotore(IstanzaMotore* m);

// Controllo della fase operativa.
void           setFaseOperativa(IstanzaMotore* m, FaseOperativa f);
FaseOperativa  getFaseOperativa(IstanzaMotore* m);

// Porta il target motore a zero (usare alla fine di CALATA).
void azzeraTarget(IstanzaMotore* m);

// Scatta la fase angolare al vero picco (+1 = destra, -1 = sinistra).
void snapAlPicco(IstanzaMotore* m, int lato);

// Lettura dello stato corrente.
float getAmpiezza(IstanzaMotore* m);
float getTheta(IstanzaMotore* m);
float getThetaReale(IstanzaMotore* m); // NUOVA FUNZIONE
#endif // MOTORE_STEPPER_H
