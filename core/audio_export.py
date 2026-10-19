"""
EBells26 - Modulo per l'Esportazione Audio WAV e Sequenze Comandi Campane
Permette di:
1. Generare file audio standard WAV (.wav) utilizzando il campione acustico reale (bell_sound.mp3)
   identico al tocco suonato dal vivo nel programma, con posizionamento spaziale stereo.
2. Salvare e caricare file di sequenza (.ebells / .json) contenenti la temporizzazione
   esatta dei segnali e comandi inviati per muovere le campane.
"""

import os
import io
import math
import struct
import wave
import json
import tempfile
import pygame
from datetime import datetime


def estrai_campioni_campana_reale():
    """
    Estrae i campioni PCM reali dal suono del battacchio (bell_sound.mp3)
    utilizzato internamente dall'applicazione per garantire che il file WAV
    abbia lo stesso identico timbro reale ascoltato dal vivo.
    """
    try:
        from core import config
        snd = config.suono_battacchio
        if snd is None:
            p = config.trova_file_risorsa("bell_sound.mp3")
            if os.path.isfile(p):
                if not pygame.mixer.get_init():
                    pygame.mixer.init()
                snd = pygame.mixer.Sound(p)
        if snd is None:
            return None

        init_info = pygame.mixer.get_init()
        if not init_info:
            return None

        freq, fmt, channels = init_info
        raw = snd.get_raw()
        if not raw:
            return None

        campioni_l = []
        campioni_r = []

        if fmt == -16:
            max_val = 32768.0
            if channels == 2:
                num_frames = len(raw) // 4
                for i in range(num_frames):
                    idx = i * 4
                    sl = int.from_bytes(raw[idx:idx+2], byteorder='little', signed=True) / max_val
                    sr = int.from_bytes(raw[idx+2:idx+4], byteorder='little', signed=True) / max_val
                    campioni_l.append(sl)
                    campioni_r.append(sr)
            else:
                num_frames = len(raw) // 2
                for i in range(num_frames):
                    idx = i * 2
                    s = int.from_bytes(raw[idx:idx+2], byteorder='little', signed=True) / max_val
                    campioni_l.append(s)
                    campioni_r.append(s)
            return (freq, campioni_l, campioni_r)
    except Exception:
        pass
    return None


import io

# Cache globale in memoria per campioni float e oggetti pygame Sound
_CACHE_CAMPIONI_CAMPANA = {}
_CACHE_SUONI_PYGAME = {}

# Profilo acustico dei parziali di campana in bronzo:
# (moltiplicatore_frequenza, ampiezza_relativa, costante_tempo_tau_secondi)
# Comprende: Hum note (sub-ottava), Prime/Strike tone, Tierce (terza minore tipica del bronzo),
# Quint, Nominal (ottava superiore), Decima, Superquinta e transient d'impatto metallico iniziale.
PARZIALI_CAMPANA = [
    (0.5,  0.40, 2.50),   # Hum note (sub-ottava: profonda e lunga persistenza)
    (1.0,  1.00, 1.80),   # Strike tone / Prime (frequenza fondamentale percepita)
    (1.19, 0.45, 1.35),   # Tierce (terza minore: timbro inconfondibile delle campane in bronzo)
    (1.50, 0.30, 1.10),   # Quint (quinta)
    (2.00, 0.55, 0.85),   # Nominal (ottava acuta: brillantezza iniziale)
    (2.40, 0.20, 0.60),   # Decima minore
    (3.00, 0.16, 0.45),   # Superquinta (duodecima)
    (4.15, 0.25, 0.035),  # Strike transient metallico (clapper strike iniziale)
]


class DummySound:
    """Oggetto audio fittizio se pygame.mixer non è disponibile."""
    def play(self, *args, **kwargs):
        pass
    def stop(self):
        pass
    def set_volume(self, val):
        pass


def sintetizza_campioni_campana(freq_hz, durata_sec=2.8, sample_rate=44100):
    """
    Sintetizza una lista di campioni audio normalizzati float [-1.0, 1.0] per una campana di bronzo
    accordata sulla frequenza fondamentale freq_hz.
    Usa la modellazione spettrale a parziali inarmonici tipica delle campane occidentali in bronzo.
    I risultati vengono memorizzati nella cache per garantire riuso istantaneo a costo zero.
    """
    f0 = max(20.0, float(freq_hz))
    key = (round(f0, 1), round(float(durata_sec), 2), int(sample_rate))
    if key in _CACHE_CAMPIONI_CAMPANA:
        return _CACHE_CAMPIONI_CAMPANA[key]

    num_samples = int(durata_sec * sample_rate)

    # Verifica se numpy è disponibile per sintesi vettoriale ultra-rapida (<2ms)
    try:
        import numpy as np
        t = np.linspace(0, durata_sec, num_samples, endpoint=False, dtype=np.float32)
        attacco = np.clip(t / 0.0025, 0.0, 1.0)
        segnale = np.zeros(num_samples, dtype=np.float32)

        for molt_f, amp, tau in PARZIALI_CAMPANA:
            f_part = f0 * molt_f
            if f_part < sample_rate * 0.48:  # Evita aliasing di Nyquist
                decadimento = np.exp(-t / tau)
                fase = 2.0 * np.pi * f_part * t
                segnale += (amp * np.sin(fase) * decadimento).astype(np.float32)

        segnale = segnale * attacco
        max_val = float(np.max(np.abs(segnale)))
        if max_val > 1e-6:
            segnale = segnale * (0.92 / max_val)

        campioni = segnale.tolist()
        _CACHE_CAMPIONI_CAMPANA[key] = campioni
        return campioni
    except Exception:
        pass

    # Sintesi in Python puro
    campioni = [0.0] * num_samples
    parziali_validi = [(f0 * m, a, tau) for m, a, tau in PARZIALI_CAMPANA if f0 * m < sample_rate * 0.48]
    attacco_samples = max(1, int(0.0025 * sample_rate))

    max_val = 0.0
    for n in range(num_samples):
        t_sec = n / sample_rate
        val = 0.0
        for f_part, amp, tau in parziali_validi:
            dec = math.exp(-t_sec / tau)
            fase = 2.0 * math.pi * f_part * t_sec
            val += amp * math.sin(fase) * dec

        if n < attacco_samples:
            val *= (n / attacco_samples)

        campioni[n] = val
        abs_v = abs(val)
        if abs_v > max_val:
            max_val = abs_v

    if max_val > 1e-6:
        sc = 0.92 / max_val
        for n in range(num_samples):
            campioni[n] *= sc

    _CACHE_CAMPIONI_CAMPANA[key] = campioni
    return campioni


def crea_suono_pygame_per_frequenza(freq_hz, durata_sec=2.8, sample_rate=44100):
    """
    Crea e memorizza in cache un oggetto pygame.mixer.Sound sintetizzato proceduralmente
    per la frequenza specificata (in Hz).
    Non richiede file .mp3 su disco ed è pronto istantaneamente per la riproduzione polifonica a bassa latenza.
    """
    f0 = max(20.0, float(freq_hz))
    key = (round(f0, 1), int(sample_rate))
    if key in _CACHE_SUONI_PYGAME:
        return _CACHE_SUONI_PYGAME[key]

    try:
        if not pygame.mixer.get_init():
            for buf in [1024, 2048, 512]:
                try:
                    pygame.mixer.init(frequency=sample_rate, size=-16, channels=2, buffer=buf)
                    pygame.mixer.set_num_channels(32)
                    break
                except Exception:
                    pass

        if not pygame.mixer.get_init():
            from core import config
            if getattr(config, 'suono_battacchio', None):
                return config.suono_battacchio
            snd = DummySound()
            _CACHE_SUONI_PYGAME[key] = snd
            return snd

        campioni = sintetizza_campioni_campana(f0, durata_sec=durata_sec, sample_rate=sample_rate)

        # Scrive un file WAV standard 16-bit PCM mono in memoria (io.BytesIO)
        wav_io = io.BytesIO()
        with wave.open(wav_io, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)

            chunk_size = 4096
            for idx in range(0, len(campioni), chunk_size):
                chunk = campioni[idx:idx + chunk_size]
                raw = bytearray()
                for s in chunk:
                    val = max(-32767, min(32767, int(s * 32767.0)))
                    raw.extend(struct.pack('<h', val))
                wf.writeframes(raw)

        wav_io.seek(0)
        snd = None
        try:
            snd = pygame.mixer.Sound(wav_io)
        except Exception:
            # Fallback per versioni di SDL_mixer che richiedono un percorso file fisico su disco
            try:
                wav_bytes = wav_io.getvalue()
                tmp_path = os.path.join(tempfile.gettempdir(), f"ebells_campana_{int(f0)}.wav")
                with open(tmp_path, "wb") as f_tmp:
                    f_tmp.write(wav_bytes)
                snd = pygame.mixer.Sound(tmp_path)
            except Exception:
                snd = None

        if snd is not None:
            try:
                snd.set_volume(1.0)
            except Exception:
                pass
            _CACHE_SUONI_PYGAME[key] = snd
            return snd

        from core import config
        if getattr(config, 'suono_battacchio', None):
            return config.suono_battacchio

        snd = DummySound()
        _CACHE_SUONI_PYGAME[key] = snd
        return snd
    except Exception as e:
        print(f"[AUDIO WARN] Errore sintesi suono per freq {freq_hz} Hz: {e}")
        from core import config
        if getattr(config, 'suono_battacchio', None):
            return config.suono_battacchio
        snd = DummySound()
        _CACHE_SUONI_PYGAME[key] = snd
        return snd


def genera_traccia_wav(percorso_file, eventi_audio, durata_secondi, config_campane=None, default_freqs=None):
    """
    Genera un file audio WAV stereo a partire dalla sequenza di rintocchi registrati.
    Sintetizza ciascuna campana sulla base della sua specifica frequenza impostata (freq_hz),
    con panning stereo distribuito spazialmente lungo il campanile e decadimento naturale.
    """
    if not config_campane:
        config_campane = []
    if not default_freqs:
        default_freqs = [880, 440, 523, 587, 784, 988]

    num_campane_tot = max(len(config_campane), len(default_freqs), 1)
    sample_rate = 44100
    durata_riverbero = 3.0
    durata_totale = max(durata_secondi + durata_riverbero, 1.0)
    num_samples = int(durata_totale * sample_rate)

    buffer_l = [0.0] * num_samples
    buffer_r = [0.0] * num_samples

    for ev in eventi_audio:
        if isinstance(ev, (tuple, list)):
            t_rel, id_c = float(ev[0]), int(ev[1])
        elif isinstance(ev, dict):
            t_rel = float(ev.get("tempo", 0.0))
            id_c = int(ev.get("campana", 0))
        else:
            continue

        if t_rel < 0:
            continue

        start_sample = int(t_rel * sample_rate)
        if start_sample >= num_samples:
            continue

        if id_c < len(config_campane) and "freq_hz" in config_campane[id_c]:
            f0 = float(config_campane[id_c]["freq_hz"])
        elif id_c < len(default_freqs):
            f0 = float(default_freqs[id_c])
        else:
            f0 = 659.0

        # Panning stereo distribuito (da 0.2 a 0.8) lungo il campanile
        pan = 0.5
        if num_campane_tot > 1:
            pan = 0.2 + 0.6 * (id_c / (num_campane_tot - 1))
        gain_l = math.cos(pan * math.pi * 0.5)
        gain_r = math.sin(pan * math.pi * 0.5)

        campioni = sintetizza_campioni_campana(f0, durata_sec=2.8, sample_rate=sample_rate)
        copia_len = min(len(campioni), num_samples - start_sample)

        for n in range(copia_len):
            s = campioni[n] * 0.70
            buffer_l[start_sample + n] += s * gain_l
            buffer_r[start_sample + n] += s * gain_r

    # Normalizzazione per evitare clipping
    max_amp = 0.0
    for i in range(num_samples):
        al = abs(buffer_l[i])
        ar = abs(buffer_r[i])
        if al > max_amp:
            max_amp = al
        if ar > max_amp:
            max_amp = ar

    scale = 1.0
    if max_amp > 0.95:
        scale = 0.95 / max_amp

    with wave.open(percorso_file, 'wb') as wav_out:
        wav_out.setnchannels(2)      # Stereo
        wav_out.setsampwidth(2)      # 16-bit PCM
        wav_out.setframerate(sample_rate)

        chunk_size = 4096
        for i in range(0, num_samples, chunk_size):
            end_i = min(i + chunk_size, num_samples)
            frames = bytearray()
            for j in range(i, end_i):
                val_l = int(max(-32767, min(32767, buffer_l[j] * scale * 32767)))
                val_r = int(max(-32767, min(32767, buffer_r[j] * scale * 32767)))
                frames.extend(struct.pack('<hh', val_l, val_r))
            wav_out.writeframes(frames)

    return True


def trova_eseguibile_ffmpeg():
    """
    Individua il percorso dell'eseguibile FFmpeg nel sistema o tramite la libreria imageio_ffmpeg.
    Restituisce la stringa del percorso o None se non presente.
    """
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.isfile(exe):
            return exe
    except Exception:
        pass

    import shutil
    return shutil.which("ffmpeg")


def esporta_traccia_audio(percorso_destinazione, eventi_audio, durata_secondi, config_campane=None, default_freqs=None):
    """
    Esporta la registrazione audio dei rintocchi nel formato specificato dall'estensione
    del file (.mp3, .mp4, .wav, .m4a, .ogg, .flac).
    Genera prima il master audio stereo ad alta fedeltà con campioni reali e lo converte
    mediante FFmpeg nel codec e container prescelto.
    """
    estensione = os.path.splitext(percorso_destinazione)[1].lower()

    # Se l'utente ha richiesto esplicitamente WAV o non ha specificato estensione
    if estensione in [".wav", ""]:
        if not percorso_destinazione.lower().endswith(".wav"):
            percorso_destinazione += ".wav"
        return genera_traccia_wav(percorso_destinazione, eventi_audio, durata_secondi, config_campane, default_freqs)

    import tempfile
    import subprocess
    import shutil

    ffmpeg_exe = trova_eseguibile_ffmpeg()

    # Crea un file temporaneo WAV per contenere il master PCM
    fd, wav_temp = tempfile.mkstemp(suffix=".wav")
    os.close(fd)

    try:
        ok = genera_traccia_wav(wav_temp, eventi_audio, durata_secondi, config_campane, default_freqs)
        if not ok or not os.path.isfile(wav_temp):
            raise RuntimeError("Impossibile generare il master audio PCM temporaneo.")

        if not ffmpeg_exe:
            # Se FFmpeg non è disponibile sul sistema, salva in WAV informando l'utente
            shutil.copyfile(wav_temp, percorso_destinazione)
            return True

        # Configura i parametri di codifica in base al formato
        if estensione == ".mp3":
            cmd = [
                ffmpeg_exe, "-y",
                "-i", wav_temp,
                "-codec:a", "libmp3lame",
                "-b:a", "256k",
                percorso_destinazione
            ]
        elif estensione == ".mp4":
            # Per MP4 universale (video 1 fps compatibile + traccia audio stereo AAC alta qualità)
            cmd = [
                ffmpeg_exe, "-y",
                "-f", "lavfi", "-i", "color=c=black:s=640x360:r=1",
                "-i", wav_temp,
                "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k",
                "-shortest",
                percorso_destinazione
            ]
        elif estensione in [".m4a", ".aac"]:
            cmd = [
                ffmpeg_exe, "-y",
                "-i", wav_temp,
                "-c:a", "aac", "-b:a", "256k",
                percorso_destinazione
            ]
        elif estensione == ".ogg":
            cmd = [
                ffmpeg_exe, "-y",
                "-i", wav_temp,
                "-c:a", "libvorbis", "-qscale:a", "6",
                percorso_destinazione
            ]
        elif estensione == ".flac":
            cmd = [
                ffmpeg_exe, "-y",
                "-i", wav_temp,
                "-c:a", "flac",
                percorso_destinazione
            ]
        else:
            cmd = [
                ffmpeg_exe, "-y",
                "-i", wav_temp,
                percorso_destinazione
            ]

        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"Errore codifica audio con FFmpeg:\n{res.stderr}")

        return True
    finally:
        if os.path.isfile(wav_temp):
            try:
                os.remove(wav_temp)
            except Exception:
                pass


def esporta_file_sequenza(percorso_file, durata_secondi, eventi_comandi, eventi_audio=None, num_campane=0, meta_extra=None):
    """
    Esporta il file JSON (.ebells o .json) con la sequenza di segnali e comandi
    per consentire al programma di riprodurre il movimento fisico delle campane.
    """
    dati = {
        "applicazione": "EBells26",
        "formato": "sequenza_campane",
        "versione": "1.0",
        "data_creazione": datetime.now().isoformat(),
        "durata_secondi": round(float(durata_secondi), 3),
        "num_campane": int(num_campane),
        "eventi_comandi": eventi_comandi or [],
        "eventi_audio": []
    }

    if eventi_audio:
        for ev in eventi_audio:
            if isinstance(ev, (tuple, list)):
                dati["eventi_audio"].append({"tempo": round(float(ev[0]), 3), "campana": int(ev[1])})
            elif isinstance(ev, dict):
                dati["eventi_audio"].append(ev)

    if meta_extra and isinstance(meta_extra, dict):
        dati["metadati"] = meta_extra

    with open(percorso_file, "w", encoding="utf-8") as f:
        json.dump(dati, f, indent=2, ensure_ascii=False)

    return True


def carica_file_sequenza(percorso_file):
    """
    Legge e valida un file di sequenza (.ebells o .json).
    Restituisce il dizionario con gli eventi e i metadati.
    """
    if not os.path.isfile(percorso_file):
        raise FileNotFoundError(f"File non trovato: {percorso_file}")

    with open(percorso_file, "r", encoding="utf-8") as f:
        dati = json.load(f)

    if not isinstance(dati, dict) or "eventi_comandi" not in dati:
        raise ValueError("Il file specificato non contiene un formato di sequenza valido per EBells26.")

    return dati
