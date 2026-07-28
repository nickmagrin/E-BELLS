#include "motore_stepper.h"
#include <math.h>

// ============================================================================
// LOGICA PURA
// ============================================================================

float omegaDaAmpiezza(float omega0, float ampiezza) {
    // ω/ω₀ = AGM(1, cos(A/2)): formula esatta per il pendolo non lineare.
    //
    // Il periodo esatto del pendolo si esprime tramite l'integrale ellittico
    // completo del primo tipo:  T = (2/π)·T₀·K(sin(A/2))
    // Vale l'identità  K(k) = π / (2·AGM(1, √(1−k²))), con k = sin(A/2)
    // e √(1−k²) = cos(A/2), da cui:  ω/ω₀ = T₀/T = AGM(1, cos(A/2))
    //
    // La serie di Lindstedt ω/ω₀ ≈ 1 − A²/16 + A⁴/3072 diverge sopra ~120°:
    //   a 150° l'errore supera il 3%, a 170° supera il 10%.
    // L'AGM è esatta per qualunque ampiezza, incluso il regime "a bicchiere"
    // (A vicino a 180°), e converge quadraticamente in 5 iterazioni.
    float a = 1.0f;
    float g = cosf(ampiezza * 0.5f);
    for (int i = 0; i < 5; i++) {
        float a_new = (a + g) * 0.5f;
        g = sqrtf(a * g);
        a = a_new;
    }
    return omega0 * a;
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
    // 1. Se siamo già a destinazione, teniamo il cronometro sincronizzato al tempo reale.
    // Questo evita che si accumuli un ritardo "fantasma" mentre la campana è ferma.
    if (m->stepAttuale == m->stepTarget) {
        m->tUltimoStep = micros();
        return;
    }

    unsigned long ora = micros();
    unsigned long dt = ora - m->tUltimoStep; // Tempo trascorso dall'ultimo step

    // Se non è passato abbastanza tempo nemmeno per un passo, usciamo
    if (dt < m->cfg.intervalloMinStepUs) return;

    // 2. Calcoliamo quanti passi POTREMMO aver fatto in questo lasso di tempo
    long passiConsentiti = dt / m->cfg.intervalloMinStepUs;
    
    // Calcoliamo quanti passi dobbiamo EFFETTIVAMENTE fare per raggiungere il target
    long passiMancanti = abs(m->stepTarget - m->stepAttuale);
    
    // Scegliamo il valore minore: non facciamo più passi di quanti ne servono
    long passiDaFare = min(passiConsentiti, passiMancanti);

    // 3. LIMITE DI SICUREZZA (Antiblock)
    // Evita che un blocco anomalo della seriale causi un batch talmente 
    // lungo da bloccare Arduino per troppo tempo in questo ciclo for.
    if (passiDaFare > 50) passiDaFare = 50; 

    if (passiDaFare > 0) {
        // Impostiamo la direzione una volta sola
        int dir = (m->stepTarget > m->stepAttuale) ? 1 : -1;
        digitalWrite(m->pinDir, dir > 0 ? HIGH : LOW);

        // 4. ESECUZIONE IN BATCH
        // Inviamo tutti gli impulsi necessari uno dietro l'altro alla massima velocità
        for (long i = 0; i < passiDaFare; i++) {
            digitalWrite(m->pinStep, HIGH);
            delayMicroseconds(3); // Durata minima dell'impulso per farsi leggere dal driver
            digitalWrite(m->pinStep, LOW);
            
            // Brevissima pausa tra un impulso e l'altro all'interno del batch 
            if (i < passiDaFare - 1) {
                delayMicroseconds(3); 
            }
        }

        // Aggiorniamo la posizione reale della campana
        m->stepAttuale += dir * passiDaFare;
        
        // 5. RECUPERO DEL TEMPO
        // Non azzeriamo il cronometro con "ora", ma lo facciamo avanzare del tempo 
        // esatto che abbiamo "consumato". Così manteniamo una cadenza perfetta senza derive.
        m->tUltimoStep += passiDaFare * m->cfg.intervalloMinStepUs;
    }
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

float getThetaReale(IstanzaMotore* m) {
    if (m->cfg.passiPerRad == 0) return 0.0f; // Evita divisioni per zero
    return (float)m->stepAttuale / m->cfg.passiPerRad;
}