# Cablaggio Totale — Mappatura Hardware su Arduino Mega 2560

Guida completa per il collegamento hardware di tutte le campane del campanile,
controllate da un'unica scheda **Arduino Mega 2560**. Ogni campana ha il proprio driver
stepper e pannello pulsanti (4 pulsanti fisici). 

> [!NOTE]
> **LED di stato**: I LED di stato di tutte le campane sono visualizzati **esclusivamente nella GUI Python** (sia in modalità online collegata ad Arduino che in modalità offline simulata). Questo approccio azzera l'overhead di calcolo/I-O della scheda Arduino Mega, libera decine di pin digitali ed elimina qualsiasi problema di spazio pin. L'unico LED fisico presente sul quadro comandi è il **LED di Sgancio Emergenza** (pin **A5**).

> [!IMPORTANT]
> **Fonte di verità: il codice** — `src/main.cpp`, `include/campane.h`, `lib/Pulsanti/pulsanti.h`.
> Se questa guida diverge dal firmware, **il firmware ha ragione**.

---

## 📦 Materiali Necessari per il Progetto (Distinta Base Hardware)

> [!NOTE]
> **Distinta base calcolata e aggiornata dinamicamente**: Questo elenco dei materiali si aggiorna automaticamente ad ogni aggiunta, rimozione o modifica delle campane (attualmente **6 campane / 6 motori** configurati).

| Categoria | Componente / Materiale | Quantità | Note e Specifiche Tecniche |
|---|---|:---:|---|
| **Controllo** | **Arduino Mega 2560 R3** (ATmega2560 @ 16 MHz) | **1** | Microcontrollore centrale (54 pin digitali, 16 analogici) |
| **Interfaccia PC** | **Cavo USB 2.0 Tipo A – Tipo B** | **1** | Telemetria seriale a 115200 baud e caricamento firmware |
| **Motori Stepper** | **Motore Passo-Passo NEMA 17** (1.8°, 200 passi/giro) | **3** | Campane: Campana 2 (rid. 2:1), Campana 5 (rid. 4:1), Campana 6 (rid. 4:1) |
| **Motori Stepper** | **Motore Passo-Passo NEMA 23** (coppia 1.9 – 3.0 Nm) | **3** | Campane: Campana 1 (rid. 2:1), Campana 3 (rid. 2:1), Campana 4 (rid. 4:1) |
| **Driver Motori** | **Driver TB6600** (fino a 4.0A peak, optoisolato) | **3** | 1 driver dedicato per ogni motore NEMA 17 |
| **Driver Motori** | **Driver Digitale DM556T** (DSP fino a 5.6A peak) | **3** | 1 driver dedicato per ogni motore NEMA 23 |
| **Input Comandi** | **Pulsanti da pannello NA (Normalmente Aperti)** | **24** | 4 pulsanti per ciascuna delle 6 campane (P1..P4) |
| **Sicurezza** | **Pulsante di arresto a fungo di emergenza** | **1** | Sgancio immediato di emergenza |
| **Segnalatore LED** | **LED rosso 5 mm con resistenza 220–330 Ω** | **1** | Indicatore hardware di Sgancio Emergenza (pin A5) |
| **Alimentazione** | **Alimentatore Switching 24V DC 10A (240W)** | **1** | Assorbimento totale a pieno regime: ~180 W (~7.50 A @ 24V) |
| **Cavi Potenza 24V** | **Cavo flessibile unipolare sez. 2.5 mm²** | ~3–5 m | Collegamento alimentatore – morsettiere di distribuzione |
| **Cavi Fasi Motori** | **Cavo 4 poli sez. 0.75 – 1.0 mm²** | **6 tratte** | Collegamento uscite driver (A+, A-, B+, B-) verso i motori |
| **Cavi Segnali Logici**| **Cavetti flessibili sez. 0.22 – 0.35 mm² (AWG 22–24)** | **18 linee** | Segnali STEP, DIR, EN da Arduino Mega ai driver |
| **Cavi Pulsanti** | **Cavetti flessibili sez. 0.22 mm² (AWG 24)** | **24 linee** | Collegamento tra pulsanti e pin digitali Arduino / GND |
| **Morsettiere** | **Barre di distribuzione / Morsettiere bipolari** | **2 (o 4)** | Distribuzione stella +24V e barra comune GND unificata |
| **Trasmissione** | **Pulegge dentate e cinghie sincrone (HTD o GT2)** | **6 coppie** | Pulegge e cinghie per rapporti di riduzione asse |
| **Supporti Meccanici**| **Cuscinetti a sfere flangiati (KP/KFL o radiali)** | **12** | Supporti per perno di oscillazione di ciascuna campana |

### 💡 Sintesi di dimensionamento per 6 campane:
* **Motori (6 totali)**: 3× NEMA 17 e 3× NEMA 23.
* **Driver (6 totali)**: 3× TB6600 e 3× DM556T alimentati a 24V DC.
* **Pulsanti (24 totali)**: 4 pulsanti fisici per ciascuna campana (P1..P4) + 1 fungo di emergenza.
* **Alimentazione**: 1 alimentatore switching da 24V 10A (240W) per una potenza stimata a pieno regime di **~180 W** (~7.50 A @ 24V).

---

## 1. Panoramica delle Campane

| Idx | Nome | Motore | Coppia | Driver | Riduzione | Note |
|-----|------|--------|--------|--------|-----------|------|
| 0 | CamPana 1 | NEMA 17 | — | TB6600 | 4:1 | Già collaudata |
| 1 | Campana 2 (grande) | NEMA 23 | 3 Nm | DM556T | 2:1 | Già collaudata |
| 2 | Campana 3 | NEMA 23 | 3 Nm | DM556T | 2:1 | Nuova |
| 3 | Campana 4 | NEMA 23 | 1.9 Nm | DM556T (o TB6600 adeguato) | 2:1 | Nuova |
| 4 | Campana 5 | NEMA 17 | — | TB6600 | 4:1 | Nuova |
| 5 | Campana 6 | NEMA 17 | — | TB6600 | 4:1 | Nuova |

---

## 2. Mappatura Completa dei Pin — Arduino Mega 2560

### 🔔 CamPana 1 (Idx 0) — NEMA 17 + TB6600, riduzione 4:1

| Funzione | Pin Mega | Destinazione | Note |
|---|---|---|---|
| STEP | **D2** | TB6600 `PUL+` (`PUL-` a GND) | Segnale passo |
| DIR | **D5** | TB6600 `DIR+` (`DIR-` a GND) | Segnale direzione |
| EN | **D8** | TB6600 `ENA+` (`ENA-` a GND) | Sgancio di emergenza |
| Pulsante P1 (DISTESA) | **A0** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P2 (SALITA) | **A1** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P3 (CONCERTO) | **A2** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P4 (CALATA) | **A3** | Pulsante verso GND | `INPUT_PULLUP` |
| *LED P1..P4* | *Solo GUI* | Visualizzati a schermo | Nessun pin fisico |

---

### 🔔 Campana 2 (Idx 1) — NEMA 23 3 Nm + DM556T, riduzione 2:1

| Funzione | Pin Mega | Destinazione | Note |
|---|---|---|---|
| STEP | **D10** | DM556T `PUL+` (`PUL-` a GND) | `PIN_STEP[1]` |
| DIR | **D12** | DM556T `DIR+` (`DIR-` a GND) | `PIN_DIR[1]` |
| EN | **D11** | DM556T `ENA+` (`ENA-` a GND) | `PIN_EN[1]` |
| Pulsante P1 (DISTESA) | **A6** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P2 (SALITA) | **A7** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P3 (CONCERTO) | **A8** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P4 (CALATA) | **A9** | Pulsante verso GND | `INPUT_PULLUP` |
| *LED P1..P4* | *Solo GUI* | Visualizzati a schermo | Nessun pin fisico |

---

### 🔔 Campana 3 (Idx 2) — NEMA 23 3 Nm + DM556T, riduzione 2:1

| Funzione | Pin Mega | Destinazione | Note |
|---|---|---|---|
| STEP | **D3** | DM556T `PUL+` (`PUL-` a GND) | `PIN_STEP[2]` |
| DIR | **D4** | DM556T `DIR+` (`DIR-` a GND) | `PIN_DIR[2]` |
| EN | **D6** | DM556T `ENA+` (`ENA-` a GND) | `PIN_EN[2]` |
| Pulsante P1 (DISTESA) | **A10** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P2 (SALITA) | **A11** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P3 (CONCERTO) | **A12** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P4 (CALATA) | **A13** | Pulsante verso GND | `INPUT_PULLUP` |
| *LED P1..P4* | *Solo GUI* | Visualizzati a schermo | Nessun pin fisico |

---

### 🔔 Campana 4 (Idx 3) — NEMA 23 1.9 Nm + DM556T, riduzione 2:1

| Funzione | Pin Mega | Destinazione | Note |
|---|---|---|---|
| STEP | **D44** | DM556T `PUL+` (`PUL-` a GND) | `PIN_STEP[3]` |
| DIR | **D45** | DM556T `DIR+` (`DIR-` a GND) | `PIN_DIR[3]` |
| EN | **D46** | DM556T `ENA+` (`ENA-` a GND) | `PIN_EN[3]` |
| Pulsante P1 (DISTESA) | **D38** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P2 (SALITA) | **D39** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P3 (CONCERTO) | **D40** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P4 (CALATA) | **D41** | Pulsante verso GND | `INPUT_PULLUP` |
| *LED P1..P4* | *Solo GUI* | Visualizzati a schermo | Nessun pin fisico |

---

### 🔔 Campana 5 (Idx 4) — NEMA 17 + TB6600, riduzione 4:1

| Funzione | Pin Mega | Destinazione | Note |
|---|---|---|---|
| STEP | **D26** | TB6600 `PUL+` (`PUL-` a GND) | `PIN_STEP[4]` |
| DIR | **D27** | TB6600 `DIR+` (`DIR-` a GND) | `PIN_DIR[4]` |
| EN | **D32** | TB6600 `ENA+` (`ENA-` a GND) | `PIN_EN[4]` |
| Pulsante P1 (DISTESA) | **D14** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P2 (SALITA) | **D15** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P3 (CONCERTO) | **D16** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P4 (CALATA) | **D17** | Pulsante verso GND | `INPUT_PULLUP` |
| *LED P1..P4* | *Solo GUI* | Visualizzati a schermo | Nessun pin fisico |

---

### 🔔 Campana 6 (Idx 5) — NEMA 17 + TB6600, riduzione 4:1

| Funzione | Pin Mega | Destinazione | Note |
|---|---|---|---|
| STEP | **D33** | TB6600 `PUL+` (`PUL-` a GND) | `PIN_STEP[5]` |
| DIR | **D49** | TB6600 `DIR+` (`DIR-` a GND) | `PIN_DIR[5]` |
| EN | **D7** | TB6600 `ENA+` (`ENA-` a GND) | `PIN_EN[5]` |
| Pulsante P1 (DISTESA) | **D24** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P2 (SALITA) | **D25** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P3 (CONCERTO) | **D28** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P4 (CALATA) | **D29** | Pulsante verso GND | `INPUT_PULLUP` |
| *LED P1..P4* | *Solo GUI* | Visualizzati a schermo | Nessun pin fisico |

---

> [!NOTE]
> **Nessun vincolo di spazio pin**: Tutti i LED di stato delle campane sono gestiti esclusivamente a schermo nella GUI Python, azzerando l'impiego di pin fisici sulla scheda. Ogni campana richiede solamente 7 pin (3 per il driver motore + 4 per i pulsanti). Su Arduino Mega 2560 sono disponibili decine di pin GPIO liberi, consentendo l'espansione e l'aggiunta di nuove campane senza problemi di pin.

> [!NOTE]
> **Bus SPI (D50-D53) e I2C (D20-D21)**: I pin `D50-D53` sono riservati al modulo SD Card (SPI hardware), mentre `D20-D21` sono riservati al display OLED 0.96" (I2C). I pulsanti della Campana 6 sono stati spostati su `D24, D25, D28, D29`.

---

### 🎛️ Servizi Comuni e Condivisi

| Funzione | Pin Mega | Destinazione | Note |
|---|---|---|---|
| Buzzer passivo | **D9** | Terminale + buzzer verso GND | Tocchi di tutte le campane |
| Switch Sgancio Emergenza | **A4** | Switch a levetta verso GND | Agisce su **tutte le campane** |
| LED Stato Sgancio | **A5** | LED + R 220Ω verso GND | Unico LED fisico sul quadro |
| Display OLED 0.96" (I2C) | **D20 (SDA), D21 (SCL)** | OLED `SDA` / `SCL` (`VCC` 5V, `GND`) | Interfaccia operatore locale |
| Pulsanti OLED (B1..B4) | **D18, D19, D22, D23** | Pulsanti verso GND (`INPUT_PULLUP`) | Softkey contestuali (configurabili da GUI) |
| Modulo SD Card (SPI) | **D50–D53** | `MISO` (D50), `MOSI` (D51), `SCK` (D52), `CS` (D53) | Archiviazione autonoma `.ebc` |
| **GND comune** | **GND (Mega)** | Stella di massa | Comune a Mega e tutti i driver |
| Serial (USB/GUI) | **D0, D1** | Riservati | Comunicazione con GUI Python |

---

## 3. Riepilogo Utilizzo Pin

Con la rimozione di tutti i LED fisici delle campane (ora gestiti esclusivamente via GUI), l'impegno di pin su Arduino Mega 2560 si è drasticamente ridotto. Con ogni campana che richiede solo 7 pin, la scheda offre un'ampia disponibilità per l'aggiunta di nuove campane senza alcun vincolo o carenza di pin:

| Blocco Pin | Assegnazione | Tipo | Note |
|------------|--------------|------|------|
| **D0, D1** | Serial USB | I/O | Comunicazione con interfaccia grafica Python |
| **D2, D5, D8** | Motore 0 (Camp. 1) | Output | STEP (D2), DIR (D5), EN (D8) |
| **D3, D4, D6** | Motore 2 (Camp. 3) | Output | STEP (D3), DIR (D4), EN (D6) |
| **D7, D33, D49**| Motore 5 (Camp. 6) | Output | EN (D7), STEP (D33), DIR (D49) |
| **D9** | Buzzer | Output | Frequenze tocco campane |
| **D10, D11, D12**| Motore 1 (Camp. 2) | Output | STEP (D10), EN (D11), DIR (D12) |
| **D13** | **LIBERO** | — | LED onboard Mega non utilizzato |
| **D14-D17** | Pulsanti Campana 5 | Input | P1-P4 con `INPUT_PULLUP` |
| **D18, D19, D22, D23** | Pulsanti OLED (B1..B4) | Input | Softkey menu OLED (`INPUT_PULLUP`, configurabili) |
| **D20, D21** | OLED 0.96" I2C | I2C | `SDA` (D20), `SCL` (D21) |
| **D24, D25, D28, D29** | Pulsanti Campana 6 | Input | P1-P4 con `INPUT_PULLUP` |
| **D26, D27, D32**| Motore 4 (Camp. 5) | Output | STEP (D26), DIR (D27), EN (D32) |
| **D30, D31, D34-D37** | **LIBERI** | — | Pin disponibili per espansioni |
| **D38-D41** | Pulsanti Campana 4 | Input | P1-P4 con `INPUT_PULLUP` |
| **D42, D43** | **LIBERI** | — | 2 pin completamente disponibili |
| **D44-D46** | Motore 3 (Camp. 4) | Output | STEP (D44), DIR (D45), EN (D46) |
| **D47, D48** | **LIBERI** | — | 2 pin completamente disponibili |
| **D50-D53** | Modulo SD Card (SPI) | SPI | `MISO` (D50), `MOSI` (D51), `SCK` (D52), `CS` (D53) |
| **A0-A3** | Pulsanti Campana 1 | Input | P1-P4 con `INPUT_PULLUP` |
| **A4** | Switch Emergenza | Input | Toggle verso GND |
| **A5** | LED Sgancio Fisico | Output | LED segnalazione stato sgancio emergenza |
| **A6-A9** | Pulsanti Campana 2 | Input | P1-P4 con `INPUT_PULLUP` |
| **A10-A13** | Pulsanti Campana 3 | Input | P1-P4 con `INPUT_PULLUP` |
| **A14, A15** | **LIBERI** | — | 2 pin analogici completamente disponibili |

---

## 4. Collegamento Logico: Arduino Mega → Driver (Catodo Comune)

Lo schema è identico per tutti i driver (TB6600 e DM556T). Gli ingressi di controllo
sono **optoisolati**: la corrente di pilotaggio proviene direttamente dai pin del Mega.

```
Arduino Mega                    Driver (TB6600 / DM556T)
+--------------+                +-------------------+
|  Pin STEP    | ────────────→  | PUL+  (STEP+)     |
|  Pin DIR     | ────────────→  | DIR+  (DIR+)      |
|  Pin EN      | ────────────→  | ENA+  (ENA+)      |
|              |                |                   |
|  GND         | ──┬─────────→  | PUL-  (STEP-)     |
|              |   ├─────────→  | DIR-  (DIR-)      |
|              |   └─────────→  | ENA-  (ENA-)      |
+--------------+                +-------------------+
```

> [!TIP]
> I pin `-` (PUL-, DIR-, ENA-) di ciascun driver vanno **tutti** al GND del Mega.
> Usare un unico bus GND robusto (stella di massa) piuttosto che catene daisy-chain.

---

## 5. Alimentazione di Potenza

I driver dei motori stepper possono essere alimentati con alimentatori dedicati oppure mediante alimentatori switching stabilizzati a **24V 10A (240 W)** per l'intero banco campane (1 alimentatore fino a 240 W, 2 alimentatori con rami separati se si supera tale potenza).

| Driver | Tensione Operativa (VDC) | Morsetti Alimentazione | Note |
|--------|--------------------------|------------------------|------|
| **TB6600** (NEMA 17) | 9 – 42 VDC (ottimale: 12 – 24V) | `VCC` / `GND` | Alimentabili a 24V |
| **DM556T** (NEMA 23) | 20 – 50 VDC (ottimale: 24 – 48V) | `+V` / `GND` | Alimentabili a 24V |

---

### ⚡ Alimentazione a 24V DC e Gestione della Potenza

È possibile ed economicamente vantaggioso alimentare i driver con alimentatori stabilizzati **24V DC da 10A (240 Watt)** (es. serie industriale Mean Well o similari).

#### Perché la corrente a 24V è inferiore alla somma delle correnti di targa?
Un errore comune è sommare aritmeticamente le correnti nominali di targa dei motori:

I driver moderni (TB6600 e DM556T) sono regolatori switching di tipo **Step-Down (Chopper PWM)**:
1. La resistenza interna degli avvolgimenti di fase è molto bassa ($1.0 - 2.0\,\Omega$).
2. Per erogare la corrente di fase impostata, il driver applica sul motore una tensione media di soli **$3 - 5\text{ Volt}$**.
3. Il driver preleva corrente a **24V** e la converte con efficienza $\sim 85\%$. La corrente assorbita dalla linea a 24V è quindi circa un terzo della corrente di fase!

#### Bilancio di Potenza a Pieno Regime:
| Driver / Motore | Corrente Fase (DIP) | Potenza Asse (Elettrica + Meccanica) | Quantità | Potenza Totale | Corrente a 24V |
|---|---|---|---|---|---|
| **TB6600 / NEMA 17** (Camp. 5, 6) | 1.5 A RMS | ~18 – 20 W | 2 | **~40 W** | 1.67 A |
| **DM556T / NEMA 23 3Nm** (Camp. 2, 3) | 2.7 A RMS | ~40 – 45 W | 2 | **~90 W** | 3.75 A |
| **DM556T / NEMA 23 1.9Nm** (Camp. 4) | 2.1 A RMS | ~30 W | 1 | **~30 W** | 1.25 A |
| **DM556T / NEMA 23** (Camp. 1) | 2.5 A RMS | ~40 W | 1 | **~40 W** | 1.67 A |
| **TOTALE (6 campane attive)** | — | — | **6** | **~200 W** | **~8.33 A** |

* **Potenza disponibile (1 alimentatore 24V 10A)**: 24V × 10A = **240 W**
* **Potenza massima assorbita**: **~200 W**
* **Margine di sicurezza**: **17%** (l'alimentatore lavora al 83% del suo carico nominale, garantendo bassa temperatura d'esercizio e assenza di trip termici).

---

### 🔌 Schema di Cablaggio con Alimentatore Unico 24V 10A

> [!CAUTION]
> **MAI collegare i driver a catena (Daisy-Chain)**: non portare i fili di alimentazione da un driver al successivo. Le commutazioni PWM ad alta frequenza genererebbero cadute di tensione e disturbi elettromagnetici.
> 
> Utilizzare sempre un **cablaggio a stella** mediante una morsettiera di distribuzione bipolare (+24V e GND).

```
                      ┌──────────────────────────────────────────────┐
                      │    ALIMENTATORE SWITCHING 24V 10A (240W)    │
                      │         [ +V (24V) ]       [ -V (GND) ]      │
                      └──────────────┬───────────────────┬───────────┘
                                     │ Cavo 2.5 mm²      │ Cavo 2.5 mm²
                                     ▼                   ▼
                      ┌──────────────────────────┐┌──────────────────────────┐
                      │ BARRA DISTRIBUZIONE +24V ││ BARRA DISTRIBUZIONE GND  │
                      └──────┬───┬───┬───┬───┬───┘└──────┬───┬───┬───┬───┬───┘
                             │   │   │   │   │   │       │   │   │   │   │   │   Fili 0.75-1.0 mm²
      ┌──────────────────────┘   │   │   │   │   └─┐     │   │   │   │   │   └──┐
      │  ┌───────────────────────┘   │   │   └─┐   │     │   │   │   │   └──┐   │
      │  │  ┌────────────────────────┘   └──┐  │   │     │   │   │   └──┐   │   │   │
      │  │  │                               │  │   │     │   │   └──┐   │   │   │   │
      ▼  ▼  ▼                               ▼  ▼   ▼     ▼   ▼   ▼  ▼   ▼   ▼   ▼   ▼
    ┌──────────┐                          ┌──────────┐   │   │   │  │   │   │   │   │
    │  TB6600  │                          │  DM556T  │   │   │   │  │   │   │   │   │
    │ VCC  GND │                          │  +V  GND │   │   │   │  │   │   │   │   │
    └──┬────┬──┘                          └──┬────┬──┘   │   │   │  │   │   │   │   │
       │    └────────────────────────────────┼────┼──────┘   │   │  │   │   │   │   │
       │                                     │    └──────────┘   │  │   │   │   │   │
       │                                     └───────────────────┼──┘   │   │   │   │
       └─────────────────────────────────────────────────────────┼──────┘   │   │   │
                                                                 │          │   │   │
                                        ┌────────────────────────┴──────────┴───┴─────┐
                                        │ COLLEGAMENTO GND COMUNE VERSO ARDUINO MEGA  │
                                        │       (Pin GND su Arduino Mega 2560)        │
                                        └─────────────────────────────────────────────┘
```

#### Regole fondamentali per il cablaggio a 24V:
1. **GND comune obbligatorio con Arduino**: Il polo negativo (GND / `-V`) dell'alimentatore a 24V deve essere collegato a uno dei pin **GND di Arduino Mega**. Questo è indispensabile per chiudere il circuito di riferimento dei segnali logici `STEP`, `DIR` ed `EN`.
2. **Sezione dei conduttori**:
   * Dorsale principale (dall'alimentatore alla morsettiera di distribuzione): cavo unipolare da **2.5 mm²** (adatto a correnti fino a 15–20A).
   * Derivazioni individuali (dalla morsettiera a ogni singolo driver): cavi da **0.75 - 1.0 mm²**.
3. **Alimentatore stabilizzato DC**: Usare esclusivamente alimentatori in corrente continua stabilizzata (**DC**), mai trasformatori in alternata pura (AC).
4. **DIP Switch "Half Current" attivato**:
   * Driver DM556T: impostare `SW4 = OFF` (Half Current). Quando la campana è ferma (in `RIPOSO` o a `BICCHIERE`), la corrente di fase si dimezza automaticamente, riducendo l'assorbimento dell'intero asse a soli 3–5 Watt.
5. **Arduino Mega indipendente**: Il Mega viene alimentato separatamente via USB dal PC o tramite jack DC esterno (7–9V), mai dall'uscita di potenza a 24V.
6. **MAI scollegare i motori sotto tensione**: Spegnere sempre l'alimentatore a 24V prima di scollegare o collegare i cavi a 4 poli dei motori passo-passo (scollegare una fase sotto carico distruggerebbe i MOSFET del driver).

---

## 6. Configurazione DIP Switch — TB6600 (Campane 1, 5, 6)

### A. Microstepping (SW1/SW2/SW3)

Il firmware usa `MICROSTEPPING = 8` (modificabile via GUI/seriale). Con NEMA 17 a
200 passi/giro → **1600 impulsi/giro**.

| Microstep | Impulsi/giro | SW1 | SW2 | SW3 |
|-----------|--------------|-----|-----|-----|
| 1 | 200 | ON | ON | ON |
| 2/A | 400 | ON | OFF | ON |
| 4 | 800 | ON | OFF | OFF |
| **8** | **1600** | **OFF** | **ON** | **OFF** |
| 16 | 3200 | OFF | OFF | ON |

### B. Corrente (SW4/SW5/SW6)

Impostare in base alla targhetta del motore. Esempio per 1.5 A/fase:

| Corrente (A) | Picco (A) | SW4 | SW5 | SW6 |
|---|---|---|---|---|
| **1.5** | **1.7** | **ON** | **ON** | **OFF** |

---

## 7. Configurazione DIP Switch — DM556T (Campane 2, 3, 4)

### A. Microstepping (SW5-SW8)

Stesso microstepping 8 → **1600 impulsi/giro** per NEMA 23 a 200 passi/giro:

| Pulse/rev | Microstep | SW5 | SW6 | SW7 | SW8 |
|---|---|---|---|---|---|
| 400 | 2 | OFF | ON | ON | ON |
| 800 | 4 | ON | OFF | ON | ON |
| **1600** | **8** | **OFF** | **OFF** | **ON** | **ON** |
| 3200 | 16 | ON | ON | OFF | ON |

### B. Corrente di Fase (SW1-SW3)

Per **NEMA 23 3 Nm** (tipico ~2.8 A/fase):
| Corrente RMS | Corrente Picco | SW1 | SW2 | SW3 |
|---|---|---|---|---|
| **2.7 A** | **3.2 A** | **OFF** | **ON** | **OFF** |

Per **NEMA 23 1.9 Nm** (tipico ~2.0 A/fase):
| Corrente RMS | Corrente Picco | SW1 | SW2 | SW3 |
|---|---|---|---|---|
| **2.1 A** | **2.5 A** | **ON** | **ON** | **OFF** |

> [!TIP]
> Consultare sempre la serigrafia stampata sul case del proprio DM556T per la tabella
> precisa, perché varia leggermente tra produttori.

### C. Corrente a Riposo (SW4)

- **`SW4 = OFF`** (Half Current, consigliato): la corrente viene dimezzata quando il
  motore è fermo, riducendo il riscaldamento.
- `SW4 = ON` (Full Current): mantiene la corrente al 100% anche a motore fermo.

---

## 8. Collegamento Motori → Driver

### NEMA 17 (4 fili, bipolare) → TB6600

| TB6600 | Motore |
|--------|--------|
| A+ | Fase A, filo 1 |
| A- | Fase A, filo 2 |
| B+ | Fase B, filo 1 |
| B- | Fase B, filo 2 |

### NEMA 23 (4 fili, bipolare) → DM556T

| DM556T | Motore |
|--------|--------|
| A+ | Fase A, filo 1 |
| A- | Fase A, filo 2 |
| B+ | Fase B, filo 1 |
| B- | Fase B, filo 2 |

### Identificazione delle fasi con multimetro

1. Impostare il tester su **resistenza (Ω)** o **continuità (beep)**
2. Provare a coppie: se la resistenza è bassa (0.5-3.0 Ω), sono la stessa fase
3. Se il motore gira al contrario, invertire i fili di **una sola** fase

---

## 9. Pulsanti e LED di Stato

### Pulsanti Fisici (4 per campana, 24 in totale)

Tutti i pulsanti sono collegati con configurazione semplice verso GND:
- **Un terminale al pin designato su Arduino Mega**
- **L'altro terminale al GND comune (stella di massa)**
- Il firmware attiva internamente la resistenza di `INPUT_PULLUP` su ogni pin: nessuna resistenza esterna richiesta.

Ordine standard dei pulsanti su ciascun pannello:
| Pulsante | Funzione | Azione |
|----------|----------|--------|
| **P1** | **DISTESA** | Avvia oscillazione continua a regime (suono a distesa) |
| **P2** | **SALITA** | Porta la campana ad oscillare fino alla posizione a bicchiere |
| **P3** | **CONCERTO** | Singola mezza oscillazione con arresto a bicchiere opposto |
| **P4** | **CALATA** | Frena la campana fino all'arresto a riposo (ore 6) |

### LED di Stato (Gestione Esclusiva via GUI)

I 4 LED di stato per ciascuna campana **non sono collegati fisicamente ad Arduino**, ma vengono riprodotti graficamente dall'interfaccia **GUI Python** sia in modalità online (con Arduino collegato via USB) che in modalità offline (simulatore).

Questo comporta notevoli vantaggi:
1. **Prestazioni Arduino ottimizzate**: nessun ciclo macchina sprecato per cicli di lampeggio / toggle pin dei 24 LED.
2. **24 Pin digitali liberati**: i pin del Mega rimangono liberi per future espansioni o sensori.
3. **Cablaggio semplificato**: non occorre saldare 24 resistenze e 24 LED con i relativi fasci di cavi.

I colori visualizzati nella GUI per ciascun tasto/fase rimangono coerenti:
- 🟢 **Verde**: DISTESA (attivo durante salita distesa, discesa distesa, regime distesa)
- 🟠 **Arancione**: SALITA (attivo durante la manovra di salita a bicchiere)
- 🔵 **Azzurro**: CONCERTO (attivo durante l'esecuzione del tocco a concerto)
- 🔴 **Rosso**: CALATA (attivo durante la fase di frenatura/smorzamento)

---

## 10. Switch di Sgancio Emergenza e LED

- **Switch a levetta (toggle)**: tra pin **A4** e **GND**
  - Aperto = funzionamento normale
  - Chiuso = **tutti e 6** i motori sganciati (bobine disalimentate)
- **LED sgancio**: **A5** → R 220Ω → anodo → catodo a GND
  - Lampeggio veloce = errore / troppo presto per riagganciare
  - Lampeggio lento = azzeramento in corso
  - Fisso = pronto al riaggancio

---

## 11. Buzzer

Pin **D9** → un terminale del buzzer passivo, l'altro a GND.
Il buzzer è **condiviso** tra tutte e 6 le campane. Ogni campana ha la propria frequenza
di tocco:

| Campana | Nota | Frequenza |
|---------|------|-----------|
| 1 (Idx 0) | LA5 | 880 Hz |
| 2 (Idx 1) | LA4 | 440 Hz |
| 3 (Idx 2) | DO5 | 523 Hz |
| 4 (Idx 3) | RE5 | 587 Hz |
| 5 (Idx 4) | SOL5 | 784 Hz |
| 6 (Idx 5) | SI5 | 988 Hz |

---

## 12. Logica del Pin ENABLE (ENA)

La polarità ENA è la stessa per TB6600 e DM556T:

| Stato | ENA+ | Effetto |
|-------|------|---------|
| Funzionamento normale | **LOW** (0V) | Motore alimentato, in coppia |
| Sgancio emergenza | **HIGH** (5V) | Motore disalimentato, gira libero |

> [!CAUTION]
> **Verificare SEMPRE la polarità ENA sul banco prima del collaudo finale con la
> campana montata**: collegare il motore, dare alimentazione, e verificare che:
> - Con switch sgancio in posizione normale → motore bloccato
> - Con switch sgancio attivato → motore libero di ruotare a mano
>
> Se il comportamento è invertito, la sicurezza NON funziona. Non procedere.

---

## 13. Checklist di Collaudo — Prima Accensione

### Fase 1: Verifica segnali logici (senza motori)

1. Collegare **solo** i segnali STEP/DIR/EN di tutti i driver al Mega (senza motori)
2. Alimentare il Mega via USB
3. Per ogni driver: verificare che il LED PWR si accenda e ALARM resti spento
4. Caricare il firmware: `pio run -e ebells26_mega -t upload`
5. Avviare la GUI (`python gui_campanile.py`): verificare che si connetta e crei dinamicamente i riquadri per le **6 campane** tramite il protocollo binario ad alta efficienza.

### Fase 2: Verifica polarità ENA (una campana alla volta)

Per ogni campana (partendo dalla 1):
1. Spegnere tutto
2. Collegare il motore e l'alimentazione DC al driver corrispondente
3. Riaccendere
4. Switch sgancio in posizione "normale": verificare motore bloccato
5. Attivare switch sgancio: verificare motore libero + LED A5 lampeggia

### Fase 3: Test di oscillazione (una campana alla volta)

1. Disattivare lo sgancio
2. Premere il pulsante **P1 (SALITA)** di ciascuna campana, uno alla volta
3. Verificare che il motore inizi a oscillare con ampiezza crescente
4. Premere **P3 (CALATA)** e verificare lo smorzamento fino al riposo
5. Testare **P2 (CONCERTO)** e **P4 (DISTESA)**

### Fase 4: Test simultaneo

1. Avviare 2-3 campane contemporaneamente con P1
2. Verificare che non ci siano interferenze tra i motori
3. Verificare che lo sgancio di emergenza fermi **tutte** le campane

### Fase 5: Test GUI

1. Lanciare `python gui_campanile.py`
2. Verificare che la GUI rilevi 6 campane
3. Testare i comandi dalla GUI e verificare la corrispondenza con l'hardware

---

## 14. Suggerimenti per il Cablaggio

1. **Etichettare tutti i cavi**: con 6 driver, 24 pulsanti e 24 LED, un errore di
   cablaggio può essere difficile da trovare. Etichettare ogni filo con il nome del
   pin e la campana a cui appartiene.

2. **Morsettiere a blocchi**: usare morsettiere con vite per raggruppare i collegamenti
   GND (stella di massa) piuttosto che splice/saldature volanti.

3. **Lunghezza cavi STEP/DIR**: mantenere i cavi dei segnali STEP e DIR il più corti
   possibile (max 30-50 cm) per evitare interferenze. Se servono cavi più lunghi,
   considerare cavi schermati.

4. **Sezione cavi motore**: i cavi delle fasi motore trasportano correnti di 1.5-3 A.
   Usare sezione adeguata (minimo AWG 22 per NEMA 17, AWG 18-20 per NEMA 23).

5. **Separazione potenza/segnale**: evitare di far correre i cavi di segnale (STEP/DIR)
   paralleli e vicini ai cavi di potenza del motore. L'induzione magnetica può causare
   passi persi.