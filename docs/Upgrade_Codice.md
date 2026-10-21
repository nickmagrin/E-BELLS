# Guida all'Architettura del Codice e Cronologia Upgrade (EBells26)

Questo documento costituisce la **guida tecnica di riferimento al codice** per il firmware Arduino e per l'applicazione desktop Python (PyQt6). Illustra l'architettura complessiva del sistema, il modello fisico, il protocollo di comunicazione ad alte prestazioni e tutte le funzionalità avanzate introdotte nel progetto.

---

## 1. Architettura Generale del Sistema

Il progetto EBells26 è articolato in due componenti principali perfettamente integrate e sincronizzate:

```
┌────────────────────────────────────────────────────────┐
│             APPLICAZIONE DESKTOP (PyQt6)               │
│  - Quadro Comandi & Telemetria Real-Time               │
│  - Simulazione Fisica Offline (50 Hz) con Audio        │
│  - Taratura Parametri & Gestione Dinamica Campane      │
│  - Caricamento Firmware & Visualizzatore Markdown/LaTeX │
└──────────────────────────▲─────────────────────────────┘
                           │ Protocollo Binario (115200 baud)
                           │ Frame 55 byte @ ~28.5 Hz, Checksum XOR
┌──────────────────────────▼─────────────────────────────┐
│          FIRMWARE EMBEDDED (Arduino Mega 2560)         │
│  - Modello Fisico Pendolo Non Lineare in loop()        │
│  - Generatore Passi DDA su Interrupt Timer1 (20 kHz)   │
│  - Anello Chiuso Feed-Forward + Correzione Posizione   │
│  - Buffer Circolare TX Espanso a 128 Byte              │
└────────────────────────────────────────────────────────┘
```

1. **Firmware C++ (PlatformIO / Arduino Mega 2560)**:
   - Risiede in `src/main.cpp`, `include/campane.h` e nelle librerie `lib/MotoreStepper` e `lib/Pulsanti`.
   - Esegue la macchina a stati per ciascuna campana, calcola la dinamica del pendolo ed emette impulsi di STEP ad alta precisione tramite interrupt hardware su Timer1.
2. **Interfaccia Grafica Desktop (`gui_campanile.py`)**:
   - Sviluppata in Python con **PyQt6**, **Pygame** e **PySerial**.
   - Fornisce il quadro di controllo visivo, il monitoraggio angolare, la simulazione fisica autonoma offline, la modifica dinamica dei parametri, la gestione delle campane e il flashing del firmware.
3. **File di Configurazione e Persistenza**:
   - `include/campane.h`: definizioni C++ statiche usate dal compilatore PlatformIO.
   - `parametri_campane.json`: salvataggio JSON dei parametri fisici, frequenze e rapporti di riduzione per tutte le campane configurate.
   - `colori_led.json`: personalizzazione dei colori dell'interfaccia per ciascuno stato operativo.
   - `CABLAGGIO.md`: documentazione automatica del cablaggio pin e del bilancio energetico a 24V.

---

## 2. Modello Fisico e Generazione Passi ad Alta Frequenza

### A. Dinamica del Pendolo Non Lineare
Il moto della campana non segue una semplice approssimazione armonica per piccoli angoli, ma modella fedelmente il pendolo reale a grandi oscillazioni (fino al regime "a bicchiere", $\theta \approx 180^\circ$).

La frequenza istantanea dell'oscillazione è calcolata tramite la media aritmetico-geometrica (AGM):
$$\frac{\omega}{\omega_0} = \text{AGM}\left(1, \cos\left(\frac{A}{2}\right)\right)$$
valida per qualsiasi ampiezza $A \in [0, \pi]$.

### B. Generatore di Passi ad Interrupt Timer1 (20 kHz)
Per evitare che il calcolo matematico o la comunicazione seriale introducano jitter o perdita di passi nei motori stepper:
- Il ciclo principale `loop()` calcola ad ogni iterazione la posizione angolare $\theta$ e la velocità teorica $\frac{d\theta}{dt} = A \omega \cos(\phi)$.
- Gli impulsi fisici di STEP sono generati all'interno dell'**ISR del Timer1 a 20 kHz** (`F_TICK_HZ` in `motore_stepper.h`).
- All'interno dell'ISR, un **accumulatore DDA (Digital Differential Analyzer)** determina ad ogni tick se emettere un fronte di salita/discesa sul pin STEP del driver.
- Un anello di correzione proporzionale sulla posizione (`KP_POSIZIONE`, costante di tempo ~33 ms) recupera istante per istante qualsiasi discrepanza fra passi richiesti e passi teorici.
- Un watchdog nell'ISR azzera la velocità del motore qualora il `loop()` non invii aggiornamenti per oltre 200 ms.

---

## 3. Protocollo Seriale Binario vs Stringhe ASCII

### A. Il Problema Originale con 6 Campane
Nelle prime versioni, la telemetria veniva inviata formattando una stringa di testo ASCII:
```text
DATA:0,1.234,1.234,1.850,3;1,1.234,1.234,1.850,3;...|SGANCIATO:0\r\n
```
Con 6 campane attive, questo approccio causava gravi colli di bottiglia:
1. **Saturazione del buffer TX (64 byte)**: il messaggio ASCII pesava 160–185 byte. Una volta riempito il buffer, `Serial.print()` entrava in un **busy-wait spinlock** per oltre $10\,\text{ms}$, congelando la CPU dell'ATmega2560 per il 30% del tempo totale.
2. **Costo delle conversioni float-to-string**: 18 conversioni software a 32 bit ogni 35 ms su una CPU a 8 bit a 16 MHz priva di FPU hardware.
3. **Jitter e instabilità**: il tempo di ciclo $dt$ del `loop()` scendeva a 30–50 Hz, destabilizzando il controllo proporzionale del motore.

### B. La Soluzione: Frame Binario a 55 Byte
Il protocollo è stato convertito a pacchetti binari a lunghezza fissa con verifica di integrità:

| Offset | Campo | Tipo | Descrizione |
|---|---|---|---|
| 0 | **SYNC1** | `uint8_t` | `0xAA` (Primo byte di sincronizzazione) |
| 1 | **SYNC2** | `uint8_t` | `0x55` (Secondo byte di sincronizzazione) |
| 2 | **MSG_TYPE** | `uint8_t` | `0x01` = DATA (telemetria), `0x02` = TOCCO, `0x03` = CONFIG |
| 3 | **LEN** | `uint8_t` | Lunghezza del payload (50 byte per 6 campane) |
| 4 .. 53 | **PAYLOAD** | `uint8_t[]` | Dati campane in milliradianti (`int16_t`) |
| 54 | **CHECKSUM** | `uint8_t` | Checksum XOR calcolato da `MSG_TYPE` a fine payload |

- **Milliradianti**: gli angoli $\theta$, $\theta_{\text{reale}}$ e $A$ sono moltiplicati per 1000 e trasmessi come interi a 16 bit con segno (`int16_t` little-endian). La risoluzione è di $1\,\text{mrad} \approx 0.057^\circ$, identica a 3 cifre decimali, con occupazione dimezzata e zero conversioni float.
- **Espansione Buffer TX**: con `-DSERIAL_TX_BUFFER_SIZE=128` in `platformio.ini`, il frame entra interamente nel buffer RAM con una singola `memcpy`, riducendo il tempo di impegno della CPU a meno di $10\,\mu\text{s}$.
- **Zero Allocazioni Heap**: ricezione ed elaborazione comandi avvengono tramite buffer statici in C puro, eliminando completamente l'uso della classe `String` di Arduino.

---

## 4. Gestione Dinamica delle Campane

La GUI consente la configurazione scalabile e in tempo reale dell'intero campanile, senza richiedere modifiche manuali al codice sorgente:

### A. Aggiunta Campana (`DialogAggiungiCampana`)
- Apre una finestra con la stessa interfaccia del pannello di controllo parametri.
- Calcola e assegna automaticamente la configurazione fisica base e la frequenza di default.
- Assegna automaticamente i pin hardware liberi su Arduino Mega 2560 (`step`, `dir`, `en`, pulsanti `p1..p4`).
- Registra i parametri in `parametri_campane.json` e rigenera `include/campane.h`.
- Aggiunge la nuova campana nel file `CABLAGGIO.md` prima delle note/servizi comuni e ricalcola il bilancio di potenza a pieno regime.
- Istanzia a caldo la campana nel quadro comandi e nel motore di simulazione fisica offline.

### B. Rimozione Campana (`attiva_modalita_rimozione`)
- Attivabile dal menu *Impostazioni ➔ Rimuovi campana*.
- Fa comparire un pulsante con una **"✕"** in alto a destra nel riquadro di ciascuna campana.
- Cliccando sulla "✕", il riquadro si evidenzia con bordo rosso e sfondo di allerta.
- Un contatore laterale mostra quante campane sono selezionate.
- Alla pressione di *"Salva modifiche"*, previa conferma di sicurezza dell'utente:
  1. Rimuove le campane da `CAMPANE_CONFIG` e da `parametri_campane.json`.
  2. Rigenera `include/campane.h`.
  3. Elimina le voci relative e le tabelle di pin da `CABLAGGIO.md`.
  4. Ricalcola il bilancio energetico e aggiorna l'interfaccia grafica principale.

### C. Riordino e Scambio Campane (`DialogRiordinaCampane`)
- Attivabile dal menu *Impostazioni ➔ Riordina campane*.
- Permette di modificare liberamente la sequenza delle campane tramite:
  - **Drag & drop** visivo degli elementi della lista.
  - Pulsanti direzionali **▲ Sposta Su** e **▼ Sposta Giù**.
  - Strumento rapido **"⇄ Scambia Posizioni"**: permette di selezionare *Campana A* e *Campana B* da due menu a tendina e invertirle all'istante.
  - Pulsanti di ordinamento automatico per frequenza (crescente / decrescente).
- **Ridenominazione Progressiva Automatica al Salvataggio**:
  - Quando si preme **"💾 Salva impostazioni"**, l'ordine scelto viene applicato e le campane vengono **rinominate sequenzialmente da sinistra a destra**: la prima posizione diventa `Campana 1`, la seconda `Campana 2`, la terza `Campana 3`, ecc.
  - I parametri fisici, i rapporti di riduzione e la frequenza in Hz rimangono associati alla campana collocata in quella posizione.
  - L'interfaccia principale si riaggiorna istantaneamente mostrando i titoli puliti `CAMPANA 1`, `CAMPANA 2` con sotto il badge azzurro indicante la frequenza corretta.
  - Vengono aggiornati `parametri_campane.json`, `include/campane.h` e la simulazione offline.

---

## 5. File di Configurazione e Bilancio di Potenza Automatico

### A. Rigenerazione di `include/campane.h`
La funzione `aggiorna_file_campane_h(tutti_params)` riscrive l'array di configurazione C++:
```cpp
struct ConfigCampana {
    float         passiGiroMotore;
    float         rapportoRiduzione;
    float         omega0;
    float         aIniziale;
    float         aMax;
    float         aMin;
    float         aMaxDistesa;
    float         aMinBicchiere;
    float         angoloSpinta;
    float         incrementoA;
    float         kSmorzamentoNaturale;
    float         kSmorzamentoForzato;
    unsigned long intervalloMinStepUs;
    float         aTocco;
    unsigned int  freqToccoHz;
};
```
Questo garantisce che ogni modifica apportata nella GUI sia immediatamente compilabile e pronta per il flashing sulla scheda.

### B. Analisi Dinamica Assorbimento e Gestione 2 Alimentatori (`CABLAGGIO.md`)
La funzione `aggiorna_analisi_potenza_cablaggio(tutti_params)` analizza ad ogni aggiunta, rimozione o riordino l'assorbimento complessivo a 24V:
- **NEMA 17** (riduzione 4:1 con TB6600): ~1.2 A di picco, ~18 W assorbiti a pieno regime.
- **NEMA 23** (riduzione 2:1 con DM556T): ~3.0 A di picco, ~45 W assorbiti a pieno regime.
- **Elettronica di controllo & logica**: ~5 W fissi.

Se la potenza nominale richiesta supera **240 W** (il limite di un singolo alimentatore 24V 10A):
1. Inserisce in `CABLAGGIO.md` lo **"Schema di Cablaggio con 2 Alimentatori 24V 10A (GND Comune a Stella)"**, specificando la separazione dei rami positivi +24V e la connessione del solo riferimento GND in comune.
2. Mostra un **pop-up warning di sicurezza** all'utente nella GUI, raccomandando l'installazione del secondo alimentatore prima del collaudo hardware.

---

## 6. Funzionalità Avanzate dell'Interfaccia Grafica (PyQt6)

### A. Badge della Frequenza delle Campane
Sotto al titolo di ciascuna campana nel quadro principale e nel pannello di controllo parametri è presente un badge grafico dedicato:
- Visualizza la frequenza di risonanza / tono del battacchio in Hertz (es. `880 Hz`, `440 Hz`, `523 Hz`).
- Stile grafico moderno ad alto contrasto con sfondo azzurro tenue (`#eff6ff`), bordo blu chiaro (`#bfdbfe`) e testo in grassetto.
- Si aggiorna automaticamente in tempo reale alla variazione del valore nel pannello parametri o al riordino delle campane.

### B. Personalizzazione Colori LED (`DialogColoriLed`)
Accessibile dal pulsante *"Colori Led"* del pannello di controllo:
- Permette di modificare interattivamente tramite `QColorDialog` i colori associati a ciascuno stato:
  - **Salita**: default giallo `#eab308`
  - **Distesa**: default blu `#3b82f6`
  - **Concerto**: default verde `#22c55e`
  - **Calata**: default rosso `#ef4444`
- Mostra un'anteprima visiva in tempo reale dei pulsanti e dei LED.
- Salva la configurazione su `colori_led.json` (e in `dist/` per l'eseguibile compilato).

### C. Caricamento Firmware Integrato e Autonomo (`UploadThread`)
Accessibile dal menu *Impostazioni ➔ Carica codice*:
- **Doppia Modalità di Caricamento**:
  - **Modalità Sviluppo (PlatformIO)**: Se `pio.exe` è presente nel sistema, compila direttamente dal codice sorgente (`pio run -e ebells26_mega -t upload`) e carica il firmware aggiornato.
  - **Modalità Autonoma Standalone (`avrdude`)**: Se `pio.exe` non è presente o si esegue l'applicazione compilata (.exe) su un computer client (es. **Windows 7**), l'applicazione utilizza automaticamente e in modo trasparente l'eseguibile flasher standalone `tools/avrdude/avrdude.exe` e il firmware precompilato `firmware/ebells26_mega.hex`. Non richiede alcuna installazione di Python o PlatformIO da parte dell'utente.
- Rileva automaticamente la porta seriale COM connessa tramite `serial.tools.list_ports`.
- Chiude in sicurezza la connessione seriale attiva durante il flashing per liberare la porta COM e si riconnette automaticamente a operazione terminata.
- Mostra una finestra di dialogo con barra di avanzamento e terminale di output in tempo reale.
- Dispone di un pulsante *"Annulla"* per terminare in sicurezza il processo in caso di necessità.

### D. Visualizzatore Markdown con Parser Formule LaTeX
Accessibile dal menu *Info* (*Introduzione*, *Cablaggio*, *Codice*, oppure *Altro...* per aprire qualsiasi file `.md` o `.txt` esterno):
- Motore di parsing matematico nativo integrato in Python:
  - Riconosce formule matematiche LaTeX in linea (`$...$`) e a blocco (`$$...$$`).
  - Interpreta apici, pedici, frazioni `\frac{A}{B}`, radici `\sqrt{}`, sommatorie `\sum`, prodotti `\prod`, integrali `\int`.
  - Interpreta simboli greci ($\omega, \theta, \phi, \pi$), operatori di moltiplicazione (`\times`), approssimazione (`\approx`), testo formattato (`\text{Volt}`, `\mu\text{s}`) e grassetti matematici (`\mathbf{...}`).
- Pulsante di toggle rapido **"📐 Formule: Attive / Disattive"** per alternare la vista grafica ricca al codice sorgente grezzo.

### E. Compilazione ed Estrazione Eseguibile Standalone (`BuildExeThread`)
Accessibile dal menu *Impostazioni ➔ Estrai .exe*:
- Automatizza l'esecuzione di **PyInstaller** direttamente dall'applicazione.
- Compila preventivamente il firmware Arduino MEGA aggiornato (`firmware/ebells26_mega.hex`) e lo include nel bundle.
- Include automaticamente tutti gli asset necessari: file audio `.mp3`, flasher autonomo `tools/avrdude/`, firmware precompilato `firmware/`, documenti `.md` (inclusa `Guida.md`, `README.md`, `CABLAGGIO.md`, `Upgrade_Codice.md`), file `.json` di configurazione e icone (.ico).
- Rileva automaticamente icone personalizzate (`app_icon.ico`) iniettandole nelle risorse PE dell'eseguibile e nella barra delle applicazioni.
- Seleziona in automatico l'interprete Python 3.8 se presente sul sistema per garantire la massima retrocompatibilità sia con Windows 7 SP1 sia con Windows 10/11.
- Genera il pacchetto distribuibile standalone nella cartella `dist/` con relative `ISTRUZIONI.txt`.

### F. Simulatore Fisico Offline a 50 Hz
- Quando la porta seriale hardware non è connessa, la GUI attiva automaticamente il motore di simulazione fisica interna (`CampanaSimulata`).
- Simula l'equazione del pendolo a passi temporali di 20 ms con calcolo dell'attrito naturale e forzato.
- Integra il feedback acustico del tocco del battacchio mediante **Pygame Mixer**, consentendo l'ascolto realistico dei rintocchi anche in assenza di hardware fisico.

### G. Architettura Dual-Stack PyQt6 / PyQt5 (`core/qt_compat.py`)
Per garantire la compatibilità sia con i moderni sistemi operativi (**Windows 10 / 11** con Python 3.10–3.13) sia con i sistemi operativi legacy (**Windows 7 SP1 / 8 / 8.1** con Python 3.8 nativo):
- Il modulo centrale `core/qt_compat.py` rileva dinamicamente quale versione di Qt è presente nell'ambiente di esecuzione.
- Fornisce un layer proxy di aliasing bidirezionale in `sys.modules`: il codice può importare indifferentemente `PyQt6` o `PyQt5`.
- Gestisce in modo trasparente lo scoping delle enumerazioni (`Qt.AlignmentFlag.AlignCenter` $\leftrightarrow$ `Qt.AlignCenter`), la posizione di `QAction`/`QActionGroup` (tra `QtGui` e `QtWidgets`), il metodo `.exec()` e la lettura delle coordinate negli eventi mouse (`event.position()`).
- Consente di compilare un unico repository di codice sorgente per qualsiasi piattaforma di destinazione.
