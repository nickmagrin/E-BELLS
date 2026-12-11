# Complete Wiring Guide — Hardware Mapping on Arduino Mega 2560

Comprehensive guide for hardware connections across all belfry bells,
controlled by a single **Arduino Mega 2560** board. Each bell has its own dedicated
stepper driver and push-button panel (4 physical buttons).

> [!NOTE]
> **Status LEDs**: Bell status LEDs are displayed **exclusively in the Python GUI** (both in online mode connected to Arduino and in simulated offline mode). This architecture eliminates microcontroller calculation/I-O overhead on the Arduino Mega, frees up dozens of digital pins, and prevents any pin shortages. The only physical LED on the control panel is the **Emergency Release LED** (pin **A5**).

> [!IMPORTANT]
> **Source of Truth: The Code** — `src/main.cpp`, `include/campane.h`, `lib/Pulsanti/pulsanti.h`.
> If this guide ever diverges from the firmware, **the firmware is correct**.

---

## 📦 Required Bill of Materials (Hardware BOM)

> [!NOTE]
> **Dynamically Calculated Bill of Materials**: This materials list automatically reflects the current belfry configuration (currently **6 bells / 6 stepper motors** configured).

| Category | Component / Material | Quantity | Technical Specifications & Notes |
|---|---|:---:|---|
| **Controller** | **Arduino Mega 2560 R3** (ATmega2560 @ 16 MHz) | **1** | Central MCU (54 digital pins, 16 analog pins) |
| **PC Interface** | **USB 2.0 Cable Type A – Type B** | **1** | Serial telemetry @ 115200 baud & firmware upload |
| **Stepper Motors** | **NEMA 17 Stepper Motor** (1.8°, 200 steps/rev) | **3** | Bells: Bell 2 (4:1 red.), Bell 5 (4:1 red.), Bell 6 (4:1 red.) |
| **Stepper Motors** | **NEMA 23 Stepper Motor** (1.9 – 3.0 Nm holding torque) | **3** | Bells: Bell 1 (2:1 red.), Bell 3 (2:1 red.), Bell 4 (2:1 red.) |
| **Motor Drivers** | **TB6600 Driver** (up to 4.0A peak, optocoupled) | **3** | 1 dedicated driver per NEMA 17 motor |
| **Motor Drivers** | **DM556T Digital Driver** (DSP up to 5.6A peak) | **3** | 1 dedicated driver per NEMA 23 motor |
| **Control Inputs** | **NO (Normally Open) Panel Pushbuttons** | **24** | 4 physical buttons per bell (P1..P4) |
| **Safety** | **Emergency Stop Mushroom Switch** | **1** | Immediate emergency motor disengagement |
| **Indicator LED** | **5 mm Red LED with 220–330 Ω Resistor** | **1** | Hardware Emergency Release indicator (pin A5) |
| **Power Supply** | **24V DC 10A Switching Power Supply (240W)** | **1** | Full-load power consumption: ~195 W (~8.12 A @ 24V) |
| **24V Power Wiring** | **Single-Core Flexible Cable 2.5 mm²** | ~3–5 m | PSU connection to distribution bus bars |
| **Motor Phase Wiring**| **4-Core Cable 0.75 – 1.0 mm²** | **6 runs** | Driver outputs (A+, A-, B+, B-) to stepper motors |
| **Logic Signal Wiring**| **Flexible Wires 0.22 – 0.35 mm² (AWG 22–24)** | **18 lines** | STEP, DIR, EN signals from Arduino Mega to drivers |
| **Pushbutton Wiring** | **Flexible Wires 0.22 mm² (AWG 24)** | **24 lines** | Pushbuttons to Arduino digital pins / common GND |
| **Terminal Blocks** | **Bipolar Distribution Bars / Terminal Blocks** | **2 (or 4)**| Star +24V distribution and unified common GND bus |
| **Timing Drives** | **Toothed Pulleys and Timing Belts (HTD or GT2)** | **6 pairs** | Reduction pulleys and belts for bell shafts |
| **Mechanical Flanges**| **Flanged Ball Bearings (KP/KFL or radial)** | **12** | Pivot shaft bearing supports for each bell |

### 💡 Sizing Summary for 6 Bells:
* **Motors (6 total)**: 3× NEMA 17 and 3× NEMA 23.
* **Drivers (6 total)**: 3× TB6600 and 3× DM556T powered at 24V DC.
* **Pushbuttons (24 total)**: 4 physical buttons per bell (P1..P4) + 1 emergency stop switch.
* **Power Supply**: 1× 24V 10A (240W) switching PSU for an estimated full-load consumption of **~195 W** (~8.12 A @ 24V).

---

## 1. Bell Overview

| Idx | Bell Name | Motor | Torque | Driver | Reduction | Notes |
|-----|-----------|-------|--------|--------|-----------|-------|
| 0 | Bell 1 | NEMA 17 | — | TB6600 | 4:1 | Tested |
| 1 | Bell 2 (large) | NEMA 23 | 3 Nm | DM556T | 2:1 | Tested |
| 2 | Bell 3 | NEMA 23 | 3 Nm | DM556T | 2:1 | Active |
| 3 | Bell 4 | NEMA 23 | 1.9 Nm | DM556T | 2:1 | Active |
| 4 | Bell 5 | NEMA 17 | — | TB6600 | 4:1 | Active |
| 5 | Bell 6 | NEMA 17 | — | TB6600 | 4:1 | Active |

---

## 2. Complete Pinout Mapping — Arduino Mega 2560

### 🔔 Bell 1 (Idx 0) — NEMA 17 + TB6600, 4:1 reduction

| Function | Mega Pin | Destination | Notes |
|---|---|---|---|
| STEP | **D2** | TB6600 `PUL+` (`PUL-` to GND) | Step pulse |
| DIR | **D5** | TB6600 `DIR+` (`DIR-` to GND) | Direction signal |
| EN | **D8** | TB6600 `ENA+` (`ENA-` to GND) | Emergency release |
| Button P1 (SWING) | **A0** | Button to GND | `INPUT_PULLUP` |
| Button P2 (RAISE) | **A1** | Button to GND | `INPUT_PULLUP` |
| Button P3 (CONCERT) | **A2** | Button to GND | `INPUT_PULLUP` |
| Button P4 (LOWER) | **A3** | Button to GND | `INPUT_PULLUP` |
| *LEDs P1..P4* | *GUI only*| On-screen virtual LEDs | No physical pin |

---

### 🔔 Bell 2 (Idx 1) — NEMA 23 3 Nm + DM556T, 2:1 reduction

| Function | Mega Pin | Destination | Notes |
|---|---|---|---|
| STEP | **D10** | DM556T `PUL+` (`PUL-` to GND) | `PIN_STEP[1]` |
| DIR | **D12** | DM556T `DIR+` (`DIR-` to GND) | `PIN_DIR[1]` |
| EN | **D11** | DM556T `ENA+` (`ENA-` to GND) | `PIN_EN[1]` |
| Button P1 (SWING) | **A6** | Button to GND | `INPUT_PULLUP` |
| Button P2 (RAISE) | **A7** | Button to GND | `INPUT_PULLUP` |
| Button P3 (CONCERT) | **A8** | Button to GND | `INPUT_PULLUP` |
| Button P4 (LOWER) | **A9** | Button to GND | `INPUT_PULLUP` |
| *LEDs P1..P4* | *GUI only*| On-screen virtual LEDs | No physical pin |

---

### 🔔 Bell 3 (Idx 2) — NEMA 23 3 Nm + DM556T, 2:1 reduction

| Function | Mega Pin | Destination | Notes |
|---|---|---|---|
| STEP | **D3** | DM556T `PUL+` (`PUL-` to GND) | `PIN_STEP[2]` |
| DIR | **D4** | DM556T `DIR+` (`DIR-` to GND) | `PIN_DIR[2]` |
| EN | **D6** | DM556T `ENA+` (`ENA-` to GND) | `PIN_EN[2]` |
| Button P1 (SWING) | **A10** | Button to GND | `INPUT_PULLUP` |
| Button P2 (RAISE) | **A11** | Button to GND | `INPUT_PULLUP` |
| Button P3 (CONCERT) | **A12** | Button to GND | `INPUT_PULLUP` |
| Button P4 (LOWER) | **A13** | Button to GND | `INPUT_PULLUP` |
| *LEDs P1..P4* | *GUI only*| On-screen virtual LEDs | No physical pin |

---

### 🔔 Bell 4 (Idx 3) — NEMA 23 1.9 Nm + DM556T, 2:1 reduction

| Function | Mega Pin | Destination | Notes |
|---|---|---|---|
| STEP | **D44** | DM556T `PUL+` (`PUL-` to GND) | `PIN_STEP[3]` |
| DIR | **D45** | DM556T `DIR+` (`DIR-` to GND) | `PIN_DIR[3]` |
| EN | **D46** | DM556T `ENA+` (`ENA-` to GND) | `PIN_EN[3]` |
| Button P1 (SWING) | **D38** | Button to GND | `INPUT_PULLUP` |
| Button P2 (RAISE) | **D39** | Button to GND | `INPUT_PULLUP` |
| Button P3 (CONCERT) | **D40** | Button to GND | `INPUT_PULLUP` |
| Button P4 (LOWER) | **D41** | Button to GND | `INPUT_PULLUP` |
| *LEDs P1..P4* | *GUI only*| On-screen virtual LEDs | No physical pin |

---

### 🔔 Bell 5 (Idx 4) — NEMA 17 + TB6600, 4:1 reduction

| Function | Mega Pin | Destination | Notes |
|---|---|---|---|
| STEP | **D26** | TB6600 `PUL+` (`PUL-` to GND) | `PIN_STEP[4]` |
| DIR | **D27** | TB6600 `DIR+` (`DIR-` to GND) | `PIN_DIR[4]` |
| EN | **D32** | TB6600 `ENA+` (`ENA-` to GND) | `PIN_EN[4]` |
| Button P1 (SWING) | **D14** | Button to GND | `INPUT_PULLUP` |
| Button P2 (RAISE) | **D15** | Button to GND | `INPUT_PULLUP` |
| Button P3 (CONCERT) | **D16** | Button to GND | `INPUT_PULLUP` |
| Button P4 (LOWER) | **D17** | Button to GND | `INPUT_PULLUP` |
| *LEDs P1..P4* | *GUI only*| On-screen virtual LEDs | No physical pin |

---

### 🔔 Bell 6 (Idx 5) — NEMA 17 + TB6600, 4:1 reduction

| Function | Mega Pin | Destination | Notes |
|---|---|---|---|
| STEP | **D33** | TB6600 `PUL+` (`PUL-` to GND) | `PIN_STEP[5]` |
| DIR | **D49** | TB6600 `DIR+` (`DIR-` to GND) | `PIN_DIR[5]` |
| EN | **D7** | TB6600 `ENA+` (`ENA-` to GND) | `PIN_EN[5]` |
| Button P1 (SWING) | **D24** | Button to GND | `INPUT_PULLUP` |
| Button P2 (RAISE) | **D25** | Button to GND | `INPUT_PULLUP` |
| Button P3 (CONCERT) | **D28** | Button to GND | `INPUT_PULLUP` |
| Button P4 (LOWER) | **D29** | Button to GND | `INPUT_PULLUP` |
| *LEDs P1..P4* | *GUI only*| On-screen virtual LEDs | No physical pin |

---

### 🎛️ Shared Common Services

| Function | Mega Pin | Destination | Notes |
|---|---|---|---|
| Passive Buzzer | **D9** | Buzzer + terminal to GND | Acoustic strikes for all bells |
| Emergency Release Switch | **A4** | Toggle switch to GND | Affects **all bells** simultaneously |
| Release Status LED | **A5** | LED + 220Ω resistor to GND | Sole physical LED on control panel |
| OLED 0.96" Display (I²C) | **D20 (SDA), D21 (SCL)** | OLED `SDA` / `SCL` (`VCC` 5V, `GND`) | Local operator interface (`U8g2`) |
| OLED Control Buttons (B1..B4) | **D18, D19, D22, D23** | Buttons to GND (`INPUT_PULLUP`) | Context-sensitive softkeys (GUI-configurable) |
| SD Card Module (SPI) | **D50–D53** | `MISO` (D50), `MOSI` (D51), `SCK` (D52), `CS` (D53) | Autonomous `.ebc` recording storage |
| **Common GND** | **GND (Mega)** | Central star ground | Common to Mega and all drivers |
| Serial (USB/GUI) | **D0, D1** | Reserved | Communication with Python GUI |

---

## 3. Logic Wiring: Arduino Mega → Drivers (Common Cathode)

The wiring scheme is identical for TB6600 and DM556T drivers. Control inputs are
**optocoupled**: driving current flows directly from Arduino Mega pins.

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
> The negative terminals (PUL-, DIR-, ENA-) on every driver must **all** connect to Arduino Mega GND.
> Always implement a solid star ground bus rather than daisy-chaining ground wires.

---

## 4. Power Supply & 24V DC Distribution

Stepper drivers are powered via a regulated industrial **24V 10A (240W)** switching power supply.

| Driver | Operating Voltage (VDC) | Power Terminals | Notes |
|--------|--------------------------|-----------------|-------|
| **TB6600** (NEMA 17) | 9 – 42 VDC (optimal: 12 – 24V) | `VCC` / `GND` | Powered at 24V DC |
| **DM556T** (NEMA 23) | 20 – 50 VDC (optimal: 24 – 48V) | `+V` / `GND` | Powered at 24V DC |

### Why Current at 24V is Much Lower Than Nominal Motor Phase Currents:
Modern stepper drivers act as high-efficiency **Step-Down Switching Regulators (PWM Choppers)**:
1. Motor phase winding internal resistance is very low ($1.0 - 2.0\,\Omega$).
2. To deliver configured phase current, the driver applies an average voltage of only **$3 - 5\text{ V}$**.
3. The driver draws power at **24V** with $\sim 85\%$ efficiency. Current drawn from the 24V rail is therefore roughly one-third of the motor phase current.

### Full-Load Power Balance:
* **TB6600 / NEMA 17** (Bells 5, 6): 2× ~20W = **~40 W** (1.67 A @ 24V)
* **DM556T / NEMA 23 3Nm** (Bells 2, 3): 2× ~45W = **~90 W** (3.75 A @ 24V)
* **DM556T / NEMA 23 1.9Nm** (Bell 4): 1× ~30W = **~30 W** (1.25 A @ 24V)
* **DM556T / NEMA 23** (Bell 1): 1× ~40W = **~40 W** (1.67 A @ 24V)
* **TOTAL (6 active bells)**: **~200 W** (~8.33 A @ 24V)
* **Available Capacity (1× 24V 10A PSU)**: 24V × 10A = **240 W**
* **Safety Margin**: **17% headroom** (load operates below 85% capacity, ensuring cool running temperatures).

---

## 5. Star Ground & 24V Wiring Diagram

> [!CAUTION]
> **NEVER daisy-chain driver power connections**: High-frequency PWM switching induces voltage spikes and electrical noise across chained drivers. Always use star distribution via dedicated terminal blocks.

```
                      ┌──────────────────────────────────────────────┐
                      │    SWITCHING POWER SUPPLY 24V 10A (240W)    │
                      │         [ +V (24V) ]       [ -V (GND) ]      │
                      └──────────────┬───────────────────┬───────────┘
                                     │ Cable 2.5 mm²     │ Cable 2.5 mm²
                                     ▼                   ▼
                      ┌──────────────────────────┐┌──────────────────────────┐
                      │  +24V DISTRIBUTION BUS   ││   GND DISTRIBUTION BUS   │
                      └──────┬───┬───┬───┬───┬───┘└──────┬───┬───┬───┬───┬───┘
                             │   │   │   │   │   │       │   │   │   │   │   │   Wires 0.75-1.0 mm²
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
                                        │     COMMON GND CONNECTION TO ARDUINO MEGA   │
                                        │         (GND pin on Arduino Mega 2560)      │
                                        └─────────────────────────────────────────────┘
```

---

## 6. DIP Switch Settings

### TB6600 (Bells 1, 5, 6)
* **Microstepping (SW1/SW2/SW3)**: 8 microsteps $\to$ **1600 pulses/rev** (`OFF`, `ON`, `OFF`).
* **Current (SW4/SW5/SW6)**: Set to 1.5A RMS / 1.7A Peak (`ON`, `ON`, `OFF`).

### DM556T (Bells 2, 3, 4)
* **Microstepping (SW5-SW8)**: 8 microsteps $\to$ **1600 pulses/rev** (`OFF`, `OFF`, `ON`, `ON`).
* **Phase Current (SW1-SW3)**:
  * NEMA 23 3 Nm: 2.7A RMS / 3.2A Peak (`OFF`, `ON`, `OFF`).
  * NEMA 23 1.9 Nm: 2.1A RMS / 2.5A Peak (`ON`, `ON`, `OFF`).
* **Idle Current (SW4)**: `SW4 = OFF` (Half Current). Automatically halves phase current when bell is at rest.

---

## 7. Pushbuttons & Emergency Cutoff

### Physical Pushbuttons:
* Connect between the specified Arduino pin and common GND.
* `INPUT_PULLUP` is active inside firmware; external resistors are not required.
* Functions:
  * **P1**: Continuous Peal (Distesa)
  * **P2**: Raise to Top (Salita)
  * **P3**: Concert / Inverted Chime (Concerto)
  * **P4**: Controlled Braking to Rest (Calata)

### Emergency Cutoff Switch & LED:
* Toggle switch connected between pin **A4** and **GND**.
* Status LED connected to pin **A5** via 220Ω resistor to GND:
  * Fast blink: safety error / too early to re-engage
  * Slow blink: zero re-calibration in progress
  * Solid: ready to re-engage
