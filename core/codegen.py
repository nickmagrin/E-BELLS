import os
import re
import math
from core.config import BASE_DIR, PI, NOTE_FREQUENZE_DEFAULT

def formatta_pin_standard(p):
    """Normalizza la notazione del pin (es. 'A0', 'D2', '2') in formato standard 'D2' o 'A0'."""
    p_str = str(p).strip().upper()
    if p_str.startswith("D"):
        return p_str
    if p_str.startswith("A"):
        return p_str
    if p_str.isdigit():
        return f"D{p_str}"
    return p_str

def formatta_pin_per_cpp(p_str):
    """Converte un identificatore di pin nel formato per codice sorgente C++ Arduino (es. 'D2' -> '2')."""
    s = str(p_str).strip().upper()
    if s.startswith("D") and s[1:].isdigit():
        return s[1:]
    return s

def trova_file_cablaggio():
    """Trova il percorso di CABLAGGIO.md verificando la cartella docs/ e la cartella base."""
    for cartella in [os.path.join(BASE_DIR, "docs"), BASE_DIR]:
        for nome in ["CABLAGGIO.md", "cablaggio.md", "Cablaggio.md"]:
            p = os.path.join(cartella, nome)
            if os.path.isfile(p):
                return p
    return os.path.join(BASE_DIR, "docs", "CABLAGGIO.md")

def aggiorna_file_campane_h(tutti_params):
    """Riscrive include/campane.h con i parametri aggiornati per consentire il flashing con PlatformIO."""
    c_path = os.path.join(BASE_DIR, "include", "campane.h")
    include_dir = os.path.dirname(c_path)
    if not os.path.isdir(include_dir):
        return

    blocchi = []
    for i, p in enumerate(tutti_params):
        freq = int(p.get("freq_hz", NOTE_FREQUENZE_DEFAULT[i] if i < len(NOTE_FREQUENZE_DEFAULT) else 659))
        rid = float(p["riduzione"])
        fattore_w = 1.5 if rid > 3.0 else 2.0
        periodo_t = float(p["periodo_t"])
        a_distesa = float(p["a_distesa_deg"])
        a_bicchiere = float(p["a_bicchiere_deg"])
        r_salita = max(1, int(p["rintocchi_salita"]))
        r_calata = max(1, int(p["rintocchi_calata"]))
        nome = p.get("nome", f"Campana {i + 1} — riduzione {int(rid)}:1")
        motore = p.get("motore", "NEMA 17" if rid > 3.0 else "NEMA 23")
        
        inc_rad = (math.radians(a_bicchiere) - (3.0 * PI / 180.0)) / float(r_salita)
        inc_deg = math.degrees(inc_rad)
        k_forzato = 5.8 / (float(r_calata) * (periodo_t / 2.0))
        k_naturale = 0.01 if rid > 3.0 else 0.015

        blocco = f"""    // [{i}] {nome} — Motore: {motore}, pendolo T={periodo_t:.2f} s
    {{
        200.0f,                      // passiGiroMotore ({motore})
        {rid:.1f}f,                        // rapportoRiduzione
        {fattore_w:.1f}f * PI / {periodo_t:.2f}f,           // omega0
        3.0f  * PI / 180.0f,         // aIniziale
        PI,                          // aMax
        0.5f  * PI / 180.0f,         // aMin
        {a_distesa:.1f}f * PI / 180.0f,         // aMaxDistesa
        {a_bicchiere:.1f}f * PI / 180.0f,        // aMinBicchiere
        12.0f * PI / 180.0f,         // angoloSpinta
        {inc_deg:.2f}f * PI / 180.0f,          // incrementoA (~{r_salita} rintocchi salita)
        {k_naturale:.3f}f,                      // kSmorzamentoNaturale
        {k_forzato:.3f}f,                      // kSmorzamentoForzato (~{r_calata} rintocchi calata)
        500UL,                       // intervalloMinStepUs
        30.0f * PI / 180.0f,         // aTocco
        {freq}                          // freqToccoHz
    }}"""
        blocchi.append(blocco)

    array_content = ",\n".join(blocchi)
    header = f"""#pragma once
#include <Arduino.h>

struct ConfigCampana {{
    float         passiGiroMotore;
    float         rapportoRiduzione;
    float         omega0;
    float         aIniziale;
    float         aMax;
    float         aMin;
    float         aMaxDistesa;
    float         aMinBicchiere;
    float         angoloSpinta;
    float         incrementoA;
    float         kSmorzamentoNaturale;
    float         kSmorzamentoForzato;
    unsigned long intervalloMinStepUs;
    float         aTocco;
    unsigned int  freqToccoHz;
}};

static const ConfigCampana campane_default[] = {{
{array_content}
}};
"""
    try:
        with open(c_path, "w", encoding="utf-8") as f:
            f.write(header)
    except Exception as e:
        print(f"Errore scrittura campane.h: {e}")

def aggiorna_file_cablaggio_md(nuova_campana_idx, params, pins):
    """Aggiorna il file CABLAGGIO.md (e dist/CABLAGGIO.md se presente) con i pin assegnati alla nuova campana."""
    c_path = trova_file_cablaggio()
    if not os.path.isfile(c_path):
        return

    try:
        with open(c_path, "r", encoding="utf-8") as f:
            contenuto = f.read()

        num_campana = nuova_campana_idx + 1
        rid = int(params.get("riduzione", 4.0))
        motore = params.get("motore") or ("NEMA 17" if rid > 3 else "NEMA 23")
        if "NEMA 17" in motore.upper():
            driver = "TB6600"
            coppia = "—"
        elif "NEMA 23" in motore.upper():
            driver = "DM556T"
            coppia = "3 Nm" if rid <= 2 else "1.9 Nm"
        else:
            driver = "DM556T (o dedicato)"
            coppia = "—"

        step = pins.get("step", "D18")
        dir_p = pins.get("dir", "D19")
        en = pins.get("en", "D20")
        p1 = pins.get("p1", "D21")
        p2 = pins.get("p2", "D22")
        p3 = pins.get("p3", "D23")
        p4 = pins.get("p4", "D24")

        # 1. Aggiorna tabella panoramica (Sezione 1) se la riga non è già presente
        riga_check = f"| {nuova_campana_idx} |"
        if riga_check not in contenuto:
            nuova_riga = f"| {nuova_campana_idx} | Campana {num_campana} | {motore} | {coppia} | {driver} | {rid}:1 | Aggiunta da GUI |"
            idx_sec1 = contenuto.find("## 1. Panoramica")
            if idx_sec1 != -1:
                pos_div = contenuto.find("\n---", idx_sec1)
                if pos_div != -1:
                    idx_nl = contenuto.rfind("\n|", idx_sec1, pos_div)
                    if idx_nl != -1:
                        fine_riga = contenuto.find("\n", idx_nl + 1)
                        contenuto = contenuto[:fine_riga] + "\n" + nuova_riga + contenuto[fine_riga:]

        # 2. Aggiorna sezione mappatura (Sezione 2)
        sezione_check = f"### 🔔 Campana {num_campana} "
        if sezione_check not in contenuto:
            blocco_campana = f"""### 🔔 Campana {num_campana} (Idx {nuova_campana_idx}) — {motore} + {driver}, riduzione {rid}:1

| Funzione | Pin Mega | Destinazione | Note |
|---|---|---|---|
| STEP | **{step}** | {driver} `PUL+` (`PUL-` a GND) | Segnale passo (`PIN_STEP[{nuova_campana_idx}]`) |
| DIR | **{dir_p}** | {driver} `DIR+` (`DIR-` a GND) | Segnale direzione (`PIN_DIR[{nuova_campana_idx}]`) |
| EN | **{en}** | {driver} `ENA+` (`ENA-` a GND) | Sgancio di emergenza (`PIN_EN[{nuova_campana_idx}]`) |
| Pulsante P1 (DISTESA) | **{p1}** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P2 (SALITA) | **{p2}** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P3 (CONCERTO) | **{p3}** | Pulsante verso GND | `INPUT_PULLUP` |
| Pulsante P4 (CALATA) | **{p4}** | Pulsante verso GND | `INPUT_PULLUP` |
| *LED P1..P4* | *Solo GUI* | Visualizzati a schermo | Nessun pin fisico |

---

"""
            pos_inserimento = -1
            idx_sec2 = contenuto.find("## 2. Mappatura")
            if idx_sec2 == -1:
                idx_sec2 = 0

            for marker in ["> [!NOTE]", "> [!WARNING]", "### 🎛️ Servizi Comuni"]:
                idx_m = contenuto.find(marker, idx_sec2)
                if idx_m != -1:
                    if pos_inserimento == -1 or idx_m < pos_inserimento:
                        pos_inserimento = idx_m

            if pos_inserimento != -1:
                contenuto = contenuto[:pos_inserimento] + blocco_campana + contenuto[pos_inserimento:]
            else:
                contenuto += "\n" + blocco_campana

        # Salva file principale
        with open(c_path, "w", encoding="utf-8") as f:
            f.write(contenuto)

        # Salva copia in dist/docs/ se presente
        dist_path = os.path.join(BASE_DIR, "dist", "docs", os.path.basename(c_path))
        if os.path.isfile(dist_path):
            with open(dist_path, "w", encoding="utf-8") as f:
                f.write(contenuto)

    except Exception as e:
        print(f"Errore aggiornamento file cablaggio: {e}")

def rimuovi_campane_da_cablaggio_md(indici_rimossi):
    """Rimuove dal file CABLAGGIO.md le sezioni relative alle campane eliminate."""
    c_path = trova_file_cablaggio()
    if not os.path.isfile(c_path):
        return

    try:
        with open(c_path, "r", encoding="utf-8") as f:
            contenuto = f.read()

        for idx in indici_rimossi:
            num = idx + 1
            righe = contenuto.splitlines()
            nuove_righe = []
            for r in righe:
                if (f"| {idx} |" in r and f"Campana {num}" in r) or (f"| {idx} |" in r and "Aggiunta da GUI" in r):
                    continue
                nuove_righe.append(r)
            contenuto = "\n".join(nuove_righe)

            pattern_start = f"### 🔔 Campana {num}"
            pos_start = contenuto.find(pattern_start)
            if pos_start != -1:
                pos_sep = contenuto.find("\n---", pos_start)
                if pos_sep != -1:
                    pos_fine = pos_sep + 4
                    while pos_fine < len(contenuto) and contenuto[pos_fine] in ['\r', '\n']:
                        pos_fine += 1
                    contenuto = contenuto[:pos_start] + contenuto[pos_fine:]
                else:
                    pos_next = contenuto.find("\n### ", pos_start + 1)
                    if pos_next != -1:
                        contenuto = contenuto[:pos_start] + contenuto[pos_next + 1:]
                    else:
                        contenuto = contenuto[:pos_start]

        with open(c_path, "w", encoding="utf-8") as f:
            f.write(contenuto)

        dist_path = os.path.join(BASE_DIR, "dist", "docs", os.path.basename(c_path))
        if os.path.isfile(dist_path):
            with open(dist_path, "w", encoding="utf-8") as f:
                f.write(contenuto)

    except Exception as e:
        print(f"Errore rimozione da cablaggio: {e}")

def aggiorna_nome_campana_in_cablaggio_md(id_campana, vecchio_nome, nuovo_nome):
    """Aggiorna il nome della campana in CABLAGGIO.md."""
    c_path = trova_file_cablaggio()
    if not os.path.isfile(c_path):
        return

    percorsi = [c_path]
    dist_path = os.path.join(BASE_DIR, "dist", "docs", os.path.basename(c_path))
    if os.path.isfile(dist_path) and os.path.abspath(dist_path) != os.path.abspath(c_path):
        percorsi.append(dist_path)

    for p in percorsi:
        try:
            with open(p, "r", encoding="utf-8") as f:
                contenuto = f.read()

            righe = contenuto.splitlines()
            nuove_righe = []
            for r in righe:
                parti = [col.strip() for col in r.split("|")]
                if len(parti) >= 4 and parti[1] == str(id_campana):
                    colonne = r.split("|")
                    if len(colonne) >= 4:
                        colonne[2] = f" {nuovo_nome} "
                        r = "|".join(colonne)
                nuove_righe.append(r)
            contenuto = "\n".join(nuove_righe)

            pattern_sec2 = rf"(### 🔔\s*)([^\n]+?)(\s*\(Idx\s*{id_campana}\))"
            contenuto = re.sub(pattern_sec2, rf"\g<1>{nuovo_nome}\g<3>", contenuto)

            with open(p, "w", encoding="utf-8") as f:
                f.write(contenuto)
        except Exception as e:
            print(f"Errore aggiornamento nome campana in cablaggio {p}: {e}")

def genera_sezione_materiali_md(tutti_params):
    """Genera la distinta base dei materiali in base alle campane configurate."""
    tot_campane = len(tutti_params)
    motori_nema17 = []
    motori_nema23 = []
    motori_altri = {}
    tot_w = 0.0

    for i, p in enumerate(tutti_params):
        nome = p.get('nome', f'Campana {i + 1}')
        mot = str(p.get('motore', '')).strip()
        rid = float(p.get('riduzione', 4.0))
        if not mot:
            mot = 'NEMA 17' if rid > 3.0 else 'NEMA 23'

        mot_up = mot.upper()
        if 'NEMA 17' in mot_up:
            motori_nema17.append((nome, rid))
            tot_w += 20.0
        elif 'NEMA 23' in mot_up:
            motori_nema23.append((nome, rid))
            tot_w += 45.0 if rid <= 2.0 else 30.0
        else:
            if mot not in motori_altri:
                motori_altri[mot] = []
            motori_altri[mot].append((nome, rid))
            tot_w += 40.0

    tot_nema17 = len(motori_nema17)
    tot_nema23 = len(motori_nema23)
    tot_altri = sum(len(v) for v in motori_altri.values())

    tot_tb6600 = tot_nema17
    tot_dm556t = tot_nema23 + tot_altri
    tot_pulsanti = tot_campane * 4
    tot_a = tot_w / 24.0
    supera_singolo = tot_w > 240.0

    righe_tabella = []
    righe_tabella.append('| **Controllo** | **Arduino Mega 2560 R3** (ATmega2560 @ 16 MHz) | **1** | Microcontrollore centrale (54 pin digitali, 16 analogici) |')
    righe_tabella.append('| **Interfaccia PC** | **Cavo USB 2.0 Tipo A – Tipo B** | **1** | Telemetria seriale a 115200 baud e caricamento firmware |')

    if tot_nema17 > 0:
        dettaglio = ', '.join([f'{n} (rid. {int(r)}:1)' for n, r in motori_nema17])
        righe_tabella.append(f'| **Motori Stepper** | **Motore Passo-Passo NEMA 17** (1.8°, 200 passi/giro) | **{tot_nema17}** | Campane: {dettaglio} |')

    if tot_nema23 > 0:
        dettaglio = ', '.join([f'{n} (rid. {int(r)}:1)' for n, r in motori_nema23])
        righe_tabella.append(f'| **Motori Stepper** | **Motore Passo-Passo NEMA 23** (coppia 1.9 – 3.0 Nm) | **{tot_nema23}** | Campane: {dettaglio} |')

    for mot_nome, lista in motori_altri.items():
        dettaglio = ', '.join([f'{n} (rid. {int(r)}:1)' for n, r in lista])
        righe_tabella.append(f'| **Motori Stepper** | **Motore {mot_nome}** | **{len(lista)}** | Campane: {dettaglio} |')

    if tot_tb6600 > 0:
        righe_tabella.append(f'| **Driver Motori** | **Driver TB6600** (fino a 4.0A peak, optoisolato) | **{tot_tb6600}** | 1 driver dedicato per ogni motore NEMA 17 |')

    if tot_dm556t > 0:
        righe_tabella.append(f'| **Driver Motori** | **Driver Digitale DM556T** (DSP fino a 5.6A peak) | **{tot_dm556t}** | 1 driver dedicato per ogni motore NEMA 23 |')

    righe_tabella.append(f'| **Input Comandi** | **Pulsanti da pannello NA (Normalmente Aperti)** | **{tot_pulsanti}** | 4 pulsanti per ciascuna delle {tot_campane} campane (P1..P4) |')
    righe_tabella.append('| **Sicurezza** | **Pulsante di arresto a fungo di emergenza** | **1** | Sgancio immediato di emergenza |')
    righe_tabella.append('| **Segnalatore LED** | **LED rosso 5 mm con resistenza 220–330 Ω** | **1** | Indicatore hardware di Sgancio Emergenza (pin A5) |')

    if not supera_singolo:
        righe_tabella.append(f'| **Alimentazione** | **Alimentatore Switching 24V DC 10A (240W)** | **1** | Assorbimento totale a pieno regime: ~{tot_w:.0f} W (~{tot_a:.2f} A @ 24V) |')
    else:
        righe_tabella.append(f'| **Alimentazione** | **Alimentatori Switching 24V DC 10A (240W ciascuno)** | **2** | Assorbimento ~{tot_w:.0f} W (~{tot_a:.2f} A @ 24V), rami 24V separati, masse a stella |')

    righe_tabella.append('| **Cavi Potenza 24V** | **Cavo flessibile unipolare sez. 2.5 mm²** | ~3–5 m | Collegamento alimentatore – morsettiere di distribuzione |')
    righe_tabella.append(f'| **Cavi Fasi Motori** | **Cavo 4 poli sez. 0.75 – 1.0 mm²** | **{tot_campane} tratte** | Collegamento uscite driver (A+, A-, B+, B-) verso i motori |')
    righe_tabella.append(f'| **Cavi Segnali Logici**| **Cavetti flessibili sez. 0.22 – 0.35 mm² (AWG 22–24)** | **{tot_campane * 3} linee** | Segnali STEP, DIR, EN da Arduino Mega ai driver |')
    righe_tabella.append(f'| **Cavi Pulsanti** | **Cavetti flessibili sez. 0.22 mm² (AWG 24)** | **{tot_pulsanti} linee** | Collegamento tra pulsanti e pin digitali Arduino / GND |')
    righe_tabella.append('| **Morsettiere** | **Barre di distribuzione / Morsettiere bipolari** | **2 (o 4)** | Distribuzione stella +24V e barra comune GND unificata |')
    righe_tabella.append(f'| **Trasmissione** | **Pulegge dentate e cinghie sincrone (HTD o GT2)** | **{tot_campane} coppie** | Pulegge e cinghie per rapporti di riduzione asse |')
    righe_tabella.append(f'| **Supporti Meccanici**| **Cuscinetti a sfere flangiati (KP/KFL o radiali)** | **{tot_campane * 2}** | Supporti per perno di oscillazione di ciascuna campana |')

    tabella_md = "\n".join(righe_tabella)
    return f"""## 📦 Materiali Necessari per il Progetto (Distinta Base Hardware)

> [!NOTE]
> **Distinta base calcolata e aggiornata dinamicamente**: Questo elenco dei materiali si aggiorna automaticamente ad ogni aggiunta, rimozione o modifica delle campane (attualmente **{tot_campane} campane / {tot_campane} motori** configurati).

| Categoria | Componente / Materiale | Quantità | Note e Specifiche Tecniche |
|---|---|:---:|---|
{tabella_md}

### 💡 Sintesi di dimensionamento per {tot_campane} campane:
* **Motori ({tot_campane} totali)**: {tot_nema17}× NEMA 17 e {tot_nema23 + tot_altri}× NEMA 23.
* **Driver ({tot_campane} totali)**: {tot_tb6600}× TB6600 e {tot_dm556t}× DM556T alimentati a 24V DC.
* **Pulsanti ({tot_pulsanti} totali)**: 4 pulsanti fisici per ciascuna campana (P1..P4) + 1 fungo di emergenza.
* **Alimentazione**: {'1 alimentatore switching da 24V 10A (240W)' if not supera_singolo else '2 alimentatori switching da 24V 10A (240W ciascuno con GND a stella)'} per una potenza stimata a pieno regime di **~{tot_w:.0f} W** (~{tot_a:.2f} A @ 24V).

---

"""

def aggiorna_sezione_materiali_cablaggio_md(tutti_params):
    """Aggiorna la distinta base dei materiali in CABLAGGIO.md."""
    c_path = trova_file_cablaggio()
    if not os.path.isfile(c_path):
        return

    blocco_materiali = genera_sezione_materiali_md(tutti_params)

    percorsi = [c_path]
    dist_path = os.path.join(BASE_DIR, "dist", "docs", os.path.basename(c_path))
    if os.path.isfile(dist_path) and os.path.abspath(dist_path) != os.path.abspath(c_path):
        percorsi.append(dist_path)

    for p in percorsi:
        try:
            with open(p, "r", encoding="utf-8") as f:
                contenuto = f.read()

            tag_inizio = "## 📦 Materiali Necessari per il Progetto"
            tag_fine = "## 1. Panoramica delle Campane"

            pos_inizio = contenuto.find(tag_inizio)
            pos_fine = contenuto.find(tag_fine)

            if pos_inizio != -1 and pos_fine != -1:
                contenuto = contenuto[:pos_inizio] + blocco_materiali + contenuto[pos_fine:]
            elif pos_fine != -1:
                contenuto = contenuto[:pos_fine] + blocco_materiali + contenuto[pos_fine:]
            else:
                contenuto += "\n\n" + blocco_materiali

            with open(p, "w", encoding="utf-8") as f:
                f.write(contenuto)
        except Exception as e:
            print(f"Errore aggiornamento materiali in {p}: {e}")

def genera_blocco_potenza_md(tutti_params):
    """Genera la sezione del bilancio di potenza e schemi cablaggio alimentatori."""
    tb6600 = []
    dm556t_3nm = []
    dm556t_1_9nm = []
    dm556t_altri = []

    for i, p in enumerate(tutti_params):
        num = i + 1
        rid = float(p.get("riduzione", 4.0))
        mot = str(p.get("motore", "")).upper()
        if i in [1, 2]:
            dm556t_3nm.append(num)
        elif i == 3:
            dm556t_1_9nm.append(num)
        elif "NEMA 17" in mot or (not mot and rid > 3.0):
            tb6600.append(num)
        else:
            dm556t_altri.append(num)

    righe_tabella = []
    tot_w = 0.0
    tot_campane = len(tutti_params)

    if tb6600:
        w = len(tb6600) * 20.0
        a = w / 24.0
        tot_w += w
        camp_str = ", ".join(map(str, tb6600))
        righe_tabella.append(f"| **TB6600 / NEMA 17** (Camp. {camp_str}) | 1.5 A RMS | ~18 – 20 W | {len(tb6600)} | **~{w:.0f} W** | {a:.2f} A |")

    if dm556t_3nm:
        w = len(dm556t_3nm) * 45.0
        a = w / 24.0
        tot_w += w
        camp_str = ", ".join(map(str, dm556t_3nm))
        righe_tabella.append(f"| **DM556T / NEMA 23 3Nm** (Camp. {camp_str}) | 2.7 A RMS | ~40 – 45 W | {len(dm556t_3nm)} | **~{w:.0f} W** | {a:.2f} A |")

    if dm556t_1_9nm:
        w = len(dm556t_1_9nm) * 30.0
        a = w / 24.0
        tot_w += w
        camp_str = ", ".join(map(str, dm556t_1_9nm))
        righe_tabella.append(f"| **DM556T / NEMA 23 1.9Nm** (Camp. {camp_str}) | 2.1 A RMS | ~30 W | {len(dm556t_1_9nm)} | **~{w:.0f} W** | {a:.2f} A |")

    if dm556t_altri:
        w = len(dm556t_altri) * 40.0
        a = w / 24.0
        tot_w += w
        camp_str = ", ".join(map(str, dm556t_altri))
        righe_tabella.append(f"| **DM556T / NEMA 23** (Camp. {camp_str}) | 2.5 A RMS | ~40 W | {len(dm556t_altri)} | **~{w:.0f} W** | {a:.2f} A |")

    tot_a = tot_w / 24.0
    righe_tabella.append(f"| **TOTALE ({tot_campane} campane attive)** | — | — | **{tot_campane}** | **~{tot_w:.0f} W** | **~{tot_a:.2f} A** |")

    testo_tabella = "\n".join(righe_tabella)
    supera_singolo = tot_w > 240.0

    if not supera_singolo:
        margine = max(0.0, ((240.0 - tot_w) / 240.0) * 100.0)
        carico = 100.0 - margine
        blocco = f"""#### Bilancio di Potenza a Pieno Regime:
| Driver / Motore | Corrente Fase (DIP) | Potenza Asse (Elettrica + Meccanica) | Quantità | Potenza Totale | Corrente a 24V |
|---|---|---|---|---|---|
{testo_tabella}

* **Potenza disponibile (1 alimentatore 24V 10A)**: 24V × 10A = **240 W**
* **Potenza massima assorbita**: **~{tot_w:.0f} W**
* **Margine di sicurezza**: **{margine:.0f}%** (l'alimentatore lavora al {carico:.0f}% del suo carico nominale, garantendo bassa temperatura d'esercizio e assenza di trip termici).

---

### 🔌 Schema di Cablaggio con Alimentatore Unico 24V 10A

> [!CAUTION]
> **MAI collegare i driver a catena (Daisy-Chain)**: non portare i fili di alimentazione da un driver al successivo. Le commutazioni PWM ad alta frequenza genererebbero cadute di tensione e disturbi elettromagnetici.
> 
> Utilizzare sempre un **cablaggio a stella** mediante una morsettiera di distribuzione bipolare (+24V e GND).

```
                      ┌──────────────────────────────────────────────┐
                      │    ALIMENTATORE SWITCHING 24V 10A (240W)    │
                      │         [ +V (24V) ]       [ -V (GND) ]      │
                      └──────────────┬───────────────────┬───────────┘
                                     │ Cavo 2.5 mm²      │ Cavo 2.5 mm²
                                     ▼                   ▼
                      ┌──────────────────────────┐┌──────────────────────────┐
                      │ BARRA DISTRIBUZIONE +24V ││ BARRA DISTRIBUZIONE GND  │
                      └──────┬───┬───┬───┬───┬───┘└──────┬───┬───┬───┬───┬───┘
                             │   │   │   │   │   │       │   │   │   │   │   │   Fili 0.75-1.0 mm²
      ┌──────────────────────┘   │   │   │   │   └─┐     │   │   │   │   │   └──┐
      │  ┌───────────────────────┘   │   │   └─┐   │     │   │   │   │   └──┐   │
      │  │  ┌────────────────────────┘   └──┐  │   │     │   │   │   └──┐   │   │   │
      │  │  │                               │  │   │     │   │   └──┐   │   │   │   │
      ▼  ▼  ▼                               ▼  ▼   ▼     ▼   ▼   ▼  ▼   ▼   ▼   ▼   ▼
    ┌──────────┐                          ┌──────────┐   │   │   │  │   │   │   │   │
    │  TB6600  │                          │  DM556T  │   │   │   │  │   │   │   │   │
    │ VCC  GND │                          │  +V  GND │   │   │   │  │   │   │   │   │
    └──┬────┬──┘                          └──┬────┬──┘   │   │   │  │   │   │   │   │
       │    └────────────────────────────────┼────┼──────┘   │   │  │   │   │   │   │
       │                                     │    └──────────┘   │  │   │   │   │   │
       │                                     └───────────────────┼──┘   │   │   │   │
       └─────────────────────────────────────────────────────────┼──────┘   │   │   │
                                                                 │          │   │   │
                                        ┌────────────────────────┴──────────┴───┴─────┐
                                        │ COLLEGAMENTO GND COMUNE VERSO ARDUINO MEGA  │
                                        │       (Pin GND su Arduino Mega 2560)        │
                                        └─────────────────────────────────────────────┘
```

#### Regole fondamentali per il cablaggio a 24V:
1. **GND comune obbligatorio con Arduino**: Il polo negativo (GND / `-V`) dell'alimentatore a 24V deve essere collegato a uno dei pin **GND di Arduino Mega**. Questo è indispensabile per chiudere il circuito di riferimento dei segnali logici `STEP`, `DIR` ed `EN`.
2. **Sezione dei conduttori**:
   * Dorsale principale (dall'alimentatore alla morsettiera di distribuzione): cavo unipolare da **2.5 mm²** (adatto a correnti fino a 15–20A).
   * Derivazioni individuali (dalla morsettiera a ogni singolo driver): cavi da **0.75 - 1.0 mm²**.
3. **Alimentatore stabilizzato DC**: Usare esclusivamente alimentatori in corrente continua stabilizzata (**DC**), mai trasformatori in alternata pura (AC).
4. **DIP Switch "Half Current" attivato**:
   * Driver DM556T: impostare `SW4 = OFF` (Half Current). Quando la campana è ferma (in `RIPOSO` o a `BICCHIERE`), la corrente di fase si dimezza automaticamente, riducendo l'assorbimento dell'intero asse a soli 3–5 Watt.
5. **Arduino Mega indipendente**: Il Mega viene alimentato separatamente via USB dal PC o tramite jack DC esterno (7–9V), mai dall'uscita di potenza a 24V.
6. **MAI scollegare i motori sotto tensione**: Spegnere sempre l'alimentatore a 24V prima di scollegare o collegare i cavi a 4 poli dei motori passo-passo (scollegare una fase sotto carico distruggerebbe i MOSFET del driver).

---

"""
    else:
        metà = max(1, tot_campane // 2)
        blocco = f"""#### Bilancio di Potenza a Pieno Regime:
| Driver / Motore | Corrente Fase (DIP) | Potenza Asse (Elettrica + Meccanica) | Quantità | Potenza Totale | Corrente a 24V |
|---|---|---|---|---|---|
{testo_tabella}

* **Potenza totale richiesta**: **~{tot_w:.0f} W** ({tot_a:.2f} A @ 24V)
* **Capacità singolo alimentatore (24V 10A = 240W)**: **SUPERATA** (eccedenza di circa {tot_w - 240.0:.0f} W).
* **Configurazione necessaria**: **2 Alimentatori Switching da 24V 10A (240W ciascuno)**.

> [!WARNING]
> **ATTENZIONE: RICHIESTI 2 ALIMENTATORI 24V 10A**
> La potenza complessiva assorbita dalle {tot_campane} campane a pieno regime è di **~{tot_w:.0f} W** ({tot_a:.1f} A a 24V) e supera la capacità nominale di un singolo alimentatore da 240 W (24V 10A).
> È indispensabile collegare **DUE ALIMENTATORI da 24V 10A** suddividendo i driver in due rami separati (+24V_1 e +24V_2), mantenendo il **GND comune a stella verso Arduino Mega**.

---

### 🔌 Schema di Cablaggio con 2 Alimentatori 24V 10A (GND Comune a Stella)

```
    ┌──────────────────────────────┐          ┌──────────────────────────────┐
    │  ALIMENTATORE 1: 24V 10A     │          │  ALIMENTATORE 2: 24V 10A     │
    │   [ +V (24V_1) ] [ -V (GND) ]│          │   [ +V (24V_2) ] [ -V (GND) ]│
    └────────┬──────────────┬──────┘          └────────┬──────────────┬──────┘
             │ Cavo 2.5 mm² │ Cavo 2.5 mm²             │ Cavo 2.5 mm² │ Cavo 2.5 mm²
             ▼              │                          ▼              │
    ┌──────────────────┐    │                 ┌──────────────────┐    │
    │ BARRA +24V_ALIM1 │    │                 │ BARRA +24V_ALIM2 │    │
    │ (Gruppo Driver A)│    │                 │ (Gruppo Driver B)│    │
    └────────┬─────────┘    │                 └────────┬─────────┘    │
             │              │                          │              │
      Ai driver Gruppo A    │                   Ai driver Gruppo B    │
      (Campane 1..{metà})        │                   (Campane {metà+1}..{tot_campane})       │
                            ▼                                         ▼
                   ┌─────────────────────────────────────────────────────────┐
                   │           BARRA COMUNE DI DISTRIBUZIONE GND             │
                   │              (STELLA DI MASSA UNIFICATA)                │
                   └──────────────────────────┬──────────────────────────────┘
                                              │ Cavo 2.5 mm² verso GND Arduino
                                              ▼
                                ┌─────────────────────────────┐
                                │ PIN GND SU ARDUINO MEGA 2560│
                                └─────────────────────────────┘
```

#### Regole fondamentali per il cablaggio con 2 Alimentatori:
1. **GND UNIFICATO A STELLA (Obbligatorio)**: I morsetti negativi (`-V` / GND) di **entrambi** gli alimentatori devono confluire sulla stessa barra di terra comune collegata al pin **GND di Arduino Mega**.
2. **LINEE POSITIVE +24V SEPARATE (CRITICO)**: I poli positivi `+V` dei due alimentatori **NON DEVONO MAI ESSERE COLLEGATI IN PARALLELO TRA LORO**.
3. **Sezione dei conduttori**: Dorsali da **2.5 mm²**, derivazioni individuali ai driver da **0.75 - 1.0 mm²**.
4. **DIP Switch "Half Current" attivo**: impostare `SW4 = OFF` sui driver DM556T.
5. **Alimentazione Arduino Mega**: Mantenere Arduino alimentato via USB o jack DC (7–9V), mai dalle linee a 24V.

---

"""
    return blocco, supera_singolo, tot_w, tot_a

def aggiorna_analisi_potenza_cablaggio(tutti_params):
    """Aggiorna bilancio di potenza, schema cablaggio e distinta materiali in CABLAGGIO.md."""
    try:
        aggiorna_sezione_materiali_cablaggio_md(tutti_params)
    except Exception as e_mat:
        print(f"Errore aggiornamento distinta materiali: {e_mat}")

    c_path = trova_file_cablaggio()
    if not os.path.isfile(c_path):
        return False, 0.0, 0.0

    blocco_nuovo, supera_singolo, tot_w, tot_a = genera_blocco_potenza_md(tutti_params)

    try:
        with open(c_path, "r", encoding="utf-8") as f:
            contenuto = f.read()

        tag_inizio = "#### Bilancio di Potenza a Pieno Regime:"
        tag_fine = "## 6. Configurazione DIP Switch"

        pos_inizio = contenuto.find(tag_inizio)
        pos_fine = contenuto.find(tag_fine)

        if pos_inizio != -1 and pos_fine != -1:
            contenuto = contenuto[:pos_inizio] + blocco_nuovo + contenuto[pos_fine:]
            with open(c_path, "w", encoding="utf-8") as f:
                f.write(contenuto)

            dist_path = os.path.join(BASE_DIR, "dist", "docs", os.path.basename(c_path))
            if os.path.isfile(dist_path):
                with open(dist_path, "w", encoding="utf-8") as f:
                    f.write(contenuto)

        return supera_singolo, tot_w, tot_a
    except Exception as e:
        print(f"Errore aggiornamento potenza in cablaggio: {e}")
        return False, 0.0, 0.0

def aggiorna_pin_in_main_cpp(lista_pins_campane):
    """Aggiorna le definizioni PIN_STEP, PIN_DIR, PIN_EN, gruppi, N_GRUPPI_ATTIVI e campanaPerGruppo in src/main.cpp."""
    main_cpp = os.path.join(BASE_DIR, "src", "main.cpp")
    if not os.path.isfile(main_cpp):
        return
    try:
        with open(main_cpp, "r", encoding="utf-8") as f:
            code = f.read()

        n_campane = len(lista_pins_campane)
        steps = ", ".join([formatta_pin_per_cpp(p.get("step", "2")) for p in lista_pins_campane])
        dirs  = ", ".join([formatta_pin_per_cpp(p.get("dir", "5")) for p in lista_pins_campane])
        ens   = ", ".join([formatta_pin_per_cpp(p.get("en", "8")) for p in lista_pins_campane])

        gruppi_lines = []
        for i, p in enumerate(lista_pins_campane):
            p1 = formatta_pin_per_cpp(p.get("p1", "A0"))
            p2 = formatta_pin_per_cpp(p.get("p2", "A1"))
            p3 = formatta_pin_per_cpp(p.get("p3", "A2"))
            p4 = formatta_pin_per_cpp(p.get("p4", "A3"))
            gruppi_lines.append(f"        {{ {{{p1}, {p2}, {p3}, {p4}}} }}")
        gruppi_str = ",\n".join(gruppi_lines)

        campane_per_gruppo_str = ", ".join(str(i) for i in range(n_campane))

        code = re.sub(
            r"#define\s+N_GRUPPI_ATTIVI\s+\d+",
            f"#define N_GRUPPI_ATTIVI {n_campane}",
            code
        )
        code = re.sub(
            r"static (?:const )?uint8_t PIN_STEP\[\]\s*=\s*\{[^}]*\};",
            f"static uint8_t PIN_STEP[] = {{ {steps} }};",
            code
        )
        code = re.sub(
            r"static (?:const )?uint8_t PIN_DIR\[\]\s*=\s*\{[^}]*\};",
            f"static uint8_t PIN_DIR[]  = {{ {dirs} }};",
            code
        )
        code = re.sub(
            r"static (?:const )?uint8_t PIN_EN\[\]\s*=\s*\{[^}]*\};",
            f"static uint8_t PIN_EN[]   = {{ {ens} }};",
            code
        )
        code = re.sub(
            r"static GruppoPulsanti gruppi\[\]\s*=\s*\{[\s\S]*?\};",
            f"static GruppoPulsanti gruppi[] = {{\n{gruppi_str}\n    }};",
            code
        )
        code = re.sub(
            r"static uint8_t campanaPerGruppo\[\]\s*=\s*\{[^}]*\};",
            f"static uint8_t campanaPerGruppo[] = {{ {campane_per_gruppo_str} }};",
            code
        )

        with open(main_cpp, "w", encoding="utf-8") as f:
            f.write(code)
    except Exception as e:
        print(f"Avviso aggiornamento main.cpp: {e}")

def aggiorna_tutti_pin_in_cablaggio_md(lista_pins_campane):
    """Aggiorna le tabelle pin di ciascuna campana nel file CABLAGGIO.md."""
    c_path = trova_file_cablaggio()
    if not os.path.isfile(c_path):
        return
    try:
        with open(c_path, "r", encoding="utf-8") as f:
            contenuto = f.read()

        for idx, pins in enumerate(lista_pins_campane):
            num = idx + 1
            pattern_sec = rf"(### 🔔 Campana {num} [^\n]*\n)([\s\S]*?)(?=---|\Z)"
            match = re.search(pattern_sec, contenuto)
            if match:
                blocco = match.group(2)
                blocco = re.sub(r"(\|\s*STEP\s*\|\s*\*\*)[^*]+(\*\*)", rf"\g<1>{pins.get('step', '-')}\g<2>", blocco)
                blocco = re.sub(r"(\|\s*DIR\s*\|\s*\*\*)[^*]+(\*\*)", rf"\g<1>{pins.get('dir', '-')}\g<2>", blocco)
                blocco = re.sub(r"(\|\s*EN\s*\|\s*\*\*)[^*]+(\*\*)", rf"\g<1>{pins.get('en', '-')}\g<2>", blocco)
                blocco = re.sub(r"(\|\s*Pulsante P1 \(DISTESA\)\s*\|\s*\*\*)[^*]+(\*\*)", rf"\g<1>{pins.get('p1', '-')}\g<2>", blocco)
                blocco = re.sub(r"(\|\s*Pulsante P2 \(SALITA\)\s*\|\s*\*\*)[^*]+(\*\*)", rf"\g<1>{pins.get('p2', '-')}\g<2>", blocco)
                blocco = re.sub(r"(\|\s*Pulsante P3 \(CONCERTO\)\s*\|\s*\*\*)[^*]+(\*\*)", rf"\g<1>{pins.get('p3', '-')}\g<2>", blocco)
                blocco = re.sub(r"(\|\s*Pulsante P4 \(CALATA\)\s*\|\s*\*\*)[^*]+(\*\*)", rf"\g<1>{pins.get('p4', '-')}\g<2>", blocco)
                contenuto = contenuto[:match.start(2)] + blocco + contenuto[match.end(2):]

        with open(c_path, "w", encoding="utf-8") as f:
            f.write(contenuto)

        dist_path = os.path.join(BASE_DIR, "dist", "docs", os.path.basename(c_path))
        if os.path.isfile(dist_path):
            with open(dist_path, "w", encoding="utf-8") as f:
                f.write(contenuto)
    except Exception as e:
        print(f"Avviso aggiornamento cablaggio.md: {e}")
