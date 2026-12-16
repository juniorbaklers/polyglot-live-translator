# GUIDE -- apparence de GUELAGLOU : palettes, mode sombre / clair, application aux fenetres Tkinter.
#  - PALETTES : les 10 palettes proposees a l'utilisateur (5 teintes, de la plus foncee a la plus claire).
#    Ajouter une palette = ajouter une ligne ici ; elle apparait toute seule dans le choix.
#  - tokens(palette, mode) : calcule les couleurs de l'interface (fond, cartes, texte, accent...) en
#    garantissant un texte lisible (contraste >= 4,5:1, norme WCAG AA).
#  - Le choix est garde dans glou_theme.json (dossier principal) et partage par toutes les fenetres.
#  - apply(root) : applique le theme a ttk et aux widgets enregistres avec paint() ; instantane.
#  - ThemeDialog : fenetre « Apparence » (glou_apparence.py ; l'ancienne fenetre reste en secours).
#  - Mode « auto » : suit le mode clair / sombre de Windows (verifie toutes les 2 secondes).
#  - Palettes personnelles (« Creer mon theme ») : glou_themes_perso.json, avec des couleurs
#    remplacees role par role (EDITABLE) pour le mode sombre et pour le mode clair.
#  - Toutes les fenetres GUELAGLOU (meme dans d'autres programmes) suivent un changement en 2 secondes
#    environ : elles surveillent glou_theme.json.
"""Theme de GUELAGLOU (palettes, sombre / clair / auto, themes personnels) pour Tkinter."""
import json
import os
import time
from pathlib import Path

APP_NAME = "GUELAGLOU"
ROOT = Path(__file__).resolve().parent.parent
PREFS = ROOT / "glou_theme.json"
CUSTOM = ROOT / "glou_themes_perso.json"
FONT = "Segoe UI"                       # police de secours (les roles typographiques sont dans glou_ui.py)
MODES = ("sombre", "clair", "auto")

PALETTES = {
    "Nuit corail": ["#1A1B2E", "#42426F", "#6D5BA6", "#F08A8A", "#FFD6C9"],
    "Forêt": ["#2E4D3D", "#527F5B", "#A3C9A8", "#DCEAD9", "#F7F7F2"],
    "Lagon": ["#0D1B2A", "#1B4965", "#29ADB2", "#A8DADC", "#E6F4F1"],
    "Coucher de soleil": ["#E94F37", "#F9844A", "#F9C74F", "#FDD9B5", "#FFF2E7"],
    "Lavande": ["#5E4B8B", "#7D6CC4", "#B9A7E0", "#E7D6F7", "#F6F2F8"],
    "Or": ["#2B2B2B", "#D4A017", "#F0C94C", "#F7E7B5", "#FFFDF5"],
    "Ardoise": ["#263238", "#455A64", "#80CBC4", "#CFD8DC", "#ECEFF1"],
    "Framboise": ["#6B0F3C", "#9D174D", "#E3356A", "#F7A1B3", "#FFE6EC"],
    "Océan": ["#102A43", "#1E88E5", "#64B5F6", "#BBDEFB", "#E3F2FD"],
    "Graphite": ["#333333", "#757575", "#BDBDBD", "#EEEEEE", "#FAFAFA"],
    # --- palettes ajoutees en decembre 2026 (memes regles : 5 teintes, de la plus foncee a la plus claire)
    "Émeraude": ["#064E3B", "#047857", "#10B981", "#6EE7B7", "#ECFDF5"],
    "Royal": ["#1E2A78", "#2541B2", "#3D6EF7", "#A9C4FF", "#EEF4FF"],
    "Améthyste": ["#3B1D5C", "#6B2FA0", "#9B59D0", "#D4B3F0", "#F6EEFC"],
    "Minuit": ["#0B1026", "#141E4A", "#1F3A93", "#2F80FF", "#DCE8FF"],
    "Rose poudré": ["#7A4A55", "#C98A98", "#E8B4BC", "#F6DDE1", "#FBF7F4"],
    "Cappuccino": ["#3E2723", "#6D4C41", "#A1887F", "#D7CCC8", "#F5EFE6"],
    "Aurore boréale": ["#0B1D33", "#2D1B69", "#7B2FF7", "#00C2D1", "#B8F3E8"],
    "Terracotta": ["#5C2A1E", "#A4492E", "#E07A5F", "#F2CC8F", "#F8EDE3"],
    "Cerise": ["#4A0614", "#8B0F2A", "#C81D3F", "#F4A3B4", "#FDEBEF"],
    "Monochrome": ["#0A0A0A", "#404040", "#8C8C8C", "#D9D9D9", "#FFFFFF"],
    "Cyberpunk": ["#0A0A12", "#2A0A4A", "#B026FF", "#00F0FF", "#E0FCFF"],
    "Champagne": ["#4A3B28", "#B08D57", "#D9B97A", "#F1E3C6", "#FFFDF6"],
}
BUILTIN = tuple(PALETTES)               # palettes fournies (ne peuvent pas etre supprimees)
ORIGINAL_10 = BUILTIN[:10]              # les 10 palettes d'origine
DEFAULT = {"palette": "Nuit corail", "mode": "sombre"}
# Couleurs qu'un theme personnel peut remplacer (cle interne, libelle affiche).
EDITABLE = [("accent", "Couleur principale"), ("accent2", "Couleur secondaire"), ("highlight", "Couleur d'accentuation"),
            ("bg", "Arrière-plan général"), ("surface", "Arrière-plan des cartes"), ("button", "Couleur des boutons"),
            ("text", "Couleur des textes"), ("border", "Couleur des bordures"), ("selection", "Couleur de sélection"),
            ("hover", "Couleur de survol"), ("progress", "Barres de progression"), ("current", "Transcription active")]


# ---------------------------------------------------------------- calcul des couleurs

def rgb(color):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) / 255 for i in (0, 2, 4))


def hexa(r, g, b):
    return "#" + "".join(f"{max(0, min(255, round(v * 255))):02X}" for v in (r, g, b))


def mix(a, b, t):
    """Melange a et b (t = part de b, 0 a 1)."""
    ra, rb = rgb(a), rgb(b)
    return hexa(*(x + (y - x) * t for x, y in zip(ra, rb)))


def luminance(color):
    def channel(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(c) for c in rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def readable(color, background, ratio=4.5, toward=None):
    """Eclaircit ou fonce color (vers toward, sinon blanc/noir) jusqu'a un contraste suffisant."""
    target = toward or ("#FFFFFF" if luminance(background) < 0.4 else "#000000")
    step, result = 0.0, color
    while contrast(result, background) < ratio and step < 1:
        step += 0.04
        result = mix(color, target, step)
    if contrast(result, background) < ratio:
        return readable(result, background, ratio)          # dernier recours : blanc / noir
    return result


def chroma(color):
    """Intensite de la couleur (0 = gris) : sert a choisir l'accent."""
    values = rgb(color)
    return max(values) - min(values)


def at_luminance(color, target):
    """Meme teinte, assombrie (vers le noir) ou eclaircie (vers le blanc) jusqu'a la luminance voulue."""
    other = "#000000" if luminance(color) > target else "#FFFFFF"
    low, high = 0.0, 1.0
    for _ in range(30):
        middle = (low + high) / 2
        if (luminance(mix(color, other, middle)) > target) == (other == "#000000"):
            low = middle
        else:
            high = middle
    return mix(color, other, (low + high) / 2)


def system_mode():
    """Mode de Windows pour les applications ('clair' ou 'sombre'). Hors Windows : 'sombre'."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return "clair" if winreg.QueryValueEx(key, "AppsUseLightTheme")[0] else "sombre"
    except Exception:
        return "sombre"


def effective_mode(mode):
    return system_mode() if mode == "auto" else (mode if mode in ("sombre", "clair") else DEFAULT["mode"])


def tokens(palette=None, mode=None, preview=None):
    """Couleurs de l'interface pour une palette et un mode ('sombre', 'clair' ou 'auto').
    t["mode"] est toujours le mode reellement affiche ('sombre' ou 'clair') ; t["mode_choisi"] le choix.
    preview = {"tones": [...], "overrides": {...}} : apercu d'un theme pas encore enregistre (editeur)."""
    prefs = load_prefs()
    palette = palette or prefs["palette"]
    chosen = mode or prefs["mode"]
    mode = effective_mode(chosen)
    palettes = all_palettes()
    if preview is None and palette not in palettes:
        palette = DEFAULT["palette"]
    tones = preview["tones"] if preview else palettes[palette]
    custom = preview if preview else custom_palettes().get(palette, {})
    overrides = {k: v for k, v in (custom.get("overrides", {}).get(mode) or {}).items() if _is_hex(v)}
    darkest = min(tones, key=luminance)
    lightest = max(tones, key=luminance)
    # Accent = la teinte la plus vive de la palette ; accent2 = la suivante, pour les details (heures...).
    vivid = sorted(tones, key=chroma, reverse=True)
    accent, accent2 = vivid[0], vivid[1]
    if chroma(accent) < 0.05:                       # palette grise : accent = teinte la plus foncee
        accent, accent2 = darkest, tones[1]
    # Les fonds gardent la teinte de la palette mais avec une luminosite fixe (lisible pour toutes).
    hue = darkest                                   # fonds teintes par la couleur la plus foncee de la palette
    if mode == "clair":
        surface = "#FFFFFF"
        bg = at_luminance(mix(lightest, hue, 0.08), 0.90)
        surface2 = at_luminance(mix(lightest, hue, 0.12), 0.80)
        border = at_luminance(mix(lightest, hue, 0.3), 0.58)
        text = readable(at_luminance(hue, 0.025), surface, 10)
        accent = readable(accent, surface, 3.4, toward=at_luminance(accent, 0.02))
        accent2 = readable(accent2, surface, 3.2, toward=at_luminance(accent2, 0.02))
        toolbar, status = surface, surface2
    else:
        bg = at_luminance(hue, 0.008)
        surface = at_luminance(hue, 0.016)
        surface2 = at_luminance(hue, 0.04)
        border = at_luminance(mix(hue, tones[1], 0.5), 0.07)
        text = at_luminance(mix(lightest, "#FFFFFF", 0.5), 0.86)
        accent = readable(accent, surface, 3.4)
        accent2 = readable(accent2, surface, 3.2)
        toolbar, status = at_luminance(hue, 0.011), at_luminance(hue, 0.011)
    t = {"bg": bg, "surface": surface, "surface2": surface2, "border": border, "text": text,
         "accent": accent, "accent2": accent2, "toolbar": toolbar, "status": status}
    # Couleurs choisies par l'utilisateur (theme personnel) : elles passent avant le calcul.
    for key in ("bg", "surface", "border", "text", "accent", "accent2"):
        if key in overrides:
            t[key] = overrides[key]
    if "surface" in overrides or "bg" in overrides:
        t["surface2"] = mix(t["surface"], t["text"], 0.07)
        t["toolbar"] = t["surface"] if mode == "clair" else mix(t["bg"], t["surface"], 0.4)
        t["status"] = t["surface2"] if mode == "clair" else t["toolbar"]
    t["muted"] = readable(mix(t["text"], t["surface"], 0.45), t["surface"], 4.6)
    t["accent_text"] = "#FFFFFF" if contrast("#FFFFFF", t["accent"]) >= contrast("#111111", t["accent"]) else "#111111"
    if contrast(t["accent_text"], t["accent"]) < 4.5 and "accent" not in overrides:
        # Bouton accent : on ajuste legerement sa teinte pour que son texte reste lisible.
        t["accent"] = readable(t["accent"], t["accent_text"], 4.5,
                               toward="#000000" if t["accent_text"] == "#FFFFFF" else "#FFFFFF")
    t["accent_hover"] = mix(t["accent"], t["text"], 0.15)
    # Roles ajoutes (decembre 2026) : boutons, selection, survol, progression, accentuation.
    t["highlight"] = overrides.get("highlight") or readable(mix(t["accent"], t["accent2"], 0.5), t["surface"], 3.0)
    t["button"] = overrides.get("button") or t["surface2"]
    t["selection"] = overrides.get("selection") or t["accent"]
    t["hover"] = overrides.get("hover") or mix(t["button"], t["accent"], 0.22)
    t["progress"] = overrides.get("progress") or t["accent"]
    t["current"] = overrides.get("current") or mix(t["accent"], t["surface"], 0.8)   # fond de la phrase en cours
    t["current_text"] = readable(t["text"], t["current"], 7)
    for name in ("button", "selection", "hover", "progress", "highlight", "accent2"):
        t[name + "_text"] = text_on(t[name])
    for name, base in (("success", "#10B981"), ("danger", "#EF4444"), ("warning", "#F59E0B"), ("info", "#3B82F6")):
        t[name] = readable(base, t["surface"], 4.5)
    t["video"] = "#05060A"                                         # l'ecran video reste sombre
    t["video_text"] = "#9CA3AF"
    t["shadow"] = "#000000" if mode == "sombre" else mix(t["text"], "#000000", 0.4)
    t["mode"], t["mode_choisi"], t["palette"], t["tones"] = mode, chosen, palette, list(tones)
    t["custom"] = bool(preview) or palette in custom_palettes()
    return t


def text_on(color):
    """Blanc ou presque noir : le plus lisible sur color."""
    return "#FFFFFF" if contrast("#FFFFFF", color) >= contrast("#111111", color) else "#111111"


def _is_hex(value):
    if not isinstance(value, str) or not value.startswith("#") or len(value) != 7:
        return False
    try:
        int(value[1:], 16)
        return True
    except ValueError:
        return False


def check_readability(t):
    """Liste des problemes de lisibilite (pour l'editeur de theme) : [(texte, ratio)]."""
    problems = []
    for label, fg, bg_, need in (("Texte sur l'arrière-plan", t["text"], t["bg"], 4.5),
                                 ("Texte sur les cartes", t["text"], t["surface"], 4.5),
                                 ("Texte des boutons principaux", t["accent_text"], t["accent"], 4.5),
                                 ("Texte de la phrase active", t["current_text"], t["current"], 4.5),
                                 ("Texte des boutons", t["button_text"], t["button"], 4.5)):
        ratio = contrast(fg, bg_)
        if ratio < need:
            problems.append((label, round(ratio, 2)))
    return problems


# ---------------------------------------------------------------- preferences

def _read_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_json(path, data):
    """Ecriture atomique (fichier temporaire puis remplacement) : pas de fichier a moitie ecrit."""
    try:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def load_prefs():
    """Preferences d'apparence. Les anciens fichiers ({"palette", "mode"}) restent valables."""
    data = _read_json(PREFS)
    result = dict(DEFAULT)
    result.update(data)
    if result.get("palette") not in all_palettes():
        result["palette"] = DEFAULT["palette"]
    if result.get("mode") not in MODES:
        result["mode"] = DEFAULT["mode"]
    return result


def save_prefs(palette=None, mode=None, **extra):
    """Enregistre la palette et le mode ; les autres cles (historique, favoris...) sont conservees."""
    data = _read_json(PREFS)
    if palette is not None:
        data["palette"] = palette
    if mode is not None:
        data["mode"] = mode
    data.update(extra)
    _write_json(PREFS, data)


def reset_prefs():
    """Apparence par defaut (Nuit corail, sombre). Les palettes personnelles ne sont pas effacees."""
    data = _read_json(PREFS)
    data.update(DEFAULT)
    _write_json(PREFS, data)


# ---------------------------------------------------------------- palettes personnelles

def custom_palettes():
    data = _read_json(CUSTOM).get("palettes", {})
    return {name: value for name, value in data.items()
            if isinstance(value, dict) and name not in BUILTIN and len(value.get("tones", [])) == 5
            and all(_is_hex(c) for c in value["tones"])}


def all_palettes():
    """Palettes fournies puis palettes personnelles : {nom: [5 teintes]}."""
    result = dict(PALETTES)
    for name, value in custom_palettes().items():
        result[name] = value["tones"]
    return result


def is_custom(name):
    return name in custom_palettes()


def unique_name(name):
    base, n, palettes = name.strip() or "Mon thème", 2, all_palettes()
    result = base
    while result in palettes:
        result = f"{base} {n}"
        n += 1
    return result


def save_custom(name, tones, overrides, base=None, old_name=None):
    """Cree ou modifie une palette personnelle. Renvoie le nom enregistre (ou None si refuse)."""
    if name in BUILTIN or not name.strip():
        return None
    data = _read_json(CUSTOM)
    palettes = data.setdefault("palettes", {})
    if old_name and old_name != name:
        palettes.pop(old_name, None)
    palettes[name] = {"tones": list(tones),
                      "overrides": {m: {k: v for k, v in (overrides.get(m) or {}).items() if _is_hex(v)}
                                    for m in ("sombre", "clair")},
                      "base": base, "modifie": time.strftime("%Y-%m-%d %H:%M")}
    if not _write_json(CUSTOM, data):
        return None
    if old_name and old_name != name and load_prefs()["palette"] == old_name:
        save_prefs(palette=name)
    return name


def delete_custom(name):
    """Supprime une palette personnelle (jamais une palette fournie)."""
    if name in BUILTIN:
        return False
    data = _read_json(CUSTOM)
    if data.get("palettes", {}).pop(name, None) is None:
        return False
    _write_json(CUSTOM, data)
    if load_prefs()["palette"] == name:
        save_prefs(palette=DEFAULT["palette"])
    return True


def duplicate(name):
    """Copie une palette (fournie ou personnelle) en palette personnelle modifiable."""
    tones = all_palettes().get(name)
    if not tones:
        return None
    source = custom_palettes().get(name, {})
    return save_custom(unique_name(f"{name} (copie)"), tones, source.get("overrides", {}), base=source.get("base") or name)


def export_theme(name, path):
    tones = all_palettes()[name]
    source = custom_palettes().get(name, {})
    Path(path).write_text(json.dumps({"glou_theme": 1, "name": name, "tones": tones,
                                      "overrides": source.get("overrides", {})}, ensure_ascii=False, indent=1),
                          encoding="utf-8")


def import_theme(path):
    """Importe un theme exporte par GUELAGLOU. Renvoie le nom enregistre ; ValueError si le fichier n'est pas valable."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    tones = data.get("tones") if isinstance(data, dict) else None
    if not isinstance(tones, list) or len(tones) != 5 or not all(_is_hex(c) for c in tones):
        raise ValueError("Ce fichier ne contient pas un thème GUELAGLOU (5 couleurs #RRGGBB attendues).")
    overrides = data.get("overrides") if isinstance(data.get("overrides"), dict) else {}
    name = unique_name(str(data.get("name") or "Thème importé")[:40])
    return save_custom(name, [c.upper() for c in tones], overrides, base=None)


# ---------------------------------------------------------------- application a Tkinter

_painted = []      # (widget, {option: role}) a repeindre quand le theme change
_current = {}      # dernier theme applique (« t »)
_listeners = []    # fonctions appelees apres un changement de theme


def paint(widget, **roles):
    """Colore un widget tk avec des roles du theme, ex. paint(label, bg="surface", fg="muted").
    Le widget sera repeint tout seul au prochain changement de palette."""
    _painted.append((widget, roles))
    _paint_one(widget, roles, current())
    return widget


def _paint_one(widget, roles, t):
    try:
        widget.configure(**{option: t[role] for option, role in roles.items()})
    except Exception:
        pass


def current():
    """Theme affiche en ce moment (dernier apply), sinon celui des preferences."""
    return _current.get("t") or tokens()


def on_change(callback):
    _listeners.append(callback)


def _signature():
    """Ce qui decide du theme affiche : sert a voir si une autre fenetre GUELAGLOU l'a change."""
    prefs = load_prefs()
    try:
        custom_time = CUSTOM.stat().st_mtime
    except OSError:
        custom_time = 0
    return (prefs["palette"], prefs["mode"], effective_mode(prefs["mode"]), custom_time)


def _watch(root):
    """Toutes les 2 s : suit le mode de Windows (mode auto) et les changements faits par une autre fenetre."""
    try:
        if not root.winfo_exists():
            return
        if _current.get("followed", True) and _signature() != _current.get("signature"):
            apply(root)
        root.after(2000, _watch, root)
    except Exception:
        pass


def apply(root, palette=None, mode=None):
    """Applique le theme a toute l'application (styles ttk + widgets peints + ecouteurs).
    Sans palette/mode : celui des preferences (et la fenetre suit ensuite les changements)."""
    from tkinter import ttk
    t = tokens(palette, mode)
    _current["t"] = t
    _current["followed"] = palette is None and mode is None or (
        palette == load_prefs()["palette"] and (mode or load_prefs()["mode"]) == load_prefs()["mode"])
    _current["signature"] = _signature()
    if not _current.get("watching"):
        _current["watching"] = True
        root.after(2000, _watch, root)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    base = (FONT, 10)
    style.configure(".", background=t["bg"], foreground=t["text"], fieldbackground=t["surface2"],
                    bordercolor=t["border"], lightcolor=t["surface2"], darkcolor=t["surface2"],
                    troughcolor=t["surface2"], selectbackground=t["accent"], selectforeground=t["accent_text"],
                    insertcolor=t["text"], focuscolor=t["accent"], font=base)
    for name, color in (("TFrame", t["bg"]), ("Card.TFrame", t["surface"]), ("Tool.TFrame", t["toolbar"])):
        style.configure(name, background=color)
    style.configure("TLabel", background=t["bg"], foreground=t["text"])
    style.configure("Card.TLabel", background=t["surface"], foreground=t["text"])
    style.configure("Tool.TLabel", background=t["toolbar"], foreground=t["muted"])
    style.configure("Muted.TLabel", background=t["bg"], foreground=t["muted"])
    style.configure("Warning.TLabel", background=t["bg"], foreground=readable(t["warning"], t["bg"], 4.5))
    style.configure("Success.TLabel", background=t["bg"], foreground=readable(t["success"], t["bg"], 4.5))
    style.configure("Danger.TLabel", background=t["bg"], foreground=readable(t["danger"], t["bg"], 4.5))
    style.configure("Title.TLabel", background=t["bg"], foreground=t["text"], font=("Segoe UI Semibold", 15))
    style.configure("Brand.TLabel", background=t["toolbar"], foreground=t["text"], font=("Segoe UI Semibold", 15))
    style.configure("TButton", background=t["button"], foreground=t["button_text"], bordercolor=t["border"],
                    padding=(12, 6), relief="flat", focusthickness=0)
    style.map("TButton", background=[("disabled", t["surface"]), ("pressed", t["accent"]), ("active", t["hover"])],
              foreground=[("disabled", t["muted"]), ("pressed", t["accent_text"]), ("active", t["hover_text"])])
    style.configure("Accent.TButton", background=t["accent"], foreground=t["accent_text"], bordercolor=t["accent"],
                    padding=(14, 6), font=("Segoe UI Semibold", 10))
    style.map("Accent.TButton", background=[("disabled", t["surface2"]), ("active", t["accent_hover"])],
              foreground=[("disabled", t["muted"])])
    style.configure("TCheckbutton", background=t["bg"], foreground=t["text"], indicatorbackground=t["surface2"],
                    indicatorforeground=t["accent_text"])
    style.map("TCheckbutton", indicatorbackground=[("selected", t["accent"])], background=[("active", t["bg"])])
    style.configure("Tool.TCheckbutton", background=t["toolbar"], foreground=t["text"])
    style.map("Tool.TCheckbutton", indicatorbackground=[("selected", t["accent"])], background=[("active", t["toolbar"])])
    style.configure("TRadiobutton", background=t["bg"], foreground=t["text"], indicatorbackground=t["surface2"])
    style.map("TRadiobutton", indicatorbackground=[("selected", t["accent"])], background=[("active", t["bg"])])
    style.configure("TCombobox", fieldbackground=t["surface2"], background=t["surface2"], foreground=t["text"],
                    arrowcolor=t["text"], bordercolor=t["border"], padding=4)
    style.map("TCombobox", fieldbackground=[("readonly", t["surface2"]), ("disabled", t["surface"])],
              foreground=[("readonly", t["text"]), ("disabled", t["muted"])],
              selectbackground=[("readonly", t["surface2"])], selectforeground=[("readonly", t["text"])])
    root.option_add("*TCombobox*Listbox.background", t["surface"])
    root.option_add("*TCombobox*Listbox.foreground", t["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", t["selection"])
    root.option_add("*TCombobox*Listbox.selectForeground", t["selection_text"])
    style.configure("TSpinbox", fieldbackground=t["surface2"], foreground=t["text"], arrowcolor=t["text"], background=t["surface2"])
    style.configure("TEntry", fieldbackground=t["surface2"], foreground=t["text"])
    style.configure("TLabelframe", background=t["bg"], bordercolor=t["border"])
    style.configure("TLabelframe.Label", background=t["bg"], foreground=t["text"], font=("Segoe UI Semibold", 10))
    style.configure("TNotebook", background=t["surface"], borderwidth=0)
    style.configure("TNotebook.Tab", background=t["surface"], foreground=t["muted"], padding=(14, 6))
    style.map("TNotebook.Tab", background=[("selected", t["surface2"])], foreground=[("selected", t["text"])])
    style.configure("Treeview", background=t["surface"], fieldbackground=t["surface"], foreground=t["text"],
                    rowheight=26, font=base)
    style.map("Treeview", background=[("selected", t["selection"])], foreground=[("selected", t["selection_text"])])
    style.configure("Treeview.Heading", background=t["surface2"], foreground=t["muted"], relief="flat")
    style.configure("Horizontal.TProgressbar", background=t["progress"], troughcolor=t["surface2"],
                    bordercolor=t["surface2"], lightcolor=t["progress"], darkcolor=t["progress"], thickness=10)
    style.configure("TScrollbar", background=t["surface2"], troughcolor=t["surface"], arrowcolor=t["muted"],
                    bordercolor=t["surface"])
    style.configure("Horizontal.TScale", background=t["accent"], troughcolor=t["surface2"])
    root.configure(bg=t["bg"])
    for name, background in (("Card", t["surface"]), ("Tool", t["toolbar"])):
        style.configure(f"{name}.TCheckbutton", background=background, foreground=t["text"])
        style.map(f"{name}.TCheckbutton", indicatorbackground=[("selected", t["accent"])], background=[("active", background)])
        style.configure(f"{name}.TRadiobutton", background=background, foreground=t["text"])
        style.map(f"{name}.TRadiobutton", indicatorbackground=[("selected", t["accent"])], background=[("active", background)])
    style.configure("CardMuted.TLabel", background=t["surface"], foreground=t["muted"])
    style.configure("Card.TLabelframe", background=t["surface"], bordercolor=t["border"])
    style.configure("Card.TLabelframe.Label", background=t["surface"], foreground=t["text"])
    try:
        import glou_ui                               # composants modernes : polices, barres de defilement...
        glou_ui.style_ttk(root, style, t)
    except Exception:
        pass
    alive = []
    for widget, roles in list(_painted):
        try:
            if widget.winfo_exists():
                _paint_one(widget, roles, t)
                alive.append((widget, roles))
        except Exception:
            pass
    _painted[:] = alive
    for callback in list(_listeners):
        try:
            if callback(t) == "oublier":
                _listeners.remove(callback)
        except Exception:
            pass
    return t


def logo_pil(size=34, t=None):
    """Logo GUELAGLOU (image PIL RGBA) : carre arrondi en degrade accent -> accent2 avec un G."""
    from PIL import Image, ImageDraw, ImageFont
    t = t or tokens()
    scale = 4
    big = size * scale
    a, b = rgb(t["accent"]), rgb(t["accent2"])
    gradient = Image.new("RGB", (big, big))
    pixels = gradient.load()
    for y in range(big):
        for x in range(big):
            k = (x + y) / (2 * big - 2)
            pixels[x, y] = tuple(round((a[i] + (b[i] - a[i]) * k) * 255) for i in range(3))
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, big - 1, big - 1], radius=big // 4, fill=255)
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    image.paste(gradient, (0, 0), mask)
    font = None
    for name in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            font = ImageFont.truetype(name, int(big * 0.62))
            break
        except OSError:
            continue
    font = font or ImageFont.load_default()
    draw = ImageDraw.Draw(image)
    box = draw.textbbox((0, 0), "G", font=font)
    draw.text(((big - (box[2] - box[0])) / 2 - box[0], (big - (box[3] - box[1])) / 2 - box[1]), "G",
              font=font, fill=t["accent_text"])
    return image.resize((size, size), Image.LANCZOS)


def logo_image(size=34, t=None):
    """Logo GUELAGLOU pour Tkinter (PhotoImage)."""
    from PIL import ImageTk
    return ImageTk.PhotoImage(logo_pil(size, t))


def ThemeDialog(root):
    """Fenetre « Apparence ». Nouvelle fenetre (glou_apparence.py) ; l'ancienne en secours."""
    try:
        import glou_apparence
        return glou_apparence.AppearanceDialog(root)
    except Exception:
        import traceback
        traceback.print_exc()
        return ThemeDialogClassique(root)


class ThemeDialogClassique:
    """Ancienne fenetre « Apparence » (gardee en secours) : sombre / clair et choix de la palette."""

    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk
        self.root = root
        shown = current()
        prefs = {"palette": shown["palette"], "mode": shown["mode"]}
        self.win = tk.Toplevel(root)
        self.win.title(f"{APP_NAME} — Apparence")
        self.win.transient(root)
        self.win.resizable(False, False)
        paint(self.win, bg="bg")
        frame = ttk.Frame(self.win, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Apparence", font=("Segoe UI Semibold", 15)).pack(anchor="w")
        ttk.Label(frame, text="Le choix s'applique tout de suite à toutes les fenêtres de GUELAGLOU.",
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 12))
        modes = ttk.Frame(frame)
        modes.pack(anchor="w", pady=(0, 12))
        self.mode = tk.StringVar(value=prefs["mode"])
        for value, label in (("sombre", "🌙  Sombre"), ("clair", "☀  Clair")):
            ttk.Radiobutton(modes, text=label, value=value, variable=self.mode,
                            command=lambda: self.choose(self.palette)).pack(side="left", padx=(0, 18))
        self.palette = prefs["palette"]
        grid = ttk.Frame(frame)
        grid.pack()
        self.cards = {}
        for index, (name, tones) in enumerate(all_palettes().items()):
            card = tk.Canvas(grid, width=250, height=58, highlightthickness=2, bd=0, cursor="hand2")
            card.grid(row=index // 2, column=index % 2, padx=6, pady=6)
            for i, tone in enumerate(tones):
                card.create_rectangle(10 + i * 30, 10, 36 + i * 30, 36, fill=tone, outline=tone)
            card.create_text(10, 47, text=name, anchor="w", font=(FONT, 9, "bold"), tags="name")
            card.bind("<Button-1>", lambda e, n=name: self.choose(n))
            self.cards[name] = card
        self.refresh(current())
        on_change(self.refresh)
        ttk.Button(frame, text="Fermer", style="Accent.TButton", command=self.win.destroy).pack(anchor="e", pady=(14, 0))

    def choose(self, name):
        self.palette = name
        save_prefs(name, self.mode.get())
        apply(self.root, name, self.mode.get())

    def refresh(self, t):
        try:
            for name, card in self.cards.items():
                selected = name == t["palette"]
                card.configure(bg=t["surface"], highlightbackground=t["accent"] if selected else t["border"],
                               highlightcolor=t["accent"])
                card.itemconfigure("name", fill=t["text"] if selected else t["muted"])
        except Exception:
            pass
