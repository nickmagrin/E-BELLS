"""
EBells26 - Finestra di Riproduzione Audio ed Esecuzione Sequenze (.ebells / .wav)
Permette di:
1. Ascoltare registrazioni audio (.wav, .mp3, .ogg).
2. Caricare ed eseguire file di sequenza (.ebells / .json) per muovere le campane
   e riprodurre fedelmente la sequenza di segnali e rintocchi sul campanile.
"""

import os
import io
import time
import math
import wave
import pygame
from datetime import datetime

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QProgressBar, QTableWidget, QTableWidgetItem, QHeaderView,
    QMessageBox, QFrame, QWidget
)

from core import config
from core.audio_export import carica_file_sequenza


class DialogPlayerRegistrazione(QDialog):
    """Finestra pop-up per ascoltare file audio o eseguire sequenze di comandi (.ebells) sulle campane."""

    def __init__(self, percorso_file, dispatch_comando_callback=None, suona_tocco_callback=None, arresta_campane_callback=None, parent=None):
        super().__init__(parent)
        self.percorso_file = percorso_file
        self.dispatch_comando_callback = dispatch_comando_callback
        self.suona_tocco_callback = suona_tocco_callback
        self.arresta_campane_callback = arresta_campane_callback

        self.nome_file = os.path.basename(percorso_file)
        self.estensione = os.path.splitext(self.nome_file)[1].lower()

        self.is_sequenza = self.estensione in [".ebells", ".json"]
        self.is_audio = self.estensione in [".wav", ".mp3", ".ogg", ".flac", ".mp4", ".m4a", ".aac"]

        # Stato di riproduzione
        self.is_in_esecuzione = False
        self.tempo_virtuale = 0.0
        self.ultimo_tempo_reale = 0.0
        self.durata_totale = 1.0
        self.velocita_2x = False
        self.timer_aggiornamento = None

        # Dati specifici
        self.sound_obj_1x = None
        self.sound_obj_2x = None
        self.canale_audio = None
        self.dati_sequenza = None
        self.eventi_unificati = []
        self.prossimo_indice_evento = 0

        self.setWindowTitle(f"EBells26 - {'Esecuzione Sequenza' if self.is_sequenza else 'Riproduzione Audio'}: {self.nome_file}")
        if self.is_sequenza:
            self.resize(680, 520)
            self.setMinimumSize(540, 400)
        else:
            self.resize(680, 320)
            self.setMinimumSize(520, 270)

        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)
        self.setModal(False)

        self._carica_dati_file()
        self._inizializza_ui()

    def _crea_suono_2x(self, sound_base):
        """Genera un oggetto Sound a velocità doppia (2x) mediante decimazione 2:1 dei frame PCM."""
        if not sound_base:
            return None
        try:
            init_info = pygame.mixer.get_init()
            if not init_info:
                return None
            freq, fmt, channels = init_info
            raw = sound_base.get_raw()
            if not raw:
                return None

            import array
            bytes_per_sample = max(1, abs(fmt) // 8)
            frame_size = bytes_per_sample * channels

            if frame_size == 4:
                arr = array.array('I', raw)
                raw_2x = arr[::2].tobytes()
            elif frame_size == 2:
                arr = array.array('H', raw)
                raw_2x = arr[::2].tobytes()
            elif frame_size == 8:
                arr = array.array('Q', raw)
                raw_2x = arr[::2].tobytes()
            elif frame_size == 1:
                raw_2x = raw[::2]
            else:
                raw_2x = bytearray()
                step = frame_size * 2
                for i in range(0, len(raw), step):
                    raw_2x.extend(raw[i:i + frame_size])
                raw_2x = bytes(raw_2x)

            return pygame.mixer.Sound(buffer=raw_2x)
        except Exception as e:
            print(f"EBells26 Player: Impossibile generare suono 2x: {e}")
            return None

    def _carica_dati_file(self):
        """Carica le informazioni dal file audio o dal file di sequenza .ebells."""
        if self.is_sequenza:
            try:
                self.dati_sequenza = carica_file_sequenza(self.percorso_file)
                self.durata_totale = max(0.5, float(self.dati_sequenza.get("durata_secondi", 1.0)))

                # Unifica comandi di movimento e rintocchi audio in un'unica timeline ordinata
                comandi = self.dati_sequenza.get("eventi_comandi", [])
                rintocchi = self.dati_sequenza.get("eventi_audio", [])

                lista_temp = []
                for c in comandi:
                    lista_temp.append({
                        "tipo": "comando",
                        "tempo": float(c.get("tempo", 0.0)),
                        "campana": int(c.get("campana", 0)),
                        "valore": str(c.get("comando", "P1"))
                    })
                for r in rintocchi:
                    t_val = float(r[0]) if isinstance(r, (tuple, list)) else float(r.get("tempo", 0.0))
                    c_val = int(r[1]) if isinstance(r, (tuple, list)) else int(r.get("campana", 0))
                    lista_temp.append({
                        "tipo": "audio",
                        "tempo": t_val,
                        "campana": c_val,
                        "valore": "Tocco Acustico"
                    })

                self.eventi_unificati = sorted(lista_temp, key=lambda x: x["tempo"])
            except Exception as e:
                QMessageBox.critical(self, "Errore Lettura Sequenza", f"Impossibile leggere il file di sequenza:\n{e}")
                self.dati_sequenza = {}
                self.eventi_unificati = []

        elif self.is_audio:
            try:
                if not pygame.mixer.get_init():
                    pygame.mixer.init()

                # Se il file è MP4 o AAC container, estrae lo stream PCM con FFmpeg
                if self.estensione in [".mp4", ".m4a", ".aac"]:
                    try:
                        from core.audio_export import trova_eseguibile_ffmpeg
                        import io
                        import subprocess
                        exe = trova_eseguibile_ffmpeg()
                        if exe:
                            res = subprocess.run([exe, "-i", self.percorso_file, "-f", "wav", "-"], capture_output=True)
                            if res.stdout:
                                self.sound_obj_1x = pygame.mixer.Sound(io.BytesIO(res.stdout))
                    except Exception:
                        pass

                if self.sound_obj_1x is None:
                    self.sound_obj_1x = pygame.mixer.Sound(self.percorso_file)

                self.durata_totale = max(0.5, self.sound_obj_1x.get_length())
                self.sound_obj_2x = self._crea_suono_2x(self.sound_obj_1x)
            except Exception:
                # Fallback con modulo wave se WAV
                if self.estensione == ".wav":
                    try:
                        with wave.open(self.percorso_file, 'rb') as wf:
                            frames = wf.getnframes()
                            rate = wf.getframerate()
                            self.durata_totale = max(0.5, frames / float(rate))
                    except Exception:
                        self.durata_totale = 5.0
                else:
                    self.durata_totale = 5.0

    def _inizializza_ui(self):
        """Costruisce i componenti dell'interfaccia utente in stile coerente con il tema."""
        is_scuro = (config.TEMA_ATTUALE == "scuro")
        bg_col = "#1e293b" if is_scuro else "#ffffff"
        fg_col = "#f8fafc" if is_scuro else "#0f172a"
        border_col = "#334155" if is_scuro else "#cbd5e1"

        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg_col};
                color: {fg_col};
            }}
            QLabel {{
                color: {fg_col};
            }}
            QProgressBar {{
                border: 1px solid {border_col};
                border-radius: 4px;
                text-align: center;
                background-color: {'#0f172a' if is_scuro else '#f1f5f9'};
                color: {fg_col};
                height: 18px;
                font-weight: bold;
                font-size: 8pt;
            }}
            QProgressBar::chunk {{
                background-color: #2563eb;
                border-radius: 3px;
            }}
        """)

        layout_master = QVBoxLayout(self)
        layout_master.setContentsMargins(18, 16, 18, 16)
        layout_master.setSpacing(12)

        # 1. Riquadro Intestazione con info file
        frame_header = QFrame()
        frame_header.setStyleSheet(f"""
            QFrame {{
                background-color: {'#0f172a' if is_scuro else '#f8fafc'};
                border: 1px solid {border_col};
                border-radius: 6px;
                padding: 10px;
            }}
        """)
        lay_hdr = QVBoxLayout(frame_header)
        lay_hdr.setSpacing(5)
        lay_hdr.setContentsMargins(10, 8, 10, 8)

        tipo_str = "📜 File Sequenza Comandi EBells26" if self.is_sequenza else "🎵 Traccia Audio Registrata"
        col_tipo = "#60a5fa" if is_scuro else "#1d4ed8"
        lbl_tipo = QLabel(f"<b>{tipo_str}</b>")
        lbl_tipo.setWordWrap(True)
        lbl_tipo.setStyleSheet(f"font-size: 10pt; color: {col_tipo}; border: none; background: transparent;")
        lay_hdr.addWidget(lbl_tipo)

        lbl_nome = QLabel(f"<b>File:</b> {self.nome_file}")
        lbl_nome.setWordWrap(True)
        lbl_nome.setStyleSheet("font-size: 9pt; border: none; background: transparent;")
        lay_hdr.addWidget(lbl_nome)

        minuti_tot = int(self.durata_totale // 60)
        secondi_tot = self.durata_totale % 60
        info_durata = f"<b>Durata totale:</b> {self.durata_totale:.2f} s ({minuti_tot:02d}:{secondi_tot:04.1f})"
        if self.is_sequenza and self.dati_sequenza:
            num_c = len(self.dati_sequenza.get("eventi_comandi", []))
            num_a = len(self.dati_sequenza.get("eventi_audio", []))
            info_durata += f" &nbsp;|&nbsp; <b>Comandi:</b> {num_c} &nbsp;|&nbsp; <b>Rintocchi:</b> {num_a}"

        lbl_durata = QLabel(info_durata)
        lbl_durata.setWordWrap(True)
        lbl_durata.setStyleSheet(f"color: {'#cbd5e1' if is_scuro else '#334155'}; font-size: 8.5pt; border: none; background: transparent;")
        lay_hdr.addWidget(lbl_durata)

        lbl_percorso = QLabel(f"<b>Percorso:</b> {self.percorso_file}")
        lbl_percorso.setWordWrap(True)
        lbl_percorso.setStyleSheet(f"color: {'#94a3b8' if is_scuro else '#64748b'}; font-size: 8pt; border: none; background: transparent;")
        lay_hdr.addWidget(lbl_percorso)

        layout_master.addWidget(frame_header)

        # 2. Se è una sequenza, mostra tabella con anteprima cronologica degli eventi
        if self.is_sequenza:
            lbl_anteprima = QLabel("<b>Sequenza temporale dei segnali:</b>")
            lbl_anteprima.setStyleSheet("font-size: 8.5pt;")
            layout_master.addWidget(lbl_anteprima)

            self.tabella_eventi = QTableWidget()
            self.tabella_eventi.setColumnCount(4)
            self.tabella_eventi.setHorizontalHeaderLabels(["Tempo (s)", "Campana", "Tipo", "Azione / Segnale"])
            self.tabella_eventi.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            self.tabella_eventi.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            self.tabella_eventi.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            self.tabella_eventi.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
            self.tabella_eventi.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            self.tabella_eventi.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
            self.tabella_eventi.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

            if is_scuro:
                self.tabella_eventi.setStyleSheet("""
                    QTableWidget {
                        background-color: #0f172a;
                        color: #f8fafc;
                        border: 1px solid #334155;
                        border-radius: 4px;
                        gridline-color: #1e293b;
                        font-size: 8.5pt;
                    }
                    QHeaderView::section {
                        background-color: #1e293b;
                        color: #94a3b8;
                        font-weight: bold;
                        border: 1px solid #334155;
                        padding: 4px;
                    }
                    QTableWidget::item:selected {
                        background-color: #2563eb;
                        color: #ffffff;
                    }
                """)
            else:
                self.tabella_eventi.setStyleSheet("""
                    QTableWidget {
                        background-color: #ffffff;
                        color: #0f172a;
                        border: 1px solid #cbd5e1;
                        border-radius: 4px;
                        gridline-color: #f1f5f9;
                        font-size: 8.5pt;
                    }
                    QHeaderView::section {
                        background-color: #f8fafc;
                        color: #475569;
                        font-weight: bold;
                        border: 1px solid #cbd5e1;
                        padding: 4px;
                    }
                    QTableWidget::item:selected {
                        background-color: #3b82f6;
                        color: #ffffff;
                    }
                """)

            self.tabella_eventi.setRowCount(len(self.eventi_unificati))
            nomi_comandi = {
                "P1": "P1 - DISTESA",
                "P2": "P2 - SALITA",
                "P3": "P3 - CONCERTO",
                "P4": "P4 - CALATA",
                "SGANCIOTOGGLE": "Sgancio / Riaggancio"
            }

            for row, ev in enumerate(self.eventi_unificati):
                t_str = f"{ev['tempo']:.3f} s"
                c_str = f"Campana {ev['campana'] + 1}"
                tipo_ev = "Comando Moto" if ev["tipo"] == "comando" else "Rintocco"
                val_ev = nomi_comandi.get(ev["valore"], ev["valore"])

                it_t = QTableWidgetItem(t_str)
                it_t.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                it_c = QTableWidgetItem(c_str)
                it_c.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                it_tipo = QTableWidgetItem(tipo_ev)
                it_tipo.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                it_val = QTableWidgetItem(val_ev)

                if ev["tipo"] == "comando":
                    it_val.setForeground(QColor("#38bdf8" if is_scuro else "#0284c7"))
                else:
                    it_val.setForeground(QColor("#fbbf24" if is_scuro else "#d97706"))

                self.tabella_eventi.setItem(row, 0, it_t)
                self.tabella_eventi.setItem(row, 1, it_c)
                self.tabella_eventi.setItem(row, 2, it_tipo)
                self.tabella_eventi.setItem(row, 3, it_val)

            layout_master.addWidget(self.tabella_eventi, stretch=1)
        else:
            # Nel player sonoro aggiungiamo uno stretch per distanziare armonicamente i controlli
            layout_master.addStretch(1)

        # 3. Barra di avanzamento e tempi
        lay_progress = QVBoxLayout()
        lay_progress.setSpacing(4)

        lay_labels_t = QHBoxLayout()
        self.lbl_tempo_trascorso = QLabel("00:00.0")
        self.lbl_tempo_trascorso.setStyleSheet("font-weight: bold; font-size: 8.5pt;")
        self.lbl_tempo_totale = QLabel(f"{int(self.durata_totale // 60):02d}:{self.durata_totale % 60:04.1f}")
        self.lbl_tempo_totale.setStyleSheet("font-weight: bold; font-size: 8.5pt; color: #94a3b8;" if is_scuro else "font-weight: bold; font-size: 8.5pt; color: #64748b;")

        lay_labels_t.addWidget(self.lbl_tempo_trascorso)
        lay_labels_t.addStretch()
        lay_labels_t.addWidget(self.lbl_tempo_totale)
        lay_progress.addLayout(lay_labels_t)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 1000)
        self.progress_bar.setValue(0)
        lay_progress.addWidget(self.progress_bar)

        layout_master.addLayout(lay_progress)

        # 4. Barra inferiore con controlli Play / Stop / Velocità 2x e Chiudi
        layout_controlli = QHBoxLayout()
        layout_controlli.setSpacing(10)

        # Pulsante Play / Esegui
        btn_label = "▶ Esegui Sequenza sul Campanile" if self.is_sequenza else "▶ Riproduci Audio"
        self.btn_play = QPushButton(btn_label)
        self.btn_play.setFixedHeight(32)
        self.btn_play.setStyleSheet("""
            QPushButton {
                background-color: #16a34a;
                color: #ffffff;
                font-size: 9pt;
                font-weight: bold;
                border-radius: 4px;
                padding: 4px 14px;
            }
            QPushButton:hover {
                background-color: #15803d;
            }
        """)
        self.btn_play.clicked.connect(self.avvia_esecuzione)
        layout_controlli.addWidget(self.btn_play)

        # Pulsante Stop
        self.btn_stop = QPushButton("■ Stop")
        self.btn_stop.setFixedHeight(32)
        self.btn_stop.setEnabled(False)
        self.btn_stop.setStyleSheet("""
            QPushButton {
                background-color: #ef4444;
                color: #ffffff;
                font-size: 9pt;
                font-weight: bold;
                border-radius: 4px;
                padding: 4px 14px;
            }
            QPushButton:hover {
                background-color: #dc2626;
            }
            QPushButton:disabled {
                background-color: #64748b;
                color: #94a3b8;
            }
        """)
        self.btn_stop.clicked.connect(self.ferma_esecuzione)
        layout_controlli.addWidget(self.btn_stop)

        # Pulsante Riprendi posizionato tra Stop e 2x
        self.btn_riprendi = QPushButton("⏯ Riprendi")
        self.btn_riprendi.setFixedHeight(32)
        self.btn_riprendi.setEnabled(False)
        self.btn_riprendi.setToolTip("Riprende la riproduzione dal punto esatto in cui è stata fermata con Stop")
        self.btn_riprendi.setStyleSheet("""
            QPushButton {
                background-color: #0284c7;
                color: #ffffff;
                font-size: 9pt;
                font-weight: bold;
                border-radius: 4px;
                padding: 4px 14px;
            }
            QPushButton:hover {
                background-color: #0369a1;
            }
            QPushButton:disabled {
                background-color: #64748b;
                color: #94a3b8;
            }
        """)
        self.btn_riprendi.clicked.connect(self.riprendi_esecuzione)
        layout_controlli.addWidget(self.btn_riprendi)

        # Pulsante Doppia Velocità (2x) posizionato a fianco di Riprendi
        self.btn_velocita = QPushButton("⏩ 2x")
        self.btn_velocita.setFixedHeight(32)
        self.btn_velocita.setCheckable(True)
        self.btn_velocita.setChecked(False)
        self.btn_velocita.setToolTip("Riproduci al doppio della velocità (2x)")
        self._aggiorna_stile_btn_velocita()
        self.btn_velocita.clicked.connect(self._on_toggle_velocita)
        layout_controlli.addWidget(self.btn_velocita)

        layout_controlli.addStretch()

        btn_chiudi = QPushButton("Chiudi")
        btn_chiudi.setFixedHeight(32)
        btn_chiudi.setFixedWidth(90)
        btn_chiudi.setStyleSheet("""
            QPushButton {
                background-color: #e2e8f0;
                color: #0f172a;
                font-size: 9pt;
                font-weight: bold;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #cbd5e1;
            }
        """ if not is_scuro else """
            QPushButton {
                background-color: #334155;
                color: #f8fafc;
                font-size: 9pt;
                font-weight: bold;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #475569;
            }
        """)
        btn_chiudi.clicked.connect(self.accept)
        layout_controlli.addWidget(btn_chiudi)

        layout_master.addLayout(layout_controlli)

    def _aggiorna_stile_btn_velocita(self):
        """Aggiorna lo stile visivo del pulsante di velocità 2x in base allo stato attivo o non attivo."""
        is_scuro = (config.TEMA_ATTUALE == "scuro")
        if self.btn_velocita.isChecked():
            self.btn_velocita.setText("⏩ 2x [ATTIVO]")
            self.btn_velocita.setToolTip("Velocità 2x attiva (fai clic per tornare a velocità normale 1x)")
            self.btn_velocita.setStyleSheet("""
                QPushButton {
                    background-color: #d97706;
                    color: #ffffff;
                    font-size: 9pt;
                    font-weight: bold;
                    border: 1px solid #b45309;
                    border-radius: 4px;
                    padding: 4px 12px;
                }
                QPushButton:hover {
                    background-color: #b45309;
                }
            """)
        else:
            self.btn_velocita.setText("⏩ 2x")
            self.btn_velocita.setToolTip("Riproduci al doppio della velocità (2x)")
            if is_scuro:
                self.btn_velocita.setStyleSheet("""
                    QPushButton {
                        background-color: #334155;
                        color: #f8fafc;
                        font-size: 9pt;
                        font-weight: bold;
                        border: 1px solid #475569;
                        border-radius: 4px;
                        padding: 4px 12px;
                    }
                    QPushButton:hover {
                        background-color: #475569;
                    }
                """)
            else:
                self.btn_velocita.setStyleSheet("""
                    QPushButton {
                        background-color: #e2e8f0;
                        color: #0f172a;
                        font-size: 9pt;
                        font-weight: bold;
                        border: 1px solid #cbd5e1;
                        border-radius: 4px;
                        padding: 4px 12px;
                    }
                    QPushButton:hover {
                        background-color: #cbd5e1;
                    }
                """)

    def _on_toggle_velocita(self):
        """Gestisce il click sul pulsante ⏩ 2x, applicando il cambio di velocità anche se in esecuzione."""
        self.velocita_2x = self.btn_velocita.isChecked()
        self._aggiorna_stile_btn_velocita()

        # Se non è in esecuzione, aggiorna solo l'etichetta del tempo se all'inizio
        if not self.is_in_esecuzione:
            if self.tempo_virtuale == 0.0:
                suffisso = " (2x)" if self.velocita_2x else ""
                self.lbl_tempo_trascorso.setText(f"00:00.0{suffisso}")
            return

        # Se è in esecuzione, adegua la riproduzione in corso al nuovo fattore
        self._cambia_velocita_in_corso()

    def _cambia_velocita_in_corso(self):
        """Modifica la velocità di riproduzione al volo senza interrompere il flusso temporale."""
        if self.is_audio:
            # Per l'audio, calcola il punto relativo corrente e riavvia dal campione corrispondente
            ratio = min(1.0, self.tempo_virtuale / max(0.1, self.durata_totale))
            if ratio >= 1.0:
                self.ferma_esecuzione()
                return

            try:
                if self.canale_audio:
                    self.canale_audio.stop()
            except Exception:
                pass
            try:
                pygame.mixer.stop()
            except Exception:
                pass

            snd_target = self.sound_obj_2x if (self.velocita_2x and self.sound_obj_2x) else self.sound_obj_1x
            if snd_target:
                try:
                    raw_target = snd_target.get_raw()
                    init_info = pygame.mixer.get_init()
                    frame_size = (max(1, abs(init_info[1]) // 8)) * init_info[2] if init_info else 4
                    total_frames = len(raw_target) // frame_size
                    start_frame = int(ratio * total_frames)
                    start_byte = start_frame * frame_size
                    if start_byte < len(raw_target):
                        snd_slice = pygame.mixer.Sound(buffer=raw_target[start_byte:])
                        self.canale_audio = snd_slice.play()
                    else:
                        self.ferma_esecuzione()
                except Exception as e:
                    print(f"Errore cambio velocità audio al volo: {e}")
                    try:
                        self.canale_audio = snd_target.play()
                    except Exception:
                        pass

    def avvia_esecuzione(self):
        """Avvia la riproduzione del file audio o l'esecuzione della sequenza di segnali dall'inizio."""
        if self.is_in_esecuzione:
            return

        self.is_in_esecuzione = True
        self.tempo_virtuale = 0.0
        self.ultimo_tempo_reale = time.time()
        self.prossimo_indice_evento = 0
        self.btn_play.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.btn_riprendi.setEnabled(False)

        if self.is_audio:
            snd_da_suonare = self.sound_obj_2x if (self.velocita_2x and self.sound_obj_2x) else self.sound_obj_1x
            if snd_da_suonare:
                try:
                    self.canale_audio = snd_da_suonare.play()
                except Exception:
                    pass

        # Timer a 20 ms per aggiornamento fluido avanzamento ed emissione eventi
        if self.timer_aggiornamento is None:
            self.timer_aggiornamento = QTimer(self)
            self.timer_aggiornamento.timeout.connect(self._tick_avanzamento)
        self.timer_aggiornamento.start(20)

    def riprendi_esecuzione(self):
        """Riprende la riproduzione audio o l'esecuzione della sequenza dal punto esatto in cui era stata stoppata."""
        if self.is_in_esecuzione:
            return

        if self.tempo_virtuale >= self.durata_totale:
            self.avvia_esecuzione()
            return

        self.is_in_esecuzione = True
        self.ultimo_tempo_reale = time.time()
        self.btn_play.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.btn_riprendi.setEnabled(False)

        if self.is_audio:
            ratio = min(1.0, self.tempo_virtuale / max(0.1, self.durata_totale))
            snd_target = self.sound_obj_2x if (self.velocita_2x and self.sound_obj_2x) else self.sound_obj_1x
            if snd_target:
                try:
                    raw_target = snd_target.get_raw()
                    init_info = pygame.mixer.get_init()
                    frame_size = (max(1, abs(init_info[1]) // 8)) * init_info[2] if init_info else 4
                    total_frames = len(raw_target) // frame_size
                    start_frame = int(ratio * total_frames)
                    start_byte = start_frame * frame_size
                    if start_byte < len(raw_target):
                        snd_slice = pygame.mixer.Sound(buffer=raw_target[start_byte:])
                        self.canale_audio = snd_slice.play()
                    else:
                        self.ferma_esecuzione(resetta=True)
                        return
                except Exception as e:
                    print(f"Errore ripresa audio: {e}")
                    try:
                        self.canale_audio = snd_target.play()
                    except Exception:
                        pass

        elif self.is_sequenza and self.eventi_unificati:
            # Sincronizza l'indice dell'evento al punto temporale corrente
            self.prossimo_indice_evento = 0
            while (self.prossimo_indice_evento < len(self.eventi_unificati) and
                   self.eventi_unificati[self.prossimo_indice_evento]["tempo"] <= self.tempo_virtuale):
                self.prossimo_indice_evento += 1

        if self.timer_aggiornamento is None:
            self.timer_aggiornamento = QTimer(self)
            self.timer_aggiornamento.timeout.connect(self._tick_avanzamento)
        self.timer_aggiornamento.start(20)

    def _tick_avanzamento(self):
        """Metronomo per aggiornare barra di avanzamento ed emettere comandi/rintocchi."""
        if not self.is_in_esecuzione:
            return

        ora = time.time()
        dt = max(0.0, ora - self.ultimo_tempo_reale)
        self.ultimo_tempo_reale = ora

        fattore = 2.0 if self.velocita_2x else 1.0
        self.tempo_virtuale += dt * fattore

        t_visibile = min(self.durata_totale, self.tempo_virtuale)
        ratio = min(1.0, t_visibile / max(0.1, self.durata_totale))

        # Aggiorna progress bar e label
        self.progress_bar.setValue(int(ratio * 1000))
        minuti = int(t_visibile // 60)
        secondi = t_visibile % 60
        testo_t = f"{minuti:02d}:{secondi:04.1f}"
        if self.velocita_2x:
            testo_t += " (2x)"
        self.lbl_tempo_trascorso.setText(testo_t)

        # Se sequenza, emette i comandi alle campane e i tocchi
        if self.is_sequenza and self.eventi_unificati:
            while (self.prossimo_indice_evento < len(self.eventi_unificati) and
                   self.eventi_unificati[self.prossimo_indice_evento]["tempo"] <= self.tempo_virtuale):
                ev = self.eventi_unificati[self.prossimo_indice_evento]
                self._esegui_singolo_evento(ev, self.prossimo_indice_evento)
                self.prossimo_indice_evento += 1

        # Controllo completamento naturale al termine della traccia
        if self.tempo_virtuale >= self.durata_totale:
            self.ferma_esecuzione(resetta=True)

    def _esegui_singolo_evento(self, ev, indice):
        """Invia il segnale di movimento alla campana o emette il rintocco sonoro."""
        campana = ev["campana"]
        valore = ev["valore"]

        if ev["tipo"] == "comando":
            if self.dispatch_comando_callback:
                if valore == "SGANCIOTOGGLE":
                    # Inoltra sgancio globale se supportato
                    if hasattr(self.parent(), 'premi_pulsante_sgancio'):
                        self.parent().premi_pulsante_sgancio()
                else:
                    self.dispatch_comando_callback(campana, valore)
        elif ev["tipo"] == "audio":
            if self.suona_tocco_callback:
                self.suona_tocco_callback(campana)

        # Evidenzia la riga corrispondente nella tabella
        if hasattr(self, 'tabella_eventi') and indice < self.tabella_eventi.rowCount():
            self.tabella_eventi.selectRow(indice)

    def ferma_esecuzione(self, resetta=False):
        """Interrompe l'audio o la sequenza attiva, arrestando le campane e abilitando Riprendi se fermato a metà."""
        self.is_in_esecuzione = False
        if self.timer_aggiornamento and self.timer_aggiornamento.isActive():
            self.timer_aggiornamento.stop()

        if self.canale_audio:
            try:
                self.canale_audio.stop()
            except Exception:
                pass
            self.canale_audio = None

        if self.sound_obj_1x:
            try:
                self.sound_obj_1x.stop()
            except Exception:
                pass

        if self.sound_obj_2x:
            try:
                self.sound_obj_2x.stop()
            except Exception:
                pass

        try:
            pygame.mixer.stop()
        except Exception:
            pass

        if self.is_sequenza and self.arresta_campane_callback:
            try:
                self.arresta_campane_callback()
            except Exception:
                pass

        self.btn_play.setEnabled(True)
        self.btn_stop.setEnabled(False)

        if resetta:
            self.tempo_virtuale = 0.0
            self.prossimo_indice_evento = 0
            self.progress_bar.setValue(0)
            suffisso = " (2x)" if self.velocita_2x else ""
            self.lbl_tempo_trascorso.setText(f"00:00.0{suffisso}")
            self.btn_riprendi.setEnabled(False)
        else:
            # Se è stato stoppato prima del termine, abilita il pulsante Riprendi
            puo_riprendere = (0.0 < self.tempo_virtuale < self.durata_totale)
            self.btn_riprendi.setEnabled(puo_riprendere)

    def accept(self):
        """Intercetta la chiusura con il pulsante 'Chiudi' arrestando audio e comandi."""
        self.ferma_esecuzione(resetta=True)
        super().accept()

    def reject(self):
        """Intercetta la chiusura con tasto Esc o annullamento arrestando audio e comandi."""
        self.ferma_esecuzione(resetta=True)
        super().reject()

    def closeEvent(self, event):
        """Intercetta la chiusura della finestra ('X') arrestando audio e comandi."""
        self.ferma_esecuzione(resetta=True)
        event.accept()
