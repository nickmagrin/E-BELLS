"""
Modulo di compatibilità trasparente PyQt6 / PyQt5 (Dual-Stack).
Permette all'intero codice sorgente di funzionare indistintamente sia con PyQt6 (Python 3.10+ / 3.13)
sia con PyQt5 (Python 3.8 nativamente compatibile con Windows 7 e successivi).

Risolve in modo trasparente:
- Mappatura bidirezionale in sys.modules (sia 'PyQt6' che 'PyQt5' risultano sempre importabili)
- Scoping delle enumerazioni (es. Qt.AlignmentFlag.AlignCenter <-> Qt.AlignCenter)
- Posizione di QAction e QActionGroup (QtGui su PyQt6 vs QtWidgets su PyQt5)
- Metodi .exec() su QDialog, QMessageBox, QMenu, QApplication
- Metodo .position() sugli eventi del mouse (QMouseEvent / QTabletEvent)
"""

import sys
import types

QT_VERSION = None

class _EnumProxy:
    """
    Proxy intelligente che inoltra la ricerca di attributi al target (es. Qt o classe widget)
    risolvendo le differenze di nomenclatura tra enumerazioni scoped (PyQt6) e flat (PyQt5).
    """
    def __init__(self, target, extra_targets=None):
        self._target = target
        self._extra_targets = extra_targets or []

    def __getattr__(self, name):
        # 1. Ricerca diretta sul target principale
        val = getattr(self._target, name, None)
        if val is not None:
            return val

        # 2. Ricerca su eventuali target secondari (es. Qt per QTableWidgetItem)
        for extra in self._extra_targets:
            val = getattr(extra, name, None)
            if val is not None:
                return val

        # 3. Rimozione di prefissi o suffissi ridondanti di PyQt6 (es. Key_Return -> Return / Key_Return)
        if name.startswith("Key_"):
            clean = name[4:]
            for t in [self._target] + self._extra_targets:
                val = getattr(t, clean, None)
                if val is not None:
                    return val
                val = getattr(t, "Key_" + clean, None)
                if val is not None:
                    return val

        raise AttributeError(f"L'attributo '{name}' non è stato trovato nell'enum proxy {self._target}.")


# Rilevamento dinamico di PyQt6 o PyQt5
_backend = None
try:
    import PyQt6.QtCore as QtCore
    import PyQt6.QtGui as QtGui
    import PyQt6.QtWidgets as QtWidgets
    _backend = 6
except ImportError:
    try:
        import PyQt5.QtCore as QtCore
        import PyQt5.QtGui as QtGui
        import PyQt5.QtWidgets as QtWidgets
        _backend = 5
    except ImportError as e:
        raise ImportError(
            "Nessun framework grafico Qt (PyQt6 o PyQt5) trovato nell'ambiente Python attivo.\n"
            "Per Windows 10/11:  pip install PyQt6\n"
            "Per Windows 7/8:    pip install PyQt5"
        ) from e

QT_VERSION = _backend

if QT_VERSION == 6:
    # -------------------------------------------------------------
    # AMBIENTE PyQt6 (Python 3.10+ / Windows 10-11)
    # -------------------------------------------------------------
    from PyQt6.QtCore import (
        Qt, pyqtSignal, pyqtSlot, QThread, QTimer, QEvent,
        QPoint, QPointF, QRect, QRectF, QSize, QSizeF, QObject
    )

    # 1. Aliasing retroattivo per permettere anche sintassi flat stile PyQt5 su PyQt6
    _scoped_enums = [
        "AlignmentFlag", "CursorShape", "PenStyle", "BrushStyle", "GlobalColor",
        "WindowType", "Key", "KeyboardModifier", "WidgetAttribute", "Orientation",
        "ItemFlag", "ItemDataRole", "CheckState", "MouseButton", "FocusPolicy"
    ]
    for enum_name in _scoped_enums:
        enum_cls = getattr(Qt, enum_name, None)
        if enum_cls is not None:
            for attr in dir(enum_cls):
                if not attr.startswith("_") and not hasattr(Qt, attr):
                    try:
                        setattr(Qt, attr, getattr(enum_cls, attr))
                    except Exception:
                        pass

    # 2. Aliasing per codice che importa QAction/QActionGroup da QtWidgets
    if not hasattr(QtWidgets, "QAction") and hasattr(QtGui, "QAction"):
        QtWidgets.QAction = QtGui.QAction
    if not hasattr(QtWidgets, "QActionGroup") and hasattr(QtGui, "QActionGroup"):
        QtWidgets.QActionGroup = QtGui.QActionGroup
    if hasattr(QtWidgets, "QSizePolicy") and hasattr(QtWidgets.QSizePolicy, "Policy"):
        for attr in dir(QtWidgets.QSizePolicy.Policy):
            if not attr.startswith("_") and not hasattr(QtWidgets.QSizePolicy, attr):
                try:
                    setattr(QtWidgets.QSizePolicy, attr, getattr(QtWidgets.QSizePolicy.Policy, attr))
                except Exception:
                    pass

    # 3. Registrazione di PyQt5 fittizio in sys.modules per codice che importa PyQt5
    p5 = types.ModuleType("PyQt5")
    p5.QtCore = QtCore
    p5.QtGui = QtGui
    p5.QtWidgets = QtWidgets
    sys.modules.setdefault("PyQt5", p5)
    sys.modules.setdefault("PyQt5.QtCore", QtCore)
    sys.modules.setdefault("PyQt5.QtGui", QtGui)
    sys.modules.setdefault("PyQt5.QtWidgets", QtWidgets)

else:
    # -------------------------------------------------------------
    # AMBIENTE PyQt5 (Python 3.8 / Windows 7-8-10-11)
    # -------------------------------------------------------------
    from PyQt5.QtCore import (
        Qt, pyqtSignal, pyqtSlot, QThread, QTimer, QEvent,
        QPoint, QPointF, QRect, QRectF, QSize, QSizeF, QObject
    )

    # 1. Configurazione dei proxy di scoping su Qt (PyQt6-style -> PyQt5 flat)
    _qt_proxies = {
        "AlignmentFlag": _EnumProxy(Qt),
        "CursorShape": _EnumProxy(Qt),
        "PenStyle": _EnumProxy(Qt),
        "BrushStyle": _EnumProxy(Qt),
        "GlobalColor": _EnumProxy(Qt),
        "WindowType": _EnumProxy(Qt),
        "Key": _EnumProxy(Qt),
        "KeyboardModifier": _EnumProxy(Qt),
        "WidgetAttribute": _EnumProxy(Qt),
        "Orientation": _EnumProxy(Qt),
        "ItemFlag": _EnumProxy(Qt),
        "ItemDataRole": _EnumProxy(Qt),
        "CheckState": _EnumProxy(Qt),
        "MouseButton": _EnumProxy(Qt),
        "FocusPolicy": _EnumProxy(Qt),
        "TextInteractionFlag": _EnumProxy(Qt),
        "DropAction": _EnumProxy(Qt),
        "AspectRatioMode": _EnumProxy(Qt),
        "TransformationMode": _EnumProxy(Qt)
    }
    for k, v in _qt_proxies.items():
        if not hasattr(Qt, k):
            setattr(Qt, k, v)

    # 2. Enum proxy sui widget QtWidgets e QtGui
    if not hasattr(QtWidgets.QDialog, "DialogCode"):
        QtWidgets.QDialog.DialogCode = _EnumProxy(QtWidgets.QDialog)

    if not hasattr(QtWidgets.QMessageBox, "StandardButton"):
        QtWidgets.QMessageBox.StandardButton = _EnumProxy(QtWidgets.QMessageBox)

    if not hasattr(QtWidgets.QMessageBox, "Icon"):
        QtWidgets.QMessageBox.Icon = _EnumProxy(QtWidgets.QMessageBox)

    if not hasattr(QtWidgets.QSlider, "TickPosition"):
        QtWidgets.QSlider.TickPosition = _EnumProxy(QtWidgets.QSlider)

    if not hasattr(QtWidgets.QFrame, "Shape"):
        QtWidgets.QFrame.Shape = _EnumProxy(QtWidgets.QFrame)

    if not hasattr(QtWidgets.QFrame, "Shadow"):
        QtWidgets.QFrame.Shadow = _EnumProxy(QtWidgets.QFrame)

    if hasattr(QtWidgets, "QSizePolicy") and not hasattr(QtWidgets.QSizePolicy, "Policy"):
        QtWidgets.QSizePolicy.Policy = _EnumProxy(QtWidgets.QSizePolicy)

    if not hasattr(QtWidgets.QHeaderView, "ResizeMode"):
        QtWidgets.QHeaderView.ResizeMode = _EnumProxy(QtWidgets.QHeaderView)

    if not hasattr(QtWidgets.QTableWidgetItem, "ItemFlag"):
        QtWidgets.QTableWidgetItem.ItemFlag = _EnumProxy(Qt)

    if not hasattr(QtWidgets.QAbstractItemView, "SelectionBehavior"):
        QtWidgets.QAbstractItemView.SelectionBehavior = _EnumProxy(QtWidgets.QAbstractItemView)

    if not hasattr(QtWidgets.QAbstractItemView, "SelectionMode"):
        QtWidgets.QAbstractItemView.SelectionMode = _EnumProxy(QtWidgets.QAbstractItemView)

    if not hasattr(QtWidgets.QAbstractItemView, "ScrollHint"):
        QtWidgets.QAbstractItemView.ScrollHint = _EnumProxy(QtWidgets.QAbstractItemView)

    if not hasattr(QtWidgets.QFileDialog, "FileMode"):
        QtWidgets.QFileDialog.FileMode = _EnumProxy(QtWidgets.QFileDialog)

    if not hasattr(QtWidgets.QFileDialog, "AcceptMode"):
        QtWidgets.QFileDialog.AcceptMode = _EnumProxy(QtWidgets.QFileDialog)

    if not hasattr(QtWidgets.QLineEdit, "EchoMode"):
        QtWidgets.QLineEdit.EchoMode = _EnumProxy(QtWidgets.QLineEdit)

    if not hasattr(QtGui.QPainter, "RenderHint"):
        QtGui.QPainter.RenderHint = _EnumProxy(QtGui.QPainter)

    if not hasattr(QtGui.QFont, "Weight"):
        QtGui.QFont.Weight = _EnumProxy(QtGui.QFont)

    if hasattr(QtGui, "QTextCursor") and not hasattr(QtGui.QTextCursor, "MoveOperation"):
        QtGui.QTextCursor.MoveOperation = _EnumProxy(QtGui.QTextCursor)

    # 3. Posizione di QAction e QActionGroup (PyQt5 li ha in QtWidgets, PyQt6 in QtGui)
    if not hasattr(QtGui, "QAction") and hasattr(QtWidgets, "QAction"):
        QtGui.QAction = QtWidgets.QAction
    if not hasattr(QtGui, "QActionGroup") and hasattr(QtWidgets, "QActionGroup"):
        QtGui.QActionGroup = QtWidgets.QActionGroup

    # 4. Compatibilità con il metodo .exec() (PyQt5 su Python 2/3 vecchi usa exec_())
    for cls in [QtWidgets.QDialog, QtWidgets.QApplication, QtWidgets.QMenu]:
        if not hasattr(cls, "exec") and hasattr(cls, "exec_"):
            cls.exec = cls.exec_

    # 5. Compatibilità .position() e .globalPosition() sugli eventi del mouse per PyQt5
    if hasattr(QtGui, "QMouseEvent"):
        if not hasattr(QtGui.QMouseEvent, "position"):
            QtGui.QMouseEvent.position = lambda self: self.pos()
        if not hasattr(QtGui.QMouseEvent, "globalPosition"):
            QtGui.QMouseEvent.globalPosition = lambda self: self.globalPos()

    # Garantisce che .toPoint() sia disponibile anche su QPoint in PyQt5
    if hasattr(QtCore, "QPoint") and not hasattr(QtCore.QPoint, "toPoint"):
        QtCore.QPoint.toPoint = lambda self: self

    # 6. Registrazione di PyQt6 fittizio in sys.modules per codice che fa 'from PyQt6 import ...'
    p6 = types.ModuleType("PyQt6")
    p6.QtCore = QtCore
    p6.QtGui = QtGui
    p6.QtWidgets = QtWidgets
    sys.modules.setdefault("PyQt6", p6)
    sys.modules.setdefault("PyQt6.QtCore", QtCore)
    sys.modules.setdefault("PyQt6.QtGui", QtGui)
    sys.modules.setdefault("PyQt6.QtWidgets", QtWidgets)


def get_event_pos(event):
    """
    Ritorna la coordinata dell'evento del mouse garantendo compatibilità
    tra PyQt6 (dove event.position() restituisce QPointF) e PyQt5 (event.pos()).
    """
    if hasattr(event, "position"):
        return event.position()
    return event.pos()
