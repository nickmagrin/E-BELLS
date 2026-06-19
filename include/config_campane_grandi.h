#ifndef CONFIG_CAMPANE_GRANDI_H
#define CONFIG_CAMPANE_GRANDI_H

#ifndef PI
  #define PI 3.14159265358979323846f
#endif

// --- GEOMETRIA (campane grandi: riduzione 2:1, 400 passi/oscillazione) ---
const float PASSI_GIRO_MOTORE  = 200.0f;
const float RAPPORTO_RIDUZIONE = 2.0f;

// --- FISICA: oscillazione ---
// Periodo piccolo-angolo: 2.00 s (pendolo lungo = campane grandi)
const float OMEGA_0    = 2.0f * PI / 2.00f;
const float A_INIZIALE = 3.0f  * PI / 180.0f;
const float A_MAX      = PI;
const float A_MIN      = 0.5f  * PI / 180.0f;

// --- SOGLIA "DISTESA" ---
const float A_MAX_DISTESA = 70.0f * PI / 180.0f;   // ampiezza massima distesa

// --- SOGLIA "A BICCHIERE" ---
const float A_MIN_BICCHIERE = 165.0f * PI / 180.0f;        // 165 gradi

// --- ZONA DI SPINTA ---
const float ANGOLO_SPINTA = 12.0f * PI / 180.0f;
const float INCREMENTO_A  =  7.0f * PI / 180.0f;  // ~25 attraversamenti per raggiungere A_MIN_BICCHIERE

// --- SMORZAMENTO (1/s) ---
const float K_SMORZAMENTO_NATURALE = 0.015f;
const float K_SMORZAMENTO_FORZATO  = 0.080f;      // ~56 semi-oscillazioni per calata completa

// --- PROTEZIONE STEPPER ---
const unsigned long INTERVALLO_MIN_STEP_US = 500UL;

// --- BUZZER: tocco del batacchio ---
const uint8_t        PIN_BUZZER    = 9;                     // pin buzzer passivo
const float          A_TOCCO       = 30.0f * PI / 180.0f;  // angolo di impatto (30°)
const unsigned int   FREQ_TOCCO_HZ = 440;                   // LA4 (campana grande)

#endif // CONFIG_CAMPANE_GRANDI_H
