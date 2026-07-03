# Cablaggio fisico — Arduino Mega 2560 + CNC Shield V3.0 + A4988 + NEMA 17

Guida per il montaggio hardware reale, basata sui pin definiti nel firmware
(`src/main.cpp`), incrociati con `diagram.json` (simulatore Wokwi, config Mega).

> Fonte di verità: il **codice**. Il simulatore riproduce fedelmente STEP/DIR,
> pulsanti, LED, buzzer e switch di sgancio — ma **non** il pin EN del driver
> (vedi nota di sicurezza al punto 4). Non cablare l'EN come nel simulatore.

Configurazione attuale del firmware: **1 pannello (gruppo 0) → 1 motore →
campana piccola** (`campanaPerGruppo[0] = 0` in `main.cpp`). Il resto è
predisposto ma non cablato.

---

## 1. Panoramica collegamenti

| Funzione                    | Pin Mega    | Note |
|------------------------------|-------------|------|
| STEP (driver asse X)         | D2          | verso A4988 pin STEP |
| DIR (driver asse X)          | D5          | verso A4988 pin DIR |
| EN (enable driver)           | D8          | verso A4988 pin ENABLE — **attivo basso** |
| Switch emergenza (sgancio)   | A4          | a GND, `INPUT_PULLUP` |
| LED sgancio                  | A5          | tramite resistenza a GND |
| Pulsante P1 — SALITA         | A0          | a GND, `INPUT_PULLUP` |
| Pulsante P2 — CONCERTO       | A1          | a GND, `INPUT_PULLUP` |
| Pulsante P3 — CALATA         | A2          | a GND, `INPUT_PULLUP` |
| Pulsante P4 — DISTESA        | A3          | a GND, `INPUT_PULLUP` |
| LED P1 (SALITA)              | D3          | tramite resistenza a GND |
| LED P2 (CONCERTO)            | D4          | tramite resistenza a GND |
| LED P3 (CALATA)              | D6          | tramite resistenza a GND |
| LED P4 (DISTESA)             | D7          | tramite resistenza a GND |
| Buzzer                       | D9          | a GND |

Tutti i pulsanti e i LED condividono il GND del Mega. I pin 0-13 e A0-A5
sono elettricamente identici tra Uno e Mega (vedi CLAUDE.md), quindi la
mappatura non cambia passando da un board all'altro.

---

## 2. Alimentazione — leggere prima di collegare il motore

Il CNC Shield ha **due alimentazioni separate**:

- **Logica**: 5 V forniti dal Mega tramite gli header di espansione (basta
  alimentare il Mega da USB o dal suo jack barrel).
- **Motore**: tensione del NEMA 17 (tipicamente 12 V, verificare la
  targhetta/datasheet del motore) sul connettore a vite **VMOT / GND** del
  CNC Shield, da un alimentatore esterno dedicato.

Regole:

1. **GND comune obbligatorio**: il GND dell'alimentatore motore deve essere
   collegato al GND del Mega (di norma lo shield lo fa già internamente se
   inserito correttamente — verificare comunque con un tester).
2. Non alimentare mai il motore con il solo USB del Mega: il jack VMOT vuole
   un alimentatore separato in grado di erogare la corrente del NEMA 17.
3. **Non collegare/scollegare il connettore del motore con l'alimentazione
   VMOT accesa**: può danneggiare il driver A4988.

---

## 3. Driver A4988 sullo slot asse X

1. Inserire l'A4988 nello slot **X** del CNC Shield, con il potenziometro di
   regolazione corrente rivolto verso il bordo esterno dello shield (verificare
   la serigrafia dello shield: il pin ENABLE/GND del driver deve allinearsi
   con la serigrafia "ENABLE" dello slot — un A4988 montato al contrario
   brucia in pochi secondi).
2. **Prima di collegare il motore**, alimentare solo VMOT/logica e regolare
   il trimmer di corrente del driver alla corrente nominale di fase del NEMA
   17 (misurando Vref sul trimmer, `Vref = I_fase × 8 × R_sense`; per la
   maggior parte dei moduli A4988 con Rsense 0.1 Ω, `Vref = I_fase × 0.8`).
   Se non si è sicuri del valore, partire basso e alzare gradualmente.
3. **Jumper di microstepping (MS1/MS2/MS3, slot X)** — il firmware usa
   `MICROSTEPPING = 2` (half step) in `main.cpp`, quindi:

   | MS1 | MS2 | MS3 | Microstepping |
   |-----|-----|-----|----------------|
   | **J** (installato) | — (vuoto) | — (vuoto) | **2 ← configurazione attuale** |

   Se si modifica `MICROSTEPPING` nel firmware, aggiornare i jumper di
   conseguenza (tabella completa nel commento sopra `PIN_STEP_0` in
   `main.cpp`).

---

## 4. Pin EN — nota di sicurezza (differenza rispetto al simulatore)

Nel simulatore Wokwi (`diagram.json`) i pin RESET e SLEEP dell'A4988 sono
cablati direttamente a 5 V e il pin ENABLE a GND: il driver risulta sempre
abilitato, perché il simulatore non deve testare lo sgancio di emergenza.

**Sull'hardware reale non va fatto così.** Il firmware pilota attivamente
l'ENABLE del driver X (`PIN_EN_0 = 8`) per implementare lo sgancio di
emergenza (bobine disalimentate quando lo switch A4 è attivato):

- Collegare **D8 del Mega → pin ENABLE del socket X** sul CNC Shield (di
  norma è già cablato internamente dallo shield stesso all'header Arduino
  corrispondente — verificare con il tester che il pin ENABLE dello slot X
  risponda a D8 e non sia forzato a GND da un jumper).
- **RESET e SLEEP** del driver X vanno invece collegati normalmente a 5 V
  (come nel simulatore) — non sono gestiti dal firmware.

Se lo shield ha un jumper fisico "EN" che lega tutti gli enable a GND in
permanenza, va rimosso: altrimenti lo sgancio di emergenza non disalimenta
il motore.

---

## 5. Motore NEMA 17 → driver

Il NEMA 17 bipolare ha 4 fili, raggruppati in 2 coppie (bobina A e bobina
B). Identificare le coppie con un tester in continuità (i fili della stessa
bobina hanno resistenza bassa misurabile tra loro; fili di bobine diverse
risultano scollegati) — i colori variano da produttore a produttore, non
affidarsi al colore da solo.

| A4988 (slot X) | Motore |
|----------------|--------|
| 1A             | Bobina A, filo 1 |
| 1B             | Bobina A, filo 2 |
| 2A             | Bobina B, filo 1 |
| 2B             | Bobina B, filo 2 |

Se il motore gira nella direzione sbagliata, invertire i due fili di **una
sola** bobina (non entrambe).

---

## 6. Pulsanti e LED del pannello

Ogni pulsante: un terminale al pin analogico indicato in tabella (§1), l'altro
terminale a GND. Nessuna resistenza di pull-up esterna necessaria — il
firmware configura `INPUT_PULLUP` internamente; il pulsante deve solo
chiudere verso GND quando premuto.

Ogni LED: pin digitale → resistenza (220 Ω, come nel simulatore) → anodo
LED → catodo LED a GND.

## 7. Switch di sgancio emergenza e relativo LED

- Switch a levetta (toggle) a 2 posizioni: un terminale a **A4**, l'altro a
  GND. Aperto = funzionamento normale, chiuso = motori sganciati (bobine
  disalimentate via EN).
- LED di stato sgancio: **A5** → resistenza 220 Ω → anodo LED → catodo a GND.
  Lampeggio veloce = errore/troppo presto per riagganciare, lampeggio lento =
  azzeramento in corso, fisso = pronto al riaggancio.

---

## 8. Buzzer

Pin **D9** a un terminale, l'altro a GND. Il buzzer usato in simulazione è
passivo (pilotato con `tone()`); usare un buzzer passivo anche sull'hardware
reale, non uno attivo con oscillatore interno.

---

## 9. Checklist di accensione

1. Shield montato sul Mega, driver A4988 inserito nello slot X, jumper
   microstepping impostati (§3).
2. Motore **non ancora collegato**. Alimentare Mega + shield, verificare
   Vref sul trimmer del driver (§3.2).
3. Spegnere tutto, collegare il motore (§5).
4. Verificare il cablaggio EN/RESET/SLEEP (§4) prima di ridare corrente.
5. Riaccendere, caricare il firmware (`pio run -e ebells26_mega -t upload`).
6. Con lo switch di sgancio in posizione "normale", premere SALITA (A0) e
   controllare che il motore parta con un'oscillazione piccola e crescente.
7. Testare lo switch di sgancio: chiuderlo durante il movimento e verificare
   che le bobine si disalimentino (motore libero da ruotare a mano) e il LED
   A5 lampeggi.
