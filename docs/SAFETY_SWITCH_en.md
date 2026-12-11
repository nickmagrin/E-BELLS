# Physical Emergency Release Switch — Implementation Guide

Currently, the emergency release switch on **pin `A4`** (`PIN_SWITCH_EMERGENZA` in `src/main.cpp`) is a **software-only input**: the Arduino Mega reads `A4` and disables the stepper drivers by setting `EN = HIGH`. If the Arduino freezes or loses sync, the software switch cannot release the bells.

This guide explains how to upgrade it to a **true physical disconnect** that cuts motor power immediately while keeping the Arduino Mega, status LED (`A5`), and GUI synchronized.

---

## 1. Recommended Hardware

Choose one of the following (your 6-bell system draws up to **~8.3 A @ 24V** at full load, so size power contacts for **≥ 15–20 A DC**):

* **Option A — DPST (2-Pole) Latching Emergency Stop Switch** *(simplest)*
  * A single mushroom E-stop switch with **2 electrically isolated contacts**:
    * **Pole 1 (Power, NC, ≥ 15–20 A DC):** Cuts the `+24V` supply to the drivers.
    * **Pole 2 (Signal, NO or NC):** Signals `A4` on the Arduino Mega.
* **Option B — Single-Pole Switch + 24V DC Relay / Contactor** *(best if using a smaller panel switch)*
  * A small panel toggle/E-stop switch powers the coil of a **24V DC relay/contactor** (contacts rated **≥ 15–20 A DC**).
  * Use a **DPDT/DPST relay** (one pole for `+24V` driver power, one pole for `A4`), or a 2-pole panel switch.
  * *If using a relay coil, add a flyback diode (e.g., `1N4007`) across the 24V coil terminals (cathode to `+24V`, anode to `GND`).*

---

## 2. Wiring Diagram

Cut **only the `+24V` rail** between the 24V PSU and the `+24V DISTRIBUTION BUS` feeding the TB6600 and DM556T drivers. Keep the Mega powered via USB (or its own 5V/12V supply) so it can reset bell states and drive the release LED (`A5`) and GUI.

```text
  24V 10A PSU
  +-------------------+
  |  +V (24V)         |----[ Pole 1: E-Stop / Relay Contact (>= 15-20A DC) ]----> +24V DISTRIBUTION BUS (Drivers)
  |  -V (GND)         |----------------------------------------------------------> GND DISTRIBUTION BUS (Drivers + Mega GND)
  +-------------------+

  Arduino Mega 2560
  +-------------------+
  |  Pin A4 (PULLUP)  |----[ Pole 2: Isolated Signal Contact ]-------------------> Mega GND
  |  Pin A5 (LED)     |----[ 220-330 Ohm ]---[>|]--------------------------------> Mega GND
  +-------------------+
```

> [!CAUTION]
> **Critical Electrical Rules:**
> 1. **NEVER cut `GND`:** Breaking the common `GND` while USB or logic signals are connected can back-feed current through the Arduino I/O pins and damage the board. Always switch the **`+24V`** line.
> 2. **NEVER switch motor phase wires (`A+`, `A-`, `B+`, `B-`):** Disconnecting a stepper motor coil while the driver is powered creates high-voltage inductive spikes that can **destroy** TB6600 and DM556T drivers.
> 3. **Keep Pole 1 and Pole 2 isolated:** Never connect 24V directly to `A4`. Pole 2 must only connect `A4` to `GND`.

---

## 3. Firmware Update (`src/main.cpp`)

In `src/main.cpp`, `aggiornaSwitchEmergenza()` is currently written for a **momentary pushbutton** (each press to `LOW` toggles between `eseguiSgancio()` and `eseguiRiagancio()`).

If you install a **latching** E-stop or toggle switch (which stays `LOW` while released/engaged and returns `HIGH` when reset), update `aggiornaSwitchEmergenza()` to follow the **switch level** instead of toggling on edges (while keeping the 5-second `ATTESA_SGANCIO_MS` safety cooldown before re-engaging):

```cpp
// Reads the physical latching emergency switch (LOW = released/emergency, HIGH = normal)
static void aggiornaSwitchEmergenza() {
    static bool          raw        = HIGH;
    static bool          confermato = HIGH;
    static unsigned long tCambio    = 0;
    bool lettura = digitalRead(PIN_SWITCH_EMERGENZA);
    unsigned long now = millis();

    if (lettura != raw) { raw = lettura; tCambio = now; }
    if ((now - tCambio) >= 50UL && raw != confermato) {
        confermato = raw;
        if (confermato == LOW && !motoreSganciato) {
            eseguiSgancio();
        }
    }

    // Re-engage only when the switch is returned to HIGH and the cooldown has elapsed
    if (confermato == HIGH && motoreSganciato) {
        if (now - tSgancio >= ATTESA_SGANCIO_MS) {
            eseguiRiagancio();
        } else if (!ledSgancioErrore) {
            ledSgancioErrore = true;
            ledSgancioErroreFine = now + 1800UL;
        }
    }
}
```

---

## 4. Verification Checklist

1. **Power off 24V**, keep USB connected to the Mega, and flip the E-stop switch:
   * Confirm `A4` reads `LOW` and `PIN_LED_SGANCIO` (`A5`) blinks / lights up.
   * Confirm the GUI shows the emergency release state.
2. **Power on 24V** with E-stop engaged:
   * Measure `0 V` on the `+24V DISTRIBUTION BUS` (drivers completely unpowered, motor shafts spin freely by hand).
3. **Reset the E-stop** (after 5 seconds):
   * Confirm `+24V` returns to the distribution bus, drivers power up, and `eseguiRiagancio()` re-enables the bells in `RIPOSO`.
