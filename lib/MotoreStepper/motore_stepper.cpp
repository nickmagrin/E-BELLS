#include "motore_stepper.h"
#include "pins.h"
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
// STATO INTERNO
// ============================================================================

static ConfigFisica   _cfg;
static FaseOperativa  _faseOperativa  = SPINTA;

static float _A             = 0.0f;
static float _faseAngolare  = -(float)M_PI / 2.0f;  // parte da un apice (v=0)
static float _theta         = 0.0f;
static float _thetaPrec     = 0.0f;

static long          _stepAttuale = 0;
static long          _stepTarget  = 0;
static unsigned long _tPrec_us    = 0;
static unsigned long _tUltimoStep = 0;

// ============================================================================
// HARDWARE — init e configurazione
// ============================================================================

void motoreStepperInit() {
    pinMode(PIN_STEP, OUTPUT);
    pinMode(PIN_DIR,  OUTPUT);
    pinMode(PIN_EN,   OUTPUT);
    digitalWrite(PIN_EN, LOW);
}

void motoreFisicaConfigura(const ConfigFisica& cfg) {
    _cfg           = cfg;
    _A             = cfg.aIniziale;
    _faseAngolare  = -(float)M_PI / 2.0f;
    _theta         = 0.0f;
    _thetaPrec     = 0.0f;
    _stepAttuale   = 0;
    _stepTarget    = 0;
    _faseOperativa = SPINTA;
    _tPrec_us      = micros();
    _tUltimoStep   = 0;
}

// ============================================================================
// HARDWARE — loop principale
// ============================================================================

void aggiornaModelloFisico() {
    unsigned long ora = micros();
    float dt = (ora - _tPrec_us) / 1000000.0f;
    _tPrec_us = ora;

    if (dt <= 0.0f || dt > 0.1f) return;

    _thetaPrec = _theta;

    // Avanza la fase angolare
    float omega = omegaDaAmpiezza(_cfg.omega0, _A);
    _faseAngolare += omega * dt;
    if (_faseAngolare > 2.0f * (float)M_PI) _faseAngolare -= 2.0f * (float)M_PI;

    _theta = _A * sinf(_faseAngolare);

    // Smorzamento (naturale + eventuale forzato) — saltato in REGIME
    if (_faseOperativa != REGIME) {
        float k = _cfg.kSmorzamentoNaturale;
        if (_faseOperativa == SMORZAMENTO) k += _cfg.kSmorzamentoForzato;
        _A *= expf(-k * dt);
    }

    // Spinta nella zona centrale
    if (_faseOperativa == SPINTA) {
        float tratto   = trattoPercorsoNellaZonaSpinta(_thetaPrec, _theta, _cfg.angoloSpinta);
        float frazione = tratto / (2.0f * _cfg.angoloSpinta);
        _A += _cfg.incrementoA * frazione;
    }

    // Durante SMORZAMENTO non applichiamo il limite inferiore: A deve poter
    // scendere fino a zero per consentire la rilevazione della fine della calata.
    float aMinCorr = (_faseOperativa == SMORZAMENTO) ? 0.0f : _cfg.aMin;
    _A     = constrainFloat(_A, aMinCorr, _cfg.aMax);
    _theta = _A * sinf(_faseAngolare);

    _stepTarget = lround(_theta * _cfg.passiPerRad);
}

void aggiornaMotore() {
    if (_stepAttuale == _stepTarget) return;

    unsigned long ora = micros();
    if (ora - _tUltimoStep < _cfg.intervalloMinStepUs) return;

    int dir = (_stepTarget > _stepAttuale) ? 1 : -1;
    digitalWrite(PIN_DIR,  dir > 0 ? HIGH : LOW);
    digitalWrite(PIN_STEP, HIGH);
    delayMicroseconds(5);
    digitalWrite(PIN_STEP, LOW);

    _stepAttuale  += dir;
    _tUltimoStep   = ora;
}

// ============================================================================
// ACCESSORI
// ============================================================================

void          setFaseOperativa(FaseOperativa f) { _faseOperativa = f; }
FaseOperativa getFaseOperativa()                { return _faseOperativa; }
void          azzeraTarget()                    { _stepTarget = 0; }

void snapAlPicco(int lato) {
    _faseAngolare = (lato > 0) ? (float)M_PI / 2.0f : 3.0f * (float)M_PI / 2.0f;
    _theta        = _A * sinf(_faseAngolare);
    _stepTarget   = lround(_theta * _cfg.passiPerRad);
}
float         getAmpiezza()                     { return _A; }
float         getTheta()                        { return _theta; }
