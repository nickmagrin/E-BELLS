# EBells26

Motorizzazione del campanile di Michele con motori stepper e controller Arduino.

Controllo della motorizzazione di un campanile in miniatura tramite motori
stepper e scheda CNC shield (banco di prova su Arduino Uno).

Il programma fa oscillare il motore con un'ampiezza (numero di passi) che
cresce progressivamente per i primi 20 impulsi, per poi stabilizzarsi su un
valore di regime calcolato dalla geometria scelta (rapporto di riduzione tra
motore e campana). Ogni semi-oscillazione ha durata fissa nel tempo
(isocrona) e include una rampa interna di accelerazione/decelerazione per
muovere il motore in modo piu' fluido.

## Hardware di riferimento

Kit Quimat (CNC Shield V3.0 + R3 + 4x A4988 + NEMA 17, per stampanti
3D/CNC, compatibile GRBL):

- Arduino Uno R3
- CNC Shield V3.0 (grbl 0.8c, 4 assi, connettori Molex a 4 pin per i motori)
- Driver stepper: Pololu A4988, uno per asse, staccabile
- Motore: NEMA 17, 200 passi/giro (1.8 deg/passo), alimentazione 12V/0.4A,
  coppia di tenuta 26 NCM (~36.8 oz.in)

26 NCM e' un valore relativamente basso per un NEMA 17: se in fase di test
il motore perde passi (tipicamente nella fase di salita o a regime con molti
passi/secondo), i punti su cui intervenire per primi sono la soglia
anti-stallo (`soglia_min_delay` in `calcolaParametriRampa`, default 300us) o
la dolcezza della rampa di salita (`PASSI_MIN_PARTENZA` / 
`TOTALI_IMPULSI_SALITA` in `src/main.cpp`).

## Struttura del progetto

```
e-bells-26/
├── platformio.ini              # configurazione build, environment, test
├── diagram.json                # circuito per la simulazione Wokwi
├── wokwi.toml                  # collega Wokwi al firmware compilato da PlatformIO
├── include/
│   ├── config_campane_grandi.h # geometria: rapporto 2:1
│   └── config_campane_piccole.h# geometria: rapporto 4:1
├── lib/
│   └── MotoreStepper/
│       ├── pins.h              # mappatura pin della CNC shield (asse X)
│       ├── motore_stepper.h
│       └── motore_stepper.cpp  # logica di calcolo (pura) + controllo pin (hardware)
├── src/
│   └── main.cpp                # setup/loop, sceglie la config via build flag
└── test/
    └── test_calcolo_rampa.cpp  # unit test sulla logica di calcolo, senza hardware
```

`pins.h` vive dentro `lib/MotoreStepper/` (non in `include/`) perche' e' una
dipendenza interna del modulo motore: solo `motore_stepper.cpp` lo usa
direttamente. Tenerlo nella stessa cartella della libreria evita anche un
problema noto della Library Dependency Finder di PlatformIO, che in alcune
versioni/modalita' non propaga sempre `include/` alle librerie in `lib/`
quando vengono compilate in isolamento (vedi
[PlatformIO LDF](https://docs.platformio.org/en/stable/librarymanager/ldf.html)).

La logica e' divisa in due parti, nello stesso modulo `MotoreStepper`:

- **logica pura**: calcolo dei passi a regime, dell'incremento di salita, dei
  parametri della rampa di accelerazione. Nessuna dipendenza da pin o timing
  reale: e' la parte testata dagli unit test.
- **logica hardware**: `motoreStepperInit()` e `eseguiSemiOscillazioneIsocrona()`,
  che usano `pinMode`/`digitalWrite`/`delayMicroseconds`.

Questa separazione e' anche il motivo per cui il modulo vive in `lib/` e non
in `src/`: e' la convenzione PlatformIO per condividere codice tra il
programma principale e i test (vedi [Shared Code](https://docs.platformio.org/en/stable/advanced/unit-testing/structure/shared-code.html)).

## Selezionare la configurazione (campane grandi / piccole)

A differenza dello sketch originale, qui la configurazione si seleziona in
`platformio.ini` tramite build flag, non commentando righe nel codice:

```ini
[env:campane_piccole]
build_flags = -D CONFIG_CAMPANE_PICCOLE

[env:campane_grandi]
build_flags = -D CONFIG_CAMPANE_GRANDI
```

`src/main.cpp` include automaticamente il file di configurazione giusto in
base alla define attiva.

## Build e upload (hardware reale)

```bash
# Variante campane piccole (default)
pio run -e campane_piccole -t upload

# Variante campane grandi
pio run -e campane_grandi -t upload
```

## Unit test (nessun hardware necessario)

```bash
pio test -e test_logica
```

Verifica il calcolo dei passi a regime, dell'incremento di salita e dei
parametri della rampa di accelerazione (inclusa la protezione anti-stallo),
per entrambe le geometrie.

## Simulazione con Wokwi

1. Installa l'estensione **Wokwi for VS Code** (richiede una licenza gratuita
   per uso personale, attivabile dall'estensione stessa).
2. Apri la cartella del progetto in VS Code con PlatformIO installato.
3. Compila l'environment `debug_campane_piccole` (`pio run -e debug_campane_piccole`),
   cosi' Wokwi trova il firmware in `.pio/build/debug_campane_piccole/`.
4. Avvia la simulazione (comando "Wokwi: Start Simulator" oppure F1 dal
   diagram.json). Vedrai il motore stepper ruotare a schermo seguendo
   esattamente la logica di accelerazione del programma.

Nota su STEP/DIR/EN: `diagram.json` simula un Arduino Uno con un driver
stepper A4988 collegato su STEP (pin 2) e DIR (pin 5) — esattamente la
mappatura usata sull'asse X di una CNC shield reale. Wokwi non ha una
libreria "CNC shield" dedicata, ma dal punto di vista elettrico e del
comportamento del codice l'equivalenza su questi due segnali e' completa.

Nota sul pin EN (8): sull'hardware reale, il pin EN della CNC shield e'
attivo-basso e abilita il driver quando portato LOW — esattamente quello
che fa `motoreStepperInit()`. Il componente generico `wokwi-a4988`, invece,
ha tre pin distinti per questo tipo di controllo — RST, SLP, ed ENABLE —
che la shield reale unifica e gestisce internamente in modo diverso dal
chip nudo. Nel diagram.json, RST e SLP sono fissi a 5V e ENABLE e' fisso a
GND (il componente Wokwi richiede ENABLE attivo-basso, quindi GND =
abilitato): il driver simulato resta sempre attivo, indipendentemente da
cosa scrive il codice sul pin 8. Il codice continua a scrivere su quel pin
esattamente come sull'hardware reale, semplicemente in simulazione quel pin
non e' cablato a nulla.

Nota sulla mappatura delle bobine motore (1A/1B/2A/2B): la corrispondenza
verificata con un esempio Wokwi pubblico funzionante non e' quella piu'
intuitiva (1A->A+, 1B->A-, 2A->B+, 2B->B-), ma e' invece 1A->A-, 1B->B-,
2A->A+, 2B->B+. Con la mappatura intuitiva ma sbagliata, il driver riceve
una sequenza di fase incoerente: il firmware esegue regolarmente (si vedono
i log su Serial), ma il motore resta fermo o non si muove in modo
sensato — un sintomo facile da scambiare per un problema di debugger o di
ambiente, quando invece e' semplicemente un cablaggio errato.

Nota su MS1/MS2/MS3 (selezione microstepping): fissati a GND per garantire
la modalita' full-step (quella assunta dai calcoli del programma, basati
su 200 passi/giro). Lasciarli flottanti e' uno stato non garantito.

## Debug con GDB su Wokwi

Per metter breakpoint e ispezionare variabili durante la simulazione:

1. Compila l'environment dedicato al debug (non quello normale):
   ```bash
   pio run -e debug_campane_piccole
   ```
   Questo environment usa `build_type = debug`: niente ottimizzazioni del
   compilatore, simboli completi. Senza questo, i breakpoint possono non
   fermarsi anche se il codice viene eseguito (il compilatore in release
   riordina/elimina istruzioni).
2. `F1` → "Wokwi: Start Simulator and Wait for Debugger". Il simulatore si
   carica ma resta in pausa, non esegue ancora nulla.
3. Premi `F5` per collegare il debugger (usa la configurazione in
   `.vscode/launch.json`, gia' pronta nel progetto).
4. Imposta i breakpoint in `src/main.cpp` o `lib/MotoreStepper/motore_stepper.cpp`
   e premi `F5`/Continue per far partire l'esecuzione.

Se i breakpoint non si fermano mai, verificare in quest'ordine:
- di aver compilato `debug_campane_piccole` (non `campane_piccole`) subito
  prima di avviare la simulazione;
- di aver premuto Continue dopo l'attach (su "Wait for Debugger" il
  programma parte in pausa, prima ancora di `setup()`);
- che `gdbServerPort = 3333` sia presente in `wokwi.toml` (senza, "Wait for
  Debugger" va in timeout silenzioso, senza messaggio d'errore chiaro);
- su Windows, che `miDebuggerPath` in `.vscode/launch.json` punti a
  `avr-gdb.exe` (con estensione), non `avr-gdb`.

## Estendere il progetto

Per aggiungere una seconda campana (es. su un secondo asse della CNC
shield):

1. Aggiungere i tre pin in `lib/MotoreStepper/pins.h` (es. `PIN_STEP_2`,
   `PIN_DIR_2`, `PIN_EN_2`), seguendo lo schema esistente.
2. Il modulo `MotoreStepper` e' gia' scritto per essere riutilizzabile: le
   funzioni accettano i pin/parametri come argomenti (da generalizzare se al
   momento sono ancora hardcoded su `pins.h`) anziche' usare variabili
   globali fisse a un solo motore.
3. Aggiungere i componenti corrispondenti in `diagram.json` per simulare
   anche il secondo motore.
