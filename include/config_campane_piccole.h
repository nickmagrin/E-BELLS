#ifndef CONFIG_CAMPANE_PICCOLE_H
#define CONFIG_CAMPANE_PICCOLE_H

#ifndef PI
  #define PI 3.14159265358979323846f
#endif

// --- GEOMETRIA (campane piccole: riduzione 4:1, 800 passi/oscillazione) ---
const float PASSI_GIRO_MOTORE  = 200.0f;
const float RAPPORTO_RIDUZIONE = 4.0f;

// --- FISICA: oscillazione ---
// Periodo piccolo-angolo: 1.40 s (pendolo corto = campane piccole)
const float OMEGA_0    = 2.0f * PI / 1.40f;
const float A_INIZIALE = 3.0f  * PI / 180.0f;   //   3 gradi
const float A_MAX      = PI;                      // 180 gradi (equilibrio instabile)
const float A_MIN      = 0.5f  * PI / 180.0f;   // 0.5 gradi

// --- SOGLIA "DISTESA" ---
const float A_MAX_DISTESA = 70.0f * PI / 180.0f;   // ampiezza massima distesa

// --- SOGLIA "A BICCHIERE" ---
// Quando A supera A_MIN_BICCHIERE durante la SALITA, al prossimo punto morto la campana
// viene bloccata in posizione "a bicchiere".
const float A_MIN_BICCHIERE = 165.0f * PI / 180.0f;        // 165 gradi

// --- ZONA DI SPINTA ---
const float ANGOLO_SPINTA = 12.0f * PI / 180.0f;  // +/- 12 gradi
const float INCREMENTO_A  = 20.0f * PI / 180.0f;  // ~10 attraversamenti per raggiungere A_MIN_BICCHIERE

// --- SMORZAMENTO (1/s) ---
const float K_SMORZAMENTO_NATURALE = 0.015f;
const float K_SMORZAMENTO_FORZATO  = 0.400f;      // ~15 semi-oscillazioni per calata completa

// --- PROTEZIONE STEPPER ---
const unsigned long INTERVALLO_MIN_STEP_US = 500UL;

// --- BUZZER: tocco del batacchio ---
const uint8_t        PIN_BUZZER    = 9;                     // pin buzzer passivo
const float          A_TOCCO       = 30.0f * PI / 180.0f;  // angolo di impatto (30°)
const unsigned int   FREQ_TOCCO_HZ = 880;                   // LA5 (campana piccola)

#endif // CONFIG_CAMPANE_PICCOLE_H
