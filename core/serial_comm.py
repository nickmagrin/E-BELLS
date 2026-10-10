import time
import struct
import serial
from PyQt6.QtCore import QThread, pyqtSignal
from core.config import (
    SYNC1, SYNC2, MSG_DATA, MSG_TOCCO, MSG_CONFIG, suono_battacchio
)

class SerialThread(QThread):
    """Thread di comunicazione seriale asincrono con Arduino."""
    data_received = pyqtSignal(dict, int)
    num_campanes_received = pyqtSignal(int)
    connection_lost = pyqtSignal(str)
    tocco_received = pyqtSignal(int)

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
                    if suono_battacchio:
                        suono_battacchio.play()
                    self.tocco_received.emit(id_campana)

            elif msg_type == MSG_CONFIG:
                if len(payload) >= 1:
                    num_campanes = int(payload[0])
                    self.num_campanes_received.emit(num_campanes)

        except Exception:
            pass

    def send_cmd(self, ig, cmd):
        """Invia un comando testuale ad Arduino (es. CMD:0,P1 o CMD:0,SGANCIOTOGGLE)."""
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(f"CMD:{ig},{cmd}\n".encode('utf-8'))
            except Exception:
                pass

    def stop(self):
        """Arresta il thread e chiude la porta seriale in modo sicuro."""
        self._running = False
        try:
            if self.ser and self.ser.is_open:
                self.ser.close()
        except Exception:
            pass
        self.wait()
