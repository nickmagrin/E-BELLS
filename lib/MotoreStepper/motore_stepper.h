#ifndef MOTORE_STEPPER_H
#define MOTORE_STEPPER_H

#include <Arduino.h>

#define F_TICK_HZ 20000UL
#define N_MOTORI_ISR 4

enum FaseOperativa {
    SPINTA,       
    SMORZAMENTO,  
    REGIME        
};

struct ConfigFisica {
    float         omega0;
    float         aIniziale;
    float         aMax;
    float         aMin;
    float         angoloSpinta;
    float         incrementoA;
    float         kSmorzamentoNaturale;
    float         kSmorzamentoForzato;
    float         passiPerRad;          
    unsigned long intervalloMinStepUs;
};

struct IstanzaMotore {
    uint8_t       pinStep;
    uint8_t       pinDir;
    uint8_t       pinEn;
    int8_t        idIsr = -1;    

    ConfigFisica  cfg;

    FaseOperativa faseOperativa;
    float         A;
    float         faseAngolare;
    float         theta;
    float         thetaPrec;
    float         velTheta;      // Aggiunto per il Feed-Forward di velocità
    long          stepAttuale;   
    long          stepTarget;
    unsigned long tPrec_us;
    unsigned long tUltimoStep;
};

float omegaDaAmpiezza(float omega0, float ampiezza);
float trattoPercorsoNellaZonaSpinta(float theta1, float theta2, float limite);
float constrainFloat(float x, float minimo, float massimo);

void motoreStepperInit(IstanzaMotore* m, uint8_t pinStep, uint8_t pinDir, uint8_t pinEn);
void motoreFisicaConfigura(IstanzaMotore* m, const ConfigFisica& cfg);
void aggiornaModelloFisico(IstanzaMotore* m);
void aggiornaMotore(IstanzaMotore* m);

void setFaseOperativa(IstanzaMotore* m, FaseOperativa f);
FaseOperativa getFaseOperativa(IstanzaMotore* m);
void azzeraTarget(IstanzaMotore* m);
void snapAlPicco(IstanzaMotore* m, int lato);
float getAmpiezza(IstanzaMotore* m);
float getTheta(IstanzaMotore* m);
float getThetaReale(IstanzaMotore* m);

#endif // MOTORE_STEPPER_H