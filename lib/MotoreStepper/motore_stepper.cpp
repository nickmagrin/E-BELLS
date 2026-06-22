#include "motore_stepper.h"
#include <math.h>

// ============================================================================
// LOGICA PURA
// ============================================================================

float omegaDaAmpiezza(float omega0, float ampiezza) {
    float A2 = ampiezza * ampiezza;
    float A4 = A2 * A2;
    // Approssimazione serie di Lindstedt per pendolo fisico (non-lineare)
    float fattore = 1.0f + A2 / 16.0f + 11.0f * A4 / 3072.0f;
    return omega0 / fattore;
}

float trattoPercorsoNellaZonaSpinta(float theta1, float theta2, float limite) {
    if (theta1 < -limite && theta2 < -limite) return 0.0f;
    if (theta1 >  limite && theta2 >  limite) return 0.0f;
    float a = constrainFloat(theta1, -limite, limite);
    float b = constrainFloat(theta2, -limite, limite);
    return fabs(b - a);
}

float constrainFloat(float x, float minimo, float massimo) {
    if (x < minimo) return minimo;
    if (x > massimo) return massimo;
    return x;
}

// ============================================================================
// HARDWARE — init e configurazione
// ============================================================================

void motoreStepperInit(IstanzaMotore* m, uint8_t pinStep, uint8_t pinDir, uint8_t pinEn) {
    m->pinStep = pinStep;
    m->pinDir  = pinDir;
    m->pinEn   = pinEn;
    pinMode(m->pinStep, OUTPUT);
    pinMode(m->pinDir,  OUTPUT);
    pinMode(m->pinEn,   OUTPUT);
    digitalWrite(m->pinEn, LOW);  // abilita driver
}

void motoreFisicaConfigura(IstanzaMotore* m, const ConfigFisica& cfg) {
    m->cfg           = cfg;
    m->A             = cfg.aIniziale;
    m->faseAngolare  = -(float)M_PI / 2.0f;
    m->theta         = 0.0f;
    m->thetaPrec     = 0.0f;
    m->stepAttuale   = 0;
    m->stepTarget    = 0;
    m->faseOperativa = SPINTA;
    m->tPrec_us      = micros();
    m->tUltimoStep   = 0;
}

// ============================================================================
// HARDWARE — loop principale
// ============================================================================

void aggiornaModelloFisico(IstanzaMotore* m) {
    unsigned long ora = micros();
    float dt = (ora - m->tPrec_us) / 1000000.0f;
    m->tPrec_us = ora;

    if (dt <= 0.0f || dt > 0.1f) return;

    m->thetaPrec = m->theta;

    float omega = omegaDaAmpiezza(m->cfg.omega0, m->A);
    m->faseAngolare += omega * dt;
    if (m->faseAngolare > 2.0f * (float)M_PI) m->faseAngolare -= 2.0f * (float)M_PI;

    m->theta = m->A * sinf(m->faseAngolare);

    if (m->faseOperativa != REGIME) {
        float k = m->cfg.kSmorzamentoNaturale;
        if (m->faseOperativa == SMORZAMENTO) k += m->cfg.kSmorzamentoForzato;
        m->A *= expf(-k * dt);
    }

    if (m->faseOperativa == SPINTA) {
        float tratto   = trattoPercorsoNellaZonaSpinta(m->thetaPrec, m->theta, m->cfg.angoloSpinta);
        float frazione = tratto / (2.0f * m->cfg.angoloSpinta);
        m->A += m->cfg.incrementoA * frazione;
    }

    // Durante SMORZAMENTO A deve poter scendere fino a zero per rilevare la fine della calata.
    float aMinCorr = (m->faseOperativa == SMORZAMENTO) ? 0.0f : m->cfg.aMin;
    m->A     = constrainFloat(m->A, aMinCorr, m->cfg.aMax);
    m->theta = m->A * sinf(m->faseAngolare);

    m->stepTarget = lround(m->theta * m->cfg.passiPerRad);
}

void aggiornaMotore(IstanzaMotore* m) {
    if (m->stepAttuale == m->stepTarget) return;

    unsigned long ora = micros();
    if (ora - m->tUltimoStep < m->cfg.intervalloMinStepUs) return;

    int dir = (m->stepTarget > m->stepAttuale) ? 1 : -1;
    digitalWrite(m->pinDir,  dir > 0 ? HIGH : LOW);
    digitalWrite(m->pinStep, HIGH);
    delayMicroseconds(5);
    digitalWrite(m->pinStep, LOW);

    m->stepAttuale += dir;
    m->tUltimoStep  = ora;
}

// ============================================================================
// ACCESSORI
// ============================================================================

void setFaseOperativa(IstanzaMotore* m, FaseOperativa f) { m->faseOperativa = f; }
FaseOperativa getFaseOperativa(IstanzaMotore* m)         { return m->faseOperativa; }
void azzeraTarget(IstanzaMotore* m)                      { m->stepTarget = 0; }

void snapAlPicco(IstanzaMotore* m, int lato) {
    m->faseAngolare = (lato > 0) ? (float)M_PI / 2.0f : 3.0f * (float)M_PI / 2.0f;
    m->theta        = m->A * sinf(m->faseAngolare);
    m->stepTarget   = lround(m->theta * m->cfg.passiPerRad);
}

float getAmpiezza(IstanzaMotore* m) { return m->A; }
float getTheta(IstanzaMotore* m)    { return m->theta; }
