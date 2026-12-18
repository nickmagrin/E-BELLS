# Implementation Plan: 0.96" OLED Screen, 4 Control Buttons & SD Module

This document outlines the step-by-step plan to add a local operator interface (**0.96" I²C OLED**, **4 navigation buttons**, and an **SPI SD card module** for `.ebells` recordings) to **EBells26**.

---

## Phase 1 — Electronics, Pinout & Wiring Interface (GUI + Docs)

Before writing control logic, define the exact hardware connections and reflect them in the Python wiring UI.

### 1.1 Hardware Components
* **Display:** 0.96" OLED (`SSD1306`, `128×64`, I²C).
* **Navigation Buttons (4×):** Tactile NO pushbuttons (`UP`, `DOWN`, `OK`, `BACK`), wired to `GND` using `INPUT_PULLUP`.
* **Storage:** MicroSD / SD Card Module (SPI, 5V-tolerant with onboard 3.3V regulator and level shifter).

### 1.2 Pin Mapping & Critical Conflict Check (Arduino Mega 2560)
* **OLED (I²C):**
  * `SDA` → **`D20`** *(currently free)*
  * `SCL` → **`D21`** *(currently free)*
* **4 Screen Buttons:**
  * Pins: **`D18`, `D19`, `D22`, `D23`** (configurable from the GUI and stored in EEPROM, just like bell pins).
* **SD Card Module (Hardware SPI):**
  * `MISO` → **`D50`**, `MOSI` → **`D51`**, `SCK` → **`D52`**, `CS` → **`D53`**
  * **CONFLICT RESOLVED:** In `src/main.cpp` (`GRUPPI_DEFAULT[5]`) and `docs/WIRING_en.md`, **Bell 6's 4 physical buttons** currently use **`D50, D51, D52, D53`**.
  * **Action:** Relocate Bell 6's 4 buttons to **`D24, D25, D28, D29`**, keeping them configurable from the GUI/EEPROM like all other bells, and update `GRUPPI_DEFAULT`, EEPROM pin defaults, and wiring docs.

### 1.3 Tasks
- [x] Finalize exact pin assignments (`D24, D25, D28, D29` for Bell 6; `D18, D19, D22, D23` for OLED buttons).
- [x] Extend firmware EEPROM/serial pin configuration (`SETPIN`/`GETPINS` or dedicated OLED pin command) so both Bell 6 and OLED button pins remain GUI-configurable.
- [x] Update `ui/widgets/arduino_mega_view.py` and `ui/dialogs/wiring_dialog.py` to display the OLED (`D20/D21`), 4 menu buttons, SD module (`D50–D53`), and updated Bell 6 pins.
- [x] Update `docs/WIRING_en.md` and `docs/CABLAGGIO.md` with the new pinout and BOM entries.

---

## Phase 2 — GUI OLED Mirror / Simulator Widget

Build a virtual OLED screen in the Python GUI so you can see exactly what the hardware screen will display (similar to the virtual bell canvas and virtual LEDs).

### 2.1 Architecture & Main Window Layout
* **Main Window Layout (`main_window.py`):**
  * Arrange the **6 bell panels in 2 rows (3 + 3)**: 3 bells in `fila_sopra_layout` and 3 bells in `fila_sotto_layout`.
  * Place the **Virtual OLED Panel** directly **aside the 6 bells** (on the right side of `layout_master`), always visible at startup without opening a separate dialog.
* **New Widget (`ui/widgets/oled_widget.py`):**
  * Renders a crisp `128×64` monochrome (or blue/yellow split) OLED display that mirrors what appears on the physical 0.96" screen.
  * Includes **4 clickable virtual context-sensitive buttons** underneath the screen, whose labels update dynamically based on the active screen/state (e.g., `SKIP` / `RESTART` during startup checks, `UP` / `DOWN` / `PLAY` / `BACK` during song selection).
* **Online & Offline Parity:**
  * All OLED screens, diagnostics, and button flows must work **both with Arduino connected** (synced via `MSG_OLED` over Serial) **and in offline/simulated mode** (driven by a Python-side menu/OLED simulator).
* **Synchronization with Firmware (Fast Text/Menu-State Sync):**
  * Add a compact binary packet type (`MSG_OLED = 0x05`) to the `0xAA 0x55` serial protocol in `src/main.cpp` and `core/serial_comm.py`.
  * The Arduino sends lightweight text/menu-state updates (screen ID, cursor, lines, and current 4-button softkey labels) to the GUI, and the GUI sends virtual button presses back to the Arduino over Serial.

### 2.2 Tasks
- [x] Update `main_window.py` so the 6 bells default to a **2×3 grid (3 + 3)** with the OLED panel docked alongside them in `layout_master`.
- [x] Design `MSG_OLED` compact text/menu-state packet format (including dynamic softkey labels).
- [x] Create the virtual OLED + 4-button widget in `ui/widgets/oled_widget.py` with a Python-side offline simulator so every feature works without hardware attached.
- [x] Verify the GUI mirror works cleanly in both **online** (Arduino connected) and **offline/simulated** modes.

---

## Phase 3 — Hardware Bring-Up & Basic Screen Integration

Connect the physical OLED and 4 buttons to the Arduino Mega and test them alongside the GUI mirror.

### 3.1 Firmware Considerations (`src/main.cpp` & `platformio.ini`)
* **Library:** Add **`olikraus/U8g2`** to `lib_deps` in `platformio.ini`, using **page-buffer mode (`_1_`, 128 bytes RAM)** instead of a 1 KB full framebuffer to minimize SRAM pressure alongside the physics/stepper engine.
* **Real-Time Safety:** The Mega runs `aggiornaModelloFisico()` in `loop()` while Timer1 ISR drives `STEP` pulses.
  * Set I²C to **400 kHz** (`Wire.setClock(400000)`).
  * **Dirty-flag redraws only:** Only push an I²C display update when text/state changes (or rate-limit to ~5–10 Hz) so physics `dt` calculations are never stalled.
* **Button Handling:** Reuse the debounce pattern from `lib/Pulsanti` (or a dedicated 4-button menu handler) with short press / long press support if needed.

### 3.2 Tasks
- [x] Add OLED library to `platformio.ini` and initialize display + 4 buttons in `src/main.cpp`.
- [ ] (Optional) Add OLED + 4 buttons to `diagram.json` for Wokwi simulation testing.
- [x] Test physical OLED + buttons on the bench and confirm the GUI OLED mirror stays in sync.

---

## Phase 4 — Screen Commands & Diagnostic Features

Expand the OLED menu system into a full standalone controller.

### 4.1 Context-Sensitive Buttons & Menu Structure
The 4 physical/virtual buttons act as **context-sensitive softkeys** whose roles adapt to the current state (shown at the bottom of the OLED and on the GUI button labels):
* *Example — Boot Diagnostics:* `[SKIP]` `[RESTART]` `[...]` `[...]`
* *Example — Song / SD Browser:* `[UP]` `[DOWN]` `[PLAY]` `[BACK]`
* *(Exact button mappings per screen will be refined during implementation.)*

Proposed menu screens:
1. **Home / Live Status:** Shows active bells (`1–6`), current states (`RIP`, `SAL`, `BIC`, `CON`, `CAL`, `DIS`), and Emergency Stop status.
2. **Bell Control:** Select a bell (`1–6` or `ALL`) and trigger `P1 (Swing)`, `P2 (Raise)`, `P3 (Concert)`, `P4 (Lower)`.
3. **Diagnostics:**
   * **Boot Auto-Check:** EEPROM validity, Timer1 heartbeat, stuck/shorted pushbuttons (`INPUT_PULLUP` scan), E-stop state.
   * **Guided Motor Check:** Step-by-step motor nudge test (`±10–20` microsteps per bell) with context-sensitive confirmation (`OK` / `Skip` / `Restart`).
4. **System / Config:** View microstepping, firmware version, and trigger EEPROM save/reset.

### 4.2 Tasks
- [x] Implement non-blocking OLED menu state machine with context-sensitive softkey handling in firmware (and mirrored in Python offline mode).
- [x] Integrate boot-time and on-demand diagnostics.
- [ ] Test all menu flows both on the physical OLED and via the GUI mirror.

---

## Phase 5 — SD Card Module & Recording Storage/Playback

Enable standalone recording storage and playback without needing a PC connected.

### 5.1 Autonomous Operation & Recording Format
* The shield must **operate completely autonomously** without a PC connected (local playback and recording directly from the OLED + 4 buttons + SD card).
* Existing PC recordings in `Registrazioni/*.ebells` are **JSON** files containing `eventi_comandi` (`tempo`, `campana`, `comando`) and `eventi_audio`, using long filenames.
* On the Arduino Mega (ATmega2560, 8 KB SRAM, `SD.h` with 8.3 filenames):
  * **Confirmed approach:** Keep `.ebells` JSON on the PC, and use a **compact `.ebc` format** (e.g., CSV or binary `time_ms,bell_idx,cmd` with 8.3 filenames like `PROVA01.EBC`) on the SD card. The Python GUI exports `.ebells` → `.ebc`, and the Mega can both **play** `.ebc` files and **record** new `.ebc` sequences directly to SD in standalone mode.

### 5.2 GUI SD File Manager & Tasks
* Add a **GUI SD Manager** interface (working both with Arduino connected and in offline/graphical mode) to organize SD contents: browse folders, **rename files**, **create folders**, and export `.ebells` → `.ebc`.

- [x] Relocate Bell 6 pins in `src/main.cpp` and wire the SD module to `D50–D53`.
- [x] Add `SD` library support in firmware with graceful handling if no SD card is inserted.
- [x] Add **SD Playback** menu screens on the OLED (`Browse Folders/Files`, `Play`, `Stop`) using context-sensitive softkeys.
- [x] Build the **GUI SD File Manager** (create folders, rename files, organize recordings, export `.ebells` ↔ `.ebc`, with full offline/graphical support).
- [x] *(Optional / Final step)* Add standalone **Record without PC** directly to the SD card from the OLED + physical bell buttons.
