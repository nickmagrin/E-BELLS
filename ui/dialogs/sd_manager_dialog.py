"""
EBells26 - Finestra Gestione SD Card (.ebc)
Funziona sia in modalita' online (Arduino Mega via seriale SD:*)
sia in modalita' offline/grafica (archivio locale Registrazioni/SD_Sim).
"""

import json
import os

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QInputDialog, QFileDialog, QMessageBox
)

from core.sd_manager import (
    OfflineSdStorage, ebells_to_ebc, ebc_to_ebells, sanitize_8_3_name
)


class SdManagerDialog(QDialog):
    """Gestore grafico di cartelle e file .ebc su scheda SD (online e offline)."""

    offline_play_requested = pyqtSignal(str, str)  # (nome_file, contenuto_ebc)
    offline_stop_requested = pyqtSignal()

    def __init__(self, parent=None, serial_thread=None, offline_root=None, is_online=False):
        super().__init__(parent)
        self.setWindowTitle("Gestione SD Card (.ebc)")
        self.resize(560, 440)

        self.serial_thread = serial_thread
        self.is_online = bool(is_online and serial_thread is not None)
        if offline_root is None:
            offline_root = os.path.join(os.getcwd(), "Registrazioni", "SD_Sim")
        self.offline_storage = OfflineSdStorage(offline_root)
        self.current_dir = "/"
        self._online_items = []
        self._pending_read_lines = []
        self._pending_import_name = ""

        layout = QVBoxLayout(self)

        top_row = QHBoxLayout()
        self.lbl_mode = QLabel(
            "Modalita': <b>ARDUINO SD (D50-D53)</b>" if self.is_online
            else f"Modalita': <b>OFFLINE SIMULATA</b> ({self.offline_storage.root_dir})"
        )
        self.lbl_path = QLabel(f"Cartella: <b>{self.current_dir}</b>")
        top_row.addWidget(self.lbl_mode, 1)
        top_row.addWidget(self.lbl_path)
        layout.addLayout(top_row)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        layout.addWidget(self.list_widget, 1)

        row1 = QHBoxLayout()
        self.btn_up = QPushButton("⬆ Su")
        self.btn_refresh = QPushButton("🔄 Aggiorna")
        self.btn_mkdir = QPushButton("📁 Nuova Cartella")
        self.btn_rename = QPushButton("✏ Rinomina")
        self.btn_delete = QPushButton("🗑 Elimina")
        for b in (self.btn_up, self.btn_refresh, self.btn_mkdir, self.btn_rename, self.btn_delete):
            row1.addWidget(b)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.btn_export = QPushButton("📤 Esporta .ebells → .ebc")
        self.btn_import = QPushButton("📥 Importa .ebc → .ebells")
        self.btn_play = QPushButton("▶ Play .ebc")
        self.btn_stop = QPushButton("■ Stop")
        for b in (self.btn_export, self.btn_import, self.btn_play, self.btn_stop):
            row2.addWidget(b)
        layout.addLayout(row2)

        self.lbl_status = QLabel("Pronto.")
        layout.addWidget(self.lbl_status)

        self.btn_up.clicked.connect(self._go_up)
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_mkdir.clicked.connect(self._create_folder)
        self.btn_rename.clicked.connect(self._rename_selected)
        self.btn_delete.clicked.connect(self._delete_selected)
        self.btn_export.clicked.connect(self._export_ebells)
        self.btn_import.clicked.connect(self._import_ebc)
        self.btn_play.clicked.connect(self._play_selected)
        self.btn_stop.clicked.connect(self._stop_play)

        if self.is_online and hasattr(self.serial_thread, "sd_response"):
            self.serial_thread.sd_response.connect(self._on_serial_sd_response)

        self.refresh()

    def _join_sd_path(self, name):
        if self.current_dir == "/":
            return f"/{name}"
        return f"{self.current_dir.rstrip('/')}/{name}"

    def refresh(self):
        if self.is_online:
            self._online_items = []
            self.lbl_status.setText("Lettura SD da Arduino...")
            self.serial_thread.send_raw_command(f"SD:LS:{self.current_dir}")
        else:
            entries = self.offline_storage.list_dir(self.current_dir)
            self._populate_list(entries)
            self.lbl_status.setText(f"{len(entries)} elementi in {self.current_dir}")

    def _populate_list(self, entries):
        self.lbl_path.setText(f"Cartella: <b>{self.current_dir}</b>")
        self.list_widget.clear()
        for entry in entries:
            name = entry["name"]
            is_dir = entry["is_dir"]
            label = f"[DIR] {name}" if is_dir else f"{name}  ({entry['size']} B)"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self.list_widget.addItem(item)

    def _selected_entry(self):
        item = self.list_widget.currentItem()
        if not item:
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def _on_item_double_clicked(self, item):
        entry = item.data(Qt.ItemDataRole.UserRole)
        if not entry:
            return
        if entry["is_dir"]:
            self.current_dir = self._join_sd_path(entry["name"])
            self.refresh()
        else:
            self._play_selected()

    def _go_up(self):
        if self.current_dir == "/":
            return
        parent = os.path.dirname(self.current_dir.rstrip("/")) or "/"
        self.current_dir = parent
        self.refresh()

    def _create_folder(self):
        name, ok = QInputDialog.getText(self, "Nuova Cartella SD", "Nome cartella (max 8 car. FAT):")
        if not ok or not name.strip():
            return
        clean = sanitize_8_3_name(name, is_dir=True)
        path = self._join_sd_path(clean)
        if self.is_online:
            self.serial_thread.send_raw_command(f"SD:MKDIR:{path}")
        else:
            self.offline_storage.mkdir(path)
            self.refresh()

    def _rename_selected(self):
        entry = self._selected_entry()
        if not entry:
            return
        new_name, ok = QInputDialog.getText(
            self, "Rinomina", "Nuovo nome (formato 8.3):", text=entry["name"]
        )
        if not ok or not new_name.strip():
            return
        clean = sanitize_8_3_name(new_name, is_dir=entry["is_dir"])
        old_path = self._join_sd_path(entry["name"])
        if self.is_online:
            if entry["is_dir"]:
                QMessageBox.information(self, "Info", "Rinomina cartelle su AVR SD non supportata; rinomina i file .EBC.")
                return
            new_path = self._join_sd_path(clean)
            self.serial_thread.send_raw_command(f"SD:RENAME:{old_path},{new_path}")
        else:
            self.offline_storage.rename(old_path, clean)
            self.refresh()

    def _delete_selected(self):
        entry = self._selected_entry()
        if not entry:
            return
        path = self._join_sd_path(entry["name"])
        if self.is_online:
            self.serial_thread.send_raw_command(f"SD:RM:{path}")
        else:
            try:
                self.offline_storage.delete(path)
                self.refresh()
            except OSError as e:
                QMessageBox.warning(self, "Errore", f"Impossibile eliminare: {e}")

    def _export_ebells(self):
        default_dir = os.path.join(os.getcwd(), "Registrazioni")
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Seleziona registrazione .ebells", default_dir, "Registrazioni EBells (*.ebells)"
        )
        if not file_path:
            return
        ebc_text, suggested_name = ebells_to_ebc(file_path)
        name, ok = QInputDialog.getText(
            self, "Nome file .EBC su SD", "Nome FAT 8.3 (.EBC):", text=suggested_name
        )
        if not ok or not name.strip():
            return
        clean = sanitize_8_3_name(name, is_dir=False)
        sd_path = self._join_sd_path(clean)
        if self.is_online:
            self.serial_thread.send_raw_command(f"SD:WRITE_START:{sd_path}")
            for line in ebc_text.splitlines():
                if line.strip():
                    self.serial_thread.send_raw_command(f"SD:WRITE_LINE:{line}")
            self.serial_thread.send_raw_command("SD:WRITE_END")
        else:
            self.offline_storage.write_file(sd_path, ebc_text)
            self.refresh()
        self.lbl_status.setText(f"Esportato {clean}")

    def _import_ebc(self):
        entry = self._selected_entry()
        if not entry or entry["is_dir"]:
            return
        sd_path = self._join_sd_path(entry["name"])
        if self.is_online:
            self._pending_read_lines = []
            self._pending_import_name = entry["name"]
            self.serial_thread.send_raw_command(f"SD:READ:{sd_path}")
        else:
            ebc_text = self.offline_storage.read_file(sd_path)
            self._save_imported_ebells(entry["name"], ebc_text)

    def _save_imported_ebells(self, ebc_name, ebc_text):
        data = ebc_to_ebells(ebc_text)
        base = os.path.splitext(ebc_name)[0] + ".ebells"
        default_out = os.path.join(os.getcwd(), "Registrazioni", base)
        out_path, _ = QFileDialog.getSaveFileName(
            self, "Salva come .ebells", default_out, "Registrazioni EBells (*.ebells)"
        )
        if not out_path:
            return
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        self.lbl_status.setText(f"Importato {os.path.basename(out_path)}")

    def _play_selected(self):
        entry = self._selected_entry()
        if not entry or entry["is_dir"]:
            return
        sd_path = self._join_sd_path(entry["name"])
        if self.is_online:
            self.serial_thread.send_raw_command(f"SD:PLAY:{sd_path}")
            self.lbl_status.setText(f"Riproduzione avviata: {entry['name']}")
        else:
            ebc_text = self.offline_storage.read_file(sd_path)
            self.offline_play_requested.emit(entry["name"], ebc_text)
            self.lbl_status.setText(f"Riproduzione offline: {entry['name']}")

    def _stop_play(self):
        if self.is_online:
            self.serial_thread.send_raw_command("SD:STOP")
        else:
            self.offline_stop_requested.emit()
        self.lbl_status.setText("Riproduzione fermata.")

    def _on_serial_sd_response(self, line):
        if line.startswith("SDLIST:"):
            self._online_items = []
        elif line.startswith("SDITEM:"):
            parts = line[7:].split(",", 2)
            if len(parts) == 3:
                self._online_items.append({
                    "is_dir": parts[0] == "D",
                    "name": parts[1],
                    "size": int(parts[2]) if parts[2].isdigit() else 0,
                })
        elif line == "SDEND":
            self._populate_list(self._online_items)
            self.lbl_status.setText(f"{len(self._online_items)} elementi in {self.current_dir}")
        elif line.startswith("SDOK:"):
            op = line[5:]
            self.lbl_status.setText(f"Operazione completata: {op}")
            if op in ("MKDIR", "RM", "RENAME", "WRITE_END"):
                self.refresh()
        elif line.startswith("SDERR:"):
            self.lbl_status.setText(f"Errore SD: {line[6:]}")
        elif line.startswith("SDDATA:"):
            self._pending_read_lines.append(line[7:])
        elif line == "SDDATAEND":
            ebc_text = "\n".join(self._pending_read_lines) + "\n"
            name = self._pending_import_name or "REC.EBC"
            self._pending_read_lines = []
            self._pending_import_name = ""
            self._save_imported_ebells(name, ebc_text)
