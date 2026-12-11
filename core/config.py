import os
import sys
import math
import copy
import json
import pygame

def get_base_dir():
    """Restituisce la cartella base dell'applicazione, sia in esecuzione come script .py che compilato .exe."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BASE_DIR = get_base_dir()

def trova_file_risorsa(nome_file):
    """Trova un file di risorsa (audio, icone, config) verificando sottocartelle, cartella base e bundle PyInstaller."""
    if os.path.isabs(nome_file) and os.path.isfile(nome_file):
        return nome_file

    basi = [BASE_DIR, os.getcwd()]
    if hasattr(sys, '_MEIPASS'):
        basi.append(sys._MEIPASS)

    sottocartelle = ["", "assets", "config", "docs", "tools", os.path.join("tools", "avrdude"), "firmware"]
    for b in basi:
        for sub in sottocartelle:
            p = os.path.join(b, sub, nome_file) if sub else os.path.join(b, nome_file)
            if os.path.isfile(p):
                return p
    return nome_file

MAPPA_DOCUMENTI_EN = {
    "guida.md": ["Guide_en.md", "Guida_en.md", "Guide.md"],
    "guide.md": ["Guide_en.md", "Guida_en.md", "Guide.md"],
    "cablaggio.md": ["WIRING_en.md", "CABLAGGIO_en.md", "WIRING.md"],
    "wiring.md": ["WIRING_en.md", "CABLAGGIO_en.md", "WIRING.md"],
    "upgrade_codice.md": ["Code_Upgrade_en.md", "Upgrade_Codice_en.md", "Code_Upgrade.md"],
    "code_upgrade.md": ["Code_Upgrade_en.md", "Upgrade_Codice_en.md", "Code_Upgrade.md"],
    "readme.md": ["README_en.md", "Readme_en.md"],
}

def cerca_file_documento(nome_file):
    """Cerca un file di documentazione (.md o testo) nella cartella docs, base o corrente con supporto multilingua."""
    if os.path.isabs(nome_file) and os.path.isfile(nome_file):
        return nome_file

    base_name = os.path.basename(nome_file)
    base_lower = base_name.lower()

    # Controlla lingua attiva
    lingua = globals().get("LINGUA_ATTUALE", "it")
    try:
        from core.locale import is_inglese
        if is_inglese():
            lingua = "en"
    except Exception:
        pass

    nomi_da_cercare = []
    if lingua == "en" and base_lower in MAPPA_DOCUMENTI_EN:
        for en_name in MAPPA_DOCUMENTI_EN[base_lower]:
            if en_name not in nomi_da_cercare:
                nomi_da_cercare.append(en_name)

    # Aggiungi sempre il nome originale e le sue varianti di case come fallback
    for fallback_n in [nome_file, base_name, base_lower, base_name.upper()]:
        if fallback_n not in nomi_da_cercare:
            nomi_da_cercare.append(fallback_n)

    cartelle = [
        os.path.join(BASE_DIR, "docs"),
        BASE_DIR,
        os.path.join(os.getcwd(), "docs"),
        os.getcwd()
    ]
    dist_docs = os.path.join(BASE_DIR, "dist", "docs")
    if os.path.isdir(dist_docs) and dist_docs not in cartelle:
        cartelle.append(dist_docs)

    if hasattr(sys, '_MEIPASS'):
        cartelle.append(os.path.join(sys._MEIPASS, "docs"))
        cartelle.append(sys._MEIPASS)

    for n in nomi_da_cercare:
        for c in cartelle:
            p = os.path.join(c, n)
            if os.path.isfile(p):
                return p
    return None

# Inizializzazione audio protetta
suono_battacchio = None
try:
    if not pygame.mixer.get_init():
        for buf in [1024, 2048, 512]:
            try:
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=buf)
                pygame.mixer.set_num_channels(32)
                break
            except Exception:
                pass
    _audio_file = trova_file_risorsa("bell_sound.mp3")
    if _audio_file and os.path.isfile(_audio_file):
        suono_battacchio = pygame.mixer.Sound(_audio_file)
        if suono_battacchio:
            suono_battacchio.set_volume(1.0)
except Exception:
    suono_battacchio = None

PI = math.pi

# --- COSTANTI DI STATO (Allineate a C++) ---
RIPOSO, SALITA, BICCHIERE, CONCERTO, CALATA, DISTESA_SALITA, DISTESA_DISCESA, DISTESA_REGIME = range(8)
SPINTA, SMORZAMENTO, REGIME = range(3)
SOGLIA_PICCO     = 0.97
SOGLIA_ZERO      = 0.08
KP_POSIZIONE_SIM = 30.0   # Guadagno correzione posizione [1/s] — identico a motore_stepper.cpp

# Costanti protocollo binario seriale
SYNC1      = 0xAA
SYNC2      = 0x55
MSG_DATA   = 0x01
MSG_TOCCO  = 0x02
MSG_CONFIG = 0x03
MSG_PULSANTE = 0x04
MSG_OLED     = 0x05

NOTE_FREQUENZE_DEFAULT = [880, 440, 523, 587, 784, 988]

# Percorsi cartelle organizzate
CONFIG_DIR = os.path.join(BASE_DIR, "config")
DOCS_DIR   = os.path.join(BASE_DIR, "docs")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
REGISTRAZIONI_DIR = os.path.join(BASE_DIR, "Registrazioni")

def ottieni_cartella_registrazioni():
    """Restituisce il percorso assoluto della cartella 'Registrazioni', creandola se non esiste."""
    try:
        os.makedirs(REGISTRAZIONI_DIR, exist_ok=True)
    except Exception:
        pass
    return REGISTRAZIONI_DIR

def _risolvi_file_config(nome_file):
    """Restituisce il percorso in config/ se presente o come destinazione, con fallback a BASE_DIR se il file esiste solo lì."""
    p_config = os.path.join(CONFIG_DIR, nome_file)
    p_root = os.path.join(BASE_DIR, nome_file)
    if os.path.isfile(p_config):
        return p_config
    if os.path.isfile(p_root):
        return p_root
    return p_config

# Percorsi file di configurazione con risoluzione automatica
PARAMETRI_JSON_FILE  = _risolvi_file_config("parametri_campane.json")
COLORI_LED_FILE      = _risolvi_file_config("colori_led.json")
TEMA_LINGUA_FILE     = _risolvi_file_config("tema_lingua.json")
TEMA_FILE            = TEMA_LINGUA_FILE
CONFIG_PIO_PATH_FILE = _risolvi_file_config(".pio_config")

COLORI_LED_DEFAULT = {
    "salita": "orange",
    "distesa": "green",
    "concerto": "lightblue",
    "calata": "red",
    "applica_a_pulsanti": True
}
COLORI_LED_ATTUALI = dict(COLORI_LED_DEFAULT)

def carica_colori_led():
    """Carica la configurazione dei colori LED da file JSON, se esistente."""
    global COLORI_LED_ATTUALI
    f_path = _risolvi_file_config("colori_led.json")
    if os.path.isfile(f_path):
        try:
            with open(f_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    COLORI_LED_ATTUALI.update(data)
        except Exception as e:
            print(f"Avviso caricamento colori LED: {e}")

def salva_colori_led(nuovi_colori):
    """Salva i colori personalizzati dei LED nel file JSON (in config/ e nella cartella dist se presente)."""
    global COLORI_LED_ATTUALI
    COLORI_LED_ATTUALI.update(nuovi_colori)
    os.makedirs(CONFIG_DIR, exist_ok=True)
    dest_file = os.path.join(CONFIG_DIR, "colori_led.json")
    percorsi = [dest_file]
    dist_dir = os.path.join(BASE_DIR, "dist")
    if os.path.isdir(dist_dir):
        dist_cfg_dir = os.path.join(dist_dir, "config")
        os.makedirs(dist_cfg_dir, exist_ok=True)
        percorsi.append(os.path.join(dist_cfg_dir, "colori_led.json"))

    for p in set(percorsi):
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(COLORI_LED_ATTUALI, f, indent=2)
        except Exception as e:
            print(f"Errore salvataggio colori LED {p}: {e}")

TEMA_DEFAULT = "chiaro"
TEMA_ATTUALE = "chiaro"
LINGUA_DEFAULT = "it"
LINGUA_ATTUALE = "it"

def _trova_percorso_tema_lingua_lettura():
    """Individua il percorso da cui leggere tema e lingua, supportando tema_lingua.json e fallback tema_config.json."""
    if globals().get("TEMA_FILE") and os.path.isfile(globals()["TEMA_FILE"]):
        return globals()["TEMA_FILE"]
    p_tl = _risolvi_file_config("tema_lingua.json")
    if os.path.isfile(p_tl):
        return p_tl
    p_vecchio = _risolvi_file_config("tema_config.json")
    if os.path.isfile(p_vecchio):
        return p_vecchio
    return p_tl

def carica_tema_lingua_salvati():
    """Carica sia il tema sia la lingua salvati da tema_lingua.json (o tema_config.json legacy)."""
    global TEMA_ATTUALE, LINGUA_ATTUALE
    f_path = _trova_percorso_tema_lingua_lettura()
    if os.path.isfile(f_path):
        try:
            with open(f_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    if "tema" in data:
                        t = str(data["tema"]).strip().lower()
                        if t in ("chiaro", "notte", "scuro"):
                            TEMA_ATTUALE = t
                        elif t == "night":
                            TEMA_ATTUALE = "notte"
                        elif t == "dark":
                            TEMA_ATTUALE = "scuro"
                    if "lingua" in data:
                        l = str(data["lingua"]).strip().lower()
                        if l in ("it", "en"):
                            LINGUA_ATTUALE = l
        except Exception as e:
            print(f"Avviso caricamento tema e lingua: {e}")

    try:
        from core import locale as loc
        loc.imposta_lingua(LINGUA_ATTUALE)
    except Exception:
        pass

    return TEMA_ATTUALE, LINGUA_ATTUALE

def carica_tema_salvato():
    """Carica l'impostazione del tema da file JSON, restituendo 'chiaro', 'notte' o 'scuro'."""
    carica_tema_lingua_salvati()
    return TEMA_ATTUALE

def carica_lingua_salvata():
    """Carica l'impostazione della lingua da file JSON, restituendo 'it' o 'en'."""
    carica_tema_lingua_salvati()
    return LINGUA_ATTUALE

def salva_tema_lingua_salvati(tema=None, lingua=None):
    """Salva tema e lingua scelti in tema_lingua.json per conservarli ai successivi riavvii."""
    global TEMA_ATTUALE, LINGUA_ATTUALE
    if tema is not None:
        t_str = str(tema).strip().lower()
        if t_str == "dark":
            t_str = "scuro"
        elif t_str == "night":
            t_str = "notte"
        TEMA_ATTUALE = t_str
    if lingua is not None:
        l_str = str(lingua).strip().lower()
        if l_str in ("en", "english", "inglese"):
            LINGUA_ATTUALE = "en"
        else:
            LINGUA_ATTUALE = "it"
        try:
            from core import locale as loc
            loc.imposta_lingua(LINGUA_ATTUALE)
        except Exception:
            pass

    os.makedirs(CONFIG_DIR, exist_ok=True)
    nome_target = os.path.basename(globals().get("TEMA_FILE", "tema_lingua.json"))
    dest_file = os.path.join(CONFIG_DIR, nome_target)
    percorsi = [dest_file]

    # Salva sempre anche come tema_lingua.json esplicito
    if nome_target != "tema_lingua.json":
        percorsi.append(os.path.join(CONFIG_DIR, "tema_lingua.json"))

    dist_dir = os.path.join(BASE_DIR, "dist")
    if os.path.isdir(dist_dir):
        dist_cfg_dir = os.path.join(dist_dir, "config")
        os.makedirs(dist_cfg_dir, exist_ok=True)
        percorsi.append(os.path.join(dist_cfg_dir, nome_target))
        if nome_target != "tema_lingua.json":
            percorsi.append(os.path.join(dist_cfg_dir, "tema_lingua.json"))

    payload = {
        "tema": TEMA_ATTUALE,
        "lingua": LINGUA_ATTUALE
    }

    for p in set(percorsi):
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except Exception as e:
            print(f"Errore salvataggio tema e lingua {p}: {e}")

def salva_tema_salvato(tema):
    """Salva il tema scelto mantenendo inalterata la lingua."""
    salva_tema_lingua_salvati(tema=tema)

def salva_lingua_salvata(lingua):
    """Salva la lingua scelta mantenendo inalterato il tema."""
    salva_tema_lingua_salvati(lingua=lingua)

CAMPANE_CONFIG = [
    {
        "nome": "Campana 1",
        "freq_hz": 880,
        "omega0": 1.5 * PI / 1.40,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 70.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 20.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.01,
        "kSmorzamentoForzato": 0.400,
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 4.0,
        "intervalloMinStepUs": 500
    },
    {
        "nome": "Campana 2",
        "freq_hz": 440,
        "omega0": 2.0 * PI / 2.00,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 150.0 * PI / 180.0,
        "aMinBicchiere": 170.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 7.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.015,
        "kSmorzamentoForzato": 0.080,
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 2.0,
        "intervalloMinStepUs": 500
    },
    {
        "nome": "Campana 3",
        "freq_hz": 523,
        "omega0": 2.0 * PI / 1.80,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 150.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 10.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.015,
        "kSmorzamentoForzato": 0.100,
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 2.0,
        "intervalloMinStepUs": 500
    },
    {
        "nome": "Campana 4",
        "freq_hz": 587,
        "omega0": 2.0 * PI / 1.60,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 150.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 9.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.015,
        "kSmorzamentoForzato": 0.090,
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 2.0,
        "intervalloMinStepUs": 500
    },
    {
        "nome": "Campana 5",
        "freq_hz": 784,
        "omega0": 1.5 * PI / 1.20,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 70.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 18.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.01,
        "kSmorzamentoForzato": 0.350,
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 4.0,
        "intervalloMinStepUs": 500
    },
    {
        "nome": "Campana 6",
        "freq_hz": 988,
        "omega0": 1.5 * PI / 1.00,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 70.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 22.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.01,
        "kSmorzamentoForzato": 0.450,
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 4.0,
        "intervalloMinStepUs": 500
    }
]

CAMPANE_DEFAULT_CONFIG = copy.deepcopy(CAMPANE_CONFIG)

PIN_MEGA_TUTTI = [
    "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9", "D10", "D11", "D12", "D13",
    "D14", "D15", "D16", "D17", "D18", "D19", "D20", "D21", "D22", "D23", "D24",
    "D25", "D26", "D27", "D28", "D29", "D30", "D31", "D32", "D33", "D34", "D35",
    "D36", "D37", "D38", "D39", "D40", "D41", "D42", "D43", "D44", "D45", "D46",
    "D47", "D48", "D49", "D50", "D51", "D52", "D53", "A0", "A1", "A2", "A3",
    "A4", "A5", "A6", "A7", "A8", "A9", "A10", "A11", "A12", "A13", "A14", "A15"
]

PIN_DEFAULT_BASE_CAMPANE = [
    {"step": "D2", "dir": "D5", "en": "D8", "p1": "A0", "p2": "A1", "p3": "A2", "p4": "A3"},
    {"step": "D10", "dir": "D12", "en": "D11", "p1": "A6", "p2": "A7", "p3": "A8", "p4": "A9"},
    {"step": "D3", "dir": "D4", "en": "D6", "p1": "A10", "p2": "A11", "p3": "A12", "p4": "A13"},
    {"step": "D44", "dir": "D45", "en": "D46", "p1": "D38", "p2": "D39", "p3": "D40", "p4": "D41"},
    {"step": "D26", "dir": "D27", "en": "D32", "p1": "D14", "p2": "D15", "p3": "D16", "p4": "D17"},
    {"step": "D33", "dir": "D49", "en": "D7", "p1": "D24", "p2": "D25", "p3": "D28", "p4": "D29"},
]

PIN_OLED_FIXED = {"sda": "D20", "scl": "D21"}
PIN_SD_FIXED   = {"miso": "D50", "mosi": "D51", "sck": "D52", "cs": "D53"}
PIN_OLED_BTN_DEFAULT = ["D18", "D19", "D22", "D23"]
OLED_BTN_PINS = list(PIN_OLED_BTN_DEFAULT)

def carica_oled_pins_json():
    """Carica i pin dei 4 pulsanti OLED da config/oled_pins.json, se presente."""
    global OLED_BTN_PINS
    f_path = _risolvi_file_config("oled_pins.json")
    if os.path.exists(f_path):
        try:
            with open(f_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            pins = data.get("oled_buttons", [])
            if isinstance(pins, list) and len(pins) == 4:
                OLED_BTN_PINS = [formatta_pin_standard(p) for p in pins]
                return list(OLED_BTN_PINS)
        except Exception:
            pass
    OLED_BTN_PINS = list(PIN_OLED_BTN_DEFAULT)
    return list(OLED_BTN_PINS)

def salva_oled_pins_json(pins):
    """Salva i pin dei 4 pulsanti OLED in config/oled_pins.json (e in dist/config se presente)."""
    global OLED_BTN_PINS
    norm = [formatta_pin_standard(p) for p in pins[:4]]
    while len(norm) < 4:
        norm.append(PIN_OLED_BTN_DEFAULT[len(norm)])
    OLED_BTN_PINS = norm
    percorsi = [os.path.join(CONFIG_DIR, "oled_pins.json")]
    dist_cfg_dir = os.path.join(BASE_DIR, "dist", "config")
    if os.path.isdir(dist_cfg_dir):
        percorsi.append(os.path.join(dist_cfg_dir, "oled_pins.json"))
    for p_out in percorsi:
        try:
            os.makedirs(os.path.dirname(p_out), exist_ok=True)
            with open(p_out, "w", encoding="utf-8") as f:
                json.dump({"oled_buttons": norm}, f, indent=2)
        except Exception:
            pass

carica_oled_pins_json()

def formatta_pin_standard(p):
    """Normalizza la notazione del pin (es. 'A0', 'D2', '2') in formato standard 'D2' o 'A0'."""
    p_str = str(p).strip().upper()
    if p_str.startswith("D") or p_str.startswith("A"):
        return p_str
    if p_str.isdigit():
        return f"D{p_str}"
    return p_str

PIN_DEFAULT_NUOVE_CAMPANE = [
    # Campana 7 (Idx 6) — evita D18-D25, D28-D29 (OLED/Campana 6) e D50-D53 (SD SPI)
    {"step": "D30", "dir": "D31", "en": "D34", "p1": "D35", "p2": "D36", "p3": "D37", "p4": "D42"},
    # Campana 8 (Idx 7)
    {"step": "D43", "dir": "D47", "en": "D48", "p1": "A14", "p2": "A15", "p3": "D13", "p4": "D50"},
    # Campana 9 (Idx 8)
    {"step": "D51", "dir": "D52", "en": "D53", "p1": "D18", "p2": "D19", "p3": "D22", "p4": "D23"},
]

def ottieni_pin_proposti_campana(id_campana):
    """Restituisce la mappatura pin di default per una nuova campana su Arduino Mega 2560."""
    idx_rel = id_campana - 6
    if 0 <= idx_rel < len(PIN_DEFAULT_NUOVE_CAMPANE):
        return dict(PIN_DEFAULT_NUOVE_CAMPANE[idx_rel])
    base = 18 + ((id_campana - 6) * 7) % 36
    return {
        "step": f"D{base}",
        "dir": f"D{base + 1}",
        "en": f"D{base + 2}",
        "p1": f"D{base + 3}",
        "p2": f"D{base + 4}",
        "p3": f"D{base + 5}",
        "p4": f"D{base + 6}"
    }

def calcola_parametri_campana(cfg):
    """Estrae i parametri human-friendly (rintocchi, angoli in gradi, periodo) dalla configurazione interna."""
    a_iniziale = cfg.get("aIniziale", 3.0 * PI / 180.0)
    a_bicchiere = cfg.get("aMinBicchiere", 165.0 * PI / 180.0)
    inc_a = max(1e-4, cfg.get("incrementoA", 10.0 * PI / 180.0))
    rintocchi_salita = max(1, int(round((a_bicchiere - a_iniziale) / inc_a)))

    a_distesa_deg = round(math.degrees(cfg.get("aMaxDistesa", 70.0 * PI / 180.0)), 1)
    a_bicchiere_deg = round(math.degrees(a_bicchiere), 1)

    omega0 = max(1e-4, cfg.get("omega0", 2.0 * PI / 1.5))
    rid = float(cfg.get("rapportoRiduzione", 4.0))
    fattore = 1.5 if rid > 3.0 else 2.0
    periodo_t = round((fattore * PI) / omega0, 2)

    k_forzato = max(1e-4, cfg.get("kSmorzamentoForzato", 0.1))
    semi_t = max(0.1, periodo_t / 2.0)
    rintocchi_calata = max(1, int(round(5.8 / (k_forzato * semi_t))))

    res = {
        "rintocchi_salita": rintocchi_salita,
        "a_distesa_deg": a_distesa_deg,
        "rintocchi_calata": rintocchi_calata,
        "a_bicchiere_deg": a_bicchiere_deg,
        "periodo_t": periodo_t,
        "riduzione": rid
    }
    if "nome" in cfg:
        res["nome"] = cfg["nome"]
    if "freq_hz" in cfg:
        res["freq_hz"] = int(cfg["freq_hz"])
    if "pins" in cfg:
        res["pins"] = cfg["pins"]
    if "motore" in cfg:
        res["motore"] = cfg["motore"]
    return res

def applica_parametri_campana(cfg, params):
    """Applica i parametri modificati dal pannello di controllo alla configurazione della campana."""
    a_iniziale = cfg.get("aIniziale", 3.0 * PI / 180.0)
    a_bicchiere = math.radians(params["a_bicchiere_deg"])
    cfg["aMinBicchiere"] = a_bicchiere
    cfg["aMaxDistesa"] = math.radians(params["a_distesa_deg"])

    r_salita = max(1, int(params["rintocchi_salita"]))
    cfg["incrementoA"] = (a_bicchiere - a_iniziale) / float(r_salita)

    periodo_t = max(0.2, float(params["periodo_t"]))
    rid = float(params["riduzione"])
    cfg["rapportoRiduzione"] = rid
    fattore = 1.5 if rid > 3.0 else 2.0
    cfg["omega0"] = fattore * PI / periodo_t

    r_calata = max(1, int(params["rintocchi_calata"]))
    semi_t = periodo_t / 2.0
    cfg["kSmorzamentoForzato"] = 5.8 / (float(r_calata) * semi_t)
    cfg["kSmorzamentoNaturale"] = 0.01 if rid > 3.0 else 0.015
    if "nome" in params:
        cfg["nome"] = params["nome"]
    if "freq_hz" in params:
        cfg["freq_hz"] = int(params["freq_hz"])
    if "pins" in params:
        cfg["pins"] = params["pins"]
    if "motore" in params:
        cfg["motore"] = params["motore"]

def crea_config_base_campana(id_campana=0):
    """Genera una configurazione fisica di default per una nuova campana."""
    def_freq = NOTE_FREQUENZE_DEFAULT[id_campana] if id_campana < len(NOTE_FREQUENZE_DEFAULT) else 659
    def_motore = "NEMA 23" if (0 < id_campana < 4) else "NEMA 17"
    return {
        "nome": f"Campana {id_campana + 1}",
        "motore": def_motore,
        "omega0": 1.5 * PI / 1.40,
        "aIniziale": 3.0 * PI / 180.0,
        "aMax": PI,
        "aMin": 0.5 * PI / 180.0,
        "aMaxDistesa": 70.0 * PI / 180.0,
        "aMinBicchiere": 165.0 * PI / 180.0,
        "angoloSpinta": 12.0 * PI / 180.0,
        "incrementoA": 20.0 * PI / 180.0,
        "kSmorzamentoNaturale": 0.01,
        "kSmorzamentoForzato": 0.400,
        "passiGiroMotore": 200.0,
        "rapportoRiduzione": 4.0,
        "intervalloMinStepUs": 500,
        "freq_hz": def_freq
    }

def carica_parametri_salvati():
    """Carica i parametri precedentemente salvati in parametri_campane.json, se presenti."""
    f_path = _risolvi_file_config("parametri_campane.json")
    if os.path.isfile(f_path):
        try:
            with open(f_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    while len(CAMPANE_CONFIG) < len(data):
                        CAMPANE_CONFIG.append(crea_config_base_campana(len(CAMPANE_CONFIG)))
                    while len(CAMPANE_CONFIG) > len(data):
                        CAMPANE_CONFIG.pop()
                    for i, p in enumerate(data):
                        if i < len(CAMPANE_CONFIG):
                            if "nome" not in p:
                                p["nome"] = f"Campana {i + 1}"
                            if "freq_hz" not in p:
                                p["freq_hz"] = NOTE_FREQUENZE_DEFAULT[i] if i < len(NOTE_FREQUENZE_DEFAULT) else 659
                            if "motore" not in p:
                                rid_p = float(p.get("riduzione", 4.0))
                                p["motore"] = "NEMA 17" if rid_p > 3.0 else "NEMA 23"
                            applica_parametri_campana(CAMPANE_CONFIG[i], p)
        except Exception as e:
            print(f"Avviso caricamento parametri: {e}")

def salva_file_parametri_json(tutti_params):
    """Salva la lista dei parametri nel file parametri_campane.json (in config/ e in dist se presente)."""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    dest_file = os.path.join(CONFIG_DIR, "parametri_campane.json")
    percorsi = [dest_file]
    dist_dir = os.path.join(BASE_DIR, "dist")
    if os.path.isdir(dist_dir):
        dist_cfg_dir = os.path.join(dist_dir, "config")
        os.makedirs(dist_cfg_dir, exist_ok=True)
        percorsi.append(os.path.join(dist_cfg_dir, "parametri_campane.json"))

    for p in set(percorsi):
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(tutti_params, f, indent=2)
        except Exception as e:
            print(f"Errore salvataggio {p}: {e}")
