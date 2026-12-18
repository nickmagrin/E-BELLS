"""
EBells26 - Gestione SD Card (.ebc) e conversione .ebells <-> .ebc
Fornisce:
- Conversione bidirezionale tra file PC JSON (.ebells) e formato compatto SD (.ebc)
- Sanitizzazione nomi FAT 8.3 (es. PROVA01.EBC)
- Archivio SD locale simulato (OfflineSdStorage) per organizzare cartelle, rinominare
  file e testare la riproduzione SD anche senza Arduino collegato.
"""

import json
import os
import re
from datetime import datetime


def sanitize_8_3_name(name, is_dir=False):
    """Converte un nome arbitrario in un nome FAT 8.3 valido maiuscolo."""
    raw = str(name or "").strip()
    if is_dir:
        stem = re.sub(r"[^A-Za-z0-9_]", "", raw.upper())[:8]
        return stem or "CARTELLA"

    if "." in raw:
        base, _ext = os.path.splitext(raw)
    else:
        base = raw
    stem = re.sub(r"[^A-Za-z0-9_]", "", base.upper())[:8]
    if not stem:
        stem = "BRANO01"
    return f"{stem}.EBC"


def ebells_to_ebc(ebells_source):
    """Converte un dizionario o percorso .ebells in testo .ebc e nome 8.3 suggerito."""
    if isinstance(ebells_source, (str, os.PathLike)):
        with open(ebells_source, "r", encoding="utf-8") as f:
            data = json.load(f)
        suggested = sanitize_8_3_name(os.path.basename(str(ebells_source)), is_dir=False)
    else:
        data = dict(ebells_source)
        suggested = "BRANO01.EBC"

    events = sorted(data.get("eventi_comandi", []), key=lambda e: float(e.get("tempo", 0.0)))
    lines = ["# EBells26 EBC v1"]
    for ev in events:
        t_ms = max(0, int(round(float(ev.get("tempo", 0.0)) * 1000.0)))
        cmd = str(ev.get("comando", "P1")).strip().upper()
        bell = ev.get("campana", 0)
        if isinstance(bell, str) and bell.upper() == "ALL":
            bell_str = "ALL"
        else:
            bell_str = str(int(bell))
        if cmd in ("P1", "P2", "P3", "P4"):
            lines.append(f"{t_ms},{bell_str},{cmd}")
    return "\n".join(lines) + "\n", suggested


def ebc_to_ebells(ebc_text, num_campane=6):
    """Converte il contenuto testuale .ebc in un dizionario compatibile .ebells."""
    events = []
    max_t = 0.0
    for raw_line in str(ebc_text).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 3:
            continue
        try:
            t_sec = round(int(parts[0]) / 1000.0, 3)
        except ValueError:
            continue
        bell_raw = parts[1].upper()
        cmd = parts[2].upper()
        if bell_raw == "ALL":
            for b in range(num_campane):
                events.append({"tempo": t_sec, "campana": b, "comando": cmd})
        else:
            try:
                bell_idx = int(bell_raw)
            except ValueError:
                continue
            events.append({"tempo": t_sec, "campana": bell_idx, "comando": cmd})
        if t_sec > max_t:
            max_t = t_sec

    return {
        "applicazione": "EBells26",
        "formato": "sequenza_campane",
        "versione": "1.0",
        "data_creazione": datetime.now().isoformat(),
        "durata_secondi": round(max_t, 3),
        "num_campane": int(num_campane),
        "eventi_comandi": events,
        "eventi_audio": [],
    }


class OfflineSdStorage:
    """Archivio SD locale su disco per la modalita' offline/simulata."""

    def __init__(self, root_dir):
        self.root_dir = os.path.abspath(root_dir)
        os.makedirs(self.root_dir, exist_ok=True)

    def _resolve(self, sd_path):
        rel = str(sd_path or "/").replace("\\", "/").strip("/")
        target = os.path.abspath(os.path.join(self.root_dir, rel))
        if target != self.root_dir and not target.startswith(self.root_dir + os.sep):
            raise ValueError("Percorso SD non valido")
        return target

    def list_dir(self, sd_path="/"):
        folder = self._resolve(sd_path)
        if not os.path.isdir(folder):
            return []
        entries = []
        for name in sorted(os.listdir(folder)):
            full = os.path.join(folder, name)
            is_dir = os.path.isdir(full)
            if not is_dir and not name.upper().endswith(".EBC"):
                continue
            entries.append({
                "name": name,
                "is_dir": is_dir,
                "size": 0 if is_dir else os.path.getsize(full),
            })
        return entries

    def mkdir(self, sd_path):
        parent = os.path.dirname(str(sd_path).rstrip("/")) or "/"
        name = sanitize_8_3_name(os.path.basename(str(sd_path).rstrip("/")), is_dir=True)
        target = self._resolve(f"{parent.rstrip('/')}/{name}")
        os.makedirs(target, exist_ok=True)
        return name

    def rename(self, old_sd_path, new_name):
        src = self._resolve(old_sd_path)
        if not os.path.exists(src):
            raise FileNotFoundError(old_sd_path)
        is_dir = os.path.isdir(src)
        clean_name = sanitize_8_3_name(new_name, is_dir=is_dir)
        dst = os.path.join(os.path.dirname(src), clean_name)
        os.replace(src, dst)
        return clean_name

    def delete(self, sd_path):
        target = self._resolve(sd_path)
        if os.path.isdir(target):
            os.rmdir(target)
        elif os.path.isfile(target):
            os.remove(target)

    def read_file(self, sd_path):
        target = self._resolve(sd_path)
        with open(target, "r", encoding="utf-8") as f:
            return f.read()

    def write_file(self, sd_path, text):
        parent = os.path.dirname(str(sd_path)) or "/"
        name = sanitize_8_3_name(os.path.basename(str(sd_path)), is_dir=False)
        target = self._resolve(f"{parent.rstrip('/')}/{name}")
        with open(target, "w", encoding="utf-8") as f:
            f.write(text)
        return name
