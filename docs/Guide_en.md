# EBells26 - Practical User Guide

This guide provides a clear and straightforward explanation of how every component of **EBells26** works in practice: every button, window, menu, slider, and configuration option, without complex theoretical or mathematical formulas.

---

## 1. Visual Map of the Main Window

Here is how the main control window is organized:

```
+---------------------------------------------------------------------------------------------------------------------+
|  [⚙ Settings v]  [📁 File v]  [ℹ Info v]   |  [🔴 Record] [⏸ Pause] [■ Stop] [▶ Play] [💾 Save v] [❓ Guide]       |
+---------------------------------------------------------------------------------------------------------------------+
|  +---------------------------+  +---------------------------+  +---------------------------+  ...               |
|  |       BELL 1 (F3)         |  |       BELL 2 (G3)         |  |       BELL 3 (A3)         |                    |
|  |  [ Swing Animation ]      |  |  [ Swing Animation ]      |  |  [ Swing Animation ]      |                    |
|  |  Angle: 0.0° | 659.0 Hz   |  |  Angle: 0.0° | 784.0 Hz   |  |  Angle: 0.0° | 880.0 Hz   |                    |
|  |  -----------------------  |  |  -----------------------  |  |  -----------------------  |                    |
|  |  [ P1 - SWING       ]     |  |  [ P1 - SWING       ]     |  |  [ P1 - SWING       ]     |                    |
|  |  [ P2 - RAISE       ]     |  |  [ P2 - RAISE       ]     |  |  [ P2 - RAISE       ]     |                    |
|  |  [ P3 - CONCERT     ]     |  |  [ P3 - CONCERT     ]     |  |  [ P3 - CONCERT     ]     |                    |
|  |  [ P4 - LOWER       ]     |  |  [ P4 - LOWER       ]     |  |  [ P4 - LOWER       ]     |                    |
|  |  [ MANUAL STRIKE    ]     |  |  [ MANUAL STRIKE    ]     |  |  [ MANUAL STRIKE    ]     |                    |
|  |  State: REST              |  |  State: REST              |  |  State: REST              |                    |
|  +---------------------------+  +---------------------------+  +---------------------------+                    |
|                                                                                                                     |
|  [ 🔴 Global Release / Re-engage ]  (O) Release Status LED                                                          |
+---------------------------------------------------------------------------------------------------------------------+
|  Zoom: [-] ========O==== [+]  100%                 |  Status: Connected on COM3 (50 Hz) / Offline Mode              |
+---------------------------------------------------------------------------------------------------------------------+
```

---

## 2. Top Bar: Menus and Controls

The top bar hosts the primary system menus and the full control console for recording, playback, and saving performances.

```mermaid
graph LR
    A[Top Bar] --> B[⚙ Settings]
    A --> C[📁 File]
    A --> D[Info]
    A --> E[Audio & Sequence Recording]
    E --> F[🔴 Record]
    E --> G[⏸ Pause / ▶ Resume]
    E --> H[■ Stop]
    E --> I[▶ Play]
    E --> L[🎵 Mute]
    E --> J[💾 Save]
    A --> K[❓ Guide]
```

### ⚙ "Settings" Menu
Provides access to all technical and electronic configurations:
* **Parameter Control Panel**: opens the dialog with sliders to adjust physical parameters and motor timings for each bell (see Chapter 5).
* **Bell Management**: allows adding a new bell or removing existing ones.
* **Reorder Bells**: opens the dialog to rearrange bell order with Up/Down arrows and renumber them sequentially.
* **Wiring Configuration**: lets you assign microcontroller pins (relays, limit switch/magnetic zero sensors, etc.).
* **Customize LED Colors**: changes color schemes used to indicate bell states (thrust, concert, alarm).
* **Flash Firmware to Board**: automatically builds and uploads control firmware to the Arduino/ESP32 board.
* **Language (🌐 Lingua / Language)**: switch the entire interface dynamically between **Italiano** and **English** on the fly.

---

### 📁 "File" Menu
* **Open**: dropdown submenu featuring:
  * **Audio**: opens the `Registrazioni` folder filtered for audio files (`.mp3`, `.wav`, `.mp4`, `.ogg`, `.flac`, `.m4a`, `.aac`) and launches the dedicated Player.
  * **Peal / Sonata**: opens sequence files controlling the physical movement of bells (`.ebells`) and launches execution.
  * **Parameters**: opens any `.json` configuration file (`colori_led.json`, `parametri_campane.json`, or `tema_lingua.json`). The software automatically identifies the file type and applies it in **provisional mode** in memory. A warning banner (`⚠️ Warning: Provisional configuration`) appears on the main screen with a `Save as Default` button to write changes permanently to disk, regenerate C++ firmware (`include/campane.h`), and update technical wiring documentation (`CABLAGGIO.md`).
* **Export**: dropdown submenu to export current settings to any chosen destination directory:
  * **LED Lights**: exports LED and button color configurations (`colori_led.json`).
  * **Bells**: exports physical bell parameters (`parametri_campane.json`).
  * **Theme & Language**: exports visual theme and language preferences (`tema_lingua.json`).
  * **Complete Configuration**: creates a simultaneous backup of all configuration `.json` files in a selected directory.

---

### "Info" Menu
* **Manual / Documentation**: opens the embedded viewer showing project documentation, equipped with word search, occurrence counter, and font zoom.
* **Code**: opens technical documentation detailing firmware architecture.
* **Wiring**: displays electrical connections between Arduino, stepper drivers, and sensors.
* **Other...**: lets you open and view any arbitrary Markdown (`.md`) file on your computer.

---

### 🔴 "Record" Button
* **Function**: simultaneously starts:
  1. Real-time acoustic capture of every bell strike.
  2. Sequential recording of all motion commands dispatched (P1, P2, P3, P4, Release).
* **Anti-overwrite Protection**: if you already have an unsaved recording and press *Record* again, a warning dialog appears:
  * Button **"Record"**: confirms discarding previous recording and starting afresh.
  * Button **"Cancel"**: aborts and protects your existing recording.

---

### ⏸ "Pause / Resume" Button
* **During recording**: pressing this button immediately freezes recording:
  * The label toggles to **▶ Resume** and turns amber.
  * Elapsed recording time pauses: moving bells during pause will not introduce empty silent gaps into the final audio track.
* **Pressing again (Resume)**: continues recording seamlessly from the exact pause second.

---

### ■ "Stop" Button
* Immediately halts ongoing recording or playback.
* Calculates net recording duration and activates the **Play** and **Save** buttons.

---

### ▶ "Play" Button
* Faithful playback of the recorded bell track through computer speakers, preserving precise strike intervals.

---

### 🎵 "Mute / Audio" Button (Musical Note)
* **Function**: toggles audio playback on and off:
  * When active (symbol `🎵`), strikes and touches are played normally through speakers.
  * When pressed (symbol `🎵 ✕`), audio output is silenced (*Mute*).
  * Pressing again restores sound instantly.
* **Uninterrupted Operations**: even when muted, **all other background operations continue normally**: physical pendulum simulations, serial communication with Arduino, and data recording continue uninterrupted.

---

### 💾 "Save" Button (with dropdown)
When a recording is available, this button lights up and opens a menu to select format and destination:

```
[💾 Save v]
  ├── 🎵 Audio Only
  │     ├── 📁 Select format on save (MP3, MP4, WAV...)...
  │     ├── 🎵 Save as MP3 (.mp3)
  │     ├── 🎬 Save as MP4 (.mp4)
  │     ├── 🎼 Save as WAV (.wav)
  │     ├── 🎶 Save as OGG (.ogg)
  │     └── 💿 Save as FLAC (.flac)
  ├── 📜 Sequence Only (.ebells)
  └── 📦 Both (Sequence + Audio)
```

1. **Audio Only**:
   * **MP3 (`.mp3`)**: compact, portable, ideal for sharing via email or listening on mobile phones.
   * **MP4 (`.mp4`)**: generates a high-quality audio file with compatible container metadata, playable on smart TVs, phones, or media players.
   * **WAV (`.wav`)**: uncompressed high-fidelity stereo audio track.
   * **OGG (`.ogg`) / FLAC (`.flac`)**: open-source, lossless audio compression.
2. **Sequence Only (`.ebells`)**:
   * Lightweight text file logging chronological motor commands. Can be re-opened anytime in the Player to replay the exact same peal on the physical belfry.
3. **Both (Sequence + Audio)**:
   * Saves both the motor `.ebells` file and the audio file in the chosen format in the same destination folder.

---

### ❓ "Guide" Button and Markdown Viewer (.md)
* **Function**: opens this user guide (or any Markdown file from the `Info` menu) in an interactive pop-up viewer.
* **Viewer features**:
  * **Search Box**: find any keyword with highlighted occurrences and navigate using `▲ Prev` and `▼ Next`.
  * **Formulas Button**: toggles LaTeX mathematical formula rendering.
  * **Zoom Control**: `[-]` and `[+]` buttons to scale font size for optimal reading.

* **Docking & Window Snapping**:
  Dragging the document title bar near the main application top bar reveals an interactive dock overlay with 3 options:
  1. **◫ Side-by-Side**: splits the screen in half; keeps the belfry console on the left and places the document viewer on the right.
  2. **📑 Tab View**: adds the document as an integrated tab (`[ 🔔 Belfry ] [ 📄 Guide.md ✕ ]`) inside the main window.
  3. **✕ Cancel**: keeps the document as a floating standalone window.

* **Undock & Close**:
  Both side-by-side and tab views provide an **`🗗 Undock`** button to return to floating mode and a **`✕`** button to close the viewer.

---

## 3. Bell Control Panels and Motion Commands

In the center of the screen, each bell is represented by its own dedicated control card:

```
+------------------------------------------+
|  BELL 1 - "Campanone" (F3 - 659 Hz)      |
|                                          |
|                 / \                      |
|                /   \     <- Real-time    |
|               /  O  \       oscillation  |
|              (_______)      graphics     |
|                  |                       |
|                                          |
|  Angle: 42.5° | Max amplitude: 60.0°     |
|  --------------------------------------  |
|  [ P1 - SWING       ] -> Continuous peal |
|  [ P2 - RAISE       ] -> Lift to top     |
|  [ P3 - CONCERT     ] -> Ring inverted   |
|  [ P4 - LOWER       ] -> Controlled stop |
|  [ MANUAL STRIKE    ] -> Single strike   |
|                                          |
|  Current state: THRUST (Motor Active)    |
+------------------------------------------+
```

### Motion Command Buttons:
* **P1 - SWING (Distesa)**:
  * Initiates traditional continuous swinging. The stepper motor delivers synchronized impulses at each pass to maintain harmonic oscillation at the configured amplitude.
* **P2 - RAISE (Salita)**:
  * Progressively increases oscillation amplitude until the bell mouth reaches the top vertical position (mouth upright).
* **P3 - CONCERT (Concerto)**:
  * Holds the bell in controlled oscillation near the top dead center, enabling synchronized chords in harmony with other bells.
* **P4 - LOWER (Calata)**:
  * Gently decelerates the bell from inverted concert down to rest at bottom center.
* **MANUAL STRIKE (Tocco Manuale)**:
  * Triggers a single clapper or electromagnetic hammer strike, useful for chiming hours or testing acoustic response.

---

### Global Release / Re-engage Button & Status LED
* **Red Button "Global Release"**: master safety emergency cutoff.
  * When clicked, **instantly disconnects all bell motors** across the entire belfry.
  * Bells currently swinging decelerate naturally under friction or stop safely.
* **Status LED**:
  * **Off / Gray**: motors engaged, ready to accept commands.
  * **Bright Red**: emergency release active (no motor pulses sent until re-engaged).

---

## 4. Sequence & Audio Player Window

Opening a file from **📁 File → Open** reveals the dedicated Player interface:

```
+-----------------------------------------------------------------------------------+
| EBells26 - Player: sunday_peal.ebells                                             |
+-----------------------------------------------------------------------------------+
|  📜 EBells26 Command Sequence File                                                |
|  File: sunday_peal.ebells                                                         |
|  Total duration: 45.20 s (00:45.2)  |  Commands: 18  |  Strikes: 32               |
|  Path: C:/Belfry/Registrazioni/sunday_peal.ebells                                 |
+-----------------------------------------------------------------------------------+
|  Time (s)   |  Bell       |  Type          |  Action / Signal                     |
|  0.000 s    |  Bell 1     |  Motion Cmd    |  P1 - SWING                          |
|  2.410 s    |  Bell 2     |  Motion Cmd    |  P1 - SWING                          |
|  4.850 s    |  Bell 1     |  Chime         |  Acoustic Strike                     |
|  ...        |  ...        |  ...           |  ...                                 |
+-----------------------------------------------------------------------------------+
|  00:14.2                                                                 00:45.2  |
|  [==========================----------------------------------------------------] |
|                                                                                   |
|  [ ▶ Play Sequence ]   [ ■ Stop ]   [ ⏯ Resume ]   [ ⏩ 2x ]          [ Close ]   |
+-----------------------------------------------------------------------------------+
```

### Player Controls:
* **▶ Play / Execute Sequence**:
  * Starts audio playback (for sound files) or commands physical belfry motors (for `.ebells` sequences).
* **■ Stop**:
  * Pauses execution and disengages motors safely. Progress bar freezes at current timestamp.
* **⏯ Resume**:
  * Re-enables playback from the exact paused millisecond without restarting from zero.
* **⏩ 2x (Double Speed)**:
  * Quick-toggle button (glows amber when active). Halves command waiting intervals to replay sequences at double speed.
* **Close**:
  * Exits the player, safely stopping all sound and physical movement.

---

## 5. Parameter Control Panel

Opened from `⚙ Settings → Parameter Control Panel`, this window enables fine-grained calibration of dynamic pendulum physics for each individual bell:

```
+-----------------------------------------------------------------------------------+
|               EBells26 - BELL CHARACTERISTICS CONTROL PANEL                       |
+-----------------------------------------------------------------------------------+
|  [ Bell 1 ]             [ Bell 2 ]             [ Bell 3 ]     ...                 |
|   880 Hz                 440 Hz                 523 Hz                            |
|    (Chart)                (Chart)                (Chart)                          |
|                                                                                   |
|  Raise strikes:    [ 10 ]                     Raise strikes:    [ 10 ]            |
|  Swing angle:      [ 70.0° ]                  Swing angle:      [ 150.0°]         |
|  Lower strikes:    [ 64 ]   <-- Up to 999     Lower strikes:    [ 21 ]            |
|  Inverted angle:   [ 165.0°]                  Inverted angle:   [ 170.0°]         |
|  Period T:         [ 1.40 s]                  Period T:         [ 2.00 s]         |
|  Gear reduction:   [ 4:1 v ]                  Gear reduction:   [ 2:1 v ]         |
|  Strike freq:      [ 880 Hz]                  Strike freq:      [ 440 Hz]         |
|                                                                                   |
|  [ 🎨 LED Colors ]       [ ↺ Restore Defaults ]       [ 💾 Save and Apply ]       |
+-----------------------------------------------------------------------------------+
```

### Parameter Explanations:
1. **Raise strikes** (1 – 100):
   * Number of oscillations to build up momentum from rest to inverted position.
2. **Swing angle** (10.0° – 180.0°):
   * Maximum swing amplitude during continuous peal (P1).
3. **Lower strikes** (1 – 999 with motor resolution checking):
   * Number of oscillations to smoothly brake the bell from inverted angle to rest (P4).
4. **Inverted angle** (90.0° – 180.0°):
   * Top dead center angle where the bell locks mouth-up for concerts or controlled descent.
5. **Period T** (0.40 s – 5.00 s):
   * Natural harmonic period of the pendulum for small angles. Larger bells exhibit longer periods.
6. **Gear reduction** (4:1, 2:1, 1:1):
   * GT2 pulley reduction ratio (e.g. 4:1 with NEMA 17 for small-to-medium bells, 2:1 with NEMA 23 for large bells).
7. **Strike frequency** (100 Hz – 3000 Hz):
   * Acoustic pitch of clapper impact synthesized by audio engine.
8. **Action Buttons**:
   * **💾 Save and Apply**: saves to `config/parametri_campane.json`, updates real-time simulation, and rewrites C++ firmware header `include/campane.h`.
   * **🎨 LED Colors**: opens visual color picker to customize status indicator colors.
   * **↺ Restore Defaults**: reloads factory recommended values.

---

### ⚙️ Lowering Strikes and Motor Resolution Limits

The software allows setting up to **999 lowering strikes** for prolonged, ultra-smooth deceleration. However, real-world physical motion is constrained by **stepper motor angular resolution**:

#### 1. Calculating Motor Resolution
The stepper motors (NEMA 17 and NEMA 23) feature 200 full steps per $360^\circ$ rotation:
$$\theta_{\text{step}} = \frac{360^\circ}{200} = 1.8^\circ$$

Coupled through reduction ratio $R$, the effective angular resolution on the bell shaft is:
$$\Delta \theta_{\text{motor}} = \frac{360^\circ}{200 \times R} = \frac{1.8^\circ}{R}$$

* **4:1 Reduction** (NEMA 17, small bells): $\Delta \theta_{\text{motor}} = \frac{1.8^\circ}{4} = \mathbf{0.45^\circ}$ per step.
* **2:1 Reduction** (NEMA 23, large bells): $\Delta \theta_{\text{motor}} = \frac{1.8^\circ}{2} = \mathbf{0.90^\circ}$ per step.
* **1:1 Direct Drive**: $\Delta \theta_{\text{motor}} = \frac{1.8^\circ}{1} = \mathbf{1.80^\circ}$ per step.

#### 2. Angular Delta Between Strikes
During deceleration, the bell descends from inverted angle $\theta_{\text{inverted}}$ (e.g., $165^\circ$) to rest ($0^\circ$). Over $N$ strikes, the average amplitude change per strike is:
$$\Delta \theta = \frac{\theta_{\text{inverted}}}{N}$$

#### 3. Automatic Boundary Enforcement & Warning Pop-up
If the user specifies an $N$ so high that the required delta per strike falls below motor resolution:
$$\Delta \theta < \Delta \theta_{\text{motor}} \iff N > \frac{\theta_{\text{inverted}}}{\Delta \theta_{\text{motor}}}$$

the motor lacks the granular resolution to actuate such subtle variations. The software automatically intervenes:
1. Displays a **Warning Pop-up** explaining the physics (current reduction, motor step resolution, and requested delta).
2. **Caps the strike count** to the maximum feasible value:
$$N_{\max} = \left\lfloor \frac{\theta_{\text{inverted}}}{\Delta \theta_{\text{motor}}} \right\rfloor = \left\lfloor \frac{\theta_{\text{inverted}} \times 200 \times R}{360^\circ} \right\rfloor$$

#### Practical Examples ($\theta_{\text{inverted}} = 165.0^\circ$):
* **4:1 Reduction**: resolution $0.45^\circ \to$ maximum limit = $\lfloor 165.0 / 0.45 \rfloor = \mathbf{366}$ strikes.
* **2:1 Reduction**: resolution $0.90^\circ \to$ maximum limit = $\lfloor 165.0 / 0.90 \rfloor = \mathbf{183}$ strikes.
* **1:1 Drive**: resolution $1.80^\circ \to$ maximum limit = $\lfloor 165.0 / 1.80 \rfloor = \mathbf{91}$ strikes.

---

## 6. Additional Configuration Windows

### 🔀 Reorder Bells
* Shift bell sequence upward or downward with instant preview.
* Renames bells automatically in order (Bell 1, Bell 2, etc.) while preserving all acoustic frequencies and physical calibrations.

### 🔌 Wiring Configuration
* Displays digital pin assignments on Arduino for stepper pulse/direction signals and magnetic sensors.
* Lets you modify pin numbers to match your electrical control panel terminal blocks.

### 💡 Customize LED Colors
* Adjust UI status indicator colors:
  * **Thrust Active**: bright green by default.
  * **Concert / Hold**: amber/yellow by default.
  * **Emergency Release**: bright red by default.

### 🚀 Firmware Flashing
* Auto-detects connected microcontrollers (Arduino Uno, Due, Mega 2560, ESP32) and compiles/uploads firmware via PlatformIO with one click and integrated log stream.

---

## 7. Bottom Bar: Zoom and Connection Status

The bottom bar provides two critical status indicators:

1. **Zoom Slider (`[-] ======O====== [+]`)**:
   * Scales the entire belfry canvas smoothly between 50% and 200%, accommodating both laptops and large desktop monitors.
2. **Connection & Refresh Rate**:
   * **Green**: Arduino connected and synchronized on serial port (e.g., `COM3 at 115200 baud`).
   * **Orange / Offline Mode**: standalone 50 Hz physics simulation running on the PC when hardware is not plugged in, allowing complete sound and movement testing anytime.

---

## 8. 0.96" OLED Display and Built-in Diagnostics

The **0.96" OLED panel** (physically wired over I²C on `D20/D21` with 4 menu buttons on `D18, D19, D22, D23`) is also mirrored live in the main application window alongside the 6 bell panels—working both with an Arduino connected (**`MEGA` mode**) and in standalone simulation (**`SIM` mode**), scaling smoothly with the **Zoom** slider.

### 🖥️ How the Screen, Safety Lock, and 4 Context-Sensitive Softkeys Work
The 4 buttons below the screen dynamically adapt their labels and actions to the active screen. At power-on, the Arduino Mega automatically probes the OLED over I²C (`0x3C` / `0x3D`):
* **If the OLED is disconnected or unresponsive:** the bells automatically unlock into **Free Music** mode (physical bell buttons work immediately).
* **If the OLED is connected:** the bells remain **locked** during startup checks until you select **Free Music** (or run **Deep Check**), while **from the PC you can always bypass this lock** (sending any GUI command unlocks Free Music, and the 4 virtual OLED softkeys remain available).

Screen flow:
1. **Boot Auto-Check (`BOOT AUTO-CHECK`)**:
   * Runs passive checks (`EEPROM`, `Timer1`, stuck buttons, `E-Stop`) and presents the first choice: `DEEP` (run guided motor check), `SKIP` (go directly to mode selection), or `RETRY` (re-scan).
2. **Mode Selection (`SELEZIONA MODO`)**:
   * Shown after `SKIP` or when `DEEP` finishes:
     * `LIBERA` (**Free Music**): unlocks the bells and opens `HOME`.
     * `BRANI` (**Recorded Songs / SD**): opens the SD archive placeholder (Phase 5, physical bell buttons remain locked; `BACK` returns to mode selection).
     * `BACK`: returns to `BOOT AUTO-CHECK` so you can re-scan or launch `DEEP`.
3. **Home / Live Status (`HOME` — Free Music)**:
   * Displays live 3-letter state abbreviations for all bells (`RIP` = Rest, `DIS` = Swing, `SAL` = Raise, `BIC` = Inverted Hold, `CON` = Concert, `CAL` = Lower), active microstepping (`uStep:1/8`), and Emergency Stop status (`E:OK` or `E:SGAN`).
   * **Softkeys**: `BELL` (Bell Control), `DIAG` (Diagnostics), `MODE` (return to `SELEZIONA MODO` when all bells are at `RIPOSO`), `SYS` (System & Config).
4. **Bell Control (`BELL`)**:
   * Lets you control an individual bell or all bells directly from the OLED:
     * `BELL+`: cycles the target (`Campana 1..6` or `TUTTE` / All).
     * `CMD+`: cycles the command (`P1:Distesa` / Swing, `P2:Salita` / Raise, `P3:Concerto` / Concert, `P4:Calata` / Lower).
     * `INVIA`: executes the selected command on the chosen target.
     * `BACK`: returns to `HOME`.
5. **System & Config (`SYS`)**:
   * Shows firmware version (`EBells26 v2.0`), microstepping, and active bell count.
   * **Softkeys**: `SAVE` (saves pinout & parameters to EEPROM), `RST_P` (resets parameters to factory defaults), `BOOT` (re-opens Boot Auto-Check), `BACK`.
6. **Emergency Screen (`EMERGENZA`)**:
   * Appears automatically when the Emergency Stop switch (`A4`) is triggered, showing re-engagement instructions and quick access to `DIAG` and `HOME`.

### 🔍 How the Diagnostic Functions Work
The system includes automatic startup checks and on-demand manual verification tools:

1. **Boot Auto-Check (`BOOT AUTO-CHECK`)**:
   * Runs automatically when the Arduino Mega boots (and can be opened anytime via `DIAG → BOOT` or `SYS → BOOT`), verifying four key subsystems:
     * **EEPROM (`EEP`)**: `OK` if saved configuration and checksum are valid, `DEF` if factory defaults are active.
     * **Timer1 (`T1`)**: `OK` if the 10 kHz step-generator interrupt is running (`ERR` otherwise).
     * **Pushbuttons (`Pulsanti`)**: scans all bell and OLED `INPUT_PULLUP` inputs for stuck or shorted (`LOW`) buttons (`OK` or `BLK(n)`).
     * **E-Stop (`E-Stop`)**: reports whether the emergency switch is clear (`OK`) or engaged (`SGANC`).
   * **Softkeys**: `DEEP` (start Guided Motor Check), `SKIP` (go to `SELEZIONA MODO`), `RETRY` (re-scan).
2. **On-Demand Diagnostics (`DIAGNOSTICA`)**:
   * Shows the live summary of EEPROM, Timer1, pushbuttons, and E-Stop.
   * **Softkeys**: `SCAN` (re-run hardware scan immediately), `MOTORI` (launch Guided Motor Check), `BOOT` (open Boot Auto-Check), `BACK`.
3. **Guided Motor Check (`TEST MOTORI`)**:
   * Steps through each bell motor one by one (`Motore 1 / N` ... `N / N`) in a non-blocking sequence:
     * When the bell is at rest (`RIPOSO`) and motors are engaged, it sends a small nudge (`+16` then `-16` microsteps, returning to `0`).
     * It then prompts the operator to confirm: `OK` (pass, advance to next motor), `SKIP` (skip this motor), `RETRY` (repeat nudge on current motor), or `BACK` (return to `DIAGNOSTICA`).
     * At the end, it displays a summary (`OK: X  Saltati: Y`).
