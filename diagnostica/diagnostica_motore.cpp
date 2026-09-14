#include <Arduino.h>
#include <AccelStepper.h>

// ============================================================================
// EBells26 - FIRMWARE DI DIAGNOSTICA AVANZATA MOTORI STEPPER (Arduino Mega 2560)
// ============================================================================
// Pin Campana 2 (NEMA 23 + DM556T): STEP=D10, DIR=D12, ENA=D11
// Pin Campana 1 (NEMA 17 + TB6600): STEP=D2,  DIR=D5,  ENA=D8
// ============================================================================

static const uint8_t PIN_STEP_2 = 10;
static const uint8_t PIN_DIR_2  = 12;
static const uint8_t PIN_ENA_2  = 11;

static const uint8_t PIN_STEP_1 = 2;
static const uint8_t PIN_DIR_1  = 5;
static const uint8_t PIN_ENA_1  = 8;

static const uint8_t PIN_BUZZER = 9;

// Oggetti AccelStepper per test con profilo di accelerazione fluido
AccelStepper stepper2(AccelStepper::DRIVER, PIN_STEP_2, PIN_DIR_2);
AccelStepper stepper1(AccelStepper::DRIVER, PIN_STEP_1, PIN_DIR_1);

void stampaMenu() {
    Serial.println();
    Serial.println(F("=========================================================================="));
    Serial.println(F("           CAMPANILE MICHI — DIAGNOSTICA AVANZATA NEMA 23 / DM556T        "));
    Serial.println(F("=========================================================================="));
    Serial.println(F("Mappatura Pin:"));
    Serial.println(F("  [Campana 2 - GRANDE (NEMA 23 + DM556T)]: STEP=D10, DIR=D12, ENA=D11"));
    Serial.println(F("  [Campana 1 - PICCOLA (NEMA 17 + TB6600)]: STEP=D2,  DIR=D5,  ENA=D8"));
    Serial.println(F("--------------------------------------------------------------------------"));
    Serial.println(F("Seleziona il test da eseguire inviando il numero:"));
    Serial.println(F("  [1] Test Giro Completo con Accelerazione Dolce (1600 passi CW + 1600 CCW)"));
    Serial.println(F("  [2] Test Passi Singoli Ultra-Lenti (1 passo ogni 300ms) - VERIFICA FASI"));
    Serial.println(F("  [3] Test Rotazione Continua Regolabile (invia '+' o '-' per variare velocita')"));
    Serial.println(F("  [4] Test Polarita' Impulso (Active-HIGH standard vs Active-LOW invertito)"));
    Serial.println(F("  [5] Test Pin ENABLE D11 (Abilita 5s / Disabilita 5s per verifica coppia)"));
    Serial.println(F("  [6] Test Rotazione Campana 1 (NEMA 17 per confronto immediato)"));
    Serial.println(F("  [7] Guida a video per l'identificazione e scambio dei fili delle fasi"));
    Serial.println(F("  [b] Bip Buzzer di test (Pin D9)"));
    Serial.println(F("  [h] Ristampa questo Menu"));
    Serial.println(F("=========================================================================="));
    Serial.print(F("Comando > "));
}

void setup() {
    Serial.begin(115200);
    while (!Serial && millis() < 2000);

    pinMode(PIN_ENA_2, OUTPUT);
    digitalWrite(PIN_ENA_2, LOW); // Abilita DM556T

    pinMode(PIN_ENA_1, OUTPUT);
    digitalWrite(PIN_ENA_1, LOW); // Abilita TB6600

    pinMode(PIN_BUZZER, OUTPUT);

    // Configurazione AccelStepper per Campana 2
    stepper2.setEnablePin(PIN_ENA_2);
    stepper2.setPinsInverted(false, false, true); // ENA invertito (LOW=on)
    stepper2.setMinPulseWidth(20); // 20 microsecondi per sicurezza optoisolatori
    stepper2.setMaxSpeed(800.0);   // Passi/s max
    stepper2.setAcceleration(400.0); // Accelerazione dolce per evitare stalli

    // Configurazione AccelStepper per Campana 1
    stepper1.setEnablePin(PIN_ENA_1);
    stepper1.setPinsInverted(false, false, true);
    stepper1.setMinPulseWidth(20);
    stepper1.setMaxSpeed(800.0);
    stepper1.setAcceleration(400.0);

    stampaMenu();
}

void loop() {
    if (!Serial.available()) return;

    char c = Serial.read();
    while (Serial.available() && (Serial.peek() == '\n' || Serial.peek() == '\r')) Serial.read();

    Serial.println(c);

    switch (c) {
        // --------------------------------------------------------------------
        // TEST 1: Giro Completo con Rampa AccelStepper (1600 passi = 1 giro a 8 microstep)
        // --------------------------------------------------------------------
        case '1': {
            Serial.println(F("--> [TEST 1] Avvio 1 GIRO COMPLETO (1600 passi) con accelerazione fluida..."));
            digitalWrite(PIN_ENA_2, LOW);
            stepper2.setCurrentPosition(0);
            stepper2.setMaxSpeed(600.0);
            stepper2.setAcceleration(300.0);

            Serial.println(F("    1/2 - Rotazione in senso ORARIO di 1600 passi..."));
            stepper2.moveTo(1600);
            while (stepper2.distanceToGo() != 0) {
                stepper2.run();
                if (Serial.available()) { Serial.read(); break; }
            }
            delay(600);

            Serial.println(F("    2/2 - Rotazione in senso ANTIORARIO di 1600 passi (ritorno a zero)..."));
            stepper2.moveTo(0);
            while (stepper2.distanceToGo() != 0) {
                stepper2.run();
                if (Serial.available()) { Serial.read(); break; }
            }
            Serial.println(F("    --> Fine Test 1."));
            Serial.println(F("    L'albero ha compiuto 1 giro completo o ha solo vibrato senza ruotare?"));
            break;
        }

        // --------------------------------------------------------------------
        // TEST 2: Passi Singoli Ultra-Lenti (Diagnostica Fasi)
        // --------------------------------------------------------------------
        case '2': {
            Serial.println(F("--> [TEST 2] Test Passi Singoli Ultra-Lenti (1 passo ogni 300ms)..."));
            Serial.println(F("    OSSERVA L'ALBERO DEL MOTORE MOLTO DA VICINO:"));
            Serial.println(F("    - Se le fasi sono giuste: l'albero avanza sempre nello stesso verso a ogni scatto."));
            Serial.println(F("    - Se le fasi sono INCROCIATE: l'albero scatta avanti-indietro sul posto o trema."));
            digitalWrite(PIN_ENA_2, LOW);
            digitalWrite(PIN_DIR_2, HIGH);
            delay(10);

            for (int i = 1; i <= 20; i++) {
                Serial.print(F("    Passo ")); Serial.print(i); Serial.println(F("/20 (avanzamento)"));
                digitalWrite(PIN_STEP_2, HIGH);
                delayMicroseconds(50);
                digitalWrite(PIN_STEP_2, LOW);
                delay(300);
                if (Serial.available()) { Serial.read(); break; }
            }
            Serial.println(F("    --> Fine Test 2."));
            break;
        }

        // --------------------------------------------------------------------
        // TEST 3: Rotazione Continua Interattiva
        // --------------------------------------------------------------------
        case '3': {
            Serial.println(F("--> [TEST 3] Rotazione continua interattiva."));
            Serial.println(F("    Invia '+' per aumentare velocita', '-' per diminuire, spazio per invertire, 'q' per uscire."));
            digitalWrite(PIN_ENA_2, LOW);
            float vel = 200.0;
            stepper2.setSpeed(vel);
            bool running = true;

            while (running) {
                stepper2.runSpeed();

                if (Serial.available()) {
                    char in = Serial.read();
                    if (in == '+') {
                        vel += (vel >= 0) ? 50.0 : -50.0;
                        stepper2.setSpeed(vel);
                        Serial.print(F("    Velocita' [passi/s]: ")); Serial.println(vel);
                    } else if (in == '-') {
                        vel -= (vel >= 0) ? 50.0 : -50.0;
                        stepper2.setSpeed(vel);
                        Serial.print(F("    Velocita' [passi/s]: ")); Serial.println(vel);
                    } else if (in == ' ') {
                        vel = -vel;
                        stepper2.setSpeed(vel);
                        Serial.print(F("    Inversione direzione! Velocita': ")); Serial.println(vel);
                    } else if (in == 'q' || in == 'Q') {
                        running = false;
                    }
                }
            }
            Serial.println(F("    --> Test 3 terminato."));
            break;
        }

        // --------------------------------------------------------------------
        // TEST 4: Polarità dell'impulso STEP
        // --------------------------------------------------------------------
        case '4': {
            Serial.println(F("--> [TEST 4] Test Polarita' Impulso (Active-HIGH vs Active-LOW)..."));
            digitalWrite(PIN_ENA_2, LOW);
            digitalWrite(PIN_DIR_2, HIGH);

            Serial.println(F("    1) Prova con Active-HIGH standard (fronte di salita 20us)..."));
            for (int i = 0; i < 400; i++) {
                digitalWrite(PIN_STEP_2, HIGH);
                delayMicroseconds(20);
                digitalWrite(PIN_STEP_2, LOW);
                delayMicroseconds(2500);
            }
            delay(500);

            Serial.println(F("    2) Prova con Active-LOW invertito (fronte di discesa 20us)..."));
            digitalWrite(PIN_STEP_2, HIGH);
            for (int i = 0; i < 400; i++) {
                digitalWrite(PIN_STEP_2, LOW);
                delayMicroseconds(20);
                digitalWrite(PIN_STEP_2, HIGH);
                delayMicroseconds(2500);
            }
            digitalWrite(PIN_STEP_2, LOW);
            Serial.println(F("    --> Fine Test 4."));
            break;
        }

        // --------------------------------------------------------------------
        // TEST 5: Test Pin ENABLE D11
        // --------------------------------------------------------------------
        case '5': {
            Serial.println(F("--> [TEST 5] Test Pin D11 (ENABLE Campana 2)..."));
            Serial.println(F("    1) D11 = LOW (DRIVER ABILITATO)"));
            digitalWrite(PIN_ENA_2, LOW);
            Serial.println(F("       --> PROVA A MANO: l'albero deve essere DURO/BLOCCATO!"));
            delay(5000);

            Serial.println(F("    2) D11 = HIGH (DRIVER DISABILITATO / SGANCIO)"));
            digitalWrite(PIN_ENA_2, HIGH);
            Serial.println(F("       --> PROVA A MANO: l'albero deve essere LIBERO!"));
            delay(5000);

            digitalWrite(PIN_ENA_2, LOW);
            Serial.println(F("    --> Fine Test 5."));
            break;
        }

        // --------------------------------------------------------------------
        // TEST 6: Test Campana 1 (NEMA 17)
        // --------------------------------------------------------------------
        case '6': {
            Serial.println(F("--> [TEST 6] Test Campana 1 (NEMA 17 su D2/D5/D8)..."));
            digitalWrite(PIN_ENA_1, LOW);
            stepper1.setCurrentPosition(0);
            stepper1.setMaxSpeed(600.0);
            stepper1.setAcceleration(300.0);
            stepper1.moveTo(1600);
            while (stepper1.distanceToGo() != 0) stepper1.run();
            delay(400);
            stepper1.moveTo(0);
            while (stepper1.distanceToGo() != 0) stepper1.run();
            Serial.println(F("    --> Fine Test 6."));
            break;
        }

        // --------------------------------------------------------------------
        // TEST 7: Guida Fasi e Cablaggio
        // --------------------------------------------------------------------
        case '7': {
            Serial.println(F("=================================================================="));
            Serial.println(F("GUIDA ALL'IDENTIFICAZIONE E RISOLUZIONE FASI INCROCIATE NEMA 23:  "));
            Serial.println(F("=================================================================="));
            Serial.println(F("Se il motore vibra/ronza forte senza ruotare, 2 dei 4 fili sono"));
            Serial.println(F("invertiti tra Fase A e Fase B."));
            Serial.println();
            Serial.println(F("Procedura rapida:"));
            Serial.println(F("1. SPEGNI L'ALIMENTATORE 24V!"));
            Serial.println(F("2. Stacca i 4 fili dal DM556T (A+, A-, B+, B-)."));
            Serial.println(F("3. Prendi 2 fili a caso e unisci il rame tra loro con le dita:"));
            Serial.println(F("   - Se l'albero diventa DURO da girare: quei due fili sono la FASE A."));
            Serial.println(F("     -> Collegali ai morsetti A+ e A- del DM556T."));
            Serial.println(F("   - Gli altri due fili rimanenti sono la FASE B."));
            Serial.println(F("     -> Collegali ai morsetti B+ e B- del DM556T."));
            Serial.println(F("4. Riaccendi l'alimentatore e lancia il Test 1."));
            Serial.println(F("=================================================================="));
            break;
        }

        case 'b':
        case 'B': {
            tone(PIN_BUZZER, 880, 200);
            delay(250);
            tone(PIN_BUZZER, 440, 200);
            break;
        }

        case 'h':
        case 'H':
        case '?':
            stampaMenu();
            break;

        default:
            Serial.print(F("Comando non riconosciuto: '"));
            Serial.print(c);
            Serial.println(F("'. Invia 'h' per il menu."));
            break;
    }

    Serial.println();
    Serial.print(F("Comando > "));
}
