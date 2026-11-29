# Code Architecture Guide & Upgrade History (EBells26)

This document serves as the **technical code reference guide** for both the Arduino embedded firmware and the Python (PyQt6) desktop application. It outlines the overarching system architecture, mathematical physics model, high-performance binary protocol, and all advanced features implemented across the project.

---

## 1. General System Architecture

The EBells26 project comprises two core synchronized components:

```
┌────────────────────────────────────────────────────────┐
│             DESKTOP APPLICATION (PyQt6)                │
│  - Control Console & Real-Time Telemetry               │
│  - Offline Physics Simulation (50 Hz) with Audio       │
│  - Parameter Calibration & Dynamic Bell Architecture   │
│  - Firmware Flashing & Markdown/LaTeX Viewer           │
└──────────────────────────▲─────────────────────────────┘
                           │ Binary Protocol (115200 baud)
                           │ 55-byte frames @ ~28.5 Hz, XOR Checksum
┌──────────────────────────▼─────────────────────────────┐
│          EMBEDDED FIRMWARE (Arduino Mega 2560)         │
│  - Non-Linear Pendulum Kinematics in loop()            │
│  - DDA Step Generator on Timer1 Interrupt (20 kHz)     │
│  - Feed-Forward Closed-Loop Position Correction        │
│  - Expanded 128-Byte Circular TX Buffer                │
└────────────────────────────────────────────────────────┘
```

1. **C++ Firmware (PlatformIO / Arduino Mega 2560)**:
   - Resides in `src/main.cpp`, `include/campane.h`, and libraries `lib/MotoreStepper` and `lib/Pulsanti`.
   - Executes finite state machines for each bell, calculates pendulum kinematics, and generates jitter-free step pulses via hardware interrupts on Timer1.
2. **Desktop Graphical User Interface (`gui_campanile.py`)**:
   - Developed in Python using **PyQt6**, **Pygame**, and **PySerial**.
   - Provides visual monitoring, live angular telemetry, autonomous offline physics simulation, dynamic parameter calibration, bell management, and firmware flashing.
3. **Configuration & Persistence Files**:
   - `include/campane.h`: Static C++ definitions used by the PlatformIO compiler.
   - `parametri_campane.json`: JSON storage for physical parameters, strike frequencies, and reduction ratios.
   - `colori_led.json`: User interface color customizations.
   - `tema_lingua.json`: Persistent theme (light, night, dark) and UI language (it, en) configuration.
   - `CABLAGGIO.md` / `WIRING_en.md`: Hardware wiring documentation and 24V power balance.

---

## 2. Physical Model & High-Frequency Step Generation

### A. Non-Linear Pendulum Dynamics
Bell movement does not rely on a basic small-angle harmonic approximation; instead, it accurately models real pendulum motion across large oscillations (up to inverted position $\theta \approx 180^\circ$).

Instantaneous angular frequency is computed using the Arithmetic-Geometric Mean (AGM):
$$\frac{\omega}{\omega_0} = \text{AGM}\left(1, \cos\left(\frac{A}{2}\right)\right)$$
valid for any amplitude $A \in [0, \pi]$.

### B. Step Generation on Timer1 Interrupt (20 kHz)
To prevent mathematical calculations or serial communications from introducing jitter or missed steps into stepper motors:
- The main `loop()` calculates instantaneous angular position $\theta$ and theoretical velocity $\frac{d\theta}{dt} = A \omega \cos(\phi)$ on each iteration.
- Physical STEP pulses are generated strictly within the **Timer1 ISR at 20 kHz** (`F_TICK_HZ` in `motore_stepper.h`).
- Inside the ISR, a **Digital Differential Analyzer (DDA)** accumulator determines on each tick whether to assert a rising/falling edge on the driver STEP pin.
- A proportional position correction loop (`KP_POSIZIONE`, time constant ~33 ms) dynamically corrects accumulated phase errors.
- A watchdog timer inside the ISR zeroes motor velocity if `loop()` fails to deliver fresh target updates for more than 200 ms.

---

## 3. High-Efficiency Binary Serial Protocol

### A. Original Bottlenecks with ASCII Strings
Early versions transmitted telemetry formatted as ASCII text:
```text
DATA:0,1.234,1.234,1.850,3;1,1.234,1.234,1.850,3;...|SGANCIATO:0\r\n
```
With 6 active bells, this approach caused severe performance penalties:
1. **TX Buffer Saturation**: Messages exceeded 160–185 bytes, exceeding the 64-byte hardware buffer and causing `Serial.print()` to spinlock for over $10\,\text{ms}$, consuming 30% of total MCU time.
2. **Float Formatting Overhead**: 18 software float-to-string conversions every 35 ms on a 16 MHz 8-bit AVR without an FPU.
3. **Loop Instability**: Main loop execution frequency degraded to 30–50 Hz, introducing jitter into motor controls.

### B. The Solution: Fixed 55-Byte Binary Frames
The protocol now uses fixed-length binary packets with XOR checksum verification:

| Offset | Field | Type | Description |
|---|---|---|---|
| 0 | **SYNC1** | `uint8_t` | `0xAA` (First synchronization byte) |
| 1 | **SYNC2** | `uint8_t` | `0x55` (Second synchronization byte) |
| 2 | **MSG_TYPE** | `uint8_t` | `0x01` = DATA (telemetry), `0x02` = STRIKE, `0x03` = CONFIG |
| 3 | **LEN** | `uint8_t` | Payload length (50 bytes for 6 bells) |
| 4 .. 53 | **PAYLOAD** | `uint8_t[]` | Bell data in milliradians (`int16_t` signed little-endian) |
| 54 | **CHECKSUM** | `uint8_t` | XOR checksum from `MSG_TYPE` to end of payload |

- **Milliradians**: Angles $\theta$, $\theta_{\text{real}}$, and $A$ are multiplied by 1000 and transmitted as signed 16-bit integers (`int16_t`). Resolution is $1\,\text{mrad} \approx 0.057^\circ$, eliminating float conversions.
- **TX Buffer Expansion**: Setting `-DSERIAL_TX_BUFFER_SIZE=128` in `platformio.ini` allows entire frames to enter RAM with a single `memcpy`, reducing CPU overhead to under $10\,\mu\text{s}$.
- **Zero Heap Allocations**: Pure static buffers in C eliminate Arduino `String` heap fragmentation entirely.

---

## 4. Dynamic Bell Management

The GUI enables real-time, scalable reconfiguration of the entire belfry without manual source code editing:

### A. Adding Bells (`DialogAggiungiCampana`)
- Opens an intuitive setup window matching the parameter control panel.
- Calculates and assigns physical characteristics and default musical frequencies.
- Assigns free hardware pins on Arduino Mega 2560 (`step`, `dir`, `en`, buttons `p1..p4`).
- Updates `parametri_campane.json` and regenerates `include/campane.h`.
- Appends new bell pinout to `CABLAGGIO.md` and recalculates 24V power balance.
- Hot-instantiates bell widgets on the main window and within the offline physics engine.

### B. Removing Bells (`attiva_modalita_rimozione`)
- Enabled via *Settings ➔ Remove bell*.
- Displays an interactive **"✕"** on each bell panel.
- Selected bells highlight with red alert borders.
- Upon user confirmation:
  1. Removes bells from memory and `parametri_campane.json`.
  2. Regenerates `include/campane.h`.
  3. Updates pin tables and recalculates electrical loads in `CABLAGGIO.md`.

### C. Reordering Bells (`DialogRiordinaCampane`)
- Enabled via *Settings ➔ Reorder bells*.
- Provides **Drag & drop** list sorting, **▲ / ▼** move buttons, and **"⇄ Swap Positions"** dropdowns.
- **Automatic Sequential Renaming on Save**:
  - When saving, bells are sequentially renamed (`Bell 1, Bell 2, Bell 3...`) from left to right while preserving their new order, physical parameters, and resonant frequencies.

---

## 5. Dual-Language Architecture & On-the-Fly UI Switching

EBells26 includes full internationalization (i18n) support:
- Centralized dictionary in `core/locale.py` with Italian (`it`) and English (`en`) translations.
- Unified configuration file `config/tema_lingua.json` preserving user language alongside the visual theme.
- Dynamic `retranslate_ui()` method hot-reloads all window titles, top bar buttons, menu actions, tooltips, dialogs, and bell card widgets without restarting the application.
- Intelligent document resolver (`cerca_file_documento` in `core/config.py`) dynamically serves localized English documentation (`Guide_en.md`, `WIRING_en.md`, `Code_Upgrade_en.md`, `README_en.md`) when English is active.

---

## 6. Automated Test Suite (`pytest` and `pytest-qt`)

An automated headless test suite prevents regressions during ongoing development:
- **`pytest.ini`**: Configures test paths and PyQt6 backend.
- **`run_tests.bat`**: Windows batch runner for single-click execution.
- **`tests/test_config.py`**: Validates physical parameters, pin normalization, theme and language persistence.
- **`tests/test_codegen.py`**: Tests C++ code generation for `include/campane.h`.
- **`tests/test_ui_smoke.py`**: Headless UI smoke tests covering window creation, theme changes, language switching, and dialog lifecycle.
