"""
EBells26 - Visualizzatore Documentazione Markdown con Zoom, Formule LaTeX e Docking
Contiene:
- SearchEventFilter: Gestione tasti Invio e Shift+Invio nella ricerca
- WidgetVisualizzatoreMarkdown: Widget completo per rendering Markdown, zoom, ricerca e formule LaTeX
- DialogSceltaPosizionamentoDoc: Pop-up di scelta (Metti a fianco, Metti in un'altra scheda, Annulla)
- DialogVisualizzaMarkdown: Finestra pop-up con rilevamento dello spostamento/snap verso la MainWindow
"""

import re
from PyQt6.QtCore import Qt, QObject, QEvent, QTimer, QPoint
from PyQt6.QtGui import (
    QTextCursor, QTextDocument, QFont,
    QTextCharFormat, QColor
)
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QTextBrowser, QSlider, QTextEdit, QWidget,
    QApplication
)

from core import config
from core.locale import tr
from ui.latex_engine import converti_markdown_in_html_con_formule


class SearchEventFilter(QObject):
    """Intercetta Invio e Shift+Invio nel campo di ricerca per navigare avanti e indietro."""
    def __init__(self, callback_prev, callback_next, parent=None):
        super().__init__(parent)
        self.callback_prev = callback_prev
        self.callback_next = callback_next

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    self.callback_prev()
                    return True
                else:
                    self.callback_next()
                    return True
        return super().eventFilter(obj, event)


class WidgetVisualizzatoreMarkdown(QWidget):
    """Widget autonomo per la visualizzazione di documentazione tecnica Markdown con formule LaTeX, zoom e ricerca."""
    
    def __init__(self, titolo_sezione, nome_file, contenuto_md, percorso_file, parent=None):
        super().__init__(parent)
        self.titolo_sezione = titolo_sezione
        self.nome_file = nome_file
        self.percorso_file = percorso_file
        self.contenuto_md_originale = contenuto_md
        self.contenuto_html_formule = converti_markdown_in_html_con_formule(contenuto_md)

        # Stato interno ricerca
        self.posizioni_occorrenze = []
        self.indice_occorrenza_attuale = -1

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        is_scuro = (config.TEMA_ATTUALE in ("scuro", "notte"))

        # Intestazione con info documento, toggle formule e campo di ricerca rapida
        layout_header = QHBoxLayout()
        layout_header.setSpacing(6)

        self.lbl_info = QLabel(f"<b>Doc:</b> {nome_file}")
        self.lbl_info.setToolTip(f"Documento: {nome_file}\nPercorso: {percorso_file}")
        self.lbl_info.setStyleSheet("color: #94a3b8; font-size: 8.5pt;" if is_scuro else "color: #475569; font-size: 8.5pt;")
        self.lbl_info.setMinimumWidth(0)
        layout_header.addWidget(self.lbl_info)
        layout_header.addStretch()

        # Pulsante Toggle interpretazione formule LaTeX
        self.btn_toggle_latex = QPushButton(tr("doc_formule_attive"))
        self.btn_toggle_latex.setCheckable(True)
        self.btn_toggle_latex.setChecked(True)
        self.btn_toggle_latex.setToolTip(tr("doc_formule_tooltip"))
        self.btn_toggle_latex.setFixedHeight(26)
        self.btn_toggle_latex.setMinimumWidth(0)
        self.btn_toggle_latex.clicked.connect(self.toggle_interpretazione_formule)
        layout_header.addWidget(self.btn_toggle_latex)

        # Riquadro di ricerca con contatore chiaroscuro sulla destra (es. 3/34)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(tr("doc_cerca_placeholder"))
        self.search_edit.setMinimumWidth(80)
        self.search_edit.setMaximumWidth(180)
        self.search_edit.setFixedHeight(26)

        lay_search_inner = QHBoxLayout(self.search_edit)
        lay_search_inner.setContentsMargins(0, 0, 8, 0)
        lay_search_inner.addStretch()

        self.lbl_conteggio = QLabel("")
        self.lbl_conteggio.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.lbl_conteggio.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        col_chiaroscuro = "#94a3b8" if is_scuro else "#64748b"
        self.lbl_conteggio.setStyleSheet(
            f"color: {col_chiaroscuro}; font-size: 8pt; font-weight: bold; background: transparent; border: none;"
        )
        lay_search_inner.addWidget(self.lbl_conteggio)
        layout_header.addWidget(self.search_edit)

        # 2 Freccette per muoversi tra le parole: Sinistra (Precedente) e Destra (Successiva)
        self.btn_cerca_prev = QPushButton("◀")
        self.btn_cerca_prev.setToolTip(tr("doc_prev_tooltip"))
        self.btn_cerca_prev.setFixedSize(24, 24)
        self.btn_cerca_prev.setEnabled(False)

        self.btn_cerca_next = QPushButton("▶")
        self.btn_cerca_next.setToolTip(tr("doc_next_tooltip"))
        self.btn_cerca_next.setFixedSize(24, 24)
        self.btn_cerca_next.setEnabled(False)

        layout_header.addWidget(self.btn_cerca_prev)
        layout_header.addWidget(self.btn_cerca_next)

        # Connessioni ed eventi di ricerca
        self.search_edit.textChanged.connect(self._on_search_text_changed)
        self.search_event_filter = SearchEventFilter(self.cerca_precedente, self.cerca_successivo, self)
        self.search_edit.installEventFilter(self.search_event_filter)
        self.btn_cerca_prev.clicked.connect(self.cerca_precedente)
        self.btn_cerca_next.clicked.connect(self.cerca_successivo)

        layout.addLayout(layout_header)

        # Visualizzatore Markdown / HTML
        self.browser = QTextBrowser()
        self.browser.setReadOnly(True)
        self.browser.setOpenExternalLinks(True)
        self.browser.setMinimumWidth(60)
        try:
            self.browser.setHtml(self.contenuto_html_formule)
        except Exception:
            self.browser.setMarkdown(contenuto_md)

        layout.addWidget(self.browser, stretch=1)

        # Barra inferiore con controlli zoom
        self.layout_footer = QHBoxLayout()
        self.layout_footer.setContentsMargins(0, 0, 0, 0)
        self.layout_footer.setSpacing(6)
        self.layout_footer.addStretch()

        self.lbl_zoom_icona = QLabel("🔍 Zoom:")
        self.lbl_zoom_icona.setToolTip("Regola lo zoom del testo del documento — Ctrl + Rotella per regolare")
        self.layout_footer.addWidget(self.lbl_zoom_icona)

        self.slider_zoom = QSlider(Qt.Orientation.Horizontal)
        self.slider_zoom.setRange(50, 150)
        self.slider_zoom.setValue(100)
        self.slider_zoom.setMinimumWidth(60)
        self.slider_zoom.setMaximumWidth(120)
        self.slider_zoom.setToolTip("Regola lo zoom del documento (50% - 150%) — Ctrl + Rotella per regolare")
        self.slider_zoom.valueChanged.connect(self.on_zoom_cambiato)
        self.layout_footer.addWidget(self.slider_zoom)

        self.layout_footer.addSpacing(12)

        self.lbl_zoom_valore = QLabel("100%")
        self.lbl_zoom_valore.setFixedWidth(46)
        self.lbl_zoom_valore.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout_footer.addWidget(self.lbl_zoom_valore)

        self.layout_footer.addSpacing(4)

        self.btn_reset_zoom = QPushButton("100%")
        self.btn_reset_zoom.setToolTip("Ripristina lo zoom del documento al 100%")
        self.btn_reset_zoom.setFixedHeight(22)
        self.btn_reset_zoom.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset_zoom.clicked.connect(lambda: self.slider_zoom.setValue(100))
        self.layout_footer.addWidget(self.btn_reset_zoom)

        layout.addLayout(self.layout_footer)

        self.setMinimumWidth(180)
        self.applica_stile_tema()

    def applica_stile_tema(self, tema=None):
        """Applica gli stili visivi coerenti con il tema chiaro, notte o scuro."""
        t = str(tema).strip().lower() if tema is not None else config.TEMA_ATTUALE
        if t in ("notte", "night"):
            tema_norm = "notte"
        elif t in ("scuro", "dark", "nero", "black", "true"):
            tema_norm = "scuro"
        else:
            tema_norm = "chiaro"

        self.tema = tema_norm

        if tema_norm == "scuro":
            self.lbl_info.setStyleSheet("color: #a3a3a3; font-size: 8.5pt;")
            self.btn_toggle_latex.setStyleSheet("""
                QPushButton {
                    background-color: #262626;
                    color: #ffffff;
                    font-size: 8.5pt;
                    font-weight: bold;
                    border: 1px solid #525252;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
                QPushButton:hover {
                    background-color: #383838;
                }
            """ if self.btn_toggle_latex.isChecked() else """
                QPushButton {
                    background-color: #171717;
                    color: #a3a3a3;
                    font-size: 8.5pt;
                    font-weight: bold;
                    border: 1px solid #333333;
                    border-radius: 4px;
                    padding: 2px 10px;
                }
                QPushButton:hover {
                    background-color: #262626;
                }
            """)
            self.search_edit.setStyleSheet("""
                QLineEdit {
                    border: 1px solid #333333;
                    border-radius: 4px;
                    padding: 2px 55px 2px 8px;
                    font-size: 8.5pt;
                    background-color: #141414;
                    color: #ffffff;
                }
                QLineEdit:focus {
                    border-color: #666666;
                }
            """)
            btn_freccia_style = """
                QPushButton {
                    background-color: #262626;
                    color: #ffffff;
                    font-size: 8pt;
                    font-weight: bold;
                    border: 1px solid #404040;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: #383838;
                    color: #ffffff;
                }
                QPushButton:disabled {
                    background-color: #141414;
                    color: #525252;
                    border-color: #262626;
                }
            """
            self.browser.setStyleSheet("""
                QTextBrowser {
                    background-color: #000000;
                    color: #f5f5f5;
                    border: 1px solid #262626;
                    border-radius: 6px;
                    padding: 14px;
                    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
                    line-height: 1.6;
                }
            """)
            self.lbl_zoom_icona.setStyleSheet("color: #ffffff; font-size: 8.5pt; font-weight: bold;")
            self.lbl_zoom_valore.setStyleSheet("color: #ffffff; font-size: 8.5pt; font-weight: bold; padding: 0px 2px;")
            self.btn_reset_zoom.setStyleSheet("""
                QPushButton {
                    background-color: #262626;
                    color: #ffffff;
                    font-weight: bold;
                    font-size: 8pt;
                    border: 1px solid #444444;
                    border-radius: 4px;
                    padding: 1px 6px;
                }
                QPushButton:hover {
                    background-color: #383838;
                    border-color: #666666;
                }
            """)
            col_chiaroscuro = "#a3a3a3"
        elif tema_norm == "notte":
            self.lbl_info.setStyleSheet("color: #94a3b8; font-size: 8.5pt;")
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
            """ if self.btn_toggle_latex.isChecked() else """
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
            self.search_edit.setStyleSheet("""
                QLineEdit {
                    border: 1px solid #475569;
                    border-radius: 4px;
                    padding: 2px 55px 2px 8px;
                    font-size: 8.5pt;
                    background-color: #1e293b;
                    color: #f8fafc;
                }
                QLineEdit:focus {
                    border-color: #3b82f6;
                }
            """)
            btn_freccia_style = """
                QPushButton {
                    background-color: #334155;
                    color: #f8fafc;
                    font-size: 8pt;
                    font-weight: bold;
                    border: 1px solid #475569;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: #475569;
                    color: #ffffff;
                }
                QPushButton:disabled {
                    background-color: #1e293b;
                    color: #475569;
                    border-color: #334155;
                }
            """
            self.browser.setStyleSheet("""
                QTextBrowser {
                    background-color: #0f172a;
                    color: #f8fafc;
                    border: 1px solid #334155;
                    border-radius: 6px;
                    padding: 14px;
                    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
                    line-height: 1.6;
                }
            """)
            self.lbl_zoom_icona.setStyleSheet("color: #e2e8f0; font-size: 8.5pt; font-weight: bold;")
            self.lbl_zoom_valore.setStyleSheet("color: #93c5fd; font-size: 8.5pt; font-weight: bold; padding: 0px 2px;")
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
            col_chiaroscuro = "#94a3b8"
        else:
            self.lbl_info.setStyleSheet("color: #475569; font-size: 8.5pt;")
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
            """ if self.btn_toggle_latex.isChecked() else """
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
            self.search_edit.setStyleSheet("""
                QLineEdit {
                    border: 1px solid #cbd5e1;
                    border-radius: 4px;
                    padding: 2px 55px 2px 8px;
                    font-size: 8.5pt;
                    background-color: #ffffff;
                    color: #0f172a;
                }
                QLineEdit:focus {
                    border-color: #2563eb;
                }
            """)
            btn_freccia_style = """
                QPushButton {
                    background-color: #e2e8f0;
                    color: #1e293b;
                    font-size: 8pt;
                    font-weight: bold;
                    border: 1px solid #cbd5e1;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: #cbd5e1;
                    color: #0f172a;
                }
                QPushButton:disabled {
                    background-color: #f8fafc;
                    color: #cbd5e1;
                    border-color: #e2e8f0;
                }
            """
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
            self.lbl_zoom_icona.setStyleSheet("color: #334155; font-size: 8.5pt; font-weight: bold;")
            self.lbl_zoom_valore.setStyleSheet("color: #2563eb; font-size: 8.5pt; font-weight: bold; padding: 0px 2px;")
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
            col_chiaroscuro = "#64748b"

        self.btn_cerca_prev.setStyleSheet(btn_freccia_style)
        self.btn_cerca_next.setStyleSheet(btn_freccia_style)
        if hasattr(self, 'lbl_conteggio'):
            self.lbl_conteggio.setStyleSheet(
                f"color: {col_chiaroscuro}; font-size: 8pt; font-weight: bold; background: transparent; border: none;"
            )
        self.contenuto_html_formule = converti_markdown_in_html_con_formule(self.contenuto_md_originale, tema=tema_norm)
        if hasattr(self, 'slider_zoom'):
            self.on_zoom_cambiato(self.slider_zoom.value())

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
        """Inietta o aggiorna le dimensioni globali del testo per lo zoom."""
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
            return re.sub(r"<style id='zoom-style'>.*?</style>", lambda m, c=css: c, html_str, flags=re.DOTALL)
        return css + html_str

    def on_zoom_cambiato(self, valore):
        """Regola lo zoom del documento visualizzato."""
        if hasattr(self, 'lbl_zoom_valore'):
            self.lbl_zoom_valore.setText(f"{valore}%")

        fattore = valore / 100.0

        scroll_bar = self.browser.verticalScrollBar()
        max_scroll = scroll_bar.maximum()
        ratio = scroll_bar.value() / max(1, max_scroll) if max_scroll > 0 else 0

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

        if self.search_edit.text().strip():
            self._esegui_ricerca(mantieni_indice=True)

    def toggle_interpretazione_formule(self):
        """Alterna la visualizzazione tra formule interpretate e codice Markdown grezzo."""
        if self.btn_toggle_latex.isChecked():
            self.btn_toggle_latex.setText(tr("doc_formule_attive"))
        else:
            self.btn_toggle_latex.setText(tr("doc_formule_disattivate"))
        self.applica_stile_tema(getattr(self, 'tema', config.TEMA_ATTUALE))

    def retranslate_ui(self):
        """Aggiorna i testi del visualizzatore a caldo."""
        if hasattr(self, 'search_edit'):
            self.search_edit.setPlaceholderText(tr("doc_cerca_placeholder"))
        if hasattr(self, 'btn_cerca_prev'):
            self.btn_cerca_prev.setToolTip(tr("doc_prev_tooltip"))
        if hasattr(self, 'btn_cerca_next'):
            self.btn_cerca_next.setToolTip(tr("doc_next_tooltip"))
        if hasattr(self, 'btn_toggle_latex'):
            self.btn_toggle_latex.setToolTip(tr("doc_formule_tooltip"))
            if self.btn_toggle_latex.isChecked():
                self.btn_toggle_latex.setText(tr("doc_formule_attive"))
            else:
                self.btn_toggle_latex.setText(tr("doc_formule_disattivate"))

    def _on_search_text_changed(self, text):
        self._esegui_ricerca(mantieni_indice=False)

    def _esegui_ricerca(self, mantieni_indice=False):
        """Scansiona il documento per trovare tutte le occorrenze della query."""
        query = self.search_edit.text().strip()
        if not query:
            self.posizioni_occorrenze = []
            self.indice_occorrenza_attuale = -1
            self.lbl_conteggio.setText("")
            self.btn_cerca_prev.setEnabled(False)
            self.btn_cerca_next.setEnabled(False)
            self.browser.setExtraSelections([])
            return

        doc = self.browser.document()
        nuove_posizioni = []
        cursor = QTextCursor(doc)
        while True:
            cursor = doc.find(query, cursor)
            if cursor.isNull():
                break
            nuove_posizioni.append((cursor.selectionStart(), cursor.selectionEnd()))

        self.posizioni_occorrenze = nuove_posizioni
        totale = len(self.posizioni_occorrenze)

        if totale == 0:
            self.indice_occorrenza_attuale = -1
            is_scuro = (config.TEMA_ATTUALE in ("scuro", "notte"))
            col_chiaroscuro_err = "#f87171" if is_scuro else "#ef4444"
            self.lbl_conteggio.setText("0/0")
            self.lbl_conteggio.setStyleSheet(
                f"color: {col_chiaroscuro_err}; font-size: 8pt; font-weight: bold; background: transparent; border: none;"
            )
            self.btn_cerca_prev.setEnabled(False)
            self.btn_cerca_next.setEnabled(False)
            self.browser.setExtraSelections([])
            return

        self.btn_cerca_prev.setEnabled(True)
        self.btn_cerca_next.setEnabled(True)

        if not mantieni_indice or self.indice_occorrenza_attuale < 0 or self.indice_occorrenza_attuale >= totale:
            pos_cursore = self.browser.textCursor().position()
            idx_trovato = 0
            for i, (start, end) in enumerate(self.posizioni_occorrenze):
                if start >= pos_cursore:
                    idx_trovato = i
                    break
            self.indice_occorrenza_attuale = idx_trovato

        self._aggiorna_evidenziazione_e_vista()

    def _aggiorna_evidenziazione_e_vista(self):
        """Aggiorna il contatore, l'evidenziazione e scorre alla parola selezionata."""
        totale = len(self.posizioni_occorrenze)
        if totale == 0 or self.indice_occorrenza_attuale < 0:
            return

        numero_corrente = self.indice_occorrenza_attuale + 1
        self.lbl_conteggio.setText(f"{numero_corrente}/{totale}")

        is_scuro = (config.TEMA_ATTUALE in ("scuro", "notte"))
        col_chiaroscuro = "#94a3b8" if is_scuro else "#64748b"
        self.lbl_conteggio.setStyleSheet(
            f"color: {col_chiaroscuro}; font-size: 8pt; font-weight: bold; background: transparent; border: none;"
        )

        selections = []
        col_altre_bg = QColor("#fef08a") if not is_scuro else QColor("#854d0e")
        col_altre_fg = QColor("#854d0e") if not is_scuro else QColor("#fef08a")
        col_corr_bg = QColor("#f97316") if not is_scuro else QColor("#f59e0b")
        col_corr_fg = QColor("#ffffff") if not is_scuro else QColor("#000000")

        doc = self.browser.document()
        for idx, (start, end) in enumerate(self.posizioni_occorrenze):
            sel = QTextEdit.ExtraSelection()
            c = QTextCursor(doc)
            c.setPosition(start)
            c.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            sel.cursor = c
            fmt = QTextCharFormat()
            if idx == self.indice_occorrenza_attuale:
                fmt.setBackground(col_corr_bg)
                fmt.setForeground(col_corr_fg)
                fmt.setFontWeight(QFont.Weight.Bold)
            else:
                fmt.setBackground(col_altre_bg)
                fmt.setForeground(col_altre_fg)
            sel.format = fmt
            selections.append(sel)

        self.browser.setExtraSelections(selections)

        start, end = self.posizioni_occorrenze[self.indice_occorrenza_attuale]
        c_view = QTextCursor(doc)
        c_view.setPosition(start)
        c_view.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        self.browser.setTextCursor(c_view)
        self.browser.ensureCursorVisible()

    def cerca_successivo(self):
        if not self.posizioni_occorrenze:
            self._esegui_ricerca(mantieni_indice=False)
            return
        totale = len(self.posizioni_occorrenze)
        self.indice_occorrenza_attuale = (self.indice_occorrenza_attuale + 1) % totale
        self._aggiorna_evidenziazione_e_vista()

    def cerca_precedente(self):
        if not self.posizioni_occorrenze:
            self._esegui_ricerca(mantieni_indice=False)
            return
        totale = len(self.posizioni_occorrenze)
        self.indice_occorrenza_attuale = (self.indice_occorrenza_attuale - 1 + totale) % totale
        self._aggiorna_evidenziazione_e_vista()


class DialogSceltaPosizionamentoDoc(QDialog):
    """Pop-up con le 3 opzioni richieste: 'Metti a fianco', 'Metti in un'altra scheda', 'Annulla'."""

    def __init__(self, nome_file, parent=None):
        super().__init__(parent)
        self.nome_file = nome_file
        self.scelta = "annulla"

        self.setWindowTitle("EBells26 - Posizionamento Documento")
        self.setFixedSize(480, 290)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.WindowTitleHint | Qt.WindowType.CustomizeWindowHint)

        t = config.TEMA_ATTUALE
        if t in ("notte", "night"):
            tema_norm = "notte"
        elif t in ("scuro", "dark", "nero", "black"):
            tema_norm = "scuro"
        else:
            tema_norm = "chiaro"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        # Intestazione grafica
        lbl_titolo = QLabel(f"<b>📌 Integra '{nome_file}' nella finestra principale</b>")
        col_tit = "#ffffff" if tema_norm == "scuro" else ("#f8fafc" if tema_norm == "notte" else "#0f172a")
        lbl_titolo.setStyleSheet(f"font-size: 11pt; color: {col_tit};")
        lbl_titolo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_titolo)

        lbl_desc = QLabel(
            "Hai trascinato la barra del documento vicino alla barra superiore della finestra principale.<br>"
            "Come desideri posizionarlo?"
        )
        lbl_desc.setWordWrap(True)
        lbl_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col_desc = "#a3a3a3" if tema_norm == "scuro" else ("#94a3b8" if tema_norm == "notte" else "#475569")
        lbl_desc.setStyleSheet(f"font-size: 8.5pt; color: {col_desc};")
        layout.addWidget(lbl_desc)

        # 1. Pulsante "Metti a fianco"
        self.btn_fianco = QPushButton("◫  Metti a fianco\n(Divide la schermata in 2: campane a sinistra, documento a destra)")
        self.btn_fianco.setMinimumHeight(44)
        self.btn_fianco.setCursor(Qt.CursorShape.PointingHandCursor)
        if tema_norm == "scuro":
            self.btn_fianco.setStyleSheet("""
                QPushButton {
                    background-color: #262626;
                    color: #ffffff;
                    font-weight: bold;
                    font-size: 9pt;
                    border: 1px solid #444444;
                    border-radius: 6px;
                    padding: 4px 10px;
                    text-align: center;
                }
                QPushButton:hover {
                    background-color: #383838;
                    border-color: #666666;
                }
            """)
        else:
            self.btn_fianco.setStyleSheet("""
                QPushButton {
                    background-color: #2563eb;
                    color: #ffffff;
                    font-weight: bold;
                    font-size: 9pt;
                    border-radius: 6px;
                    padding: 4px 10px;
                    text-align: center;
                }
                QPushButton:hover {
                    background-color: #1d4ed8;
                }
            """)
        self.btn_fianco.clicked.connect(self._seleziona_fianco)
        layout.addWidget(self.btn_fianco)

        # 2. Pulsante "Metti in un'altra scheda"
        self.btn_scheda = QPushButton("📑  Metti in un'altra scheda\n(Inserisce il documento in una nuova scheda della finestra)")
        self.btn_scheda.setMinimumHeight(44)
        self.btn_scheda.setCursor(Qt.CursorShape.PointingHandCursor)
        if tema_norm == "scuro":
            self.btn_scheda.setStyleSheet("""
                QPushButton {
                    background-color: #1f1f1f;
                    color: #ffffff;
                    font-weight: bold;
                    font-size: 9pt;
                    border: 1px solid #383838;
                    border-radius: 6px;
                    padding: 4px 10px;
                    text-align: center;
                }
                QPushButton:hover {
                    background-color: #303030;
                    border-color: #555555;
                }
            """)
        else:
            self.btn_scheda.setStyleSheet("""
                QPushButton {
                    background-color: #0284c7;
                    color: #ffffff;
                    font-weight: bold;
                    font-size: 9pt;
                    border-radius: 6px;
                    padding: 4px 10px;
                    text-align: center;
                }
                QPushButton:hover {
                    background-color: #0369a1;
                }
            """)
        self.btn_scheda.clicked.connect(self._seleziona_scheda)
        layout.addWidget(self.btn_scheda)

        # 3. Pulsante "Annulla"
        self.btn_annulla = QPushButton("✕  Annulla (rimane finestra separata)")
        self.btn_annulla.setMinimumHeight(32)
        self.btn_annulla.setCursor(Qt.CursorShape.PointingHandCursor)
        if tema_norm == "scuro":
            self.btn_annulla.setStyleSheet("""
                QPushButton {
                    background-color: #141414;
                    color: #a3a3a3;
                    font-weight: bold;
                    font-size: 8.5pt;
                    border: 1px solid #2e2e2e;
                    border-radius: 5px;
                }
                QPushButton:hover {
                    background-color: #262626;
                    color: #ffffff;
                }
            """)
        elif tema_norm == "notte":
            self.btn_annulla.setStyleSheet("""
                QPushButton {
                    background-color: #334155;
                    color: #94a3b8;
                    font-weight: bold;
                    font-size: 8.5pt;
                    border: 1px solid #475569;
                    border-radius: 5px;
                }
                QPushButton:hover {
                    background-color: #475569;
                    color: #f8fafc;
                }
            """)
        else:
            self.btn_annulla.setStyleSheet("""
                QPushButton {
                    background-color: #f1f5f9;
                    color: #475569;
                    font-weight: bold;
                    font-size: 8.5pt;
                    border: 1px solid #cbd5e1;
                    border-radius: 5px;
                }
                QPushButton:hover {
                    background-color: #e2e8f0;
                    color: #0f172a;
                }
            """)
        self.btn_annulla.clicked.connect(self._seleziona_annulla)
        layout.addWidget(self.btn_annulla)

    def _seleziona_fianco(self):
        self.scelta = "a_fianco"
        self.accept()

    def _seleziona_scheda(self):
        self.scelta = "in_scheda"
        self.accept()

    def _seleziona_annulla(self):
        self.scelta = "annulla"
        self.reject()

    def esegui_scelta(self):
        """Esegue la modale e restituisce la stringa scelta."""
        self.exec()
        return self.scelta


class DialogVisualizzaMarkdown(QDialog):
    """Finestra pop-up per la lettura della documentazione tecnica con rilevamento dello snap verso la MainWindow."""

    def __init__(self, titolo_sezione, nome_file, contenuto_md, percorso_file, parent=None):
        super().__init__(parent)
        self.titolo_sezione = titolo_sezione
        self.nome_file = nome_file
        self.contenuto_md_originale = contenuto_md
        self.percorso_file = percorso_file
        self.main_window = parent

        self.setWindowTitle(f"EBells26 - Documentazione: {titolo_sezione} ({nome_file})")
        self.resize(860, 680)
        self.setMinimumSize(560, 420)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)

        # Gestione rilevamento trascinamento verso la barra superiore della MainWindow
        self._timer_snap = QTimer(self)
        self._timer_snap.setSingleShot(True)
        self._timer_snap.timeout.connect(self._verifica_snap_mainwindow)
        self._popup_snap_attivo = False
        self._drag_manuale_iniziato = False
        self._pos_ultimo_annulla = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        # Istanza del visualizzatore autonomo
        self.viewer = WidgetVisualizzatoreMarkdown(titolo_sezione, nome_file, contenuto_md, percorso_file, self)
        layout.addWidget(self.viewer, stretch=1)

        # Pulsante di chiusura pop-up nel footer del viewer
        self.btn_chiudi = QPushButton(tr("btn_chiudi"))
        self.btn_chiudi.setFixedSize(110, 30)
        t = config.TEMA_ATTUALE
        if t in ("scuro", "dark", "nero", "black"):
            self.btn_chiudi.setStyleSheet("""
                QPushButton {
                    background-color: #262626;
                    color: #ffffff;
                    font-size: 9pt;
                    font-weight: bold;
                    border: 1px solid #444444;
                    border-radius: 4px;
                }
                QPushButton:hover {
                    background-color: #383838;
                }
            """)
        else:
            self.btn_chiudi.setStyleSheet("""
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
        self.btn_chiudi.clicked.connect(self.accept)
        self.viewer.layout_footer.addSpacing(10)
        self.viewer.layout_footer.addWidget(self.btn_chiudi)

    # Proprietà e metodi delegati per retrocompatibilità
    @property
    def browser(self):
        return self.viewer.browser

    @property
    def slider_zoom(self):
        return self.viewer.slider_zoom

    @property
    def btn_toggle_latex(self):
        return self.viewer.btn_toggle_latex

    def on_zoom_cambiato(self, val):
        self.viewer.on_zoom_cambiato(val)

    def moveEvent(self, event):
        """Intercetta il movimento della finestra SOLO se l'utente sta premendo e trascinando con il mouse."""
        super().moveEvent(event)
        # Lo snap deve attivarsi SOLO se l'utente sta trascinando attivamente con il tasto sinistro del mouse
        if QApplication.mouseButtons() == Qt.MouseButton.LeftButton:
            self._drag_manuale_iniziato = True
            if not getattr(self, '_popup_snap_attivo', False) and getattr(self, 'main_window', None):
                self._timer_snap.start(180)

    def _verifica_snap_mainwindow(self):
        """Verifica se la barra superiore coincide quasi con la barra superiore della MainWindow solo dopo rilascio di un drag manuale."""
        if getattr(self, '_popup_snap_attivo', False):
            return

        # Se non c'è stato un trascinamento manuale iniziato con il mouse, ignora (es. apertura/sgancio/spostamento da codice)
        if not getattr(self, '_drag_manuale_iniziato', False):
            return

        # Se il pulsante del mouse è ancora premuto, riattende che l'utente rilasci il drag
        if QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            self._timer_snap.start(120)
            return

        # Resetta il flag di drag manuale
        self._drag_manuale_iniziato = False

        if not self.main_window or not self.main_window.isVisible() or self.main_window.isMinimized():
            return

        mw_frame = self.main_window.frameGeometry()
        dlg_frame = self.frameGeometry()

        mw_top = mw_frame.top()
        dlg_top = dlg_frame.top()
        diff_y = abs(dlg_top - mw_top)

        client_top = self.main_window.mapToGlobal(QPoint(0, 0)).y()
        diff_client_y = abs(dlg_top - client_top)

        # La barra superiore del dialog coincide quasi con la barra superiore della MainWindow
        is_near_top = (diff_y <= 55 or diff_client_y <= 55)
        # Sovrapposizione orizzontale
        is_within_x = (dlg_frame.right() >= mw_frame.left() + 80 and dlg_frame.left() <= mw_frame.right() - 80)

        if is_near_top and is_within_x:
            if self._pos_ultimo_annulla is not None:
                cur_pos = self.pos()
                dist = ((cur_pos.x() - self._pos_ultimo_annulla.x())**2 + (cur_pos.y() - self._pos_ultimo_annulla.y())**2)**0.5
                if dist < 65:
                    return

            self._apri_dialog_scelta_snap()
        else:
            if self._pos_ultimo_annulla is not None:
                if diff_y > 100:
                    self._pos_ultimo_annulla = None

    def _apri_dialog_scelta_snap(self):
        """Apre il pop-up di scelta con le 3 opzioni."""
        self._popup_snap_attivo = True
        try:
            dialog_scelta = DialogSceltaPosizionamentoDoc(self.nome_file, parent=self)
            scelta = dialog_scelta.esegui_scelta()

            if scelta == "a_fianco":
                self.close()
                if self.main_window and hasattr(self.main_window, 'integra_documento_a_fianco'):
                    self.main_window.integra_documento_a_fianco(
                        self.nome_file, self.titolo_sezione, self.contenuto_md_originale, self.percorso_file
                    )
            elif scelta == "in_scheda":
                self.close()
                if self.main_window and hasattr(self.main_window, 'integra_documento_in_scheda'):
                    self.main_window.integra_documento_in_scheda(
                        self.nome_file, self.titolo_sezione, self.contenuto_md_originale, self.percorso_file
                    )
            elif scelta == "annulla":
                self._pos_ultimo_annulla = self.pos()
        finally:
            self._popup_snap_attivo = False

    def retranslate_ui(self):
        """Aggiorna i testi del dialog a caldo."""
        if hasattr(self, 'btn_chiudi'):
            self.btn_chiudi.setText(tr("btn_chiudi"))
        if hasattr(self, 'viewer') and hasattr(self.viewer, 'retranslate_ui'):
            self.viewer.retranslate_ui()
