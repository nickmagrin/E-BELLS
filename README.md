# EBells26 — Sistema di Automazione e Controllo per Campanile in Miniatura

**EBells26** è una suite completa per la motorizzazione, il controllo in tempo reale e la simulazione dinamica di un campanile in miniatura con sistema di suono "alla veronese". Il progetto integra un **firmware real-time C++** per Arduino Mega 2560 basato su generazione passi ad interrupt hardware e un'**applicazione desktop avanzata in Python (PyQt6)** dotata di telemetria, simulazione fisica offline con audio, taratura dinamica e gestione scalabile delle campane.

---

## Storia del progetto

Il progetto nasce nel 201? dalla passione di un amico, Michele, per le campane ed in particolare per il sistema "alla veronese".

La prima versione del campanile aveva 6 campane, suonabili a corda o con marteletti comandati da una tastiera fissata su un lato del campanile stesso.

Successivamente Michele ha voluto aggiungere 3 campane, aumentando l'altezza del campanile con l'aggiunta di una cella campanaria.

Nel frattempo (nell'autunno 2022) erano iniziate alcune prove di elettrificazione di una delle campane, con motore Nema 17 e scheda Arduino UNO, con il prezioso contributo di Davide, cugino di Michele, che ha realizzato una prima implementazione del software di controllo (non versionata in questa repository).

La nuova fase di lavoro 2026 ha come punto di partenza quella prima realizzazione software, con l'introduzione di alcuni elementi evolutivi (ed altri in futuro...)
1. adozione di un modello fisico di riferimento il più possibile vicino alla cinematica reale di un sistema di campane
2. introduzione, per il controllo di ogni campana, di pulsanti e led per SALITA, CONCERTO, DISCESA, DISTESA
3. migrazione su **Arduino MEGA 2560** già completata con successo (gestione di 6 o più campane contemporaneamente mosse da motori NEMA 17 o NEMA 23 con driver e canali dedicati), pur mantenendo la piena predisposizione e compatibilità con **Arduino UNO** per configurazioni compatte con un numero ridotto di campane (es. 1 o 2 campane).

---

## Maggiori Funzionalità del Programma

L'applicazione desktop (`gui_campanile.py`) mette a disposizione un ambiente di controllo completo sia per il banco di prova hardware che per l'utilizzo standalone:

### 1. Quadro Comandi Principale e Telemetria in Tempo Reale
- Riquadro modulare per ciascuna campana configurata, con indicazione dell'angolo teorico del modello e dell'angolo reale del motore passo-passo.
- **Etichetta della Frequenza**: badge grafico dedicato in azzurro chiaro posizionato sotto al nome di ogni campana (es. `CAMPANA 1` con `880 Hz`) per identificare immediatamente il tono acustico associato.
- Visualizzazione animata dell'oscillazione della campana con orientamento dinamico e scala proporzionale automatica in base al numero di campane attive.
- Indicatore LED di stato (Salita, Concerto, Calata, Distesa) e pulsante di sgancio d'emergenza globale.

### 2. Simulazione Fisica Offline con Sintesi Audio
- Quando la scheda fisica non è collegata, il software passa automaticamente in modalità **Offline**.
- Il motore fisico integrato calcola la traiettoria del pendolo non lineare a **50 Hz** in tempo reale.
- **Feedback sonoro del battacchio**: riproduce fedelmente il rintocco acustico sincronizzato con l'angolo di tocco della campana tramite Pygame Mixer.

### 3. Pannello di Controllo e Taratura Dinamica dei Parametri
- Accessibile dal menu *Impostazioni ➔ Pannello di controllo*.
- Consente di tarare per ciascuna campana:
  - Periodo del pendolo $T$ (secondi).
  - Ampiezza massima a distesa e angolo di fermata a bicchiere (gradi).
  - Numero di rintocchi di salita e calata (fino a 999 con controllo e protezione per risoluzione del motore).
  - Rapporto di riduzione meccanica (es. 4:1 per NEMA 17, 2:1 per NEMA 23).
  - Frequenza di risonanza / tono del battacchio (Hz).
- I parametri vengono salvati su `parametri_campane.json` e riscritti istantaneamente nel codice C++ `include/campane.h`.

### 4. Gestione Dinamica dell'Architettura del Campanile
- **Aggiunta campana (*Aggiungi campana*)**: procedura guidata per espandere il campanile. Assegna in automatico i pin liberi su Arduino Mega 2560, calcola i parametri dinamici, aggiorna `CABLAGGIO.md` e crea la campana nella GUI.
- **Rimozione campana (*Rimuovi campana*)**: modalità visiva con un pulsante **"✕"** su ciascun riquadro. Evidenzia le campane selezionate in rosso e, previa conferma dell'utente, rimuove in modo pulito e coerente le configurazioni da memoria, JSON, codice C++ e documentazione di cablaggio.
- **Riordino campane (*Riordina campane*)**:
  - Finestra interattiva con supporto a **Drag & Drop**, pulsanti direzionali **▲ / ▼**, e strumento rapido **"⇄ Scambia Posizioni"** per invertire due campane selezionate da menu a tendina.
  - Funzione di ordinamento rapido per frequenza (crescente o decrescente).
  - **Ridenominazione sequenziale automatica al salvataggio**: quando l'utente preme *"💾 Salva impostazioni"*, le campane vengono automaticamente rinominate in sequenza (`Campana 1, Campana 2, Campana 3...`) mantenendo le nuove posizioni, parametri fisici e frequenze riordinate.

### 5. Caricamento Firmware Diretto (PlatformIO)
- Dal menu *Impostazioni ➔ Carica codice*, il programma compila e carica il firmware su Arduino Mega 2560 tramite PlatformIO senza bisogno di aprire il terminale.
- Rileva in automatico la porta seriale COM attiva e visualizza l'avanzamento in tempo reale con terminale di log integrato.

### 6. Personalizzazione Grafica dei Colori LED
- Dal pulsante *"Colori Led"* nel pannello di controllo è possibile impostare liberamente i colori di Salita, Distesa, Concerto e Calata con un selettore cromatico visivo, salvando le preferenze in `colori_led.json`.

### 7. Visualizzatore Markdown con Formule Matematiche LaTeX
- Dal menu *Info* è possibile consultare i documenti di progetto (*Introduzione*, *Cablaggio*, *Codice*) o qualsiasi file esterno (*"Altro..."*).
- Include un parser integrato che interpreta il codice matematico LaTeX ($...$ e $$...$$) mostrando formule, frazioni, esponenti e unità di misura con rendering tipografico curato.
- Dispone di un pulsante toggle per attivare o disattivare l'interpretazione delle formule.

### 8. Dimensionamento Elettrico e Bilancio Energetico Automatico
- Ad ogni modifica del numero o del tipo di campane, il programma calcola la potenza totale assorbita a pieno regime a 24V.
- Se la potenza richiesta supera la capacità di un singolo alimentatore (240 W / 10 A), la GUI inserisce automaticamente in `CABLAGGIO.md` lo schema di collegamento con **2 alimentatori con GND a stella** e mostra un pop-up di avviso all'utente.

---

## Modello Fisico e Controllo del Moto

Il firmware calcola la cinematica di un pendolo non lineare: la pulsazione istantanea $\omega$ tiene conto dell'ampiezza $A$ tramite la media aritmetico-geometrica (AGM):
$$\frac{\omega}{\omega_0} = \text{AGM}\left(1, \cos\left(\frac{A}{2}\right)\right)$$
valida anche in prossimità del punto morto superiore ($\theta \approx 180^\circ$, regime a bicchiere).

| Modalità | Azione |
|---|---|
| **Salita** | Spinta progressiva ad ogni oscillazione fino all'angolo di bicchiere |
| **Concerto** | Mantenimento a regime dell'ampiezza costante desiderata |
| **Calata** | Smorzamento forzato controllato fino all'arresto completo al centro |
| **Distesa** | Oscillazione a regime continuo ad ampiezza massima impostata |

### Generatore Passi ad Interrupt Timer1 (20 kHz)
Gli impulsi fisici di STEP non sono generati all'interno del `loop()`, ma da una routine di interrupt hardware su **Timer1 a 20 kHz** (`F_TICK_HZ`):
- Il `loop()` si occupa del calcolo cinematico e comanda la velocità target.
- L'interrupt gestisce un accumulatore DDA per emettere gli impulsi a frequenza costante priva di jitter.
- Un termine correttivo proporzionale ad anello chiuso sulla posizione (`KP_POSIZIONE`) azzera la deriva accumulata.
- Un watchdog nell'ISR arresta il motore in sicurezza se il ciclo principale non aggiorna la velocità per oltre 200 ms.

---

## Protocollo Seriale Binario

La comunicazione tra Arduino Mega e il PC avviene a **115200 baud** con un protocollo binario compatto:
- **Frame da 55 byte** con byte di sincronizzazione `0xAA 0x55` e checksum XOR.
- Angoli trasmessi in **milliradianti** con interi a 16 bit con segno (`int16_t` little-endian): zero calcoli float e risoluzione di $0.057^\circ$.
- Buffer di trasmissione seriale espanso a 128 byte (`SERIAL_TX_BUFFER_SIZE=128`), con tempo di impegno CPU inferiore a $10\,\mu\text{s}$ per invio.
- Ricezione comandi senza allocazioni dinamiche sulla memoria SRAM.

---

## Hardware di Riferimento

- **Microcontrollore**: Arduino Mega 2560 R3.
- **Motori**:
  - Campane piccole / medie: NEMA 17 (200 passi/giro, riduzione 4:1 con pulegge GT2).
  - Campane grandi: NEMA 23 (200 passi/giro, riduzione 2:1 con pulegge GT2).
- **Driver Stepper**:
  - TB6600 (per NEMA 17, microstepping 1/8).
  - DM556T (per NEMA 23, microstepping 1/8).
- **Alimentazione**: 24V DC (uno o due alimentatori switching da 10A / 240W con GND comune a stella).
- Per la mappatura dettagliata di tutti i pin, consultare il file [`docs/CABLAGGIO.md`](file:///c:/Users/Nick/Documents/Arduino/Campanile%20Michi/Code/e-bells-26/docs/CABLAGGIO.md).

---

## Struttura del Repository

```
e-bells-26/
├── platformio.ini              # Ambienti di compilazione PlatformIO per Mega 2560 e Uno
├── pytest.ini                  # Configurazione test suite automatica (pytest e pytest-qt)
├── run_tests.bat               # Script Windows con doppio-clic per eseguire tutti i test
├── diagram.json                # Schema circuitale simulazione Wokwi
├── wokwi.toml                  # Configurazione simulatore Wokwi
├── gui_campanile.py            # Applicazione desktop PyQt6/PyQt5 (Quadro comandi & Simulatore)
├── main_window.py              # Finestra principale dell'applicazione
├── README.md                   # Panoramica generale, storia e guida rapida
│
├── dist/                       # Versione standalone compilata (.exe) pronta all'uso senza Python
├── tests/                      # Suite di test automatici Python (configurazione, codegen, smoke UI)
├── config/                     # Configurazioni e preferenze salvate (JSON)
├── docs/                       # Documentazione tecnica completa (Guida, Cablaggio, Upgrade Codice)
├── assets/                     # Risorse multimediali (suono battacchio, icone, DLL)
├── core/                       # Logica di business (audio, fisica, codegen, seriale, qt_compat)
├── ui/                         # Interfaccia grafica (widgets, dialogs, fogli di stile, formule LaTeX)
├── include/
│   └── campane.h               # Header C++ con struct ConfigCampana generato dinamicamente
├── lib/
│   ├── MotoreStepper/          # Modello pendolo + generatore passi Timer1 (20 kHz)
│   └── Pulsanti/               # Gestione pulsanti fisici con debounce e blink LED
├── src/
│   └── main.cpp                # Macchina a stati firmware, protocollo seriale e I/O
├── diagnostica/                # Tool di diagnostica motore per PlatformIO
├── test/                       # Unit test firmware C++
├── scripts/                    # Script di automazione (export-docx.ps1)
└── Registrazioni/              # Cartella registrazioni audio (.wav) e sequenze (.ebells)
```

---

## Avvio e Utilizzo

### 1. Utilizzo Rapido Standalone (Senza Installare Ulteriori Programmi)
Il programma può essere utilizzato immediatamente **senza dover installare Python, PlatformIO o altri software**:
- È sufficiente scaricare l'intera cartella **`dist/`** presente nel repository.
- Avviare direttamente l'eseguibile **`EBells26.exe`** situato all'interno della cartella `dist/` (oppure `dist/EBells26/EBells26.exe`).
- La cartella `dist/` include già in modo autonomo tutte le librerie grafiche e audio, i file di configurazione, la documentazione e lo strumento flasher (`avrdude`) per caricare il firmware su Arduino direttamente dall'interfaccia.

### 2. Esecuzione da Codice Sorgente Python
Se si preferisce eseguire o modificare direttamente il codice sorgente:
Requisiti: Python 3.10+ (o Python 3.8 per sistemi legacy) con le relative librerie:

```bash
# Installazione dipendenze principali
pip install PyQt6 pyserial pygame

# Esecuzione dell'applicazione
python gui_campanile.py

# Esecuzione della suite di test automatici
py -m pytest
```

### 3. Compilazione e Caricamento Firmware con PlatformIO
```bash
# Caricamento su Arduino Mega 2560 da riga di comando
pio run -e ebells26_mega -t upload

# Oppure direttamente dall'interfaccia grafica:
# Menu "Impostazioni" ➔ "Carica codice"
```
