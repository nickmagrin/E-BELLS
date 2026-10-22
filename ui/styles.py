def genera_foglio_stile_globale(tema="chiaro"):
    """Genera il foglio di stile globale (QSS) per l'intera applicazione in base al tema selezionato (chiaro, notte, scuro)."""
    tema = str(tema).strip().lower()
    if tema in ("notte", "night"):
        return """
            QMainWindow, QDialog, QWidget#centralWidget {
                background-color: #0f172a;
                color: #f8fafc;
            }
            QWidget {
                color: #f8fafc;
            }
            QLabel {
                color: #f8fafc;
            }
            QScrollArea {
                background-color: #0f172a;
                border: none;
            }
            QScrollBar:vertical {
                background-color: #0f172a;
                width: 12px;
                margin: 0px;
                border: none;
            }
            QScrollBar::handle:vertical {
                background-color: #334155;
                min-height: 20px;
                border-radius: 6px;
                margin: 2px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #475569;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar:horizontal {
                background-color: #0f172a;
                height: 12px;
                margin: 0px;
                border: none;
            }
            QScrollBar::handle:horizontal {
                background-color: #334155;
                min-width: 20px;
                border-radius: 6px;
                margin: 2px;
            }
            QScrollBar::handle:horizontal:hover {
                background-color: #475569;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                width: 0px;
            }
            QLineEdit, QSpinBox, QDoubleSpinBox {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #475569;
                border-radius: 4px;
                padding: 3px 6px;
                selection-background-color: #2563eb;
            }
            QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {
                border-color: #3b82f6;
            }
            QComboBox {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #475569;
                border-radius: 4px;
                padding: 3px 6px;
            }
            QComboBox:focus {
                border-color: #3b82f6;
            }
            QComboBox QAbstractItemView {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #334155;
                selection-background-color: #2563eb;
                selection-color: #ffffff;
            }
            QGroupBox {
                font-weight: bold;
                font-size: 8.5pt;
                color: #f8fafc;
                border: 1px solid #334155;
                border-radius: 6px;
                margin-top: 8px;
                padding-top: 10px;
                background-color: #1e293b;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 8px;
                padding: 0 4px;
                color: #93c5fd;
            }
            QMenu {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #334155;
                border-radius: 4px;
                padding: 4px;
                font-size: 9pt;
            }
            QMenu::item {
                padding: 6px 22px 6px 12px;
                border-radius: 3px;
            }
            QMenu::item:selected {
                background-color: #2563eb;
                color: #ffffff;
            }
            QMenu::separator {
                height: 1px;
                background-color: #334155;
                margin: 4px 6px;
            }
            QListWidget {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #334155;
                border-radius: 6px;
            }
            QListWidget::item:selected {
                background-color: #2563eb;
                color: #ffffff;
            }
            QTextBrowser, QTextEdit {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #334155;
            }
            QToolTip {
                background-color: #1e293b;
                color: #f8fafc;
                border: 1px solid #475569;
                padding: 4px;
            }
            QMessageBox {
                background-color: #0f172a;
                color: #f8fafc;
            }
            QMessageBox QLabel {
                color: #f8fafc;
            }
            QMessageBox QPushButton,
            QColorDialog QPushButton,
            QFileDialog QPushButton,
            QInputDialog QPushButton,
            QDialogButtonBox QPushButton {
                background-color: #f8fafc;
                color: #0f172a;
                font-weight: bold;
                font-size: 8.5pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 5px 18px;
                min-width: 65px;
                min-height: 22px;
            }
            QMessageBox QPushButton:hover,
            QColorDialog QPushButton:hover,
            QFileDialog QPushButton:hover,
            QInputDialog QPushButton:hover,
            QDialogButtonBox QPushButton:hover {
                background-color: #e2e8f0;
                color: #0f172a;
                border-color: #94a3b8;
            }
            QMessageBox QPushButton:pressed,
            QColorDialog QPushButton:pressed,
            QFileDialog QPushButton:pressed,
            QInputDialog QPushButton:pressed,
            QDialogButtonBox QPushButton:pressed {
                background-color: #cbd5e1;
                color: #0f172a;
            }
            QMessageBox QPushButton:focus,
            QColorDialog QPushButton:focus,
            QFileDialog QPushButton:focus,
            QInputDialog QPushButton:focus,
            QDialogButtonBox QPushButton:focus {
                border: 2px solid #2563eb;
                color: #0f172a;
            }
            QSlider::groove:horizontal {
                border: 1px solid #334155;
                height: 6px;
                background: #0f172a;
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: #2563eb;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #38bdf8;
                border: 1px solid #0284c7;
                width: 14px;
                margin-top: -5px;
                margin-bottom: -5px;
                border-radius: 7px;
            }
            QSlider::handle:horizontal:hover {
                background: #7dd3fc;
            }
        """
    elif tema in ("scuro", "dark", "nero", "black"):
        return """
            QMainWindow, QDialog, QWidget#centralWidget {
                background-color: #000000;
                color: #ffffff;
            }
            QWidget {
                color: #ffffff;
            }
            QLabel {
                color: #ffffff;
            }
            QScrollArea {
                background-color: #000000;
                border: none;
            }
            QScrollBar:vertical {
                background-color: #000000;
                width: 12px;
                margin: 0px;
                border: none;
            }
            QScrollBar::handle:vertical {
                background-color: #262626;
                min-height: 20px;
                border-radius: 6px;
                margin: 2px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #404040;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar:horizontal {
                background-color: #000000;
                height: 12px;
                margin: 0px;
                border: none;
            }
            QScrollBar::handle:horizontal {
                background-color: #262626;
                min-width: 20px;
                border-radius: 6px;
                margin: 2px;
            }
            QScrollBar::handle:horizontal:hover {
                background-color: #404040;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                width: 0px;
            }
            QLineEdit, QSpinBox, QDoubleSpinBox {
                background-color: #141414;
                color: #ffffff;
                border: 1px solid #333333;
                border-radius: 4px;
                padding: 3px 6px;
                selection-background-color: #383838;
                selection-color: #ffffff;
            }
            QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {
                border-color: #666666;
            }
            QComboBox {
                background-color: #141414;
                color: #ffffff;
                border: 1px solid #333333;
                border-radius: 4px;
                padding: 3px 6px;
            }
            QComboBox:focus {
                border-color: #666666;
            }
            QComboBox QAbstractItemView {
                background-color: #141414;
                color: #ffffff;
                border: 1px solid #2a2a2a;
                selection-background-color: #2a2a2a;
                selection-color: #ffffff;
            }
            QGroupBox {
                font-weight: bold;
                font-size: 8.5pt;
                color: #ffffff;
                border: 1px solid #2a2a2a;
                border-radius: 6px;
                margin-top: 8px;
                padding-top: 10px;
                background-color: #141414;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 8px;
                padding: 0 4px;
                color: #e5e5e5;
            }
            QMenu {
                background-color: #141414;
                color: #ffffff;
                border: 1px solid #2a2a2a;
                border-radius: 4px;
                padding: 4px;
                font-size: 9pt;
            }
            QMenu::item {
                padding: 6px 22px 6px 12px;
                border-radius: 3px;
            }
            QMenu::item:selected {
                background-color: #2a2a2a;
                color: #ffffff;
            }
            QMenu::separator {
                height: 1px;
                background-color: #2a2a2a;
                margin: 4px 6px;
            }
            QListWidget {
                background-color: #141414;
                color: #ffffff;
                border: 1px solid #2a2a2a;
                border-radius: 6px;
            }
            QListWidget::item:selected {
                background-color: #2a2a2a;
                color: #ffffff;
            }
            QTextBrowser, QTextEdit {
                background-color: #141414;
                color: #ffffff;
                border: 1px solid #2a2a2a;
            }
            QToolTip {
                background-color: #1a1a1a;
                color: #ffffff;
                border: 1px solid #383838;
                padding: 4px;
            }
            QMessageBox {
                background-color: #0d0d0d;
                color: #ffffff;
            }
            QMessageBox QLabel {
                color: #ffffff;
            }
            QMessageBox QPushButton,
            QColorDialog QPushButton,
            QFileDialog QPushButton,
            QInputDialog QPushButton,
            QDialogButtonBox QPushButton {
                background-color: #262626;
                color: #ffffff;
                font-weight: bold;
                font-size: 8.5pt;
                border: 1px solid #444444;
                border-radius: 4px;
                padding: 5px 18px;
                min-width: 65px;
                min-height: 22px;
            }
            QMessageBox QPushButton:hover,
            QColorDialog QPushButton:hover,
            QFileDialog QPushButton:hover,
            QInputDialog QPushButton:hover,
            QDialogButtonBox QPushButton:hover {
                background-color: #383838;
                color: #ffffff;
                border-color: #666666;
            }
            QMessageBox QPushButton:pressed,
            QColorDialog QPushButton:pressed,
            QFileDialog QPushButton:pressed,
            QInputDialog QPushButton:pressed,
            QDialogButtonBox QPushButton:pressed {
                background-color: #1a1a1a;
                color: #ffffff;
            }
            QMessageBox QPushButton:focus,
            QColorDialog QPushButton:focus,
            QFileDialog QPushButton:focus,
            QInputDialog QPushButton:focus,
            QDialogButtonBox QPushButton:focus {
                border: 2px solid #888888;
                color: #ffffff;
            }
            QSlider::groove:horizontal {
                border: 1px solid #333333;
                height: 6px;
                background: #141414;
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: #555555;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #e5e5e5;
                border: 1px solid #a3a3a3;
                width: 14px;
                margin-top: -5px;
                margin-bottom: -5px;
                border-radius: 7px;
            }
            QSlider::handle:horizontal:hover {
                background: #ffffff;
            }
        """
    else:
        return """
            QMainWindow, QDialog, QWidget#centralWidget {
                background-color: #f8fafc;
                color: #0f172a;
            }
            QWidget {
                color: #0f172a;
            }
            QLabel {
                color: #0f172a;
            }
            QScrollArea {
                background-color: #f8fafc;
                border: none;
            }
            QScrollBar:vertical {
                background-color: #f1f5f9;
                width: 12px;
                margin: 0px;
                border: none;
            }
            QScrollBar::handle:vertical {
                background-color: #cbd5e1;
                min-height: 20px;
                border-radius: 6px;
                margin: 2px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #94a3b8;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar:horizontal {
                background-color: #f1f5f9;
                height: 12px;
                margin: 0px;
                border: none;
            }
            QScrollBar::handle:horizontal {
                background-color: #cbd5e1;
                min-width: 20px;
                border-radius: 6px;
                margin: 2px;
            }
            QScrollBar::handle:horizontal:hover {
                background-color: #94a3b8;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                width: 0px;
            }
            QLineEdit, QSpinBox, QDoubleSpinBox {
                background-color: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 3px 6px;
                selection-background-color: #2563eb;
            }
            QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {
                border-color: #2563eb;
            }
            QComboBox {
                background-color: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 3px 6px;
            }
            QComboBox:focus {
                border-color: #2563eb;
            }
            QComboBox QAbstractItemView {
                background-color: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                selection-background-color: #2563eb;
                selection-color: #ffffff;
            }
            QGroupBox {
                font-weight: bold;
                font-size: 8.5pt;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                margin-top: 8px;
                padding-top: 10px;
                background-color: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 8px;
                padding: 0 4px;
                color: #1e40af;
            }
            QMenu {
                background-color: #ffffff;
                color: #1e293b;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 4px;
                font-size: 9pt;
            }
            QMenu::item {
                padding: 6px 20px 6px 10px;
                border-radius: 3px;
            }
            QMenu::item:selected {
                background-color: #2563eb;
                color: #ffffff;
            }
            QMenu::separator {
                height: 1px;
                background-color: #e2e8f0;
                margin: 4px 6px;
            }
            QListWidget {
                background-color: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
            }
            QListWidget::item:selected {
                background-color: #2563eb;
                color: #ffffff;
            }
            QTextBrowser, QTextEdit {
                background-color: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
            }
            QToolTip {
                background-color: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                padding: 4px;
            }
            QMessageBox {
                background-color: #f8fafc;
                color: #0f172a;
            }
            QMessageBox QLabel {
                color: #0f172a;
            }
            QMessageBox QPushButton,
            QColorDialog QPushButton,
            QFileDialog QPushButton,
            QInputDialog QPushButton,
            QDialogButtonBox QPushButton {
                background-color: #ffffff;
                color: #0f172a;
                font-weight: bold;
                font-size: 8.5pt;
                border: 1px solid #cbd5e1;
                border-radius: 4px;
                padding: 5px 18px;
                min-width: 65px;
                min-height: 22px;
            }
            QMessageBox QPushButton:hover,
            QColorDialog QPushButton:hover,
            QFileDialog QPushButton:hover,
            QInputDialog QPushButton:hover,
            QDialogButtonBox QPushButton:hover {
                background-color: #f1f5f9;
                color: #0f172a;
                border-color: #94a3b8;
            }
            QMessageBox QPushButton:pressed,
            QColorDialog QPushButton:pressed,
            QFileDialog QPushButton:pressed,
            QInputDialog QPushButton:pressed,
            QDialogButtonBox QPushButton:pressed {
                background-color: #e2e8f0;
                color: #0f172a;
            }
            QMessageBox QPushButton:focus,
            QColorDialog QPushButton:focus,
            QFileDialog QPushButton:focus,
            QInputDialog QPushButton:focus,
            QDialogButtonBox QPushButton:focus {
                border: 2px solid #2563eb;
                color: #0f172a;
            }
            QSlider::groove:horizontal {
                border: 1px solid #cbd5e1;
                height: 6px;
                background: #e2e8f0;
                border-radius: 3px;
            }
            QSlider::sub-page:horizontal {
                background: #2563eb;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #2563eb;
                border: 1px solid #1d4ed8;
                width: 14px;
                margin-top: -5px;
                margin-bottom: -5px;
                border-radius: 7px;
            }
            QSlider::handle:horizontal:hover {
                background: #1d4ed8;
            }
        """
