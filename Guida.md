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
* **Apri**: apre una finestra di dialogo per scegliere un file salvato in precedenza sul computer.
  * Se selezioni un **file audio** (`.mp3`, `.wav`, `.mp4`, `.ogg`, `.flac`, `.m4a`), si apre la finestra del Player sonoro.
  * Se selezioni un **file sequenza** (`.ebells` o `.json`), si apre la finestra del Player di esecuzione che muove fisicamente le campane sul campanile rispettando la sequenza memorizzata.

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

Aperto dal menu `⚙ Impostazioni → Pannello di controllo parametri`, consente di calibrare con precisione il comportamento di ogni singola campana:

```
+-----------------------------------------------------------------------------------+
|                      PANNELLO DI CONTROLLO PARAMETRI                              |
+-----------------------------------------------------------------------------------+
| Seleziona Campana: [ Campana 1 (Fa3) v ]                                          |
|                                                                                   |
| PARAMETRI MECCANICI:                                                              |
| * Massa stimata (kg):             [ 120.0 ]  <-- Peso del bronzo                  |
| * Raggio equivalente (m):         [   0.45]  <-- Distanza dal perno al baricentro |
| * Attrito viscoso (aria/perni):   [   0.08]  <-- Quanto velocemente rallenta      |
|                                                                                   |
| PARAMETRI DI DISTESA E SPINTA:                                                    |
| * Ampiezza bersaglio Distesa (°): [  65.0 ]  <-- Angolo di oscillazione normale   |
| * Potenza / Coppia motore (Nm):   [  45.0 ]  <-- Forza con cui spinge il motore   |
| * Durata impulso di spinta (ms):  [ 350   ]  <-- Durata in ms della spinta        |
|                                                                                   |
| PARAMETRI CONCERTO E CALATA:                                                      |
| * Angolo di Salita/Bicchiere (°): [ 140.0 ]  <-- Angolo massimo per il concerto   |
| * Tolleranza sosta in cima (°):   [   4.0 ]  <-- Precisione di aggancio in vetta  |
| * Forza frenante calata:          [  30.0 ]  <-- Intensità freno in discesa       |
|                                                                                   |
|  [ Ripristina Valori Predefiniti ]                        [ 💾 Salva ed Applica ] |
+-----------------------------------------------------------------------------------+
```

### Significato pratico dei parametri:
1. **Massa (kg)** e **Raggio (m)**:
   * Indicano la grandezza della campana. Campane più pesanti hanno una rotazione più lenta e maestosa; campane più piccole oscillano più rapidamente.
2. **Attrito viscoso**:
   * Se aumenti questo valore, la campana perde velocità più in fretta quando il motore è spento.
3. **Ampiezza bersaglio Distesa (°)**:
   * È l'inclinazione che la campana deve raggiungere durante la suonata classica (in genere tra 50° e 80°).
4. **Potenza motore (Nm)** e **Durata impulso (ms)**:
   * Determinano quanto energicamente il relè/motore spinge la campana a ogni oscillazione. Se la campana fa fatica a raggiungere l'altezza voluta, si aumentano leggermente questi valori.
5. **Angolo di Salita (°)**:
   * L'inclinazione elevata necessaria per predisporre la campana a bicchiere (da 120° a 150°).
6. **Forza frenante calata**:
   * Regola la dolcezza con cui la campana viene accompagnata verso il basso al termine della suonata per evitare oscillazioni violente.
7. **Pulsanti**:
   * **💾 Salva ed Applica**: memorizza immediatamente le modifiche nel file di configurazione e le rende subito attive.
   * **Ripristina Valori Predefiniti**: ricarica i parametri di fabbrica raccomandati.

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
