"""
EBells26 - Visualizzatore Documentazione Markdown con Zoom e Formule LaTeX
Contiene:
- DialogVisualizzaMarkdown: Finestra pop-up per la lettura della documentazione tecnica
  con slider zoom dinamico e rendering formule matematiche LaTeX.
"""

import re
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextCursor, QTextDocument, QFont
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QTextBrowser, QSlider
)

from core import config
from ui.latex_engine import converti_markdown_in_html_con_formule


class DialogVisualizzaMarkdown(QDialog):
    """Finestra pop-up per la lettura della documentazione tecnica in formato Markdown (.md) con rendering formule LaTeX."""
    def __init__(self, titolo_sezione, nome_file, contenuto_md, percorso_file, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"EBells26 - Documentazione: {titolo_sezione} ({nome_file})")
        self.resize(850, 680)
        self.setMinimumSize(550, 420)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)

        self.contenuto_md_originale = contenuto_md
        self.contenuto_html_formule = converti_markdown_in_html_con_formule(contenuto_md)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        # Intestazione con info documento, toggle formule e campo di ricerca rapida
        is_scuro = (config.TEMA_ATTUALE == "scuro")
        layout_header = QHBoxLayout()
        lbl_info = QLabel(f"<b>Documento:</b> {nome_file} &nbsp;&nbsp;|&nbsp;&nbsp; <i>{percorso_file}</i>")
        lbl_info.setStyleSheet("color: #94a3b8; font-size: 8.5pt;" if is_scuro else "color: #475569; font-size: 8.5pt;")
        layout_header.addWidget(lbl_info)
        layout_header.addStretch()

        # Pulsante Toggle interpretazione formule LaTeX
        self.btn_toggle_latex = QPushButton("📐 Formule: Attive")
        self.btn_toggle_latex.setCheckable(True)
        self.btn_toggle_latex.setChecked(True)
        self.btn_toggle_latex.setToolTip("Abilita o disabilita l'interpretazione grafica delle formule matematiche LaTeX ($...$ e $$...$$)")
        self.btn_toggle_latex.setFixedHeight(26)
        if is_scuro:
            self.btn_toggle_latex.setStyleSheet("""
                QPushButton {
                    background-color: #1e3a5f;
                    color: #93c5fd;
                    font-size: 8.5pt;
                    font-weight: bold;
                    border: 1px solid #2563eb;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
                QPushButton:hover {
                    background-color: #1d4ed8;
                    color: #ffffff;
                }
            """)
        else:
            self.btn_toggle_latex.setStyleSheet("""
                QPushButton {
                    background-color: #eff6ff;
                    color: #1d4ed8;
                    font-size: 8.5pt;
                    font-weight: bold;
                    border: 1px solid #bfdbfe;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
                QPushButton:hover {
                    background-color: #dbeafe;
                }
            """)
        self.btn_toggle_latex.clicked.connect(self.toggle_interpretazione_formule)
        layout_header.addWidget(self.btn_toggle_latex)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Cerca nel documento...")
        self.search_edit.setFixedWidth(180)
        if is_scuro:
            self.search_edit.setStyleSheet("""
                QLineEdit {
                    border: 1px solid #475569;
                    border-radius: 4px;
                    padding: 4px 8px;
                    font-size: 8.5pt;
                    background-color: #1e293b;
                    color: #f8fafc;
                }
                QLineEdit:focus {
                    border-color: #3b82f6;
                }
            """)
        else:
            self.search_edit.setStyleSheet("""
                QLineEdit {
                    border: 1px solid #cbd5e1;
                    border-radius: 4px;
                    padding: 4px 8px;
                    font-size: 8.5pt;
                    background-color: #ffffff;
                    color: #0f172a;
                }
                QLineEdit:focus {
                    border-color: #2563eb;
                }
            """)
        self.search_edit.returnPressed.connect(self.cerca_nel_testo)
        layout_header.addWidget(self.search_edit)

        btn_cerca = QPushButton("Cerca")
        btn_cerca.setFixedHeight(26)
        if is_scuro:
            btn_cerca.setStyleSheet("""
                QPushButton {
                    background-color: #334155;
                    color: #f8fafc;
                    font-size: 8.5pt;
                    font-weight: bold;
                    border: 1px solid #475569;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
                QPushButton:hover {
                    background-color: #475569;
                }
            """)
        else:
            btn_cerca.setStyleSheet("""
                QPushButton {
                    background-color: #e2e8f0;
                    color: #1e293b;
                    font-size: 8.5pt;
                    font-weight: bold;
                    border: 1px solid #cbd5e1;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
                QPushButton:hover {
                    background-color: #cbd5e1;
                }
            """)
        btn_cerca.clicked.connect(self.cerca_nel_testo)
        layout_header.addWidget(btn_cerca)

        layout.addLayout(layout_header)

        # Visualizzatore Markdown / HTML
        self.browser = QTextBrowser()
        self.browser.setReadOnly(True)
        self.browser.setOpenExternalLinks(True)
        try:
            self.browser.setHtml(self.contenuto_html_formule)
        except Exception:
            self.browser.setMarkdown(contenuto_md)

        if is_scuro:
            self.browser.setStyleSheet("""
                QTextBrowser {
                    background-color: #1e293b;
                    color: #f8fafc;
                    border: 1px solid #334155;
                    border-radius: 6px;
                    padding: 14px;
                    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
                    line-height: 1.6;
                }
            """)
        else:
            self.browser.setStyleSheet("""
                QTextBrowser {
                    background-color: #ffffff;
                    color: #0f172a;
                    border: 1px solid #cbd5e1;
                    border-radius: 6px;
                    padding: 14px;
                    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
                    line-height: 1.6;
                }
            """)
        layout.addWidget(self.browser, stretch=1)

        # Barra inferiore con slider zoom e pulsante di chiusura
        layout_footer = QHBoxLayout()
        layout_footer.setContentsMargins(0, 0, 0, 0)
        layout_footer.setSpacing(8)
        layout_footer.addStretch()

        # Controlli Zoom a sinistra del pulsante "Chiudi"
        self.lbl_zoom_icona = QLabel("🔍 Zoom:")
        self.lbl_zoom_icona.setObjectName("lbl_zoom_icona")
        if is_scuro:
            self.lbl_zoom_icona.setStyleSheet("color: #e2e8f0; font-size: 8.5pt; font-weight: bold;")
        else:
            self.lbl_zoom_icona.setStyleSheet("color: #334155; font-size: 8.5pt; font-weight: bold;")
        layout_footer.addWidget(self.lbl_zoom_icona)

        self.slider_zoom = QSlider(Qt.Orientation.Horizontal)
        self.slider_zoom.setObjectName("slider_zoom")
        self.slider_zoom.setRange(50, 150)
        self.slider_zoom.setValue(100)
        self.slider_zoom.setFixedWidth(130)
        self.slider_zoom.setToolTip("Regola lo zoom del documento (50% - 150%)")
        self.slider_zoom.valueChanged.connect(self.on_zoom_cambiato)
        layout_footer.addWidget(self.slider_zoom)

        self.lbl_zoom_valore = QLabel("100%")
        self.lbl_zoom_valore.setObjectName("lbl_zoom_valore")
        self.lbl_zoom_valore.setFixedWidth(40)
        self.lbl_zoom_valore.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if is_scuro:
            self.lbl_zoom_valore.setStyleSheet("color: #93c5fd; font-size: 8.5pt; font-weight: bold;")
        else:
            self.lbl_zoom_valore.setStyleSheet("color: #2563eb; font-size: 8.5pt; font-weight: bold;")
        layout_footer.addWidget(self.lbl_zoom_valore)

        self.btn_reset_zoom = QPushButton("100%")
        self.btn_reset_zoom.setObjectName("btn_reset_zoom")
        self.btn_reset_zoom.setToolTip("Ripristina lo zoom del documento al 100%")
        self.btn_reset_zoom.setFixedHeight(24)
        self.btn_reset_zoom.setCursor(Qt.CursorShape.PointingHandCursor)
        if is_scuro:
            self.btn_reset_zoom.setStyleSheet("""
                QPushButton {
                    background-color: #334155;
                    color: #93c5fd;
                    font-weight: bold;
                    font-size: 8pt;
                    border: 1px solid #475569;
                    border-radius: 4px;
                    padding: 1px 6px;
                }
                QPushButton:hover {
                    background-color: #2563eb;
                    color: #ffffff;
                    border-color: #3b82f6;
                }
            """)
        else:
            self.btn_reset_zoom.setStyleSheet("""
                QPushButton {
                    background-color: #ffffff;
                    color: #334155;
                    font-weight: bold;
                    font-size: 8pt;
                    border: 1px solid #cbd5e1;
                    border-radius: 4px;
                    padding: 1px 6px;
                }
                QPushButton:hover {
                    background-color: #e2e8f0;
                    border-color: #94a3b8;
                }
            """)
        self.btn_reset_zoom.clicked.connect(lambda: self.slider_zoom.setValue(100))
        layout_footer.addWidget(self.btn_reset_zoom)

        layout_footer.addSpacing(10)

        btn_chiudi = QPushButton("Chiudi")
        btn_chiudi.setFixedSize(110, 32)
        btn_chiudi.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: #ffffff;
                font-size: 9pt;
                font-weight: bold;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #1d4ed8;
            }
        """)
        btn_chiudi.clicked.connect(self.accept)
        layout_footer.addWidget(btn_chiudi)

        layout.addLayout(layout_footer)

    @staticmethod
    def scala_font_html(html_str, fattore_zoom):
        """Scala proporzionalmente tutte le dimensioni in punti (pt) dei font definiti inline nell'HTML."""
        if not html_str or abs(fattore_zoom - 1.0) < 0.01:
            return html_str

        def sostituisci_pt(m):
            val_pt = float(m.group(1))
            nuovo_pt = max(5.0, round(val_pt * fattore_zoom, 1))
            val_str = f"{int(nuovo_pt)}" if nuovo_pt.is_integer() else f"{nuovo_pt:.1f}"
            return f"font-size:{val_str}pt"

        return re.sub(r'font-size:\s*([0-9]+(?:\.[0-9]+)?)\s*pt', sostituisci_pt, html_str)

    @staticmethod
    def inietta_stile_zoom(html_str, fattore_zoom):
        """Inietta o aggiorna le dimensioni globali del testo (p, h1, h2, li, code, th, td) per lo zoom."""
        p_pt = max(6.0, round(10.5 * fattore_zoom, 1))
        h1_pt = max(10.0, round(18.0 * fattore_zoom, 1))
        h2_pt = max(9.0, round(15.0 * fattore_zoom, 1))
        h3_pt = max(8.0, round(13.0 * fattore_zoom, 1))
        code_pt = max(6.0, round(9.5 * fattore_zoom, 1))
        css = (
            f"<style id='zoom-style'>"
            f"body, p, li, td, th {{ font-size: {p_pt}pt; }}"
            f"h1 {{ font-size: {h1_pt}pt; }}"
            f"h2 {{ font-size: {h2_pt}pt; }}"
            f"h3 {{ font-size: {h3_pt}pt; }}"
            f"code, pre {{ font-size: {code_pt}pt; }}"
            f"</style>"
        )
        if "<style id='zoom-style'>" in html_str:
            return re.sub(r"<style id='zoom-style'>.*?</style>", css, html_str, flags=re.DOTALL)
        return css + html_str

    def on_zoom_cambiato(self, valore):
        """Regola lo zoom del documento visualizzato modificando la grandezza del testo proporzionalmente."""
        if hasattr(self, 'lbl_zoom_valore'):
            self.lbl_zoom_valore.setText(f"{valore}%")

        fattore = valore / 100.0

        # Mantiene la posizione di lettura (scroll) durante la modifica dello zoom
        scroll_bar = self.browser.verticalScrollBar()
        max_scroll = scroll_bar.maximum()
        ratio = scroll_bar.value() / max(1, max_scroll) if max_scroll > 0 else 0

        # Aggiorna il font di default del documento
        font = self.browser.document().defaultFont()
        font.setPointSizeF(max(6.0, 10.5 * fattore))
        self.browser.document().setDefaultFont(font)

        if self.btn_toggle_latex.isChecked():
            html_scalato = self.scala_font_html(self.contenuto_html_formule, fattore)
            html_scalato = self.inietta_stile_zoom(html_scalato, fattore)
            self.browser.setHtml(html_scalato)
        else:
            doc_temp = QTextDocument()
            doc_temp.setMarkdown(self.contenuto_md_originale)
            html_scalato = self.scala_font_html(doc_temp.toHtml(), fattore)
            html_scalato = self.inietta_stile_zoom(html_scalato, fattore)
            self.browser.setHtml(html_scalato)

        if scroll_bar.maximum() > 0:
            scroll_bar.setValue(int(ratio * scroll_bar.maximum()))

    def toggle_interpretazione_formule(self):
        """Alterna la visualizzazione tra formule matematiche interpretate graficamente e codice sorgente Markdown grezzo."""
        is_scuro = (config.TEMA_ATTUALE == "scuro")
        if self.btn_toggle_latex.isChecked():
            self.btn_toggle_latex.setText("📐 Formule: Attive")
            self.btn_toggle_latex.setStyleSheet("""
                QPushButton {
                    background-color: #eff6ff;
                    color: #1d4ed8;
                    font-size: 8.5pt;
                    font-weight: bold;
                    border: 1px solid #bfdbfe;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
                QPushButton:hover {
                    background-color: #dbeafe;
                }
            """)
        else:
            self.btn_toggle_latex.setText("📐 Formule: Disattivate")
            if is_scuro:
                self.btn_toggle_latex.setStyleSheet("""
                    QPushButton {
                        background-color: #334155;
                        color: #94a3b8;
                        font-size: 8.5pt;
                        font-weight: bold;
                        border: 1px solid #475569;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #475569;
                    }
                """)
            else:
                self.btn_toggle_latex.setStyleSheet("""
                    QPushButton {
                        background-color: #f1f5f9;
                        color: #64748b;
                        font-size: 8.5pt;
                        font-weight: bold;
                        border: 1px solid #cbd5e1;
                        border-radius: 4px;
                        padding: 2px 10px;
                    }
                    QPushButton:hover {
                        background-color: #e2e8f0;
                    }
                """)

        # Riapplica lo zoom attualmente impostato sullo slider
        valore_zoom = self.slider_zoom.value() if hasattr(self, 'slider_zoom') else 100
        self.on_zoom_cambiato(valore_zoom)

    def cerca_nel_testo(self):
        query = self.search_edit.text().strip()
        if not query:
            return
        trovato = self.browser.find(query)
        if not trovato:
            # Riparte dall'inizio se non trova occorrenze in avanti
            cursor = self.browser.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            self.browser.setTextCursor(cursor)
            self.browser.find(query)
