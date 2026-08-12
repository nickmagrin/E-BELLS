#ifndef MOTORE_STEPPER_H
#define MOTORE_STEPPER_H

#include <Arduino.h>

// ============================================================================
// GENERAZIONE PASSI — perche' non si usa piu' AccelStepper
// ============================================================================
// AccelStepper::run() esegue AL MASSIMO UN PASSO PER CHIAMATA: la frequenza
// di passo massima coincide quindi con la frequenza di loop(). Con il modello
// fisico completo (AGM + sinf + expf) il loop gira intorno a 1-2 kHz, mentre
// la campana piccola a microstepping 8 richiede fino a ~5200 passi/s: il
// motore non riusciva a stare dietro alla traiettoria e accumulava ritardo,
// tanto piu' evidente quanto piu' si alzava il microstepping.
//
// In piu' AccelStepper e' un pianificatore punto-punto: genera da solo una
// rampa trapezoidale verso un target FISSO. Qui il target non e' fisso, e'
// una sinusoide gia' liscia prodotta dal modello del pendolo: sovrapporre
// una seconda rampa non aggiunge nulla e introduce solo ritardo di fase.
//
// Questa versione genera i passi in un'interrupt su Timer1 a frequenza fissa
// (F_TICK_HZ), completamente disaccoppiata da loop(): la seriale, i LED e il
// buzzer non possono piu' rubare passi. Il modello fisico si limita a
// comandare la VELOCITA' istantanea (feed-forward), piu' una correzione
// proporzionale sull'errore di posizione che elimina la deriva.

// Frequenza del tick di generazione passi. Ogni tick puo' emettere al piu'
// un passo per motore, quindi e' anche la frequenza di passo massima teorica.
#define F_TICK_HZ 20000UL

// Numero massimo di motori gestibili dall'ISR (bitmask a 8 bit).
#define N_MOTORI_ISR 4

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
    unsigned long intervalloMinStepUs;  // periodo minimo fra due passi (limite driver/motore)
    float         maxStepRate;          // passi/s massimi = 1e6 / intervalloMinStepUs, saturato a F_TICK_HZ
};

// Stato runtime completo di un motore stepper + fisica associata.
// Un'istanza per ogni campana: motori[] in main.cpp.
struct IstanzaMotore {
    // Hardware
    uint8_t       pinStep;
    uint8_t       pinDir;
    uint8_t       pinEn;
    int8_t        idIsr = -1;    // canale nel generatore di passi (-1 = non registrato)

    // Configurazione fisica
    ConfigFisica  cfg;

    // Stato runtime del modello
    FaseOperativa faseOperativa;
    float         A;
    float         faseAngolare;
    float         theta;
    float         thetaPrec;
    float         velTheta;      // dtheta/dt del modello [rad/s] — usata come feed-forward
    float         omegaCache;    // omega(A) memorizzata (l'AGM e' costosa)
    float         aCache;        // ampiezza per cui omegaCache e' valida
    long          stepAttuale;   // copia non volatile della posizione dell'ISR (telemetria)
    long          stepTarget;
    unsigned long tPrec_us;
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

// Inizializza i pin, registra il motore nel generatore di passi e avvia
// (alla prima chiamata) il Timer1.
void motoreStepperInit(IstanzaMotore* m, uint8_t pinStep, uint8_t pinDir, uint8_t pinEn);

// Carica la configurazione fisica e azzera lo stato dinamico.
void motoreFisicaConfigura(IstanzaMotore* m, const ConfigFisica& cfg);

// Da chiamare ogni iterazione di loop().
void aggiornaModelloFisico(IstanzaMotore* m);
void aggiornaMotore(IstanzaMotore* m);

// Da chiamare al posto di aggiornaModelloFisico() quando la campana e' in uno
// stato in cui il modello non evolve (RIPOSO, BICCHIERE): azzera la velocita'
// di feed-forward e tiene allineato il cronometro, cosi' alla ripresa il dt
// non risulta enorme e non si perde un ciclo di integrazione.
void motoreModelloInPausa(IstanzaMotore* m);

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
float getThetaReale(IstanzaMotore* m);

#endif // MOTORE_STEPPER_H
