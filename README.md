# EBells26

Firmware Arduino per la motorizzazione di un campanile in miniatura con motori stepper e CNC shield (banco di prova su Arduino Uno, progettato per scalare fino a 6 campane su Arduino Mega).

## Storia del progetto

Il progetto nasce nel 20?? dalla passione di Michele per le campane ed in particolare per il sistema alla veronese.

La prima versione del campanile aveva 6 campane, suonabili a corda o con marteletti comandati da una tastiera fissata su un lato de lcampanile stesso.

Successivamente Michele ha voluto aggiungere 3 campane, aumentando l'altezza del campanile con l'aggiunta di una cella campanaria.

Nel frattempo erano iniziate alcune prove di elettrificazione di una delle campane, con motore Nema 17 e scheda Arduino UNO, con la preziosa collaborazione del cugino di Michele, ????, che ha realizzato una prima implementazione del software di controllo (non versionata in questa repository).

Questa nuova fase di lavoro ha come punto di partenza quella prima realizzazione software, con l'introduzione di alcuni elementi evolutivi (ed altri in futuro...)
1. adozione di un modello fisico di riferimento il più possibile vicino alla cinematica reale di un sistema di campane
2. introduzione, per il controllo di ogni campana, di pulsanti e led per SALITA, CONCERTO, DISCESA, DISTESA
3. associazioni tra gruppi di pulsanti e campane facilmente configurabili, per predisporsi a futura migrazione ad Arduino MEGA (6 campane mosse da 6 motori Nema 17 o Nema 23).

## Funzionamento

Il firmware simula la fisica di un pendolo non lineare e traduce l'angolo calcolato in passi motore in tempo reale. La frequenza istantanea è calcolata con la formula esatta ω/ω₀ = AGM(1, cos(A/2)), valida anche per ampiezze vicine ai 180° (regime "a bicchiere"). La campana parte da riposo e può essere portata in quattro modalità via pulsante:

| Pulsante | Azione |
|---|---|
| P1 — Salita | Spinta progressiva fino al punto morto (a bicchiere) |
| P2 — Concerto | Oscillazione a regime a ampiezza costante |
| P3 — Calata | Smorzamento forzato fino al riposo |
| P4 — Distesa | Oscillazione a ampiezza massima |

## Hardware di riferimento

Kit Quimat (CNC Shield V3.0 + R3 + 4× A4988 + NEMA 17):

- **Arduino Uno R3**
- **CNC Shield V3.0** (GRBL 0.8c, 4 assi, connettori Molex a 4 pin)
- **Driver stepper**: Pololu A4988, uno per asse, staccabile
- **Motore**: NEMA 17, 200 passi/giro (1.8°/passo), 12 V / 0.4 A, coppia 26 NCM

Il pannello di controllo è composto da 4 pulsanti (pin A0–A3) e 4 LED (pin 3, 4, 6, 7) più un buzzer passivo (pin 9) per il tocco del batacchio.

> **Nota coppia**: 26 NCM è basso per un NEMA 17. Se il motore perde passi, alzare `intervalloMinStepUs` in `include/campane.h` (default 500 µs) prima di intervenire su altri parametri.

## Struttura del progetto

```
e-bells-26/
├── platformio.ini              # ambienti di build (ebells26, debug, test_logica)
├── diagram.json                # circuito per la simulazione Wokwi
├── wokwi.toml                  # collega Wokwi al firmware compilato da PlatformIO
├── include/
│   └── campane.h               # struct ConfigCampana + array campane[] (piccola, grande)
├── lib/
│   ├── MotoreStepper/
│   │   ├── motore_stepper.h    # IstanzaMotore, ConfigFisica, API
│   │   └── motore_stepper.cpp  # logica pura (pendolo) + controllo hardware
│   └── Pulsanti/
│       ├── pulsanti.h          # GruppoPulsanti (pin + stato debounce/blink), API LED
│       └── pulsanti.cpp
├── src/
│   └── main.cpp                # array runtime, associazione gruppi↔campane, state machine
└── test/
    └── test_calcolo_rampa.cpp  # unit test sulla logica pura, senza hardware
```

## Architettura: tre array paralleli

Il progetto separa nettamente configurazione statica e stato runtime:

| Array | Tipo | Contenuto | Dove |
|---|---|---|---|
| `campane[]` | `ConfigCampana` | parametri fisici, soglie, buzzer | `include/campane.h` |
| `motori[]` | `IstanzaMotore` | pin hardware + stato fisica (θ, A, passi…) | `src/main.cpp` |
| `istanze[]` | `IstanzaCampana` | stato macchina a stati (RIPOSO, SALITA…) | `src/main.cpp` |

Tutti e tre indicizzati per numero di campana. Le campane non collegate occupano RAM ma rimangono silenti.

Il pannello fisico (pulsanti + LED) è definito in un quarto array:

```
gruppi[]           → GruppoPulsanti   pannello fisico (pin + stato debounce/blink)
campanaPerGruppo[] → uint8_t          associazione: gruppo i → campana j
```

### Cambiare campana

Modificare una sola riga in `src/main.cpp`:

```cpp
static uint8_t campanaPerGruppo[] = {
    0    // 0 = campana piccola, 1 = campana grande
};
```

### Aggiungere campane (futuro — Arduino Mega)

```cpp
// include/campane.h — aggiungere voci a campane[]
// src/main.cpp — aggiungere pin e associazioni:
motoreStepperInit(&motori[1], PIN_STEP_1, PIN_DIR_1, PIN_EN_1);

static GruppoPulsanti gruppi[] = {
    { {A0, A1, A2, A3}, {3, 4, 6, 7} },   // gruppo 0
    { {A4, A5, A6, A7}, {22, 23, 24, 25} } // gruppo 1
};
static uint8_t campanaPerGruppo[] = { 0, 1 };
```

Il loop itera già su tutti i gruppi attivi (`N_GRUPPI_ATTIVI`) senza modifiche.

## Build

```bash
# Upload su hardware reale
pio run -t upload

# Build per simulazione Wokwi e debug GDB
pio run -e debug

# Unit test (richiede hardware collegato)
pio test -e test_logica
```

## Simulazione con Wokwi

1. Installa l'estensione **Wokwi for VS Code** (licenza gratuita per uso personale).
2. Compila l'environment `debug` — **Ctrl+Shift+B** (task di default del progetto).
3. Avvia la simulazione con F1 → "Wokwi: Start Simulator" dal file `diagram.json`.

**Note sul circuito simulato (`diagram.json`):**

- STEP (pin 2) e DIR (pin 5) sono cablati al driver A4988 simulato — mappatura identica all'asse X della CNC shield reale.
- EN (pin 8): il componente `wokwi-a4988` ha pin RST, SLP, ENABLE separati (sulla shield reale sono unificati). In simulazione RST e SLP sono fissi a 5 V, ENABLE a GND (driver sempre attivo). Il codice scrive sul pin 8 come sull'hardware reale, ma in simulazione quel pin non è cablato.
- **Cablaggio bobine**: la mappatura corretta verificata è 1A→A−, 1B→B−, 2A→A+, 2B→B+ (non quella intuitiva). Con il cablaggio sbagliato il firmware gira regolarmente ma il motore resta fermo.
- MS1/MS2/MS3 fissi a GND → full-step (200 passi/giro, coerente con i calcoli).

## Debug con GDB su Wokwi

1. **Ctrl+Shift+B** per compilare l'environment `debug`.
2. F1 → "Wokwi: Start Simulator and Wait for Debugger" (il simulatore si carica in pausa).
3. **F5** per agganciare il debugger (configurazione "Wokwi GDB" in `.vscode/launch.json`).
4. Imposta breakpoint in `src/main.cpp` o `lib/MotoreStepper/motore_stepper.cpp`, poi F5/Continue.

Se i breakpoint non si fermano mai, verificare:
- di aver compilato `debug` (non `ebells26`) prima di avviare la simulazione;
- di aver premuto Continue dopo l'attach (il programma parte in pausa prima di `setup()`);
- che `gdbServerPort = 3333` sia presente in `wokwi.toml`;
- su Windows, che `miDebuggerPath` in `.vscode/launch.json` punti a `avr-gdb.exe` (con estensione).
