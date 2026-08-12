# EBells26

Firmware Arduino per la motorizzazione di un campanile in miniatura con motori stepper e CNC shield. Banco di prova attuale: un pannello/campana su Arduino Uno o Mega 2560 (scelta di environment PlatformIO, stesso codice); l'architettura è già pronta per scalare a più campane/pannelli, in vista di un futuro campanile a 6 campane su Mega.

## Storia del progetto

Il progetto nasce nel 201? dalla passione di Michele per le campane ed in particolare per il sistema "alla veronese".

La prima versione del campanile aveva 6 campane, suonabili a corda o con marteletti comandati da una tastiera fissata su un lato de lcampanile stesso.

Successivamente Michele ha voluto aggiungere 3 campane, aumentando l'altezza del campanile con l'aggiunta di una cella campanaria.

Nel frattempo (nell'autunno 2022) erano iniziate alcune prove di elettrificazione di una delle campane, con motore Nema 17 e scheda Arduino UNO, con il prezioso contributo di Davide, cugino di Michele, che ha realizzato una prima implementazione del software di controllo (non versionata in questa repository).

La nuova fase di lavoro 2026 ha come punto di partenza quella prima realizzazione software, con l'introduzione di alcuni elementi evolutivi (ed altri in futuro...)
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

### Come la traiettoria diventa impulsi al driver

Il modello fisico gira in `loop()` e produce, oltre alla posizione angolare θ, la **velocità istantanea** dθ/dt (derivata analitica di A·sin φ). Gli impulsi di STEP non vengono però generati da `loop()`, ma da un'interrupt su **Timer1 a 20 kHz** (`F_TICK_HZ` in `motore_stepper.h`): ogni tick un accumulatore DDA decide se emettere un passo. `loop()` si limita a comandare la velocità.

Questo disaccoppiamento è necessario perché la campana piccola a microstepping 8 richiede fino a ~5200 passi/s, mentre il loop con il modello fisico completo gira intorno a 1–2 kHz: finché i passi venivano emessi da `loop()` (con `AccelStepper::run()`, che esegue **al massimo un passo per chiamata**) il motore raggiungeva solo il 30–40% dell'ampiezza teorica. Ora seriale, LED e buzzer non possono più rubare passi.

Al feed-forward di velocità si somma una correzione proporzionale sull'errore di posizione (`KP_POSIZIONE`, ~33 ms di costante di tempo) che elimina la deriva accumulata. Un watchdog nell'ISR azzera la velocità se `loop()` smette di aggiornarla per più di 200 ms.

> AccelStepper non è più usato: è un pianificatore punto-punto (genera da sé una rampa trapezoidale verso un target *fisso*), mentre qui il target è una sinusoide già liscia prodotta dal modello. Sovrapporre una seconda rampa aggiungeva solo ritardo di fase.

## Hardware di riferimento

Kit Quimat (CNC Shield V3.0 + R3 + 4× A4988 + NEMA 17):

- **Arduino Uno R3** oppure **Arduino Mega 2560** — stesso firmware, si sceglie l'environment PlatformIO (`ebells26` / `ebells26_mega`); i pin usati oggi (0–13, A0–A5) sono identici sulle due board.
- **CNC Shield V3.0** (GRBL 0.8c, 4 assi, connettori Molex a 4 pin)
- **Driver stepper**: Pololu A4988, uno per asse, staccabile
- **Motore**: NEMA 17, 200 passi/giro (1.8°/passo), 12 V / 0.4 A, coppia 26 NCM

Il pannello di controllo è composto da 4 pulsanti (pin A0–A3) e 4 LED (pin 3, 4, 6, 7) più un buzzer passivo (pin 9) per il tocco del batacchio.

> **Nota coppia**: 26 NCM è basso per un NEMA 17. Se il motore perde passi, alzare `intervalloMinStepUs` in `include/campane.h` (default 500 µs) prima di intervenire su altri parametri. Questo valore è il periodo minimo fra due passi *a passo intero*: viene diviso per il microstepping e definisce il tetto di velocità (`maxStepRate`) passato al generatore di passi, a sua volta saturato a `F_TICK_HZ`.

> **Verifica numero uno se il movimento reale non corrisponde al modello**: `MICROSTEPPING` in `src/main.cpp` deve coincidere con i DIP switch SW1/SW2/SW3 del TB6600. Se il driver è su 1/2 e il firmware su 8, la campana oscilla quattro volte più del previsto (o viceversa) — vedi `CABLAGGIO_MEGA.md` §3.

> **Target finale (in valutazione, da confermare)**: il campanile completo prevede 6 campane — 3 con motore NEMA 17 e driver **TB6600**, 3 con motore NEMA 23 e driver **DM556T**. Il banco di prova attuale (1 campana, NEMA 17 + TB6600, senza CNC Shield) copre solo una parte di questo target: sia il simulatore Wokwi (che modella un A4988) sia il prototipo fisico odierno sono omogenei per motore/driver, mentre il target finale è eterogeneo.

## Struttura del progetto

```
e-bells-26/
├── platformio.ini              # ambienti di build: ebells26/ebells26_mega, debug/debug_mega, test_logica
├── diagram.json                # circuito Wokwi — config ATTIVA in root: Arduino Mega
├── wokwi.toml                  # collega Wokwi al firmware Mega compilato da PlatformIO (env debug_mega)
├── wokwi-uno/                  # config Wokwi alternativa: Arduino Uno (diagram.json + wokwi.toml propri)
├── include/
│   └── campane.h               # struct ConfigCampana + array campane[] (piccola, grande)
├── lib/
│   ├── MotoreStepper/
│   │   ├── motore_stepper.h    # IstanzaMotore, ConfigFisica, API, F_TICK_HZ
│   │   └── motore_stepper.cpp  # logica pura (pendolo) + generatore passi su ISR Timer1
│   └── Pulsanti/
│       ├── pulsanti.h          # GruppoPulsanti (pin + stato debounce/blink), API LED, array di gruppi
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

### Aggiungere campane (scaling multi-campana, tipicamente su Mega)

La board Mega è già disponibile come environment (`ebells26_mega`); quello che manca per un secondo pannello/campana è solo cablare i nuovi array — tutto il resto (motori, macchina a stati, libreria pulsanti) è già array-based e itera automaticamente su quanti elementi trova:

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

`N_GRUPPI_ATTIVI`/`N_MAX_CAMPANE` si ricalcolano da `sizeof(gruppi)`/`sizeof(campane)`: il loop principale, `pulsantiInit()` e lo sgancio di emergenza (che agisce già su tutti i gruppi) non richiedono altre modifiche.

## Build

```bash
# Upload su hardware reale
pio run -t upload                    # Uno (default)
pio run -e ebells26_mega -t upload   # Mega 2560

# Build per simulazione Wokwi e debug GDB
pio run -e debug         # Uno
pio run -e debug_mega    # Mega 2560

# Unit test (richiede hardware collegato)
pio test -e test_logica
```

## Simulazione con Wokwi

L'estensione Wokwi legge un solo `diagram.json`/`wokwi.toml`, dalla root del progetto — non supporta più configurazioni contemporaneamente. Per questo il progetto ne tiene due:

| | Config attiva (root) | Config alternativa |
|---|---|---|
| Board | **Mega 2560** | **Uno** |
| File | `diagram.json`, `wokwi.toml` | `wokwi-uno/diagram.json`, `wokwi-uno/wokwi.toml` |
| Firmware | env `debug_mega` | env `debug` |

**Per simulare su Mega (default):**
1. Installa l'estensione **Wokwi for VS Code** (licenza gratuita per uso personale).
2. Compila l'environment `debug_mega` — **Ctrl+Shift+B** (task di default del progetto).
3. Avvia la simulazione con F1 → "Wokwi: Start Simulator" dal file `diagram.json` in root.

**Per simulare su Uno:**
1. Apri la cartella `wokwi-uno/` in una finestra VS Code separata (File → Apri cartella).
2. Compila l'environment `debug` (task "Build — simulatore / GDB Uno (debug)").
3. Avvia la simulazione con F1 → "Wokwi: Start Simulator" — userà il `diagram.json`/`wokwi.toml` di quella cartella.

**Note sul circuito simulato (valide per entrambe le config):**

- STEP (pin 2) e DIR (pin 5) sono cablati al driver A4988 simulato — mappatura identica all'asse X della CNC shield reale.
- EN (pin 8): il componente `wokwi-a4988` ha pin RST, SLP, ENABLE separati (sulla shield reale sono unificati). In simulazione RST e SLP sono fissi a 5 V, ENABLE a GND (driver sempre attivo). Il codice scrive sul pin 8 come sull'hardware reale, ma in simulazione quel pin non è cablato.
- **Cablaggio bobine**: la mappatura corretta verificata è 1A→A−, 1B→B−, 2A→A+, 2B→B+ (non quella intuitiva). Con il cablaggio sbagliato il firmware gira regolarmente ma il motore resta fermo.
- MS1/MS2/MS3 fissi a GND → full-step (200 passi/giro, coerente con i calcoli).
- Il driver simulato è un A4988 per fedeltà al kit Quimat originale; l'hardware reale del prototipo attuale usa invece un **TB6600** (e in futuro anche **DM556T** per le campane con NEMA 23) — vedi "Hardware di riferimento".

## Debug con GDB su Wokwi

1. **Ctrl+Shift+B** per compilare l'environment `debug_mega` (Mega, root) o `debug` (Uno, cartella `wokwi-uno/`).
2. F1 → "Wokwi: Start Simulator and Wait for Debugger" (il simulatore si carica in pausa).
3. **F5** per agganciare il debugger, scegliendo la configurazione giusta in `.vscode/launch.json`: "Wokwi GDB (Mega)" oppure "Wokwi GDB (Uno)".
4. Imposta breakpoint in `src/main.cpp` o `lib/MotoreStepper/motore_stepper.cpp`, poi F5/Continue.

Se i breakpoint non si fermano mai, verificare:
- di aver compilato l'environment `debug`/`debug_mega` giusto per la board simulata (non `ebells26`/`ebells26_mega`) prima di avviare la simulazione;
- di aver premuto Continue dopo l'attach (il programma parte in pausa prima di `setup()`);
- che `gdbServerPort = 3333` sia presente nel `wokwi.toml` in uso;
- su Windows, che `miDebuggerPath` in `.vscode/launch.json` punti a `avr-gdb.exe` (con estensione).
