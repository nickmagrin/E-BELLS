"""
Modulo ui.dialogs per EBells26
Esporta le classi di finestre secondarie e finestre di dialogo.
"""

from ui.dialogs.process_dialogs import DialogCaricamento, DialogEstraiExe
from ui.dialogs.led_dialog import DialogColoriLed
from ui.dialogs.control_panel import PannelloParametriCampanaWidget, FinestraPannelloControllo
from ui.dialogs.bell_manager import DialogModificaNomeCampana, DialogRiordinaCampane, DialogAggiungiCampana
from ui.dialogs.wiring_dialog import PannelloCablaggioCampanaWidget, DialogConfigurazioneCablaggio
from ui.dialogs.doc_viewer import DialogVisualizzaMarkdown
from ui.dialogs.player_dialog import DialogPlayerRegistrazione
from ui.base_dialog import chiedi_salvataggio_modifiche

__all__ = [
    "chiedi_salvataggio_modifiche",
    "DialogCaricamento",
    "DialogEstraiExe",
    "DialogColoriLed",
    "PannelloParametriCampanaWidget",
    "FinestraPannelloControllo",
    "DialogModificaNomeCampana",
    "DialogRiordinaCampane",
    "DialogAggiungiCampana",
    "PannelloCablaggioCampanaWidget",
    "DialogConfigurazioneCablaggio",
    "DialogVisualizzaMarkdown",
    "DialogPlayerRegistrazione",
]
