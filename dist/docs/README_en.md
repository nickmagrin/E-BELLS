# EBells26 — Automation & Real-Time Control Suite for Miniature Belfries

**EBells26** is a comprehensive software and hardware suite for motorizing, controlling in real-time, and simulating miniature belfries operating with traditional Veronese-style bell ringing. The project couples **real-time C++ embedded firmware** for the Arduino Mega 2560 featuring hardware timer interrupt step generation with an **advanced Python desktop application (PyQt6)** delivering telemetry, offline acoustic physics simulation, dynamic parameter calibration, and scalable bell management.

---

## Project History

This project began around 201? from the passion of a close friend, Michele, for bells and specifically for the traditional "Veronese" ringing system.

The first version of the miniature belfry had 6 bells, playable via ropes or with miniature hammers actuated from a manual keyboard mounted on the side of the tower.

Later, Michele added 3 bells, raising the height of the tower by adding a dedicated bell chamber.

In autumn 2022, initial electrification tests were conducted on one of the bells using a NEMA 17 stepper motor and an Arduino UNO board, thanks to the contributions of Davide, Michele's cousin, who developed the initial control prototype software.

The 2026 phase of work took that initial implementation as a launching point, introducing key evolutions:
1. Adoption of a rigorous physical model adhering to the non-linear kinematics of real swinging bells.
2. Independent control per bell with state pushbuttons and LED indicators for RAISE (Salita), CONCERT (Concerto), LOWER (Calata), and SWING (Distesa).
3. Migration to **Arduino MEGA 2560** (handling 6 or more bells simultaneously driven by NEMA 17 or NEMA 23 stepper motors with dedicated driver channels), while maintaining compatibility with **Arduino UNO** for compact setups (1 or 2 bells).
4. Multi-language interface supporting **Italian** and **English** with real-time UI switching.

---

## Major Software Features

The desktop application (`gui_campanile.py`) delivers a complete control suite for both physical test benches and standalone simulation:

### 1. Main Console & Real-Time Telemetry
- Modular control card for each bell, displaying theoretical kinematic model angle and actual stepper motor shaft angle.
- **Frequency Badge**: Dedicated visual badge beneath each bell title (e.g. `BELL 1` with `880 Hz`) for instant acoustic pitch identification.
- Animated bell swing rendering with dynamic orientation and proportional automatic canvas scaling.
- Visual LED indicators for operating states (Raise, Concert, Lower, Swing) and a master emergency release button.

### 2. Autonomous Offline Simulation with Sound Synthesis
- Automatically switches to **Offline Simulation** mode when microcontroller hardware is disconnected.
- Integrated physics engine simulates non-linear pendulum kinematics at **50 Hz** in real-time.
- **Acoustic Clapper Feedback**: Faithful strike playback synchronized with bell contact angles via Pygame Mixer.

### 3. Parameter Control Panel & Dynamic Calibration
- Accessible via *Settings ➔ Parameter Control Panel*.
- Calibrate per bell:
  - Natural pendulum period $T$ (seconds).
  - Maximum swing amplitude and top-dead-center inverted angle (degrees).
  - Raise and lower strike counts (up to 999 with motor step resolution enforcement).
  - Mechanical reduction ratio (e.g. 4:1 for NEMA 17, 2:1 for NEMA 23).
  - Acoustic clapper resonance frequency (Hz).
- Parameters save to `parametri_campane.json` and immediately recompile into C++ header `include/campane.h`.

### 4. Dynamic Belfry Architecture Management
- **Add Bell (*Add bell*)**: Guided expansion workflow. Auto-assigns available pins on Arduino Mega 2560, configures dynamic parameters, updates `CABLAGGIO.md`, and hot-loads the new bell widget into the GUI.
- **Remove Bell (*Remove bell*)**: Interactive removal mode with a **"✕"** button on each card. Highlights selected bells in red and cleanly removes them from memory, JSON configs, C++ headers, and wiring docs upon confirmation.
- **Reorder Bells (*Reorder bells*)**:
  - Interactive window with **Drag & Drop**, **▲ / ▼** move buttons, and **"⇄ Swap Positions"** tools.
  - Quick-sort by pitch (ascending / descending).
  - **Sequential Auto-Renaming on Save**: Bells are sequentially renamed (`Bell 1, Bell 2, Bell 3...`) from left to right while preserving their new order and calibrations.

### 5. Multi-Language Support (Italian & English)
- Switch dynamically between Italian and English at any time from *Settings ➔ 🌐 Lingua / Language*.
- All buttons, menus, dialogs, tooltips, and documentation files switch on the fly without restarting.

### 6. One-Click Firmware Flashing (PlatformIO & Standalone avrdude)
- From *Settings ➔ Flash code*, the software builds and flashes the firmware to Arduino Mega 2560 directly from the interface.
- Includes a fallback standalone flasher (`tools/avrdude/`) to flash precompiled hex files on systems without PlatformIO installed.

---

## Physical Model and Kinematic Control

The firmware calculates the kinematics of a non-linear pendulum: instantaneous angular frequency $\omega$ accounts for amplitude $A$ using the Arithmetic-Geometric Mean (AGM):
$$\frac{\omega}{\omega_0} = \text{AGM}\left(1, \cos\left(\frac{A}{2}\right)\right)$$
valid up to top dead center ($\theta \approx 180^\circ$).

### Timer1 Interrupt Step Generator (20 kHz)
Step pulses are generated inside a hardware interrupt service routine on **Timer1 at 20 kHz** (`F_TICK_HZ`):
- The `loop()` computes kinematic trajectory and commands target velocity.
- The ISR uses a Digital Differential Analyzer (DDA) accumulator to emit pulses at constant frequency without timing jitter.
- A proportional position correction loop (`KP_POSIZIONE`) continuously eliminates phase drift.

---

## Quickstart & Usage

### 1. Standalone Execution (No Dependencies Needed)
Download the **`dist/`** directory and run **`EBells26.exe`** directly. The folder contains all required DLLs, sound assets, configs, documentation, and the standalone firmware flasher.

### 2. Running from Python Source
Requirements: Python 3.10+ (or Python 3.8 on Windows 7):

```bash
# Install core dependencies
pip install PyQt6 pyserial pygame

# Run desktop application
python gui_campanile.py

# Run automated test suite
py -m pytest
```

### 3. Building Firmware with PlatformIO
```bash
# Upload to Arduino Mega 2560 via CLI
pio run -e ebells26_mega -t upload

# Or directly from the GUI: Settings ➔ Flash code
```
