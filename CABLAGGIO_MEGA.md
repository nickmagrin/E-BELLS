# Cablaggio fisico — Arduino Mega 2560 + TB6600 + NEMA 17

Guida per il montaggio hardware reale, basata sui pin definiti nel firmware
(`src/main.cpp`), incrociati con `diagram.json` (simulatore Wokwi, config Mega).

> Fonte di verità: il **codice**. Il simulatore riproduce fedelmente STEP/DIR,
> pulsanti, LED, buzzer e switch di sgancio, ma modella un driver **A4988**
> per fedeltà al kit Quimat originale — l'hardware reale di questo prototipo
> usa invece un **TB6600** (modulo standalone, cablaggio diretto ai pin del
> Mega, **niente CNC Shield**). Il protocollo STEP/DIR/EN è lo stesso, ma la
> polarità del pin EN/ENA e la meccanica di cablaggio sono diverse — vedi nota
> di sicurezza al punto 4. Non cablare l'EN come nel simulatore.

Configurazione attuale del firmware: **1 pannello (gruppo 0) → 1 motore →
campana piccola** (`campanaPerGruppo[0] = 0` in `main.cpp`). Il resto è
predisposto ma non cablato. Target finale del progetto: 6 campane, 3 con
NEMA 17 + TB6600 (questo prototipo) e 3 con NEMA 23 + DM556T (da acquistare,
cablaggio non ancora documentato) — vedi `README.md`.

---

## 1. Panoramica collegamenti

| Funzione                    | Pin Mega    | Note |
|------------------------------|-------------|------|
| STEP (driver)                | D2          | verso TB6600 pin PUL+ (PUL- a GND) |
| DIR (driver)                 | D5          | verso TB6600 pin DIR+ (DIR- a GND) |
| EN (enable driver)           | D8          | verso TB6600 pin ENA+ (ENA- a GND) — polarità da verificare, vedi §4 |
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

Il TB6600 ha **un'unica alimentazione dedicata**, sui morsetti **VCC / GND**
della sezione "High Voltage" del modulo. Non serve un'alimentazione logica
separata sul driver: gli ingressi PUL/DIR/ENA sono optoisolati e traggono
corrente direttamente dai pin del Mega (vedi §4).

- **Motore**: alimentatore DC esterno dedicato, nel range **9-42 VDC**
  accettato dal modulo (non usare l'uscita 5 V del Mega). Verificare la
  targhetta del NEMA 17 in uso per la tensione tipica di funzionamento.
- **Logica/Mega**: 5 V da USB o jack barrel, come sempre.

Regole:

1. **GND comune obbligatorio**: il GND dell'alimentatore motore deve essere
   collegato al GND del Mega — qui non c'è uno shield che lo fa
   automaticamente, va cablato esplicitamente con un filo dedicato.
2. Non alimentare mai il motore con il solo USB del Mega: serve
   l'alimentatore DC dedicato sui morsetti VCC/GND del TB6600.
3. **Non collegare/scollegare il connettore del motore (A+/A-/B+/B-) con
   l'alimentazione VCC accesa**: può danneggiare il driver.

---

## 3. Driver TB6600 (modulo standalone, DIP switch)

Modulo generico "Microstep Driver" 4A (marchio Lychee Limited o simili),
DC 9-42VDC. A differenza dell'A4988 non si inserisce in nessuno slot: si
fissa a parte e si cabla con fili singoli ai morsetti a vite. Corrente e
microstepping si impostano via DIP switch (SW1-SW6 sul lato del modulo), non
più con trimmer/jumper.

1. **DIP microstepping (SW1/SW2/SW3)** — il firmware usa `MICROSTEPPING = 2`
   in `main.cpp`, corrispondente a 400 impulsi/giro su un NEMA 17 a 200
   passi/giro:

   | Microstep | Impulsi/giro | SW1 | SW2 | SW3 |
   |-----------|--------------|-----|-----|-----|
   | 1         | 200          | ON  | ON  | ON  |
   | **2/A**   | **400**      | **ON** | **OFF** | **ON** |
   | 2/B       | 400          | OFF | ON  | ON  |
   | 4         | 800          | ON  | OFF | OFF |
   | 8         | 1600         | OFF | ON  | OFF |
   | 16        | 3200         | OFF | OFF | ON  |
   | 32        | 6400         | OFF | OFF | OFF |

   2/A e 2/B sono equivalenti per il firmware (stesso passo, differiscono
   solo nel decadimento di corrente interno del driver) — usare 2/A. Se si
   modifica `MICROSTEPPING` nel firmware, aggiornare i DIP di conseguenza
   (tabella completa nel commento sopra `PIN_STEP_0` in `main.cpp`).

2. **DIP corrente (SW4/SW5/SW6)** — impostare in base alla corrente nominale
   di fase del motore, letta dalla targhetta. Per il NEMA 17 attualmente
   montato (StepperOnline `17HS15-1504S-X1`, 1.5 A/fase):

   | Corrente (A) | Picco (A) | SW4 | SW5 | SW6 |
   |--------------|-----------|-----|-----|-----|
   | 0.5          | 0.7       | ON  | ON  | ON  |
   | **1.5**      | **1.7**   | **ON** | **ON** | **OFF** |
   | 2.0          | 2.2       | ON  | OFF | OFF |
   | 3.5          | 4.0       | OFF | OFF | OFF |

   (tabella completa a 8 righe sulla serigrafia del modulo, qui solo le
   righe rilevanti). Con un motore diverso, rileggere la targhetta e
   scegliere la riga più vicina senza superare la corrente nominale.

3. **Prima di collegare il motore**, alimentare solo la logica (segnali
   PUL/DIR/ENA dal Mega, motore ancora scollegato) e verificare che il
   modulo si accenda (LED PWR/ALARM) senza allarmi.

---

## 4. Pin ENA — nota di sicurezza (cablaggio optoisolato, diverso dal simulatore)

Nel simulatore Wokwi (`diagram.json`) i pin RESET e SLEEP del componente
`wokwi-a4988` sono cablati direttamente a 5 V e il pin ENABLE a GND: il
driver risulta sempre abilitato, perché il simulatore non deve testare lo
sgancio di emergenza — e comunque modella un A4988, non il TB6600 reale.

Gli ingressi di segnale del TB6600 (`PUL+/PUL-`, `DIR+/DIR-`, `ENA+/ENA-`)
sono **optoisolati** (fotoaccoppiatore interno), non semplici pin logici come
sull'A4988. Lo schema di cablaggio standard con un microcontrollore che
fornisce la corrente (come il Mega) è:

| TB6600 | Collegare a |
|--------|-------------|
| PUL-   | GND (Mega)  |
| PUL+   | D2 (`PIN_STEP_0`) |
| DIR-   | GND (Mega)  |
| DIR+   | D5 (`PIN_DIR_0`)  |
| ENA-   | GND (Mega)  |
| ENA+   | D8 (`PIN_EN_0`)   |

> **Da verificare prima del collaudo finale**: controllare sul manuale
> cartaceo incluso nella confezione del modulo se a 5 V serve una resistenza
> esterna in serie sui rami "+" (alcuni moduli TB6600 la richiedono quando
> pilotati a tensioni diverse da 12/24 V) — non è deducibile dalla sola
> serigrafia.

**Polarità ENA non ancora verificata sperimentalmente.** Il firmware pilota
attivamente `PIN_EN_0` per lo sgancio di emergenza (bobine disalimentate
quando lo switch A4 è attivato): oggi assume `EN HIGH` = sganciato, `EN LOW`
= normale (comportamento verificato sull'A4988, attivo-basso). Sul TB6600 la
logica dipende da come reagisce l'optoisolatore ENA — l'ipotesi più comune
per moduli generici come questo è "opto ENA attivo (corrente che scorre) →
motore rilasciato", coerente con l'assunzione del firmware, ma **va testato
sul banco prima di fidarsi**:

1. Motore scollegato, solo alimentazione logica.
2. Con lo switch di sgancio in posizione normale (`EN LOW`), verificare che
   il motore risulti frenato/bloccato a mano.
3. Attivando lo sgancio (`EN HIGH`), verificare che il motore giri libero a
   mano.

Se il comportamento è invertito rispetto a quanto sopra, la logica di
sgancio d'emergenza **non funziona come documentato** e va rivista prima di
qualsiasi test con la campana montata — non procedere al collaudo finale
finché questo punto non è verificato.

---

## 5. Motore NEMA 17 → driver

Il NEMA 17 bipolare ha 4 fili, raggruppati in 2 coppie (bobina A e bobina
B). Identificare le coppie con un tester in continuità (i fili della stessa
bobina hanno resistenza bassa misurabile tra loro; fili di bobine diverse
risultano scollegati) — i colori variano da produttore a produttore, e il
motore attuale (StepperOnline `17HS15-1504S-X1`) arriva con un connettore
JST già crimpato: **non fidarsi né del colore né dell'ordine dei pin del
connettore**, testare comunque con il tester.

| TB6600 ("High Voltage") | Motore |
|--------------------------|--------|
| A+                       | Bobina A, filo 1 |
| A-                       | Bobina A, filo 2 |
| B+                       | Bobina B, filo 1 |
| B-                       | Bobina B, filo 2 |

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

1. TB6600 cablato ai pin del Mega (§4), DIP microstepping e corrente
   impostati (§3), motore **non ancora collegato**.
2. Alimentare solo la logica (Mega via USB), verificare che il modulo TB6600
   si accenda senza LED di allarme.
3. Verificare la polarità ENA sul banco (§4) — passaggio obbligatorio prima
   di procedere, non saltarlo.
4. Spegnere tutto, collegare il motore (§5) e l'alimentazione DC dedicata
   del TB6600 (§2).
5. Riaccendere, caricare il firmware (`pio run -e ebells26_mega -t upload`).
6. Con lo switch di sgancio in posizione "normale", premere SALITA (A0) e
   controllare che il motore parta con un'oscillazione piccola e crescente.
7. Testare lo switch di sgancio: chiuderlo durante il movimento e verificare
   che le bobine si disalimentino (motore libero da ruotare a mano) e il LED
   A5 lampeggi.
