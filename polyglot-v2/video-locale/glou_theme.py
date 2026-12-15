# GUIDE -- apparence de GLOU : palettes, mode sombre / clair, application aux fenetres Tkinter.
#  - PALETTES : les 10 palettes proposees a l'utilisateur (5 teintes, de la plus foncee a la plus claire).
#    Ajouter une palette = ajouter une ligne ici ; elle apparait toute seule dans le choix.
#  - tokens(palette, mode) : calcule les couleurs de l'interface (fond, cartes, texte, accent...) en
#    garantissant un texte lisible (contraste >= 4,5:1, norme WCAG AA).
#  - Le choix est garde dans glou_theme.json (dossier principal) et partage par toutes les fenetres.
#  - apply(root) : applique le theme a ttk et aux widgets enregistres avec paint() ; instantane.
#  - ThemeDialog : fenetre « Apparence » (palette + sombre / clair).
"""Theme de GLOU (palettes, sombre / clair) pour Tkinter."""
import json
from pathlib import Path

APP_NAME = "GLOU"
ROOT = Path(__file__).resolve().parent.parent
PREFS = ROOT / "glou_theme.json"
FONT = "Segoe UI"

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
}
DEFAULT = {"palette": "Nuit corail", "mode": "sombre"}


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


def tokens(palette=None, mode=None):
    """Couleurs de l'interface pour une palette et un mode ('sombre' ou 'clair')."""
    prefs = load_prefs()
    palette = palette or prefs["palette"]
    mode = mode or prefs["mode"]
    tones = PALETTES.get(palette, PALETTES[DEFAULT["palette"]])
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
         "muted": readable(mix(text, surface, 0.45), surface, 4.6), "accent": accent, "accent2": accent2,
         "toolbar": toolbar, "status": status}
    t["accent_text"] = "#FFFFFF" if contrast("#FFFFFF", t["accent"]) >= contrast("#111111", t["accent"]) else "#111111"
    if contrast(t["accent_text"], t["accent"]) < 4.5:
        # Bouton accent : on ajuste legerement sa teinte pour que son texte reste lisible.
        t["accent"] = readable(t["accent"], t["accent_text"], 4.5,
                               toward="#000000" if t["accent_text"] == "#FFFFFF" else "#FFFFFF")
    t["accent_hover"] = mix(t["accent"], t["text"], 0.15)
    t["current"] = mix(t["accent"], t["surface"], 0.8)           # fond de la phrase en cours
    t["current_text"] = readable(t["text"], t["current"], 7)
    for name, base in (("success", "#10B981"), ("danger", "#EF4444"), ("warning", "#F59E0B")):
        t[name] = readable(base, t["surface"], 4.5)
    t["video"] = "#05060A"                                         # l'ecran video reste sombre
    t["video_text"] = "#9CA3AF"
    t["mode"], t["palette"], t["tones"] = mode, palette, tones
    return t


# ---------------------------------------------------------------- preferences

def load_prefs():
    try:
        data = json.loads(PREFS.read_text(encoding="utf-8"))
        if data.get("palette") in PALETTES and data.get("mode") in ("sombre", "clair"):
            return data
    except (OSError, ValueError):
        pass
    return dict(DEFAULT)


def save_prefs(palette, mode):
    try:
        PREFS.write_text(json.dumps({"palette": palette, "mode": mode}, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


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


def apply(root, palette=None, mode=None):
    """Applique le theme a toute l'application (styles ttk + widgets peints + ecouteurs)."""
    from tkinter import ttk
    t = tokens(palette, mode)
    _current["t"] = t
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
    style.configure("TButton", background=t["surface2"], foreground=t["text"], bordercolor=t["border"],
                    padding=(12, 6), relief="flat", focusthickness=0)
    style.map("TButton", background=[("disabled", t["surface"]), ("pressed", t["accent"]), ("active", mix(t["surface2"], t["accent"], 0.25))],
              foreground=[("disabled", t["muted"]), ("pressed", t["accent_text"])])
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
    root.option_add("*TCombobox*Listbox.selectBackground", t["accent"])
    root.option_add("*TCombobox*Listbox.selectForeground", t["accent_text"])
    style.configure("TSpinbox", fieldbackground=t["surface2"], foreground=t["text"], arrowcolor=t["text"], background=t["surface2"])
    style.configure("TEntry", fieldbackground=t["surface2"], foreground=t["text"])
    style.configure("TLabelframe", background=t["bg"], bordercolor=t["border"])
    style.configure("TLabelframe.Label", background=t["bg"], foreground=t["text"], font=("Segoe UI Semibold", 10))
    style.configure("TNotebook", background=t["surface"], borderwidth=0)
    style.configure("TNotebook.Tab", background=t["surface"], foreground=t["muted"], padding=(14, 6))
    style.map("TNotebook.Tab", background=[("selected", t["surface2"])], foreground=[("selected", t["text"])])
    style.configure("Treeview", background=t["surface"], fieldbackground=t["surface"], foreground=t["text"],
                    rowheight=26, font=base)
    style.map("Treeview", background=[("selected", t["accent"])], foreground=[("selected", t["accent_text"])])
    style.configure("Treeview.Heading", background=t["surface2"], foreground=t["muted"], relief="flat")
    style.configure("Horizontal.TProgressbar", background=t["accent"], troughcolor=t["surface2"],
                    bordercolor=t["surface2"], lightcolor=t["accent"], darkcolor=t["accent"], thickness=10)
    style.configure("TScrollbar", background=t["surface2"], troughcolor=t["surface"], arrowcolor=t["muted"],
                    bordercolor=t["surface"])
    style.configure("Horizontal.TScale", background=t["accent"], troughcolor=t["surface2"])
    root.configure(bg=t["bg"])
    for widget, roles in list(_painted):
        _paint_one(widget, roles, t)
    for callback in list(_listeners):
        try:
            callback(t)
        except Exception:
            pass
    return t


def logo_pil(size=34, t=None):
    """Logo GLOU (image PIL RGBA) : carre arrondi en degrade accent -> accent2 avec un G."""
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
    """Logo GLOU pour Tkinter (PhotoImage)."""
    from PIL import ImageTk
    return ImageTk.PhotoImage(logo_pil(size, t))


class ThemeDialog:
    """Fenetre « Apparence » : mode sombre / clair et choix de la palette (application immediate)."""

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
        ttk.Label(frame, text="Le choix s'applique tout de suite à toutes les fenêtres de GLOU.",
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
        for index, (name, tones) in enumerate(PALETTES.items()):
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
