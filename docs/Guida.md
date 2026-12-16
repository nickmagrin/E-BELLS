# EBells26 - Guida Pratica all'Uso del Programma

Questa guida spiega in modo chiaro e immediato il funzionamento pratico di tutti i componenti di **EBells26**: ogni pulsante, finestra, menu, cursore e opzione di configurazione, senza formule teoriche o trattazioni matematiche.

---

## 1. Mappa Visiva della Schermata Principale

Ecco come è organizzata la finestra di comando principale del programma:

```
+---------------------------------------------------------------------------------------------------------------------+
|  [⚙ Impostazioni v]  [📁 File v]  [ℹ Info v]  |  [🔴 Registra] [⏸ Pausa] [■ Stop] [▶ Play] [💾 Salva v] [❓ Guida] |
+---------------------------------------------------------------------------------------------------------------------+
|  +---------------------------+  +---------------------------+  +---------------------------+  ...        |
|  |       CAMPANA 1 (Fa3)     |  |       CAMPANA 2 (Sol3)    |  |       CAMPANA 3 (La3)     |             |
|  |  [ Disegno Oscillazione ] |  |  [ Disegno Oscillazione ] |  |  [ Disegno Oscillazione ] |             |
|  |  Angolo: 0.0° | 659.0 Hz  |  |  Angolo: 0.0° | 784.0 Hz  |  |  Angolo: 0.0° | 880.0 Hz  |             |
|  |  -----------------------  |  |  -----------------------  |  |  -----------------------  |             |
|  |  [ P1 - DISTESA  ]        |  |  [ P1 - DISTESA  ]        |  |  [ P1 - DISTESA  ]        |             |
|  |  [ P2 - SALITA   ]        |  |  [ P2 - SALITA   ]        |  |  [ P2 - SALITA   ]        |             |
|  |  [ P3 - CONCERTO ]        |  |  [ P3 - CONCERTO ]        |  |  [ P3 - CONCERTO ]        |             |
|  |  [ P4 - CALATA   ]        |  |  [ P4 - CALATA   ]        |  |  [ P4 - CALATA   ]        |             |
|  |  [ TOCCO MANUALE ]        |  |  [ TOCCO MANUALE ]        |  |  [ TOCCO MANUALE ]        |             |
|  |  Stato: RIPOSO            |  |  Stato: RIPOSO            |  |  Stato: RIPOSO            |             |
|  +---------------------------+  +---------------------------+  +---------------------------+             |
|                                                                                                          |
|  [ 🔴 Sgancio / Riaggancio Globale ]  (O) LED Stato Sgancio                                              |
+----------------------------------------------------------------------------------------------------------+
|  Zoom: [-] ========O==== [+]  100%               |  Stato: Connesso su COM3 (50 Hz) / Modalità Offline  |
+----------------------------------------------------------------------------------------------------------+
```

---

## 2. Barra Superiore: Menu e Controlli

La barra in alto contiene i menu principali di sistema e l'intero banco di comando per registrare, ascoltare e salvare le suonate.

```mermaid
graph LR
    A[Barra Superiore] --> B[⚙ Impostazioni]
    A --> C[📁 File]
    A --> D[Info]
    A --> E[Registrazione Audio & Sequenze]
    E --> F[🔴 Registra]
    E --> G[⏸ Pausa / ▶ Riprendi]
    E --> H[■ Stop]
    E --> I[▶ Play]
    E --> L[🎵 Muto]
    E --> J[💾 Salva]
    A --> K[❓ Guida]
```

### ⚙ Menu "Impostazioni"
Fornisce l'accesso a tutte le configurazioni tecniche ed elettroniche:
* **Pannello di controllo parametri**: apre la finestra con i cursori per regolare le proprietà fisiche e i tempi del motore di ciascuna campana (vedi Capitolo 5).
* **Gestione campane**: permette di aggiungere una nuova campana o rimuovere quelle esistenti.
* **Riordina campane**: apre la finestra per cambiare la posizione delle campane con le frecce Su/Giù e rinominarle in ordine.
* **Configurazione cablaggio**: consente di associare i pin della scheda elettronica (relè, sensori di finecorsa/zero magnetico, ecc.).
* **Personalizza colori LED**: cambia le tinte usate per indicare gli stati (spinta, concerto, allarme).
* **Carica firmware su scheda**: compila e trasferisce automaticamente il programma di controllo nella scheda Arduino/ESP32.

---

### 📁 Menu "File"
* **Apri**: sottomenu a tendina con le opzioni:
  * **Audio**: apre direttamente la cartella `Registrazioni` con filtro preimpostato per file audio (`.mp3`, `.wav`, `.mp4`, `.ogg`, `.flac`, `.m4a`, `.aac`) e avvia il Player dedicato.
  * **Sonata**: apre esclusivamente file di sequenza per il movimento fisico delle campane (`.ebells`) e avvia il Player di esecuzione.
  * **Parametri**: permette di aprire qualsiasi file di configurazione `.json` (`colori_led`, `parametri_campane.json` o `tema_config.json`). Il programma riconosce automaticamente la tipologia dal contenuto del file e la applica in **modalità provvisoria** in memoria. Nel quadro di comando, sotto al pulsante *Sgancio / Riaggancio*, compare l'avviso `⚠️ Warning: Attenzione, configurazione provvisoria` e il pulsante `Salva come predefinita` per sovrascrivere definitivamente i file originali, rigenerare il firmware C++ (`include/campane.h`) e aggiornare la documentazione tecnica (`CABLAGGIO.md`).
* **Esporta**: sottomenu a tendina per salvare una copia delle configurazioni correnti in qualsiasi cartella scelta dall'utente:
  * **Luci Led**: esporta i colori correnti dei LED e dei pulsanti in un file `.json` (`colori_led.json`).
  * **Campane**: esporta i parametri correnti delle campane in un file `.json` (`parametri_campane.json`).
  * **Tema**: esporta la preferenza del tema grafico in un file `.json` (`tema_config.json`).
  * **Configurazione completa**: seleziona una cartella di destinazione e crea una copia simultanea di tutti e tre i file `.json`.

---

### Menu "Info"
* **Manuale / Documentazione**: apre il visualizzatore integrato con la spiegazione del progetto, provvisto di casella di ricerca parole, contatore e regolazione zoom.
* **Codice**: apre le note tecniche sul firmware.
* **Cablaggio**: mostra la tabella dei collegamenti elettrici tra Arduino, relè e sensori.
* **Altro...**: permette di aprire e leggere qualsiasi altro file Markdown (`.md`) presente nel computer.

---

### 🔴 Pulsante "Registra"
* **Cosa fa**: avvia contemporaneamente:
  1. La cattura sonora di ogni rintocco di campana.
  2. La registrazione della sequenza temporale di tutti i comandi di moto inviati (P1, P2, P3, P4, Sgancio).
* **Protezione anticancellazione**: se hai già una registrazione pronta e premi nuovamente *Registra* senza averla salvata, compare una finestra di avviso:
  * Pulsante **"Registra"**: conferma che vuoi cancellare la registrazione precedente e iniziarne una nuova da capo.
  * Pulsante **"Annulla"**: chiude l'avviso e mantiene al sicuro la tua registrazione attuale.

---

### ⏸ Pulsante "Pausa / Riprendi"
* **Durante la registrazione**: premendo questo pulsante, la registrazione viene congelata all'istante:
  * L'etichetta cambia in **▶ Riprendi** e il pulsante si colora in ambra.
  * Il tempo registrato non avanza: se fai muovere le campane durante la pausa, questi movimenti non creeranno "buchi di silenzio vuoto" nella traccia finale.
* **Premendo di nuovo (Riprendi)**: la registrazione riprende a registrare esattamente dall'ultimo secondo utile.

---

### ■ Pulsante "Stop"
* Arresta immediatamente la registrazione in corso oppure ferma la riproduzione del brano se era in ascolto.
* Calcola la durata netta della registrazione e rende subito attivi i pulsanti **Play** e **Salva**.

---

### ▶ Pulsante "Play"
* Riproduce fedelmente la registrazione appena effettuata attraverso gli altoparlanti del computer, rispettando gli esatti intervalli temporali dei rintocchi.

---

### 🎵 Pulsante "Muto / Audio" (Nota musicale)
* **Cosa fa**: attiva o disattiva l'uscita sonora durante l'esecuzione del programma:
  * Quando l'audio è **attivo** (simbolo `🎵`), ogni tocco e rintocco viene riprodotto normalmente attraverso gli altoparlanti.
  * Quando viene premuto (simbolo `🎵 ✕`), l'audio viene silenziato (*Muto*).
  * Premendolo nuovamente, il suono torna immediatamente a sentirsi.
* **Funzionalità invariate**: anche quando il suono è silenziato, **tutte le altre funzionalità continuano a operare normalmente**: la simulazione fisica del moto delle campane, la ricezione dei segnali seriali da Arduino e la registrazione dei dati/rintocchi proseguono regolarmente.

---

### 💾 Pulsante "Salva" (con menu a tendina)
Quando è presente una registrazione, questo pulsante si illumina e apre un menu per scegliere cosa e come salvare:

```
[💾 Salva v]
  ├── 🎵 Solo audio
  │     ├── 📁 Scegli formato al salvataggio (MP3, MP4, WAV...)...
  │     ├── 🎵 Salva come MP3 (.mp3)
  │     ├── 🎬 Salva come MP4 (.mp4)
  │     ├── 🎼 Salva come WAV (.wav)
  │     ├── 🎶 Salva come OGG (.ogg)
  │     └── 💿 Salva come FLAC (.flac)
  ├── 📜 Solo sequenza (.ebells)
  └── 📦 Entrambi (Sequenza + Audio)
```

1. **Solo audio**:
   * **MP3 (`.mp3`)**: ideale da ascoltare su computer, inviare per e-mail o condividere su smartphone (molto compatto).
   * **MP4 (`.mp4`)**: genera un file multimediale con traccia audio ad alta qualità e schermata compatibile, leggibile da qualsiasi televisore, smartphone o lettore video.
   * **WAV (`.wav`)**: formato non compresso ad altissima fedeltà sonora con posizionamento stereo dei rintocchi.
   * **OGG (`.ogg`) / FLAC (`.flac`)**: formati aperti e compressi senza perdita di qualità.
2. **Solo sequenza (`.ebells`)**:
   * Salva un file leggero contenente l'elenco cronologico di tutti i segnali e comandi impartiti per muovere le campane. Questo file può essere riaperto in qualsiasi momento per far ripetere al campanile fisico la stessa identica esecuzione.
3. **Entrambi**:
   * Salva nella stessa cartella sia il file sequenza `.ebells` per i motori sia la traccia audio nel formato prescelto (MP3, WAV o MP4).

---

### ❓ Pulsante "Guida" e Visualizzatore Documenti (.md)
* **Cosa fa**: apre immediatamente questa guida (o qualsiasi documento Markdown da `Info`) in una comoda finestra pop-up all'interno del programma.
* **Funzionalità della finestra**:
  * **Casella di ricerca**: permette di digitare qualsiasi termine per evidenziare e scorrere tutte le occorrenze nel testo con i pulsanti `▲ Prec` e `▼ Succ`.
  * **Pulsante Formule**: abilita/disabilita l'interpretazione matematica LaTeX.
  * **Regolazione Zoom**: pulsanti `[-]` e `[+]` per ingrandire o rimpicciolire i caratteri per una lettura ottimale.

* **Integrazione rapida con la schermata principale (Docking & Snap)**:
  Se afferri la barra superiore del documento con il mouse e la trascini vicino alla barra superiore della finestra principale del programma, comparirà un pop-up interattivo con 3 opzioni:
  1. **◫ Metti a fianco**: divide la schermata principale a metà; lascia a sinistra l'intera console del campanile (campane, oscillazioni, pulsanti di moto e controllo globale) e posiziona a destra il documento con il proprio visualizzatore e barra di ricerca.
  2. **📑 Metti in un'altra scheda**: inserisce il documento in una nuova linguetta a schede (`[ 🔔 Campanile ] [ 📄 Guida.md ✕ ]`) all'interno della schermata principale, permettendo di passare comodamente da una visuale all'altra.
  3. **✕ Annulla**: interrompe l'operazione lasciando il documento come finestra separata indipendente.

* **Sgancio o Chiusura Rapida**:
  Sia nella visualizzazione a fianco sia nella visualizzazione a scheda, è sempre presente il pulsante **`🗗 Sgancia`** per riportare il documento a finestra fluttuante e il pulsante **`✕`** per chiuderlo.

---

## 3. Schede Individuali delle Campane e Comandi di Moto

Al centro dello schermo ogni campana dispone di un proprio pannello di controllo dedicato:

```
+------------------------------------------+
|  CAMPANA 1 - "Campanone" (Fa3 - 659 Hz)  |
|                                          |
|                 / \                      |
|                /   \     <- Grafica con  |
|               /  O  \       angolo in    |
|              (_______)      tempo reale  |
|                  |                       |
|                                          |
|  Angolo: 42.5° | Ampiezza max: 60.0°     |
|  --------------------------------------  |
|  [ P1 - DISTESA  ]  -> Oscillazione lib. |
|  [ P2 - SALITA   ]  -> Porta in cima     |
|  [ P3 - CONCERTO ]  -> Suona a bicchiere |
|  [ P4 - CALATA   ]  -> Abbassa a riposo  |
|  [ TOCCO MANUALE ]  -> Singolo rintocco  |
|                                          |
|  Stato attuale: SPINTA (Motore Attivo)   |
+------------------------------------------+
```

### Cosa fanno i pulsanti di ciascuna campana:
* **P1 - DISTESA**:
  * Avvia l'oscillazione tradizionale a distesa continua. Il motore fornisce spinte sincronizzate a ogni passaggio per mantenere la campana in movimento armonico all'ampiezza prefissata.
* **P2 - SALITA**:
  * Comanda l'aumento progressivo dell'ampiezza fino a portare la campana con la bocca rivolta verso l'alto (posizione a bicchiere o a concerto).
* **P3 - CONCERTO**:
  * Mantiene la campana in oscillazione controllata nella parte alta, consentendo l'esecuzione di rintocchi sincronizzati in accordo con le altre campane.
* **P4 - CALATA**:
  * Esegue la discesa graduale e frenata della campana dal concerto fino al completo ritorno nella posizione di riposo verticale.
* **TOCCO MANUALE**:
  * Comanda un singolo colpo di battacchio/martello elettromagnetico sulla campana, utile per segnare le ore o verificare l'acustica.

---

### Pulsante e LED "Sgancio / Riaggancio Globale"
* **Pulsante rosso "Sgancio"**: è il pulsante di sicurezza e arresto generale.
  * Quando viene premuto, **disconnette immediatamente tutti i motori** di tutte le campane contemporaneamente.
  * Le campane che stavano oscillando continuano la corsa per sola inerzia fino a fermarsi naturalmente per attrito, oppure vengono arrestate in sicurezza.
* **LED rosso**:
  * **Spento / Grigio**: campane regolarmente agganciate e pronte a ricevere comandi.
  * **Acceso / Rosso brillante**: sgancio attivo (nessun comando motore viene inviato finché non si preme nuovamente il pulsante).

---

## 4. Finestra Player di Riproduzione e Sequenze

Quando apri un file dal menu **📁 File → Apri**, compare la finestra del Player dedicata:

```
+-----------------------------------------------------------------------------------+
| EBells26 - Player: sequenza_domenica.ebells                                       |
+-----------------------------------------------------------------------------------+
|  📜 File Sequenza Comandi EBells26                                                |
|  File: sequenza_domenica.ebells                                                   |
|  Durata totale: 45.20 s (00:45.2)  |  Comandi: 18  |  Rintocchi: 32               |
|  Percorso: C:/Campanile/Registrazioni/sequenza_domenica.ebells                    |
+-----------------------------------------------------------------------------------+
|  Tempo (s)  |  Campana    |  Tipo          |  Azione / Segnale                    |
|  0.000 s    |  Campana 1  |  Comando Moto  |  P1 - DISTESA                        |
|  2.410 s    |  Campana 2  |  Comando Moto  |  P1 - DISTESA                        |
|  4.850 s    |  Campana 1  |  Rintocco      |  Tocco Acustico                      |
|  ...        |  ...        |  ...           |  ...                                 |
+-----------------------------------------------------------------------------------+
|  00:14.2                                                                 00:45.2  |
|  [==========================----------------------------------------------------] |
|                                                                                   |
|  [ ▶ Esegui Sequenza ]  [ ■ Stop ]  [ ⏯ Riprendi ]  [ ⏩ 2x ]          [ Chiudi ] |
+-----------------------------------------------------------------------------------+
```

### Comandi del Player:
* **▶ Play / Esegui Sequenza**:
  * Fa partire la riproduzione sonora (se è un file audio) o avvia i motori delle campane sul campanile (se è un file `.ebells`).
* **■ Stop**:
  * Blocca la riproduzione o l'esecuzione, arrestando e sganciando le campane per sicurezza.
  * Il tempo e la barra di avanzamento restano congelati al punto esatto in cui hai fermato.
* **⏯ Riprendi**:
  * Si attiva non appena premi *Stop*. Permette di riprendere l'esecuzione **esattamente dallo stesso millisecondo**, senza dover ricominciare la suonata da capo.
* **⏩ 2x (Velocità Doppia)**:
  * Pulsante ad attivazione/disattivazione rapida (si illumina in ambra quando attivo).
  * Quando è inserito, il suono o la sequenza dei comandi alle campane viene riprodotto al **doppio della velocità**, dimezzando i tempi di attesa tra un comando e l'altro.
* **Chiudi**:
  * Chiude la finestra del player, fermando in totale sicurezza qualsiasi suono o movimento ancora attivo.

---

## 5. Pannello di Controllo: Parametri da Cambiare

Aperto dal menu `⚙ Impostazioni → Pannello di controllo parametri` (o premendo il pulsante dedicato), consente di calibrare con precisione il comportamento fisico e dinamico di ogni singola campana:

```
+-----------------------------------------------------------------------------------+
|               EBells26 - PANNELLO DI CONTROLLO CARATTERISTICHE                     |
+-----------------------------------------------------------------------------------+
|  [ Campana 1 ]          [ Campana 2 ]          [ Campana 3 ]  ...                 |
|   880 Hz                440 Hz                 523 Hz                             |
|    (Grafico)             (Grafico)              (Grafico)                         |
|                                                                                   |
|  Rintocchi salita: [ 10 ]                     Rintocchi salita: [ 10 ]            |
|  Angolo distesa:   [ 70.0° ]                  Angolo distesa:   [ 150.0°]         |
|  Rintocchi calata: [ 64 ]   <-- Fino a 999    Rintocchi calata: [ 21 ]            |
|  Angolo bicchiere: [ 165.0°]                  Angolo bicchiere: [ 170.0°]         |
|  Periodo T:        [ 1.40 s]                  Periodo T:        [ 2.00 s]         |
|  Riduzione:        [ 4:1 v ]                  Riduzione:        [ 2:1 v ]         |
|  Freq. tocco:      [ 880 Hz]                  Freq. tocco:      [ 440 Hz]         |
|                                                                                   |
|  [ 🎨 Colori Led ]      [ ↺ Ripristina Default ]      [ 💾 Salva ed Applica ]     |
+-----------------------------------------------------------------------------------+
```

### Significato pratico dei parametri:
1. **Rintocchi salita** (1 – 100):
   * Numero di oscillazioni per raggiungere la posizione verticale a bicchiere partendo dal riposo.
2. **Angolo distesa** (10.0° – 180.0°):
   * Ampiezza massima di oscillazione a regime durante la classica suonata a distesa (P1).
3. **Rintocchi calata** (1 – 999 con controllo di risoluzione motore):
   * Numero di oscillazioni/rintocchi per frenare dolcemente la campana dal punto a bicchiere fino al completo riposo (P4).
4. **Angolo bicchiere** (90.0° – 180.0°):
   * Angolo al punto morto superiore in cui la campana si aggancia verticalmente a bocca in su (a bicchiere per concerto o discesa).
5. **Periodo T** (0.40 s – 5.00 s):
   * Periodo naturale proprio del pendolo per piccole oscillazioni. Campane più grandi hanno periodi più lunghi.
6. **Riduzione meccanica** (4:1, 2:1, 1:1):
   * Rapporto di trasmissione delle pulegge GT2 (es. 4:1 con motori NEMA 17 per campane medio-piccole, 2:1 con motori NEMA 23 per campane grandi).
7. **Freq. tocco** (100 Hz – 3000 Hz):
   * Frequenza audio della nota generata al tocco del battacchio (buzzer/sintesi audio).
8. **Pulsanti di comando**:
   * **💾 Salva ed Applica**: memorizza le impostazioni in `config/parametri_campane.json`, aggiorna la simulazione in tempo reale e riscrive il file firmware C++ `include/campane.h`.
   * **🎨 Colori Led**: apre il selettore cromatico visivo per personalizzare i LED di stato.
   * **↺ Ripristina Default**: ricarica i parametri di fabbrica consigliati.

---

### ⚙️ Rintocchi di Calata e Limite Fisico della Risoluzione del Motore

Nel pannello di controllo è possibile impostare fino a **999 rintocchi di calata**, permettendo discese prolungate ed estremamente dolci. Tuttavia, il moto reale è vincolato dalla **risoluzione angolare meccanica del motore passo-passo**:

#### 1. Come viene calcolata la risoluzione del motore
I motori passo-passo impiegati (NEMA 17 e NEMA 23) compiono $200$ passi per ogni giro completo di $360^\circ$, con un passo meccanico elementare di:
$$\theta_{\text{passo}} = \frac{360^\circ}{200} = 1.8^\circ$$

Poiché il motore è collegato alla campana tramite una riduzione meccanica a cinghia con rapporto $R$, la risoluzione angolare effettiva sull'asse della campana risulta:
$$\Delta \theta_{\text{motore}} = \frac{360^\circ}{200 \times R} = \frac{1.8^\circ}{R}$$

* **Riduzione 4:1** (NEMA 17, campane piccole): $\Delta \theta_{\text{motore}} = \frac{1.8^\circ}{4} = \mathbf{0.45^\circ}$ per passo.
* **Riduzione 2:1** (NEMA 23, campane grandi): $\Delta \theta_{\text{motore}} = \frac{1.8^\circ}{2} = \mathbf{0.90^\circ}$ per passo.
* **Riduzione 1:1** (Presa diretta): $\Delta \theta_{\text{motore}} = \frac{1.8^\circ}{1} = \mathbf{1.80^\circ}$ per passo.

#### 2. Differenza di angolo tra un rintocco e l'altro
Durante la fase di calata, la campana scende dall'inclinazione a bicchiere $\theta_{\text{bicchiere}}$ (tipicamente $165^\circ$) fino alla quiete verticale ($0^\circ$). Distribuendo la discesa su $N$ rintocchi, la variazione angolare media di ampiezza tra un rintocco e il successivo è:
$$\Delta \theta = \frac{\theta_{\text{bicchiere}}}{N}$$

#### 3. Controllo automatico e Pop-up Warning
Se l'utente imposta un numero di rintocchi $N$ così elevato da rendere la differenza di angolo tra due rintocchi successivi più piccola della minima risoluzione che il motore può attuare:
$$\Delta \theta < \Delta \theta_{\text{motore}} \iff N > \frac{\theta_{\text{bicchiere}}}{\Delta \theta_{\text{motore}}}$$

il motore non avrebbe la granularità meccanica necessaria per eseguire una variazione d'ampiezza così fine ad ogni oscillazione. In questo caso il software interviene tempestivamente:
1. Mostra all'utente una finestra di **Pop-up Warning** intitolata *"Limite Risoluzione Motore - Calata"*, che spiega in dettaglio i valori fisici in gioco (l'angolo a bicchiere, il rapporto di riduzione, la risoluzione del motore in gradi e la differenza d'angolo richiesta).
2. **Limita automaticamente il valore di rintocchi di calata** al limite massimo consentito dalla risoluzione del motore:
$$N_{\max} = \left\lfloor \frac{\theta_{\text{bicchiere}}}{\Delta \theta_{\text{motore}}} \right\rfloor = \left\lfloor \frac{\theta_{\text{bicchiere}} \times 200 \times R}{360^\circ} \right\rfloor$$

#### Esempi pratici (con $\theta_{\text{bicchiere}} = 165.0^\circ$):
* **Con riduzione 4:1**: risoluzione $0.45^\circ \to$ limite massimo consentito = $\lfloor 165.0 / 0.45 \rfloor = \mathbf{366}$ rintocchi.
* **Con riduzione 2:1**: risoluzione $0.90^\circ \to$ limite massimo consentito = $\lfloor 165.0 / 0.90 \rfloor = \mathbf{183}$ rintocchi.
* **Con riduzione 1:1**: risoluzione $1.80^\circ \to$ limite massimo consentito = $\lfloor 165.0 / 1.80 \rfloor = \mathbf{91}$ rintocchi.

Se l'utente prova ad inserire ad esempio `500` o `999` rintocchi, il pop-up avviserà che la differenza d'angolo tra i rintocchi risulterebbe inferiore alla risoluzione del motore e riporterà automaticamente il campo al valore limite massimo (es. 366 su 4:1 o 183 su 2:1).

---

## 6. Altre Finestre di Configurazione

### 🔀 Riordina Campane
* Permette di spostare l'ordine delle campane verso l'alto o verso il basso.
* Le campane vengono rinominate in sequenza automatica (Campana 1, Campana 2, ecc.) preservando tutte le frequenze audio e le impostazioni associate.

### 🔌 Configurazione Cablaggio
* Mostra la tabella dei pin digitali di Arduino usati per comandare i relè di marcia e leggere i sensori magnetici di battuta/zero.
* Puoi modificare i numeri di pin per adattarli esattamente alla morsettiera del tuo quadro elettrico.

### 💡 Personalizza Colori LED
* Permette di scegliere il colore con cui l'interfaccia evidenzia gli stati operativi:
  * **Spinta attiva**: di default verde brillante.
  * **Sosta / Concerto**: di default giallo / ambra.
  * **Sgancio / Allarme**: di default rosso vivo.

### 🚀 Caricamento Firmware
* Quando colleghi una nuova scheda Arduino via USB, questa finestra rileva il modello (Arduino Uno, Due, Mega, ESP32) e programma il microcontrollore con un solo clic tramite PlatformIO, visualizzando i messaggi di avanzamento passo-passo.

---

## 7. Barra Inferiore: Zoom e Stato

Alla base della schermata principale si trovano due strumenti fondamentali:

1. **Cursore di Zoom (`[-] ======O====== [+]`)**:
   * Consente di ingrandire o rimpicciolire liberamente l'intero quadro delle campane da 50% fino a 200%. Utile sia su monitor piccoli di computer portatili che su grandi schermi da postazione fissa.
2. **Indicatore di Connessione e Frequenza**:
   * **Verde**: scheda Arduino collegata e sincronizzata sulla porta seriale (es. `COM3 a 115200 baud`).
   * **Arancione / Modalità Offline**: simulazione fisica autonoma attiva a 50 Hz nel computer quando l'hardware non è collegato, consentendo di collaudare suonate, grafiche e suoni in qualsiasi momento.

---

## 8. Display OLED 0.96" e Diagnostica Integrata

Il pannello **OLED 0.96"** (collegato fisicamente via I²C sui pin `D20/D21` con 4 pulsanti sui pin `D18, D19, D22, D23`) è riprodotto in tempo reale anche nella finestra principale del programma accanto alle 6 campane, sia con Arduino connesso (**modalità `MEGA`**) sia in simulazione autonoma (**modalità `SIM`**), scalando insieme allo slider **Zoom**.

### 🖥️ Funzionamento dello Schermo, Blocco Sicurezza e 4 Softkey Contestuali
I 4 pulsanti sotto lo schermo cambiano funzione ed etichetta in base alla schermata attiva. All'accensione della scheda Mega viene eseguito un rilevamento automatico I²C (`0x3C` / `0x3D`) dello schermo:
* **Se l'OLED è scollegato o non risponde:** le campane vengono impostate automaticamente in **Musica Libera** (pulsanti fisici subito attivi).
* **Se l'OLED è collegato:** le campane restano **bloccate** fino al completamento della procedura guidata di avvio, ma **dal PC è sempre possibile bypassare il blocco** (inviando qualsiasi comando dalla GUI o usando i 4 softkey virtuali).

Flusso delle schermate:
1. **Controllo Automatico all'Avvio (`BOOT AUTO-CHECK`)**:
   * Esegue i controlli passivi (`EEPROM`, `Timer1`, pulsanti bloccati, `E-Stop`) e propone la prima scelta: `DEEP` (avvia il controllo approfondito motori), `SKIP` (salta direttamente alla scelta modalità) oppure `RETRY` (ripete la scansione).
2. **Scelta Modalità (`SELEZIONA MODO`)**:
   * Dopo `SKIP` o al termine del controllo approfondito, permette di scegliere:
     * `LIBERA` (**Musica Libera**): sblocca le campane e apre la schermata principale `HOME`.
     * `BRANI` (**Brani Registrati SD**): apre l'anteprima dell'archivio SD (Fase 5, campane fisiche bloccate; `BACK` torna alla scelta modalità).
     * `BACK`: torna alla schermata `BOOT AUTO-CHECK` per ripetere la scansione o avviare `DEEP`.
3. **Schermata Principale (`HOME` — Musica Libera)**:
   * Mostra in tempo reale lo stato abbreviato di tutte le campane (`RIP` = Riposo, `DIS` = Distesa, `SAL` = Salita, `BIC` = Bicchiere, `CON` = Concerto, `CAL` = Calata), il microstepping attivo (`uStep:1/8`) e lo stato dell'arresto di emergenza (`E:OK` o `E:SGAN`).
   * **Pulsanti**: `BELL` (Controllo Campane), `DIAG` (Diagnostica), `MODE` (torna a `SELEZIONA MODO` se tutte le campane sono a `RIPOSO`), `SYS` (Sistema & Configurazione).
4. **Controllo Campane (`BELL`)**:
   * Permette di comandare una singola campana o tutte insieme direttamente dal display:
     * `BELL+`: seleziona la campana (`Campana 1..6` oppure `TUTTE`).
     * `CMD+`: seleziona il comando (`P1:Distesa`, `P2:Salita`, `P3:Concerto`, `P4:Calata`).
     * `INVIA`: esegue il comando selezionato sul target scelto.
     * `BACK`: torna alla schermata `HOME`.
5. **Sistema & Configurazione (`SYS`)**:
   * Visualizza versione firmware (`EBells26 v2.0`), microstepping e numero di campane attive.
   * **Pulsanti**: `SAVE` (salva pin e parametri in EEPROM), `RST_P` (ripristina i parametri di fabbrica), `BOOT` (riapre il controllo automatico di avvio), `BACK`.
6. **Schermata di Emergenza (`EMERGENZA`)**:
   * Compare automaticamente quando viene attivato lo switch di sgancio (`A4`), mostrando le istruzioni di riaggancio e l'accesso rapido a `DIAG` e `HOME`.

### 🔍 Funzionamento della Diagnostica
Il sistema integra controlli automatici all'avvio e strumenti di verifica manuale su richiesta:

1. **Controllo Automatico all'Avvio (`BOOT AUTO-CHECK`)**:
   * All'accensione della scheda Mega (o aprendolo manualmente da `DIAG → BOOT` / `SYS → BOOT`), il firmware verifica quattro parametri critici:
     * **EEPROM (`EEP`)**: `OK` se i dati salvati e il checksum sono validi, `DEF` se sono in uso i valori predefiniti di fabbrica.
     * **Timer1 (`T1`)**: `OK` se l'interrupt di generazione passi a 10 kHz è attivo (`ERR` in caso contrario).
     * **Pulsanti (`Pulsanti`)**: scansiona tutti gli ingressi `INPUT_PULLUP` delle campane e dell'OLED per rilevare eventuali tasti bloccati o in corto verso massa (`OK` oppure `BLK(n)`).
     * **E-Stop (`E-Stop`)**: indica se lo switch di emergenza è libero (`OK`) o sganciato (`SGANC`).
   * **Pulsanti**: `DEEP` (avvia il controllo guidato motori), `SKIP` (vai a `SELEZIONA MODO`), `RETRY` (ripeti scansione).
2. **Diagnostica su Richiesta (`DIAGNOSTICA`)**:
   * Mostra il riepilogo live di EEPROM, Timer1, pulsanti ed E-Stop.
   * **Pulsanti**: `SCAN` (riesegue subito la scansione), `MOTORI` (avvia il test guidato motori), `BOOT` (apre il Boot Auto-Check), `BACK`.
3. **Test Guidato Motori (`TEST MOTORI`)**:
   * Verifica i motori uno alla volta (`Motore 1 / N` ... `N / N`) senza bloccare il sistema:
     * Se la campana è a `RIPOSO` e i motori non sono sganciati, invia un piccolo impulso di prova (`+16` poi `-16` microstep, tornando a `0`).
     * Al termine dell'impulso chiede conferma all'operatore: `OK` (motore funzionante, passa al successivo), `SKIP` (salta questo motore), `RETRY` (ripete l'impulso sul motore corrente) o `BACK` (torna a `DIAGNOSTICA`).
     * Alla fine mostra il riepilogo completo (`OK: X  Saltati: Y`).
