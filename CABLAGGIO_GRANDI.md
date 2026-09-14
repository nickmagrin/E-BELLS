# Cablaggio fisico — Seconda Campana (NEMA 23 + Driver DM556T + Arduino Mega 2560)

Guida per il collegamento hardware della **seconda campana** (Campana grande / Gruppo 1 nel firmware `src/main.cpp`), azionata da un motore **NEMA 23** e controllata tramite un driver digitale **DM556T**.

> [!IMPORTANT]
> **Nessuna modifica alla prima campana**: tutti i collegamenti esistenti della Campana 1 (NEMA 17 + TB6600, pulsanti A0–A3, LED 34–37) rimangono **esattamente invariati**. La seconda campana si aggiunge in parallelo utilizzando i pin dedicati già predisposti nel firmware.

---

## 1. Mappatura completa dei Pin su Arduino Mega 2560

Ecco il quadro complessivo dei collegamenti con entrambe le campane attive (`N_GRUPPI_ATTIVI = 2` in `main.cpp`):

### 🔔 Campana 1 (Piccola — Invariata)
| Funzione | Pin Mega | Destinazione / Driver TB6600 | Note |
|---|---|---|---|
| STEP | **D2** | TB6600 `PUL+` (`PUL-` a GND) | Segnale passo |
| DIR | **D5** | TB6600 `DIR+` (`DIR-` a GND) | Segnale direzione |
| EN | **D8** | TB6600 `ENA+` (`ENA-` a GND) | Disattivazione / Sgancio |
| Pulsanti (P1–P4) | **A0, A1, A2, A3** | Pulsanti verso GND | `INPUT_PULLUP` interno |
| LED (P1–P4) | **D34, D35, D36, D37** | LED tramite resistenze 220 Ω verso GND | Salita, Concerto, Calata, Distesa |

---

### 🔔 Campana 2 (Grande — Nuova: NEMA 23 + DM556T)
| Funzione | Pin Mega | Destinazione / Driver DM556T | Note |
|---|---|---|---|
| **STEP (PUL)** | **D10** | DM556T **`PUL+`** (`PUL-` a GND) | `PIN_STEP[1]` |
| **DIR** | **D12** | DM556T **`DIR+`** (`DIR-` a GND) | `PIN_DIR[1]` |
| **ENABLE (ENA)** | **D11** | DM556T **`ENA+`** (`ENA-` a GND) | `PIN_EN[1]` |
| Pulsante P1 (SALITA) | **A6** | Pulsante verso GND | `INPUT_PULLUP` interno |
| Pulsante P2 (CONCERTO) | **A7** | Pulsante verso GND | `INPUT_PULLUP` interno |
| Pulsante P3 (CALATA) | **A8** | Pulsante verso GND | `INPUT_PULLUP` interno |
| Pulsante P4 (DISTESA) | **A9** | Pulsante verso GND | `INPUT_PULLUP` interno |
| LED P1 (SALITA) | **D22** | LED tramite resistenza 220 Ω verso GND | Anodo a D22, Catodo a GND |
| LED P2 (CONCERTO) | **D23** | LED tramite resistenza 220 Ω verso GND | Anodo a D23, Catodo a GND |
| LED P3 (CALATA) | **D24** | LED tramite resistenza 220 Ω verso GND | Anodo a D24, Catodo a GND |
| LED P4 (DISTESA) | **D25** | LED tramite resistenza 220 Ω verso GND | Anodo a D25, Catodo a GND |

---

### 🎛️ Servizi Comuni e Condivisi
| Funzione | Pin Mega | Destinazione | Note |
|---|---|---|---|
| Switch Sgancio Emergenza | **A4** | Switch a levetta verso GND | Agisce contemporaneamente su **entrambe** le campane |
| LED Stato Sgancio | **A5** | LED tramite resistenza 220 Ω verso GND | Segnala stato di sgancio / riaggancio |
| Buzzer passivo | **D9** | Terminale + buzzer verso GND | Suona i rintocchi (880 Hz per Campana 1, 440 Hz per Campana 2) |
| **GND** | **GND (Mega)** | **Massa comune (Stella di massa)** | Comune a Mega, TB6600, DM556T, alimentatori DC |

---

## 2. Collegamento Logico: Arduino Mega → Driver DM556T

Il DM556T possiede ingressi di controllo optoisolati. La configurazione da adottare per coerenza con il firmware e con il primo driver è quella a **Catodo Comune (Common Cathode)**:

```
Arduino Mega                    Driver DM556T
+--------------+                +---------------+
|  Pin D10     | -------------> | PUL+  (STEP+) |
|  Pin D12     | -------------> | DIR+  (DIR+)  |
|  Pin D11     | -------------> | ENA+  (ENA+)  |
|              |                |               |
|  GND         | --+----------> | PUL-  (STEP-) |
|              |   +----------> | DIR-  (DIR-)  |
|              |   +----------> | ENA-  (ENA-)  |
+--------------+                +---------------+
```

### Note importanti sui segnali:
1. **Tensione di comando 5V**: I pin di Arduino Mega emettono segnali a 5V TTL. Il DM556T gestisce direttamente i segnali a 5V senza bisogno di resistenze esterne di caduta sui rami `+`.
2. **Logica del segnale ENABLE (ENA)**:
   - Con ENA scollegato o a 0V (`LOW`), il driver è **abilitato** (motore alimentato e in coppia).
   - Quando viene attivato lo switch di emergenza (A4), il firmware invia `HIGH` (5V) su D11 (`PIN_EN[1]`), facendo circolare corrente nell'optoisolatore e **disabilitando lo stadio di potenza** del driver. In questo modo la campana è libera di oscillare senza resistenza magnetica.

---

## 3. Alimentazione di Potenza del DM556T

I morsetti di potenza si trovano nella morsettiera inferiore del DM556T:

| Morsetto DM556T | Collegamento | Note |
|---|---|---|
| **`+V` / `VDC`** | Polo Positivo (**+**) dell'alimentatore DC | Tensione consigliata: **24V – 48V DC** |
| **`GND` / `0V`** | Polo Negativo (**−**) dell'alimentatore DC | Collegare anche al **GND di Arduino Mega** |

> [!WARNING]
> 1. **GND comune**: Il polo negativo (`-` / `GND`) dell'alimentatore DC del NEMA 23 deve essere collegato elettricamente al GND di Arduino Mega.
> 2. **MAI scollegare o collegare i fili del motore (A+/A-/B+/B-) con l'alimentatore acceso**: l'arco voltaico o la sovratensione induttiva possono bruciare istantaneamente i MOSFET del driver DM556T.

---

## 4. Collegamento Motore NEMA 23 → Driver DM556T

I motori passo-passo NEMA 23 bipolari standard hanno **4 fili** corrispondenti a due avvolgimenti interni indipendenti (Fase A e Fase B):

```
Driver DM556T                   Motore NEMA 23
+---------------+               +---------------+
|      A+       | ------------> | Fase A (Filo 1)|
|      A-       | ------------> | Fase A (Filo 2)|
|      B+       | ------------> | Fase B (Filo 1)|
|      B-       | ------------> | Fase B (Filo 2)|
+---------------+               +---------------+
```

### Come identificare le coppie di cavi con un multimetro (tester):
1. Impostare il tester su **misura di resistenza (Ω)** o **continuità (beep)**.
2. Prendere due fili a caso:
   - Se il tester misura una resistenza bassa (tipicamente tra **0.5 Ω e 3.0 Ω**), quei due fili formano una fase (es. **Fase A**).
   - Gli altri due fili rimanenti formeranno la seconda fase (**Fase B**).
3. **Senso di rotazione**: Se al primo test il motore ruota nel verso opposto rispetto a quello desiderato, spegnere l'alimentazione e **invertire i due fili di una sola fase** (ad esempio scambiare tra loro `A+` e `A-`, lasciando invariati `B+` e `B-`).

---

## 5. Configurazione dei DIP Switch sul DM556T

Sul lato del driver DM556T è presente un blocco di 8 microinterruttori DIP switch (**SW1 – SW8**).

### A. Impostazione Microstepping (SW5 – SW8)
Il firmware `main.cpp` è configurato con `MICROSTEPPING = 8`. Per un motore NEMA 23 standard a 200 passi/giro (1.8° a passo intero), 8 microstep corrispondono a **1600 impulsi/giro** (`Pulse/rev = 1600`).

Impostare i DIP switch **SW5, SW6, SW7, SW8** come segue (standard StepperOnline DM556T):

| Pulse/rev | Microstep | SW5 | SW6 | SW7 | SW8 |
|---|---|---|---|---|---|
| 400 | 2 | OFF | ON | ON | ON |
| 800 | 4 | ON | OFF | ON | ON |
| **1600** | **8 (Default Firmware)** | **OFF** | **OFF** | **ON** | **ON** |
| 3200 | 16 | ON | ON | OFF | ON |

> [!TIP]
> Se in futuro modifichi la variabile `MICROSTEPPING` nel firmware, aggiorna i DIP switch SW5–SW8 in modo che corrispondano esattamente al nuovo valore moltiplicato per 200.

---

### B. Corrente di Fase / Peak Current (SW1 – SW3)
Imposta la corrente erogata in base alla corrente nominale del tuo specifico modello di NEMA 23 (rilevabile sull'etichetta del motore).

*Esempio per valori tipici di motori NEMA 23:*
| Corrente RMS | Corrente Picco (Peak) | SW1 | SW2 | SW3 |
|---|---|---|---|---|
| 2.1 A | 2.5 A | ON | ON | OFF |
| 2.7 A | 3.2 A | OFF | ON | OFF |
| 3.2 A | 3.8 A | ON | OFF | OFF |
| 3.6 A | 4.3 A | OFF | OFF | OFF |

*(Consultare la serigrafia stampata sul case del proprio DM556T per la tabella precisa del proprio modello).*

---

### C. Corrente di Standstill / Riposo (SW4)
- **`SW4 = OFF` (Half Current - Consigliato)**: Quando il motore è fermo, la corrente viene dimezzata automaticamente al 50%. Questo riduce drasticamente il riscaldamento del motore e del driver a riposo senza perdere la posizione.
- `SW4 = ON` (Full Current): Mantiene la corrente al 100% anche a motore fermo.

---

## 6. Pannello di Controllo e Pulsantiera per la Campana 2

Se desideri aggiungere i pulsanti e i LED fisici anche per la seconda campana (Gruppo 1):

### Collegamento Pulsanti Gruppo 1
Tutti i pulsanti chiudono verso **GND** (il microcontrollore usa le resistenze di pull-up interne):
- **Pulsante Salita (P1)**: tra pin **A6** e **GND**
- **Pulsante Concerto (P2)**: tra pin **A7** e **GND**
- **Pulsante Calata (P3)**: tra pin **A8** e **GND**
- **Pulsante Distesa (P4)**: tra pin **A9** e **GND**

### Collegamento LED Gruppo 1
Ogni LED è collegato con una resistenza di limitazione da 220 Ω in serie:
- **LED Salita**: Pin **D22** → Resistenza 220 Ω → Anodo (+) LED → Catodo (−) a **GND**
- **LED Concerto**: Pin **D23** → Resistenza 220 Ω → Anodo (+) LED → Catodo (−) a **GND**
- **LED Calata**: Pin **D24** → Resistenza 220 Ω → Anodo (+) LED → Catodo (−) a **GND**
- **LED Distesa**: Pin **D25** → Resistenza 220 Ω → Anodo (+) LED → Catodo (−) a **GND**

*(Nota: Anche se non monti subito i pulsanti fisici del Gruppo 1, puoi comunque pilotare la Campana 2 direttamente dalla GUI Python `gui_campanile.py` via interfaccia grafica).*

---

## 7. Checklist di Collaudo e Prima Accensione

1. **Verifica a vuoto (senza motore collegato)**:
   - Collega i segnali logici D10, D11, D12 e GND tra Mega e DM556T.
   - Accendi Arduino Mega: verifica che il LED verde `PWR` del DM556T si accenda e che il LED rosso `ALARM` rimanga spento.
2. **Collegamento motore e alimentazione**:
   - Spegni alimentatore e scollega USB da Arduino.
   - Collega le 2 fasi del motore NEMA 23 ai morsetti `A+`, `A-`, `B+`, `B-`.
   - Collega l'alimentazione DC (es. 24V/36V) a `+V` e `GND`.
   - Collega il GND dell'alimentatore al GND di Arduino.
3. **Test di Sgancio di Emergenza**:
   - Accendi il sistema.
   - A motore fermo normale (sgancio non attivo), il NEMA 23 deve risultare bloccato/frenato in coppia.
   - Attiva lo switch di emergenza (pin A4 a GND): verifica che il NEMA 23 si disabiliti e possa essere ruotato liberamente a mano.
4. **Test di Oscillazione**:
   - Disattiva lo sgancio.
   - Premi il pulsante SALITA della Campana 2 (A6 o tramite comando GUI `CMD:1,P1`): verifica che il motore inizi a oscillare con ampiezza progressivamente crescente secondo il modello fisico.
