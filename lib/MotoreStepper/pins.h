#ifndef PINS_H
#define PINS_H

// --- CONFIGURAZIONE HARDWARE (BANCO DI PROVA UNO + CNC SHIELD) ---
// Asse X della CNC shield, usato per pilotare il motore stepper del campanile.
// Se in futuro si aggiungono altre campane, ogni asse aggiuntivo (Y, Z...)
// avra' la sua terna di pin definita qui, secondo lo stesso schema.
//
// Kit hardware di riferimento (Quimat - CNC Shield V3.0 + R3 + 4x A4988 +
// NEMA 17, per stampanti 3D/CNC, compatibile GRBL):
//   - Arduino Uno R3
//   - CNC Shield V3.0 (grbl 0.8c, 4 assi, connettori Molex a 4 pin per i motori)
//   - Driver stepper: Pololu A4988 (uno per asse, staccabile)
//   - Motore: NEMA 17, 200 passi/giro (1.8 deg/passo), alimentazione 12V/0.4A,
//     coppia di tenuta 26 NCM (~36.8 oz.in)
//
// Nota sulla coppia: 26 NCM e' un valore relativamente basso per un NEMA 17.
// Se in fase di test il motore perde passi (specialmente nella fase di
// salita o a regime con molti passi/secondo), agire prima sulla soglia
// anti-stallo (soglia_min_delay in calcolaParametriRampa, default 300us)
// alzandola leggermente, oppure rendere piu' dolce la rampa di salita
// agendo su PASSI_MIN_PARTENZA / TOTALI_IMPULSI_SALITA in main.cpp.

const int PIN_STEP = 2;
const int PIN_DIR  = 5;
const int PIN_EN   = 8;

#endif // PINS_H

