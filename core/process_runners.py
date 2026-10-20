import os
import sys
import shutil
import subprocess
import serial.tools.list_ports
from PyQt6.QtCore import QThread, pyqtSignal
from core.config import CONFIG_PIO_PATH_FILE

def salva_percorso_pio(percorso):
    """Salva il percorso dell'eseguibile PlatformIO nel file di configurazione locale."""
    try:
        with open(CONFIG_PIO_PATH_FILE, "w", encoding="utf-8") as f:
            f.write(percorso)
    except Exception:
        pass

def carica_percorso_pio():
    """Carica il percorso salvato dell'eseguibile PlatformIO se esistente."""
    if os.path.isfile(CONFIG_PIO_PATH_FILE):
        try:
            with open(CONFIG_PIO_PATH_FILE, "r", encoding="utf-8") as f:
                p = f.read().strip()
                if os.path.isfile(p):
                    return p
        except Exception:
            pass
    return None

def trova_eseguibile_pio():
    """Cerca l'eseguibile di PlatformIO nel sistema o nelle configurazioni salvate."""
    salvato = carica_percorso_pio()
    if salvato:
        return salvato

    for nome in ["pio", "pio.exe", "platformio", "platformio.exe"]:
        p = shutil.which(nome)
        if p and os.path.isfile(p):
            return p

    home = os.path.expanduser("~")
    userprofile = os.environ.get("USERPROFILE", home)
    localappdata = os.environ.get("LOCALAPPDATA", "")

    candidati = [
        os.path.join(home, ".platformio", "penv", "Scripts", "pio.exe"),
        os.path.join(userprofile, ".platformio", "penv", "Scripts", "pio.exe"),
        os.path.join(home, ".platformio", "penv", "bin", "pio"),
        os.path.join(home, ".platformio", "penv", "bin", "pio.exe"),
        os.path.join(localappdata, "Programs", "Python", "Python313", "Scripts", "pio.exe"),
        os.path.join(localappdata, "Programs", "Python", "Python312", "Scripts", "pio.exe"),
        os.path.join(localappdata, "Programs", "Python", "Python311", "Scripts", "pio.exe"),
        os.path.join(localappdata, "Programs", "Python", "Python310", "Scripts", "pio.exe"),
    ]

    for p in candidati:
        if p and os.path.isfile(p):
            return p

    return None

def verifica_compatibilita_scheda(tipo_scheda, campane_config):
    """
    Verifica se la scheda selezionata ('UNO', 'MEGA', 'DUE') è compatibile
    con il numero di campane e l'architettura hardware del campanile.
    Restituisce: (is_compatibile: bool, titolo_popup: str, messaggio_popup: str)
    """
    num_campane = len(campane_config)
    pin_richiesti = (num_campane * 7) + 2

    if tipo_scheda == "UNO":
        if num_campane > 2:
            msg = (
                f"⚠️ INCOMPATIBILITÀ HARDWARE RILEVATA!\n\n"
                f"La scheda selezionata (Arduino UNO) non ha caratteristiche compatibili con l'attuale configurazione del sistema:\n\n"
                f"• NUMERO DI CAMPANE CONFIGURATE: {num_campane}\n"
                f"• PIN FISICI NECESSARI: ~{pin_richiesti} pin ({num_campane} campane × 7 pin + servizi di emergenza e buzzer)\n"
                f"• PIN DISPONIBILI SU ARDUINO UNO: soli 18 pin I/O utilizzabili (D2–D13, A0–A5)\n\n"
                f"La scheda Arduino UNO dispone di un numero limitato di pin e può gestire al massimo 1 o 2 campane.\n"
                f"Con {num_campane} campane, il numero di pin necessari supera la capacità fisica della scheda.\n"
                f"Inoltre, i pin estesi assegnati alle campane (D22–D53, A6–A15) non esistono sul microcontrollore ATmega328P.\n\n"
                f"⚡ SOLUZIONE CONSIGLIATA:\n"
                f"Seleziona 'MEGA' per caricare il firmware su Arduino Mega 2560 (dotata di 70 pin I/O)."
            )
            return False, "Scheda Non Compatibile - Arduino UNO", msg

    elif tipo_scheda == "DUE":
        msg = (
            f"⚠️ INCOMPATIBILITÀ ARCHITETTURALE E TENSIONE!\n\n"
            f"La scheda selezionata (Arduino DUE) non è compatibile con il sistema attuale per i seguenti motivi tecnici:\n\n"
            f"1. TENSIONE LOGICA 3.3V (PERICOLO DANNEGGIAMENTO):\n"
            f"   I pin di Arduino Due operano rigorosamente a 3.3V e NON sono tolleranti ai 5V.\n"
            f"   Il collegamento diretto ai driver industriali (TB6600, DM556T) e agli ingressi con pull-up a 5V danneggerebbe irreparabilmente la scheda.\n\n"
            f"2. INCOMPATIBILITÀ REGISTRI HARDWARE TIMER:\n"
            f"   Il firmware genera i passi a 20 kHz tramite interrupt hardware sui registri AVR a 8 bit Timer1 (TCCR1A, OCR1A, TIMSK1).\n"
            f"   Il microcontrollore ARM Cortex-M3 (SAM3X8E) di Arduino Due possiede un'architettura timer differente e non compatibile.\n"
        )
        if num_campane >= 10:
            msg += (
                f"\n3. NUMERO DI PIN:\n"
                f"   {num_campane} campane richiedono {pin_richiesti} pin fisici, superando i pin disponibili anche su Arduino Due.\n"
            )
        msg += f"\n⚡ SOLUZIONE CONSIGLIATA:\nUtilizzare la scheda di riferimento 'MEGA' (Arduino Mega 2560 a 5V con architettura AVR)."
        return False, "Scheda Non Compatibile - Arduino DUE", msg

    elif tipo_scheda == "MEGA":
        if num_campane >= 10:
            msg = (
                f"⚠️ NUMERO DI PIN INSUFFICIENTE!\n\n"
                f"La configurazione attuale include {num_campane} campane.\n\n"
                f"• PIN FISICI NECESSARI: ~{pin_richiesti} pin ({num_campane} campane × 7 pin + servizi comuni)\n"
                f"• PIN DISPONIBILI SU ARDUINO MEGA 2560: 70 pin I/O totali (54 digitali + 16 analogici)\n\n"
                f"Con {num_campane} campane, il numero di pin necessari supera la capacità fisica massima della scheda Arduino Mega 2560.\n\n"
                f"⚡ SOLUZIONE CONSIGLIATA:\nRiduci il numero di campane a un massimo di 9 oppure adotta moduli espansori I/O dedicati su bus I2C/SPI (es. MCP23017)."
            )
            return False, "Scheda Non Compatibile - Arduino MEGA", msg

    return True, "", ""

def rileva_scheda_selezionata(tipo_scheda):
    """
    Scansiona le porte COM/USB del computer per verificare se la scheda selezionata
    ('UNO', 'MEGA', 'DUE') è fisicamente collegata.
    Restituisce: (trovata: bool, porta: str, elenco_porte: list, motivo_non_trovata: str)
    """
    porte = list(serial.tools.list_ports.comports())
    if not porte:
        msg = "Nessun dispositivo seriale USB o porta COM rilevato nel sistema."
        return False, None, [], msg

    PIDS_UNO = {0x0001, 0x0043, 0x0243}
    PIDS_MEGA = {0x0010, 0x0042, 0x0242}
    PIDS_DUE = {0x003D, 0x003E}

    for p in porte:
        desc = (p.description or "").upper()
        hwid = (p.hwid or "").upper()
        vid = getattr(p, 'vid', None)
        pid = getattr(p, 'pid', None)

        if tipo_scheda == "MEGA":
            if (vid in (0x2341, 0x2A03) and pid in PIDS_MEGA) or "MEGA" in desc or "2560" in desc or "MEGA" in hwid or "2560" in hwid:
                return True, p.device, porte, f"Rilevata: {p.description} su {p.device}"

        elif tipo_scheda == "UNO":
            if (vid in (0x2341, 0x2A03) and pid in PIDS_UNO) or "UNO" in desc or "UNO" in hwid:
                return True, p.device, porte, f"Rilevata: {p.description} su {p.device}"

        elif tipo_scheda == "DUE":
            if (vid in (0x2341, 0x2A03) and pid in PIDS_DUE) or "DUE" in desc or "DUE" in hwid:
                return True, p.device, porte, f"Rilevata: {p.description} su {p.device}"

    for p in porte:
        desc = (p.description or "").upper()
        vid = getattr(p, 'vid', None)

        is_altra_scheda = False
        if tipo_scheda != "MEGA" and ("MEGA" in desc or "2560" in desc):
            is_altra_scheda = True
        if tipo_scheda != "UNO" and ("UNO" in desc):
            is_altra_scheda = True
        if tipo_scheda != "DUE" and ("DUE" in desc):
            is_altra_scheda = True

        if not is_altra_scheda:
            if vid in (0x1A86, 0x0403, 0x10C4) or any(x in desc for x in ["CH340", "CH34", "CP210", "FTDI", "SERIAL", "USB"]):
                return True, p.device, porte, f"Rilevata (adattatore seriale clone): {p.description} su {p.device}"

    elenco_str = "\n".join([f"• {p.device}: {p.description}" for p in porte])
    msg = f"Dispositivi seriali rilevati sul PC ma non corrispondenti ad Arduino {tipo_scheda}:\n{elenco_str}"
    return False, None, porte, msg

class UploadThread(QThread):
    """Thread di compilazione e flashing firmware via PlatformIO."""
    log_output = pyqtSignal(str)
    upload_finished = pyqtSignal(bool, str)

    def __init__(self, pio_path, project_dir, pio_env="ebells26_mega", upload_port=None):
        super().__init__()
        self.pio_path = pio_path
        self.project_dir = project_dir
        self.pio_env = pio_env
        self.upload_port = upload_port
        self.process = None
        self._is_cancelled = False

    def run(self):
        try:
            cmd = [self.pio_path, "run"]
            if self.pio_env:
                cmd.extend(["-e", self.pio_env])
            cmd.extend(["-t", "upload"])
            if self.upload_port:
                cmd.extend(["--upload-port", self.upload_port])

            self.log_output.emit(f"Comando: {' '.join(cmd)}\n")
            self.log_output.emit(f"Cartella di lavoro: {self.project_dir}\n")
            self.log_output.emit(f"Ambiente PlatformIO: {self.pio_env} | Porta: {self.upload_port or 'Rilevamento automatico'}\n")
            self.log_output.emit("Avvio compilazione e caricamento con PlatformIO...\n")
            self.log_output.emit("=" * 60 + "\n\n")

            creationflags = 0
            if sys.platform == "win32":
                creationflags = subprocess.CREATE_NO_WINDOW

            self.process = subprocess.Popen(
                cmd,
                cwd=self.project_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                creationflags=creationflags
            )

            for line in iter(self.process.stdout.readline, ''):
                if line:
                    self.log_output.emit(line)
                if self._is_cancelled:
                    break

            self.process.stdout.close()
            return_code = self.process.wait()

            if self._is_cancelled:
                self.upload_finished.emit(False, "Caricamento annullato dall'utente.")
            elif return_code == 0:
                self.upload_finished.emit(True, "Upload completato con successo!")
            else:
                self.upload_finished.emit(False, f"Upload fallito (codice di uscita: {return_code}).")

        except Exception as e:
            self.log_output.emit(f"\nErrore durante l'esecuzione: {str(e)}\n")
            self.upload_finished.emit(False, f"Errore durante l'avvio del processo: {str(e)}")

    def annulla(self):
        self._is_cancelled = True
        if self.process:
            try:
                self.process.terminate()
            except Exception:
                pass

class BuildExeThread(QThread):
    """Thread di compilazione PyInstaller per estrarre l'eseguibile standalone Windows."""
    log_output = pyqtSignal(str)
    build_finished = pyqtSignal(bool, str, str)

    def __init__(self, script_path, project_dir):
        super().__init__()
        self.script_path = script_path
        self.project_dir = project_dir
        self.process = None
        self._is_cancelled = False

    def run(self):
        try:
            creationflags = 0
            if sys.platform == "win32":
                creationflags = subprocess.CREATE_NO_WINDOW

            self.log_output.emit("Controllo presenza di PyInstaller nell'ambiente Python in uso...\n")

            test_proc = subprocess.run(
                [sys.executable, "-m", "PyInstaller", "--version"],
                cwd=self.project_dir,
                capture_output=True,
                text=True,
                creationflags=creationflags
            )

            if test_proc.returncode != 0:
                self.log_output.emit("PyInstaller non trovato. Avvio installazione automatica con pip...\n")
                pip_proc = subprocess.Popen(
                    [sys.executable, "-m", "pip", "install", "pyinstaller"],
                    cwd=self.project_dir,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    universal_newlines=True,
                    creationflags=creationflags
                )
                for line in iter(pip_proc.stdout.readline, ''):
                    if line:
                        self.log_output.emit(line)
                    if self._is_cancelled:
                        pip_proc.terminate()
                        break
                pip_proc.stdout.close()
                pip_proc.wait()

                if self._is_cancelled:
                    self.build_finished.emit(False, "Operazione annullata dall'utente.", "")
                    return

            self.log_output.emit("\nAvvio compilazione dell'eseguibile standalone (.exe)...\n" + "=" * 60 + "\n")

            py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
            from core.qt_compat import QT_VERSION
            self.log_output.emit(f"Ambiente di build: Python {py_ver} | Backend grafico: PyQt{QT_VERSION}\n")
            if sys.version_info < (3, 9):
                self.log_output.emit("✔ Profilo compatibilità: Universale (Windows 7 SP1, 8, 8.1, 10, 11)\n\n")
            else:
                self.log_output.emit(f"ℹ Profilo compatibilità: Windows 10 e 11 nativo\n")
                self.log_output.emit("  (Per creare il file .exe per Windows 7, compilare avviando l'app con l'interprete Python 3.8)\n\n")

            cmd = [
                sys.executable, "-m", "PyInstaller",
                "--noconsole",
                "--onefile",
                "--name", "EBells26",
                "--clean"
            ]

            # Inclusione dei dati e della documentazione nel pacchetto eseguibile (--add-data)
            sep = ";" if sys.platform == "win32" else ":"
            asset_bundle = [
                ("assets/bell_sound.mp3", "assets"),
                ("docs/Guida.md", "docs"),
                ("docs/CABLAGGIO.md", "docs"),
                ("docs/Upgrade_Codice.md", "docs"),
                ("README.md", "docs"),
                ("config/colori_led.json", "config"),
                ("config/tema_config.json", "config"),
                ("config/parametri_campane.json", "config"),
            ]
            for src_rel, dest_rel in asset_bundle:
                p_asset = os.path.join(self.project_dir, src_rel)
                if os.path.isfile(p_asset):
                    cmd.extend(["--add-data", f"{p_asset}{sep}{dest_rel}"])

            # Rilevamento automatico icona personalizzata (.ico) per l'eseguibile Windows
            nomi_icona = ["assets/app_icon.ico", "app_icon.ico", "ebells.ico", "icon.ico", "campana.ico"]
            icona_trovata = None
            for nome_ico in nomi_icona:
                p_ico = os.path.join(self.project_dir, nome_ico)
                if os.path.isfile(p_ico):
                    icona_trovata = p_ico
                    break

            if icona_trovata:
                rel_ico = os.path.relpath(icona_trovata, self.project_dir)
                cmd.extend(["--icon", icona_trovata])
                cmd.extend(["--add-data", f"{icona_trovata}{sep}assets"])
                self.log_output.emit(f"✔ Icona personalizzata trovata ed inclusa: {rel_ico}\n")
            else:
                self.log_output.emit("ℹ Nessun file icona (.ico) rilevato nella cartella del progetto (es. assets/app_icon.ico). L'eseguibile userà l'icona predefinita.\n")

            # Rilevamento automatico DLL di retrocompatibilità Windows 7/8 (api-ms-win-core-path-l1-1-0.dll)
            compat_dll = "api-ms-win-core-path-l1-1-0.dll"
            compat_trovata = None
            for p_dll in [os.path.join(self.project_dir, "assets", compat_dll), os.path.join(self.project_dir, compat_dll)]:
                if os.path.isfile(p_dll):
                    compat_trovata = p_dll
                    break

            if compat_trovata:
                cmd.extend(["--add-binary", f"{compat_trovata}{sep}."])
                self.log_output.emit(f"✔ Rilevata DLL di retrocompatibilità Windows 7/8: {os.path.relpath(compat_trovata, self.project_dir)} (inclusa nel build)\n")

            cmd.append(self.script_path)
            self.log_output.emit(f"Comando di build: {' '.join(cmd)}\n\n")

            self.process = subprocess.Popen(
                cmd,
                cwd=self.project_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                creationflags=creationflags
            )

            for line in iter(self.process.stdout.readline, ''):
                if line:
                    self.log_output.emit(line)
                if self._is_cancelled:
                    break

            self.process.stdout.close()
            ret = self.process.wait()

            if self._is_cancelled:
                self.build_finished.emit(False, "Compilazione annullata dall'utente.", "")
                return

            if ret == 0:
                dist_dir = os.path.join(self.project_dir, "dist")
                self.log_output.emit("\nCopia dei file ausiliari (.json, .mp3, .md) nelle rispettive cartelle in 'dist'...\n")

                # Pulizia di eventuali vecchi file duplicati lasciati nella cartella principale di dist
                file_sciolti_da_rimuovere = [
                    "bell_sound.mp3",
                    "parametri_campane.json",
                    "colori_led.json",
                    "tema_config.json",
                    "Guida.md",
                    "CABLAGGIO.md",
                    "Upgrade_Codice.md",
                    "app_icon.ico",
                    "diagram.json",
                    "README.md"
                ]
                for f_vecchio in file_sciolti_da_rimuovere:
                    p_vecchio = os.path.join(dist_dir, f_vecchio)
                    if os.path.isfile(p_vecchio):
                        try:
                            os.remove(p_vecchio)
                        except Exception:
                            pass

                mappa_copia = [
                    ("assets/bell_sound.mp3", "assets/bell_sound.mp3"),
                    ("config/parametri_campane.json", "config/parametri_campane.json"),
                    ("config/colori_led.json", "config/colori_led.json"),
                    ("config/tema_config.json", "config/tema_config.json"),
                    ("docs/Guida.md", "docs/Guida.md"),
                    ("docs/CABLAGGIO.md", "docs/CABLAGGIO.md"),
                    ("docs/Upgrade_Codice.md", "docs/Upgrade_Codice.md"),
                    ("README.md", "docs/README.md")
                ]
                if icona_trovata:
                    mappa_copia.append((os.path.relpath(icona_trovata, self.project_dir), "assets/app_icon.ico"))

                if compat_trovata:
                    mappa_copia.append((os.path.relpath(compat_trovata, self.project_dir), compat_dll))

                for src_rel, dst_rel in mappa_copia:
                    src = os.path.join(self.project_dir, src_rel)
                    dst = os.path.join(dist_dir, dst_rel)
                    if os.path.isfile(src):
                        try:
                            os.makedirs(os.path.dirname(dst), exist_ok=True)
                            shutil.copy2(src, dst)
                            self.log_output.emit(f"✔ Copiato nella cartella di destinazione: {dst_rel}\n")
                        except Exception as e:
                            self.log_output.emit(f"Avviso copia {dst_rel}: {e}\n")

                # Creazione cartella vuota predefinita per le registrazioni audio e sequenze
                try:
                    cartella_registrazioni = os.path.join(dist_dir, "Registrazioni")
                    os.makedirs(cartella_registrazioni, exist_ok=True)
                    self.log_output.emit("✔ Creata cartella vuota predefinita: Registrazioni/\n")
                except Exception as e:
                    self.log_output.emit(f"Avviso creazione cartella Registrazioni: {e}\n")

                try:
                    leggimi_path = os.path.join(dist_dir, "ISTRUZIONI.txt")
                    with open(leggimi_path, "w", encoding="utf-8") as f:
                        if sys.version_info < (3, 9):
                            nota_compatibilita = (
                                "Compatibilità Sistema Operativo:\n"
                                "Questo eseguibile è compilato con stack nativo Python 3.8 + PyQt5 ed è\n"
                                "pienamente compatibile con Windows 7 SP1, Windows 8, Windows 8.1, Windows 10 e Windows 11.\n"
                            )
                        else:
                            nota_compatibilita = (
                                "Compatibilità Sistema Operativo:\n"
                                f"Questo eseguibile è compilato con Python {py_ver} + PyQt{QT_VERSION} ed è ottimizzato\n"
                                "per Windows 10 e Windows 11.\n"
                                "Per generare la versione compatibile con Windows 7, compilare l'app avviandola con Python 3.8.\n"
                            )

                        f.write(
                            "EBells26 - Istruzioni Eseguibile Standalone\n"
                            "===========================================\n\n"
                            "Per utilizzare l'eseguibile su un qualsiasi computer Windows:\n"
                            "1. Copia l'intera cartella 'dist'.\n"
                            "2. La cartella 'config/' contiene i parametri fisici e le preferenze (parametri_campane.json, tema_config.json, colori_led.json).\n"
                            "3. La cartella 'docs/' contiene la documentazione tecnica e schemi di cablaggio (Guida.md, CABLAGGIO.md, Upgrade_Codice.md, README.md).\n"
                            "4. La cartella 'assets/' contiene il campione audio e le risorse grafiche (bell_sound.mp3, app_icon.ico).\n"
                            "5. La cartella 'Registrazioni/' è la cartella predefinita per l'apertura e il salvataggio dei file audio e sequenze.\n"
                            "6. Avvia EBells26.exe facendo doppio click.\n\n"
                            f"{nota_compatibilita}"
                        )
                except Exception:
                    pass

                self.build_finished.emit(True, "File .exe creato ed estratto con successo!", dist_dir)
            else:
                self.build_finished.emit(False, f"Errore durante la compilazione (codice {ret}).", "")

        except Exception as e:
            self.log_output.emit(f"\nErrore imprevisto durante l'estrazione: {str(e)}\n")
            self.build_finished.emit(False, str(e), "")

    def annulla(self):
        self._is_cancelled = True
        if self.process:
            try:
                self.process.terminate()
            except Exception:
                pass
