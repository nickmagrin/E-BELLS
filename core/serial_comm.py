import time
import struct
import serial
from PyQt6.QtCore import QThread, pyqtSignal
from core.config import (
    SYNC1, SYNC2, MSG_DATA, MSG_TOCCO, MSG_CONFIG, MSG_PULSANTE, MSG_OLED, NOTE_FREQUENZE_DEFAULT
)

class SerialThread(QThread):
    """Thread di comunicazione seriale asincrono con Arduino."""
    data_received = pyqtSignal(dict, int)
    num_campanes_received = pyqtSignal(int)
    connection_lost = pyqtSignal(str)
    tocco_received = pyqtSignal(int)
    pulsante_received = pyqtSignal(int, str)
    oled_received = pyqtSignal(dict)
    sd_response = pyqtSignal(str)

    def __init__(self, port, baudrate=115200):
        super().__init__()
        self.port = port
        self.baudrate = baudrate
        self.ser = serial.Serial(port, baudrate, timeout=0.1)
        self._running = True
        self._buffer = bytearray()

    def run(self):
        """Ciclo continuo di lettura e parsing dei frame binari."""
        while self._running:
            try:
                waiting = self.ser.in_waiting if self.ser and self.ser.is_open else 0
                if waiting > 0:
                    chunk = self.ser.read(waiting)
                    if chunk:
                        self._buffer.extend(chunk)
                        self._parse_buffer()
                else:
                    time.sleep(0.002)
            except Exception as e:
                if self._running:
                    self.connection_lost.emit(str(e))
                time.sleep(0.05)

    def _parse_buffer(self):
        """Scansiona il buffer cercando header 0xAA 0x55, verifica checksum ed estrae i frame."""
        while len(self._buffer) >= 4:
            if self._buffer[0] != SYNC1 or self._buffer[1] != SYNC2:
                # Se e' una riga ASCII SD* (terminata da \n), estraila prima di scartare byte
                nl_idx = self._buffer.find(b'\n')
                sync_idx = self._buffer.find(bytes([SYNC1, SYNC2]))
                if nl_idx != -1 and (sync_idx == -1 or nl_idx < sync_idx):
                    raw_line = bytes(self._buffer[:nl_idx]).decode('utf-8', errors='ignore').strip()
                    del self._buffer[:nl_idx + 1]
                    if raw_line.startswith('SD'):
                        self.sd_response.emit(raw_line)
                    continue
                self._buffer.pop(0)
                continue

            msg_type = self._buffer[2]
            payload_len = self._buffer[3]
            frame_len = 4 + payload_len + 1

            if len(self._buffer) < frame_len:
                break

            frame = self._buffer[:frame_len]
            chk = 0
            for b in frame[2:4 + payload_len]:
                chk ^= b

            if chk == frame[4 + payload_len]:
                payload = frame[4:4 + payload_len]
                self._handle_payload(msg_type, payload)
                del self._buffer[:frame_len]
            else:
                self._buffer.pop(0)

    def _handle_payload(self, msg_type, payload):
        """Decodifica il payload binario ed emette i relativi segnali Qt."""
        try:
            if msg_type == MSG_DATA:
                if len(payload) < 2:
                    return
                n_campane = payload[0]
                expected_len = 1 + n_campane * 8 + 1
                if len(payload) < expected_len:
                    return

                stati_dict = {}
                offset = 1
                for _ in range(n_campane):
                    ic, th, thr, amp, stato = struct.unpack_from('<BhhhB', payload, offset)
                    stati_dict[ic] = {
                        'theta': th / 1000.0,
                        'theta_reale': thr / 1000.0,
                        'ampiezza': amp / 1000.0,
                        'stato': stato
                    }
                    offset += 8

                sganciato = int(payload[offset])
                self.data_received.emit(stati_dict, sganciato)

            elif msg_type == MSG_TOCCO:
                if len(payload) >= 1:
                    id_campana = int(payload[0])
                    self.tocco_received.emit(id_campana)

            elif msg_type == MSG_CONFIG:
                if len(payload) >= 1:
                    num_campanes = int(payload[0])
                    self.num_campanes_received.emit(num_campanes)

            elif msg_type == MSG_PULSANTE:
                if len(payload) >= 2:
                    ig = int(payload[0])
                    btn_num = int(payload[1])
                    mappa_btn = {1: "P1", 2: "P2", 3: "P3", 4: "P4"}
                    cmd_str = mappa_btn.get(btn_num, "P1")
                    self.pulsante_received.emit(ig, cmd_str)

            elif msg_type == MSG_OLED:
                if len(payload) >= 3:
                    screen_id = int(payload[0])
                    cursor = struct.unpack_from('<b', payload, 1)[0]
                    flags = int(payload[2])
                    raw_text = payload[3:].decode('ascii', errors='replace')
                    parts = raw_text.split('\n')
                    title = parts[0] if len(parts) > 0 else ""
                    lines = parts[1:4] if len(parts) > 1 else []
                    while len(lines) < 3:
                        lines.append("")
                    btns_raw = parts[4] if len(parts) > 4 else ""
                    buttons = btns_raw.split('|') if btns_raw else ["", "", "", ""]
                    while len(buttons) < 4:
                        buttons.append("")
                    self.oled_received.emit({
                        "screen_id": screen_id,
                        "cursor": cursor,
                        "flags": flags,
                        "title": title,
                        "lines": lines[:3],
                        "buttons": buttons[:4],
                    })

        except Exception:
            pass

    def send_cmd(self, ig, cmd):
        """Invia un comando testuale ad Arduino (es. CMD:0,P1 o CMD:0,SGANCIOTOGGLE)."""
        if self.ser and self.ser.is_open:
            try:
                line = f"CMD:{ig},{cmd}\n"
                self.ser.write(line.encode('utf-8'))
                self.ser.flush()
                return True
            except Exception:
                pass
        return False

    def send_raw_command(self, raw_str):
        """Invia una riga di comando testuale ad Arduino terminata con newline."""
        if self.ser and self.ser.is_open:
            try:
                if not raw_str.endswith('\n'):
                    raw_str += '\n'
                self.ser.write(raw_str.encode('utf-8'))
                self.ser.flush()
                return True
            except Exception:
                pass
        return False

    def invia_configurazione_pin(self, lista_pins):
        """Invia la mappatura dei pin a ciascuna campana e richiede il salvataggio in EEPROM."""
        if not (self.ser and self.ser.is_open):
            return False
        try:
            for idx, p in enumerate(lista_pins):
                step = p.get('step', 'D2')
                dir_ = p.get('dir', 'D5')
                en   = p.get('en', 'D8')
                p1   = p.get('p1', 'A0')
                p2   = p.get('p2', 'A1')
                p3   = p.get('p3', 'A2')
                p4   = p.get('p4', 'A3')
                self.send_raw_command(f"SETPIN:{idx},{step},{dir_},{en},{p1},{p2},{p3},{p4}")
                time.sleep(0.01)
            self.send_raw_command("SAVEPINS")
            return True
        except Exception:
            return False

    def invia_configurazione_oled_pin(self, oled_pins):
        """Invia i 4 pin dei pulsanti OLED all'Arduino e salva in EEPROM."""
        if not (self.ser and self.ser.is_open):
            return False
        try:
            b1, b2, b3, b4 = oled_pins[:4]
            self.send_raw_command(f"SETOLEDPINS:{b1},{b2},{b3},{b4}")
            time.sleep(0.01)
            self.send_raw_command("SAVEPINS")
            return True
        except Exception:
            return False

    def invia_pulsante_oled(self, btn_idx):
        """Invia alla scheda Arduino la pressione di uno dei 4 pulsanti virtuali OLED (0..3)."""
        if not (self.ser and self.ser.is_open):
            return False
        try:
            self.send_raw_command(f"OLEDBTN:{int(btn_idx)}")
            return True
        except Exception:
            return False

    def richiedi_stato_oled(self):
        """Richiede all'Arduino l'invio immediato dello stato corrente del display OLED."""
        if not (self.ser and self.ser.is_open):
            return False
        try:
            self.send_raw_command("GETOLED")
            return True
        except Exception:
            return False

    def invia_parametri_campane(self, tutti_params):
        """Invia i parametri fisici/cinematici di ciascuna campana e richiede il salvataggio in EEPROM."""
        if not (self.ser and self.ser.is_open):
            return False
        try:
            for idx, p in enumerate(tutti_params):
                r_salita    = int(p.get("rintocchi_salita", 10))
                r_calata    = int(p.get("rintocchi_calata", 15))
                a_distesa   = float(p.get("a_distesa_deg", 70.0))
                a_bicchiere = float(p.get("a_bicchiere_deg", 165.0))
                periodo_t   = float(p.get("periodo_t", 1.40))
                riduzione   = float(p.get("riduzione", 4.0))
                def_freq    = NOTE_FREQUENZE_DEFAULT[idx] if idx < len(NOTE_FREQUENZE_DEFAULT) else 659
                freq_hz     = int(p.get("freq_hz", def_freq))
                self.send_raw_command(
                    f"SETPARAM:{idx},{r_salita},{r_calata},{a_distesa:.1f},{a_bicchiere:.1f},{periodo_t:.2f},{riduzione:.1f},{freq_hz}"
                )
                time.sleep(0.01)
            self.send_raw_command("SAVEPARAMS")
            return True
        except Exception:
            return False


    def stop(self):
        """Arresta il thread e chiude la porta seriale in modo sicuro."""
        self._running = False
        try:
            if self.ser and self.ser.is_open:
                self.ser.close()
        except Exception:
            pass
        self.wait()
