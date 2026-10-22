import re
from PyQt6.QtGui import QTextDocument
from core import config

def estrai_graffe_latex(s, start_pos):
    """Estrae il contenuto della prima coppia di parentesi graffe bilanciate {...} a partire da start_pos."""
    while start_pos < len(s) and s[start_pos].isspace():
        start_pos += 1
    if start_pos >= len(s):
        return None, start_pos
    if s[start_pos] != '{':
        if s[start_pos] == '\\':
            m = re.match(r'^\\[a-zA-Z]+', s[start_pos:])
            if m:
                return m.group(0), start_pos + len(m.group(0))
        return s[start_pos], start_pos + 1
    contatore = 0
    for i in range(start_pos, len(s)):
        if s[i] == '{':
            contatore += 1
        elif s[i] == '}':
            contatore -= 1
            if contatore == 0:
                return s[start_pos + 1:i], i + 1
    return s[start_pos + 1:], len(s)

def converti_contenuto_latex(expr, is_block=False):
    """Converte una stringa di codice matematico LaTeX in codice HTML/Unicode per visualizzatore."""
    if not expr:
        return ""

    expr = expr.strip()
    expr = expr.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')

    expr = re.sub(r'\\left\s*([(\[{\|\.])', lambda m: "" if m.group(1) == "." else m.group(1), expr)
    expr = re.sub(r'\\right\s*([)\]\}\|\.])', lambda m: "" if m.group(1) == "." else m.group(1), expr)

    for cmd in [r"\mathbf", r"\textbf"]:
        while cmd in expr:
            idx = expr.find(cmd)
            txt, end_idx = estrai_graffe_latex(expr, idx + len(cmd))
            if txt is None:
                break
            sub_conv = converti_contenuto_latex(txt, is_block=is_block)
            expr = expr[:idx] + f"<b>{sub_conv}</b>" + expr[end_idx:]

    for cmd in [r"\mathit", r"\textit"]:
        while cmd in expr:
            idx = expr.find(cmd)
            txt, end_idx = estrai_graffe_latex(expr, idx + len(cmd))
            if txt is None:
                break
            sub_conv = converti_contenuto_latex(txt, is_block=is_block)
            expr = expr[:idx] + f"<i>{sub_conv}</i>" + expr[end_idx:]

    text_blocks = []
    def salva_text(txt):
        idx_t = len(text_blocks)
        txt_safe = txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace(" ", "&nbsp;")
        text_blocks.append(f'<font face="Segoe UI, system-ui, sans-serif">{txt_safe}</font>')
        return f"XXTXTBLOCK{idx_t}XX"

    for cmd in [r"\text", r"\mathrm", r"\operatorname"]:
        while cmd in expr:
            idx = expr.find(cmd)
            txt, end_idx = estrai_graffe_latex(expr, idx + len(cmd))
            if txt is None:
                break
            placeholder = salva_text(txt)
            expr = expr[:idx] + placeholder + expr[end_idx:]

    while r"\frac" in expr:
        idx = expr.find(r"\frac")
        num, end_num = estrai_graffe_latex(expr, idx + 5)
        if num is None:
            break
        den, end_den = estrai_graffe_latex(expr, end_num)
        if den is None:
            break
        num_c = converti_contenuto_latex(num, is_block=is_block)
        den_c = converti_contenuto_latex(den, is_block=is_block)
        frac_html = f"<sup>{num_c}</sup>&frasl;<sub>{den_c}</sub>"
        expr = expr[:idx] + frac_html + expr[end_den:]

    while r"\sqrt" in expr:
        idx = expr.find(r"\sqrt")
        rad, end_rad = estrai_graffe_latex(expr, idx + 5)
        if rad is None:
            break
        rad_c = converti_contenuto_latex(rad, is_block=is_block)
        expr = expr[:idx] + f"&radic;({rad_c})" + expr[end_rad:]

    simboli = {
        r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ",
        r"\epsilon": "ε", r"\varepsilon": "ε", r"\zeta": "ζ", r"\eta": "η",
        r"\theta": "θ", r"\vartheta": "ϑ", r"\iota": "ι", r"\kappa": "κ",
        r"\lambda": "λ", r"\mu": "µ", r"\nu": "ν", r"\xi": "ξ",
        r"\pi": "π", r"\varpi": "ϖ", r"\rho": "ρ", r"\varrho": "ϱ",
        r"\sigma": "σ", r"\varsigma": "ς", r"\tau": "τ", r"\upsilon": "υ",
        r"\phi": "φ", r"\varphi": "ϕ", r"\chi": "χ", r"\psi": "ψ",
        r"\omega": "ω",
        r"\Gamma": "Γ", r"\Delta": "Δ", r"\Theta": "Θ", r"\Lambda": "Λ",
        r"\Xi": "Ξ", r"\Pi": "Π", r"\Sigma": "Σ", r"\Upsilon": "Υ",
        r"\Phi": "Φ", r"\Psi": "Ψ", r"\Omega": "Ω",
        r"\times": "×", r"\cdot": "·", r"\approx": "≈", r"\sim": "∼",
        r"\pm": "±", r"\mp": "∓",
        r"\leq": "≤", r"\le": "≤",
        r"\geq": "≥", r"\ge": "≥",
        r"\neq": "≠", r"\ne": "≠",
        r"\equiv": "≡", r"\cong": "≅",
        r"\infty": "∞", r"\partial": "∂", r"\nabla": "∇",
        r"\circ": "°", r"\degree": "°", r"\angle": "∠",
        r"\iff": "⟺", r"\implies": "⟹", r"\impliedby": "⟸",
        r"\Rightarrow": "⇒", r"\Leftarrow": "⇐", r"\Leftrightarrow": "⇔",
        r"\rightarrow": "→", r"\to": "→", r"\leftarrow": "←",
        r"\leftrightarrow": "↔", r"\longleftrightarrow": "⟺",
        r"\longrightarrow": "⟶", r"\longleftarrow": "⟵",
        r"\sum": "∑", r"\prod": "∏", r"\int": "∫", r"\iint": "∬", r"\oint": "∮",
        r"\forall": "∀", r"\exists": "∃", r"\notin": "∉", r"\in": "∈",
        r"\subseteq": "⊆", r"\subset": "⊂", r"\cup": "∪", r"\cap": "∩",
        r"\cdots": "···", r"\ldots": "…", r"\vdots": "⋮", r"\ddots": "⋱",
        r"\bullet": "•",
        r"\qquad": "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;",
        r"\quad": "&nbsp;&nbsp;&nbsp;&nbsp;",
        r"\,": "&nbsp;", r"\:": "&nbsp;", r"\;": "&nbsp;", r"\!": "",
        r"\ ": "&nbsp;", r"~": "&nbsp;",
        r"\%": "%", r"\$": "$", r"\&": "&", r"\_": "_",
        r"\{": "{", r"\}": "}",
    }

    for k, v in simboli.items():
        expr = expr.replace(k, v)

    funzioni = [
        r"\sin", r"\cos", r"\tan", r"\cot", r"\sec", r"\csc",
        r"\arcsin", r"\arccos", r"\arctan",
        r"\sinh", r"\cosh", r"\tanh",
        r"\ln", r"\log", r"\exp", r"\max", r"\min", r"\lim", r"\det"
    ]
    for fn in funzioni:
        nome_fn = fn[1:]
        expr = re.sub(re.escape(fn) + r'(?![a-zA-Z])', f'<font face="Segoe UI, sans-serif">{nome_fn}</font>', expr)

    expr = re.sub(r'\^\{?°\}?', '°', expr)
    expr = re.sub(r'\^\{([^}]+)\}', r'<sup>\1</sup>', expr)
    expr = re.sub(r'\_\{([^}]+)\}', r'<sub>\1</sub>', expr)
    expr = re.sub(r'\^([a-zA-Z0-9°])', r'<sup>\1</sup>', expr)
    expr = re.sub(r'\_([a-zA-Z0-9])', r'<sub>\1</sub>', expr)

    parti = re.split(r'(<[^>]+>|XXTXTBLOCK\d+XX)', expr)
    parti_proc = []
    for p in parti:
        if p.startswith('<') or p.startswith('XXTXTBLOCK'):
            parti_proc.append(p)
        else:
            p_it = re.sub(r'\b([a-zA-Z]{1,2})\b', r'<i>\1</i>', p)
            parti_proc.append(p_it)
    expr = "".join(parti_proc)

    for i, tb in enumerate(text_blocks):
        expr = expr.replace(f"XXTXTBLOCK{i}XX", tb)

    return expr

def render_block_math_html(formula_raw, tema=None):
    """Genera il blocco HTML per una formula a display centrata ($$...$$)."""
    formula_html = converti_contenuto_latex(formula_raw, is_block=True)
    tema_effettivo = str(tema or config.TEMA_ATTUALE).strip().lower()
    if tema_effettivo == "scuro":
        bg_t = "#141414"
        bd_t = "#2e2e2e"
        bl_t = "#737373"
        fg_t = "#ffffff"
    elif tema_effettivo == "notte":
        bg_t = "#1e293b"
        bd_t = "#334155"
        bl_t = "#3b82f6"
        fg_t = "#f8fafc"
    else:
        bg_t = "#f8fafc"
        bd_t = "#cbd5e1"
        bl_t = "#2563eb"
        fg_t = "#0f172a"
    return (
        '<div align="center" style="margin: 14px 0;">'
        f'<table border="0" cellpadding="8" cellspacing="0" style="background-color: {bg_t}; border: 1.5px solid {bd_t}; border-left: 5px solid {bl_t}; border-radius: 6px; margin: 10px auto;">'
        '<tr><td align="center" style="white-space: nowrap;">'
        f'<font face="Cambria Math, STIX Two Math, Latin Modern Math, Times New Roman, serif" size="+1" color="{fg_t}"><b>{formula_html}</b></font>'
        '</td></tr>'
        '</table>'
        '</div>'
    )

def render_inline_math_html(formula_raw, is_bold=False, tema=None):
    """Genera l'HTML per una formula inline ($...$)."""
    formula_html = converti_contenuto_latex(formula_raw, is_block=False)
    tema_effettivo = str(tema or config.TEMA_ATTUALE).strip().lower()
    if tema_effettivo == "scuro":
        fg_t = "#ffffff"
    elif tema_effettivo == "notte":
        fg_t = "#93c5fd"
    else:
        fg_t = "#1e3a8a"
    return f'<font face="Cambria Math, STIX Two Math, Times New Roman, serif" color="{fg_t}"><b>{formula_html}</b></font>'

def converti_markdown_in_html_con_formule(testo_md, tema=None):
    """Converte Markdown in HTML interpretando tutte le formule matematiche LaTeX native."""
    if not testo_md:
        return ""

    tema_effettivo = tema or config.TEMA_ATTUALE

    code_blocks = []
    def salva_code(m):
        idx = len(code_blocks)
        code_blocks.append(m.group(0))
        return f"XXCODEBLOCK{idx}XX"

    testo_prep = re.sub(r'```[\s\S]*?```', salva_code, testo_md)
    testo_prep = re.sub(r'`[^`\n]+?`', salva_code, testo_prep)

    block_formulas = []
    def salva_block_math(m):
        idx = len(block_formulas)
        formula_raw = m.group(1).strip()
        block_formulas.append(formula_raw)
        return f"\n\nXXBLOCKMATH{idx}XX\n\n"

    testo_prep = re.sub(r'\$\$([\s\S]+?)\$\$', salva_block_math, testo_prep)
    testo_prep = re.sub(r'\\\[([\s\S]+?)\\\]', salva_block_math, testo_prep)

    inline_bold_formulas = []
    def salva_inline_bold(m):
        idx = len(inline_bold_formulas)
        formula_raw = m.group(1).strip()
        inline_bold_formulas.append(formula_raw)
        return f"XXINLINEBOLDMATH{idx}XX"

    testo_prep = re.sub(r'\*\*\$(?!\$)([^\$\n]+?)(?<!\$)\$\*\*', salva_inline_bold, testo_prep)

    inline_formulas = []
    def salva_inline_math(m):
        idx = len(inline_formulas)
        formula_raw = m.group(1).strip()
        inline_formulas.append(formula_raw)
        return f"XXINLINEMATH{idx}XX"

    testo_prep = re.sub(r'(?<!\$)\$(?!\$)([^\$\n]+?)(?<!\$)\$(?!\$)', salva_inline_math, testo_prep)
    testo_prep = re.sub(r'\\\(([^\n]+?)\\\)', salva_inline_math, testo_prep)

    for i, cb in enumerate(code_blocks):
        testo_prep = testo_prep.replace(f"XXCODEBLOCK{i}XX", cb)

    doc_temp = QTextDocument()
    doc_temp.setMarkdown(testo_prep)
    html = doc_temp.toHtml()

    for i, f_raw in enumerate(block_formulas):
        rendered_block = render_block_math_html(f_raw, tema=tema_effettivo)
        pattern_p = rf'<p[^>]*>\s*XXBLOCKMATH{i}XX\s*<\/p>'
        if re.search(pattern_p, html):
            html = re.sub(pattern_p, lambda m, rb=rendered_block: rb, html)
        else:
            html = html.replace(f"XXBLOCKMATH{i}XX", rendered_block)

    for i, f_raw in enumerate(inline_bold_formulas):
        rendered_inline = render_inline_math_html(f_raw, is_bold=True, tema=tema_effettivo)
        html = html.replace(f"XXINLINEBOLDMATH{i}XX", rendered_inline)

    for i, f_raw in enumerate(inline_formulas):
        rendered_inline = render_inline_math_html(f_raw, is_bold=False, tema=tema_effettivo)
        html = html.replace(f"XXINLINEMATH{i}XX", rendered_inline)

    if tema_effettivo == "scuro":
        style_dark = "<style>body, p, li, h1, h2, h3, h4, span { color: #ffffff !important; } code { background-color: #222222; color: #ffffff; } pre { background-color: #141414; color: #ffffff; border: 1px solid #2e2e2e; padding: 6px; } table { color: #ffffff; border-color: #2e2e2e; } th, td { border-color: #2e2e2e; } a { color: #ffffff; text-decoration: underline; }</style>"
        html = style_dark + html
    elif tema_effettivo == "notte":
        style_dark = "<style>body, p, li, h1, h2, h3, h4, span { color: #f8fafc !important; } code { background-color: #334155; color: #f8fafc; } pre { background-color: #1e293b; color: #f8fafc; border: 1px solid #334155; padding: 6px; } table { color: #f8fafc; border-color: #334155; } th, td { border-color: #334155; } a { color: #60a5fa; }</style>"
        html = style_dark + html

    return html
