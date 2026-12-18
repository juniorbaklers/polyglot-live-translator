# GUIDE -- composants graphiques modernes de GUELAGLOU (Tkinter + Pillow, aucune dependance nouvelle).
#  Tout suit la palette active (glou_theme) et se repeint tout seul quand elle change.
#  - Polices : roles typographiques (title, section, card, label, body, small, button, badge, mono)
#    -> font("title"), avec Segoe UI Variable si Windows 11 l'a, sinon Segoe UI.
#  - S(widget, px) : convertit des pixels « 100 % » en pixels reels (mises a l'echelle 125 %, 150 %...).
#  - icon(nom, taille, couleur) : icones vectorielles dessinees au trait (style Lucide, 24 x 24).
#  - Button, Toggle, Segmented, Card, ScrollArea, Scrollbar, Tooltip, Badge : composants.
#  - toast(root, texte) : notification discrete ; message(...) : fenetre de dialogue moderne.
#  - Les animations durent 150 a 250 ms (after() de Tkinter, l'interface reste fluide).
"""Composants d'interface modernes pour GUELAGLOU (Tkinter)."""
import math
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import glou_theme as theme

# ------------------------------------------------------------------ echelle et polices

_scale_cache = {}


def S(widget, px):
    """Pixels a 100 % -> pixels reels pour l'ecran (Windows : 125 %, 150 %, 200 %...)."""
    try:
        root = widget.winfo_toplevel()
        key = id(root)
        if key not in _scale_cache:
            _scale_cache[key] = max(1.0, root.winfo_fpixels("1i") / 96.0)
        return int(round(px * _scale_cache[key]))
    except Exception:
        return int(px)


# role -> (taille en px a 100 %, poids)   (hierarchie demandee : 26 / 19 / 16 / 14 / 14 / 12.5 / 14 / 12)
TYPE_SCALE = {"title": (26, "display-bold"), "section": (19, "semibold"), "card": (16, "semibold"),
              "label": (14, "medium"), "body": (14, "regular"), "small": (12.5, "regular"),
              "button": (14, "semibold"), "badge": (12, "medium"), "mono": (13, "mono"),
              "hero": (30, "display-bold"), "number": (34, "display-bold"), "tiny": (11, "regular")}
_fonts = {}
_families = {}


def _pick_families(root):
    if _families:
        return _families
    try:
        available = set(tkfont.families(root))
    except Exception:
        available = set()

    def first(*names):
        for name in names:
            if name in available:
                return name
        return names[-1]
    _families.update({
        "regular": first("Segoe UI Variable Text", "Segoe UI"),
        "medium": first("Segoe UI Variable Text Semibold", "Segoe UI Semibold"),
        "semibold": first("Segoe UI Variable Display Semib", "Segoe UI Variable Text Semibold", "Segoe UI Semibold"),
        "display-bold": first("Segoe UI Variable Display", "Segoe UI"),
        "mono": first("Cascadia Mono", "Consolas"),
    })
    return _families


_root_ref = {}


def init_fonts(root):
    """Cree (ou met a jour) les polices nommees GLOU_* pour la fenetre racine."""
    root = root.winfo_toplevel()
    while root.master is not None:
        root = root.master
    if _root_ref.get("root") is not root:
        # nouvelle fenetre principale (ex. deux ouvertures dans le meme programme) : on repart de zero
        _root_ref["root"] = root
        _fonts.clear()
        _image_cache.clear()
        _scale_cache.clear()
        _themed.clear()
    families = _pick_families(root)
    for role, (px, weight) in TYPE_SCALE.items():
        family = families[weight]
        options = {"family": family, "size": -S(root, px),
                   "weight": "bold" if weight in ("display-bold",) else "normal"}
        if weight == "medium" and family == "Segoe UI Semibold":
            options["family"] = families["regular"]
        name = "GLOU_" + role
        try:
            if name in _fonts:
                _fonts[name].configure(**options)
            else:
                _fonts[name] = tkfont.Font(root=root, name=name, **options)
        except tk.TclError:
            _fonts[name] = tkfont.Font(root=root, name=name, exists=True)
            _fonts[name].configure(**options)
    return _fonts


def measure_font(f):
    """Objet police capable de mesurer un texte (sans creer une nouvelle police Tk a chaque fois)."""
    return f if isinstance(f, tkfont.Font) else tkfont.Font(font=f)


def font(role):
    """Police nommee d'un role (init_fonts doit avoir ete appele, sinon police de secours)."""
    return _fonts.get("GLOU_" + role) or (theme.FONT, 10)


def style_ttk(root, style, t):
    """Appele par glou_theme.apply : polices et details ttk modernes (champs, barres de defilement...)."""
    init_fonts(root)
    body, label = font("body"), font("label")
    style.configure(".", font=body)
    for name in ("TLabel", "Card.TLabel", "Muted.TLabel", "CardMuted.TLabel", "TCheckbutton", "TRadiobutton",
                 "Card.TCheckbutton", "Tool.TCheckbutton"):
        style.configure(name, font=body)
    style.configure("Title.TLabel", font=font("title"))
    style.configure("Brand.TLabel", font=font("section"))
    style.configure("Section.TLabel", background=t["bg"], foreground=t["text"], font=font("section"))
    style.configure("CardTitle.TLabel", background=t["surface"], foreground=t["text"], font=font("card"))
    style.configure("Small.TLabel", background=t["bg"], foreground=t["muted"], font=font("small"))
    style.configure("CardSmall.TLabel", background=t["surface"], foreground=t["muted"], font=font("small"))
    style.configure("TButton", font=font("button"), padding=(S(root, 14), S(root, 7)))
    style.configure("Accent.TButton", font=font("button"), padding=(S(root, 16), S(root, 7)))
    pad = S(root, 7)
    style.configure("TCombobox", padding=(pad, S(root, 5)), arrowsize=S(root, 12))
    style.configure("TEntry", padding=(pad, S(root, 5)), bordercolor=t["border"], lightcolor=t["surface2"],
                    darkcolor=t["surface2"])
    style.map("TEntry", bordercolor=[("focus", t["accent"])], lightcolor=[("focus", t["accent"])])
    style.map("TCombobox", bordercolor=[("focus", t["accent"])], lightcolor=[("focus", t["accent"])])
    style.configure("TSpinbox", padding=(pad, S(root, 4)), arrowsize=S(root, 11), bordercolor=t["border"])
    root.option_add("*TCombobox*Listbox.font", body)
    # Barres de defilement ttk : fines, sans fleches, pouce arrondi par la couleur.
    for orient in ("Vertical", "Horizontal"):
        style.configure(f"{orient}.TScrollbar", gripcount=0, background=t["surface2"], troughcolor=t["bg"],
                        bordercolor=t["bg"], lightcolor=t["surface2"], darkcolor=t["surface2"],
                        arrowsize=S(root, 10), arrowcolor=t["muted"])
        style.map(f"{orient}.TScrollbar", background=[("active", t["hover"]), ("pressed", t["accent"])])
    style.configure("TScale", background=t["accent"], troughcolor=t["surface2"], bordercolor=t["bg"])
    style.configure("Horizontal.TProgressbar", thickness=S(root, 8))


# ------------------------------------------------------------------ images arrondies (anticrenelees)

_image_cache = {}


def _cache_put(key, value):
    if len(_image_cache) > 600:
        for old in list(_image_cache)[:200]:
            _image_cache.pop(old, None)
    _image_cache[key] = value
    return value


def rounded_pil(w, h, radius, fill, outline=None, width=0, bg=None, shadow=0, shadow_color="#000000",
                shadow_alpha=0.28, gradient=None):
    """Rectangle arrondi anticrenele (image PIL RGBA). shadow = flou de l'ombre en px ; gradient = (c1, c2)."""
    from PIL import Image, ImageDraw, ImageFilter
    k = 3                                                  # sur-echantillonnage
    pad = shadow * 2 if shadow else 0
    W, H = (w + 2 * pad) * k, (h + 2 * pad) * k
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0) if bg is None else _rgba(bg))
    if shadow:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        r, g, b, _ = _rgba(shadow_color)
        ImageDraw.Draw(sh).rounded_rectangle([pad * k, (pad + shadow // 3) * k, (pad + w) * k - 1,
                                              (pad + h + shadow // 3) * k - 1], radius=radius * k,
                                             fill=(r, g, b, int(255 * shadow_alpha)))
        sh = sh.filter(ImageFilter.GaussianBlur(shadow * k / 2))
        base = Image.alpha_composite(base, sh)
    box = [pad * k, pad * k, (pad + w) * k - 1, (pad + h) * k - 1]
    shape = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(shape)
    if gradient:
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rounded_rectangle(box, radius=radius * k, fill=255)
        grad = Image.new("RGBA", (W, H))
        c1, c2 = _rgba(gradient[0]), _rgba(gradient[1])
        gd = ImageDraw.Draw(grad)
        for x in range(W):
            f = x / max(1, W - 1)
            gd.line([(x, 0), (x, H)], fill=tuple(int(c1[i] + (c2[i] - c1[i]) * f) for i in range(4)))
        shape.paste(grad, (0, 0), mask)
        if outline and width:
            draw.rounded_rectangle(box, radius=radius * k, outline=_rgba(outline), width=width * k)
    else:
        draw.rounded_rectangle(box, radius=radius * k, fill=_rgba(fill) if fill else None,
                               outline=_rgba(outline) if outline and width else None, width=width * k if width else 0)
    base = Image.alpha_composite(base, shape)
    return base.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)


def rounded_pil_large(w, h, radius, fill, outline=None, width=0, bg=None, shadow=0, shadow_color="#000000",
                      shadow_alpha=0.28):
    """Meme rendu que rounded_pil pour les GRANDES cartes, 50 a 100 fois plus vite : on dessine une petite carte
    (coins + ombre), puis on l'etire en « 9 morceaux » (coins gardes, bords et centre etires)."""
    from PIL import Image
    pad = shadow * 2 if shadow else 0
    margin = radius + 2 * pad + 6
    if w <= 3 * margin or h <= 3 * margin:
        return rounded_pil(w, h, radius, fill, outline, width, bg, shadow, shadow_color, shadow_alpha)
    small = 2 * margin + 2
    tpl = rounded_pil(small, small, radius, fill, outline, width, bg, shadow, shadow_color, shadow_alpha)
    T = tpl.size[0]
    M = (T - 2) // 2                                   # coin (avec l'ombre) ; il reste 2 px au milieu
    OW, OH = w + 2 * pad, h + 2 * pad
    out = Image.new("RGBA", (OW, OH))
    out.paste(tpl.crop((0, 0, M, M)), (0, 0))
    out.paste(tpl.crop((T - M, 0, T, M)), (OW - M, 0))
    out.paste(tpl.crop((0, T - M, M, T)), (0, OH - M))
    out.paste(tpl.crop((T - M, T - M, T, T)), (OW - M, OH - M))
    out.paste(tpl.crop((M, 0, M + 1, M)).resize((OW - 2 * M, M)), (M, 0))
    out.paste(tpl.crop((M, T - M, M + 1, T)).resize((OW - 2 * M, M)), (M, OH - M))
    out.paste(tpl.crop((0, M, M, M + 1)).resize((M, OH - 2 * M)), (0, M))
    out.paste(tpl.crop((T - M, M, T, M + 1)).resize((M, OH - 2 * M)), (OW - M, M))
    out.paste(tpl.crop((M, M, M + 1, M + 1)).resize((OW - 2 * M, OH - 2 * M)), (M, M))
    return out


def rounded(w, h, radius, fill, outline=None, width=0, bg=None, shadow=0, shadow_color="#000000",
            shadow_alpha=0.28, gradient=None):
    """Meme chose en PhotoImage pour Tkinter (gardee en cache)."""
    from PIL import ImageTk
    w, h = max(2, int(w)), max(2, int(h))
    key = ("r", w, h, radius, fill, outline, width, bg, shadow, shadow_color, shadow_alpha, gradient)
    if key in _image_cache:
        return _image_cache[key]
    return _cache_put(key, ImageTk.PhotoImage(rounded_pil(w, h, radius, fill, outline, width, bg, shadow,
                                                          shadow_color, shadow_alpha, gradient)))


def keyed(w, h, radius, fill, outline, width, key, edge):
    """Rectangle arrondi pour une fenetre a couleur transparente (key) : les bords anticrenelees sont
    melanges a edge (la couleur qui sera derriere) au lieu de key, ce qui evite le halo sombre."""
    from PIL import Image, ImageTk
    cache_key = ("k", int(w), int(h), radius, fill, outline, width, key, edge)
    if cache_key in _image_cache:
        return _image_cache[cache_key]
    shape = rounded_pil(int(w), int(h), radius, fill, outline, width)
    alpha = shape.split()[3]
    base = Image.new("RGBA", shape.size, _rgba(edge))
    image = Image.alpha_composite(base, shape)
    hole = alpha.point(lambda a: 255 if a < 60 else 0)
    image.paste(Image.new("RGBA", shape.size, _rgba(key)), (0, 0), hole)
    return _cache_put(cache_key, ImageTk.PhotoImage(image.convert("RGB")))


def _rgba(color, alpha=255):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4)) + (alpha,)


# ------------------------------------------------------------------ icones (trait, grille 24 x 24)
# Primitives : ("l", x1, y1, x2, y2, ...) ligne brisee ; ("c", cx, cy, r) cercle ; ("d", cx, cy, r) point plein ;
# ("a", cx, cy, r, debut, fin) arc (degres, sens horaire depuis 3 h) ; ("r", x, y, w, h, rayon) rectangle arrondi ;
# ("p", x1, y1, ...) polygone plein ; ("t", cx, cy, texte, taille) petit texte ; ("moon",) croissant.
ICONS = {
    "upload": [("l", 12, 15, 12, 3), ("l", 7, 8, 12, 3, 17, 8), ("l", 21, 15, 21, 19, 19, 21, 5, 21, 3, 19, 3, 15)],
    "download": [("l", 12, 3, 12, 15), ("l", 7, 10, 12, 15, 17, 10), ("l", 21, 15, 21, 19, 19, 21, 5, 21, 3, 19, 3, 15)],
    "folder": [("l", 4, 20, 20, 20, 22, 18, 22, 9, 20, 7, 12, 7, 10, 4, 4, 4, 2, 6, 2, 18, 4, 20)],
    "folder-plus": [("l", 4, 20, 20, 20, 22, 18, 22, 9, 20, 7, 12, 7, 10, 4, 4, 4, 2, 6, 2, 18, 4, 20),
                    ("l", 12, 11, 12, 17), ("l", 9, 14, 15, 14)],
    "play": [("p", 7, 4, 20, 12, 7, 20)],
    "pause": [("p", 6, 4, 10, 4, 10, 20, 6, 20), ("p", 14, 4, 18, 4, 18, 20, 14, 20)],
    "play-circle": [("c", 12, 12, 10), ("p", 10, 8, 16, 12, 10, 16)],
    "back10": [("a", 12, 13, 8, 200, 470), ("l", 4, 5, 4, 10, 9, 10), ("t", 12, 13.5, "10", 7.5)],
    "fwd10": [("a", 12, 13, 8, 70, 340), ("l", 20, 5, 20, 10, 15, 10), ("t", 12, 13.5, "10", 7.5)],
    "prev": [("p", 19, 20, 9, 12, 19, 4), ("l", 5, 19, 5, 5)],
    "next": [("p", 5, 4, 15, 12, 5, 20), ("l", 19, 5, 19, 19)],
    "volume": [("p", 11, 5, 6, 9, 2, 9, 2, 15, 6, 15, 11, 19), ("a", 11, 12, 5, -50, 50), ("a", 11, 12, 9, -50, 50)],
    "mute": [("p", 11, 5, 6, 9, 2, 9, 2, 15, 6, 15, 11, 19), ("l", 22, 9, 16, 15), ("l", 16, 9, 22, 15)],
    "maximize": [("l", 15, 3, 21, 3, 21, 9), ("l", 9, 21, 3, 21, 3, 15), ("l", 21, 3, 14, 10), ("l", 3, 21, 10, 14)],
    "minimize": [("l", 4, 14, 10, 14, 10, 20), ("l", 20, 10, 14, 10, 14, 4), ("l", 14, 10, 21, 3), ("l", 3, 21, 10, 14)],
    "sparkles": [("l", 12, 3, 13.6, 10.4, 21, 12, 13.6, 13.6, 12, 21, 10.4, 13.6, 3, 12, 10.4, 10.4, 12, 3),
                 ("l", 19, 2, 19, 6), ("l", 17, 4, 21, 4), ("l", 5, 18, 5, 22), ("l", 3, 20, 7, 20)],
    "palette": [("c", 12, 12, 9.5), ("d", 7.5, 10.5, 1.4), ("d", 10.5, 7, 1.4), ("d", 15, 7.5, 1.4), ("d", 17, 11.5, 1.4),
                ("c", 12, 16.5, 2)],
    "check": [("l", 20, 6, 9, 17, 4, 12)],
    "x": [("l", 18, 6, 6, 18), ("l", 6, 6, 18, 18)],
    "alert": [("l", 12, 3, 22, 20, 2, 20, 12, 3), ("l", 12, 9, 12, 13.5), ("d", 12, 16.8, 1.2)],
    "info": [("c", 12, 12, 10), ("l", 12, 16, 12, 11.5), ("d", 12, 8, 1.2)],
    "error": [("c", 12, 12, 10), ("l", 15, 9, 9, 15), ("l", 9, 9, 15, 15)],
    "success": [("c", 12, 12, 10), ("l", 16.5, 9, 10.5, 15, 7.5, 12)],
    "question": [("c", 12, 12, 10), ("a", 12, 9.5, 3, 180, 405), ("l", 12, 12.5, 12, 14), ("d", 12, 17, 1.2)],
    "sun": [("c", 12, 12, 4), ("l", 12, 2, 12, 4), ("l", 12, 20, 12, 22), ("l", 2, 12, 4, 12), ("l", 20, 12, 22, 12),
            ("l", 4.9, 4.9, 6.3, 6.3), ("l", 17.7, 17.7, 19.1, 19.1), ("l", 4.9, 19.1, 6.3, 17.7), ("l", 17.7, 6.3, 19.1, 4.9)],
    "moon": [("moon",)],
    "monitor": [("r", 2, 3, 20, 14, 2), ("l", 8, 21, 16, 21), ("l", 12, 17, 12, 21)],
    "plus": [("l", 12, 5, 12, 19), ("l", 5, 12, 19, 12)],
    "minus": [("l", 5, 12, 19, 12)],
    "copy": [("r", 8, 8, 13, 13, 2), ("l", 4, 16, 3, 15, 3, 5, 5, 3, 15, 3, 16, 4)],
    "trash": [("l", 3, 6, 21, 6), ("l", 19, 6, 18, 20, 6, 20, 5, 6), ("l", 8, 6, 8, 4, 16, 4, 16, 6), ("l", 10, 11, 10, 17),
              ("l", 14, 11, 14, 17)],
    "edit": [("l", 16, 4, 20, 8, 8, 20, 3, 21, 4, 16, 16, 4), ("l", 14, 6, 18, 10)],
    "search": [("c", 11, 11, 7), ("l", 21, 21, 16.2, 16.2)],
    "swap": [("l", 8, 3, 4, 7, 8, 11), ("l", 4, 7, 20, 7), ("l", 16, 21, 20, 17, 16, 13), ("l", 20, 17, 4, 17)],
    "arrow-right": [("l", 5, 12, 19, 12), ("l", 12, 5, 19, 12, 12, 19)],
    "star": [("l", 12, 2.5, 14.9, 8.6, 21.5, 9.3, 16.5, 13.8, 17.9, 20.4, 12, 17, 6.1, 20.4, 7.5, 13.8, 2.5, 9.3, 9.1, 8.6, 12, 2.5)],
    "star-fill": [("p", 12, 2.5, 14.9, 8.6, 21.5, 9.3, 16.5, 13.8, 17.9, 20.4, 12, 17, 6.1, 20.4, 7.5, 13.8, 2.5, 9.3, 9.1, 8.6)],
    "pipette": [("l", 3, 21, 3, 18, 12, 9), ("l", 10, 7, 17, 14), ("l", 13.5, 10.5, 18, 6, 19.5, 4.5, 21, 6, 20, 8, 15.5, 12.5)],
    "reset": [("a", 12, 12, 8.5, 200, 520), ("l", 3, 4, 3, 9.5, 8.5, 9.5)],
    "refresh": [("a", 12, 12, 8.5, 20, 340), ("l", 21, 4, 21, 9.5, 15.5, 9.5)],
    "film": [("r", 3, 3, 18, 18, 2), ("l", 7, 3, 7, 21), ("l", 17, 3, 17, 21), ("l", 3, 12, 21, 12), ("l", 3, 7.5, 7, 7.5),
             ("l", 3, 16.5, 7, 16.5), ("l", 17, 7.5, 21, 7.5), ("l", 17, 16.5, 21, 16.5)],
    "captions": [("r", 3, 5, 18, 14, 3), ("l", 7, 15, 10, 15), ("l", 13, 15, 17, 15), ("l", 7, 11, 12, 11), ("l", 15, 11, 17, 11)],
    "sliders": [("l", 4, 21, 4, 14), ("l", 4, 10, 4, 3), ("l", 12, 21, 12, 12), ("l", 12, 8, 12, 3), ("l", 20, 21, 20, 16),
                ("l", 20, 12, 20, 3), ("l", 1, 14, 7, 14), ("l", 9, 8, 15, 8), ("l", 17, 16, 23, 16)],
    "panel": [("r", 3, 3, 18, 18, 2), ("l", 14, 3, 14, 21)],
    "panel-open": [("r", 3, 3, 18, 18, 2), ("l", 14, 3, 14, 21), ("l", 8, 9, 11, 12, 8, 15)],
    "layout": [("r", 3, 3, 18, 18, 2), ("l", 3, 9, 21, 9), ("l", 9, 21, 9, 9)],
    "eye": [("l", 2, 12, 5, 7.5, 12, 5, 19, 7.5, 22, 12, 19, 16.5, 12, 19, 5, 16.5, 2, 12), ("c", 12, 12, 3)],
    "lock": [("r", 4, 11, 16, 11, 2), ("l", 7, 11, 7, 7, 9, 4, 12, 3, 15, 4, 17, 7, 17, 11)],
    "unlock": [("r", 4, 11, 16, 11, 2), ("l", 7, 11, 7, 7, 9, 4, 12, 3, 15, 4, 17, 6)],
    "crop": [("l", 6, 2, 6, 18, 22, 18), ("l", 2, 6, 18, 6, 18, 22)],
    "clock": [("c", 12, 12, 10), ("l", 12, 6, 12, 12, 16, 14)],
    "mic": [("r", 9, 2, 6, 12, 3), ("a", 12, 11, 7, 0, 180), ("l", 12, 18, 12, 22)],
    "type": [("l", 4, 7, 4, 4, 20, 4, 20, 7), ("l", 12, 4, 12, 20), ("l", 9, 20, 15, 20)],
    "chevron-down": [("l", 6, 9, 12, 15, 18, 9)],
    "chevron-up": [("l", 6, 15, 12, 9, 18, 15)],
    "chevron-left": [("l", 15, 6, 9, 12, 15, 18)],
    "chevron-right": [("l", 9, 6, 15, 12, 9, 18)],
    "more": [("d", 5, 12, 1.6), ("d", 12, 12, 1.6), ("d", 19, 12, 1.6)],
    "gauge": [("a", 12, 14, 9, 180, 360), ("l", 12, 14, 16.5, 9.5), ("d", 12, 14, 1.4)],
    "link": [("l", 8.26, 20.26, 12.76, 15.76), ("l", 3.74, 15.74, 8.24, 11.24), ("a", 6, 18, 3.2, 45, 225), ("a", 10.5, 13.5, 3.2, 225, 405),
             ("l", 15.76, 12.76, 20.26, 8.26), ("l", 11.24, 8.24, 15.74, 3.74), ("a", 13.5, 10.5, 3.2, 45, 225), ("a", 18, 6, 3.2, 225, 405)],
    "globe": [("c", 12, 12, 10), ("l", 2, 12, 22, 12), ("a", 12, 12, 10, 0, 360)],
    "languages": [("l", 4, 5, 14, 5), ("l", 9, 3, 9, 5), ("l", 5, 14, 11, 8, 12, 5), ("l", 6, 8, 12, 14),
                  ("l", 13, 21, 17.5, 11, 22, 21), ("l", 14.5, 18, 20.5, 18)],
    "cpu": [("r", 5, 5, 14, 14, 2), ("r", 9, 9, 6, 6, 1), ("l", 9, 2, 9, 5), ("l", 15, 2, 15, 5), ("l", 9, 19, 9, 22),
            ("l", 15, 19, 15, 22), ("l", 2, 9, 5, 9), ("l", 2, 15, 5, 15), ("l", 19, 9, 22, 9), ("l", 19, 15, 22, 15)],
    "file": [("l", 14, 2, 6, 2, 4, 4, 4, 20, 6, 22, 18, 22, 20, 20, 20, 8, 14, 2, 14, 8, 20, 8)],
    "file-text": [("l", 14, 2, 6, 2, 4, 4, 4, 20, 6, 22, 18, 22, 20, 20, 20, 8, 14, 2, 14, 8, 20, 8),
                  ("l", 8, 13, 16, 13), ("l", 8, 17, 16, 17)],
    "music": [("l", 9, 18, 9, 5, 21, 3, 21, 16), ("c", 6, 18, 3), ("c", 18, 16, 3)],
    "image": [("r", 3, 3, 18, 18, 2), ("c", 9, 9, 2), ("l", 21, 15, 16, 10, 5, 21)],
    "zoom-in": [("c", 11, 11, 7), ("l", 21, 21, 16.2, 16.2), ("l", 11, 8, 11, 14), ("l", 8, 11, 14, 11)],
    "zoom-out": [("c", 11, 11, 7), ("l", 21, 21, 16.2, 16.2), ("l", 8, 11, 14, 11)],
    "move": [("l", 12, 2, 12, 22), ("l", 2, 12, 22, 12), ("l", 9, 5, 12, 2, 15, 5), ("l", 9, 19, 12, 22, 15, 19),
             ("l", 5, 9, 2, 12, 5, 15), ("l", 19, 9, 22, 12, 19, 15)],
    "crosshair": [("c", 12, 12, 9), ("l", 12, 1, 12, 6), ("l", 12, 18, 12, 23), ("l", 1, 12, 6, 12), ("l", 18, 12, 23, 12)],
    "share": [("c", 18, 5, 3), ("c", 6, 12, 3), ("c", 18, 19, 3), ("l", 8.6, 13.5, 15.4, 17.5), ("l", 15.4, 6.5, 8.6, 10.5)],
    "layers": [("l", 12, 2, 2, 7, 12, 12, 22, 7, 12, 2), ("l", 2, 12, 12, 17, 22, 12), ("l", 2, 17, 12, 22, 22, 17)],
    "wand": [("l", 4, 20, 15, 9), ("l", 15, 4, 15, 6), ("l", 15, 12, 15, 14), ("l", 19, 8, 21, 8), ("l", 9, 8, 11, 8),
             ("l", 18, 5, 19.5, 3.5), ("l", 18, 11, 19.5, 12.5), ("l", 12, 5, 10.5, 3.5)],
    "save": [("l", 19, 21, 5, 21, 3, 19, 3, 5, 5, 3, 16, 3, 21, 8, 21, 19, 19, 21), ("l", 17, 21, 17, 13, 7, 13, 7, 21),
             ("l", 7, 3, 7, 8, 15, 8)],
    "list": [("l", 8, 6, 21, 6), ("l", 8, 12, 21, 12), ("l", 8, 18, 21, 18), ("d", 3.5, 6, 1.2), ("d", 3.5, 12, 1.2),
             ("d", 3.5, 18, 1.2)],
    "hourglass": [("l", 5, 2, 19, 2), ("l", 5, 22, 19, 22), ("l", 6, 2, 6, 6, 12, 12, 6, 18, 6, 22),
                  ("l", 18, 2, 18, 6, 12, 12, 18, 18, 18, 22)],
    "follow": [("c", 12, 12, 3), ("c", 12, 12, 8), ("l", 12, 1, 12, 4), ("l", 12, 20, 12, 23), ("l", 1, 12, 4, 12),
               ("l", 20, 12, 23, 12)],
    "dot": [("d", 12, 12, 4)],
}


def icon_pil(name, size, color):
    """Icone en image PIL RGBA (taille en px reels)."""
    from PIL import Image, ImageDraw, ImageFont
    k = 4
    big = size * k
    unit = big / 24.0
    stroke = max(1, round(2 * unit * (0.92 if size >= 20 else 1.0)))
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    fill = _rgba(color)

    def P(x, y):
        return (x * unit, y * unit)

    def cap(x, y):
        r = stroke / 2
        cx, cy = P(x, y)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill)
    for part in ICONS.get(name, ICONS["dot"]):
        kind = part[0]
        if kind == "l":
            pts = [P(part[i], part[i + 1]) for i in range(1, len(part), 2)]
            draw.line(pts, fill=fill, width=stroke, joint="curve")
            for i in range(1, len(part), 2):
                cap(part[i], part[i + 1])
        elif kind == "c":
            cx, cy, r = part[1:]
            draw.ellipse([*P(cx - r, cy - r), *P(cx + r, cy + r)], outline=fill, width=stroke)
        elif kind == "d":
            cx, cy, r = part[1:]
            draw.ellipse([*P(cx - r, cy - r), *P(cx + r, cy + r)], fill=fill)
        elif kind == "a":
            cx, cy, r, start, end = part[1:]
            draw.arc([*P(cx - r, cy - r), *P(cx + r, cy + r)], start=start, end=end, fill=fill, width=stroke)
            for angle in (start, end):
                cap(cx + r * math.cos(math.radians(angle)), cy + r * math.sin(math.radians(angle)))
        elif kind == "r":
            x, y, w, h, rad = part[1:]
            draw.rounded_rectangle([*P(x, y), *P(x + w, y + h)], radius=rad * unit, outline=fill, width=stroke)
        elif kind == "p":
            draw.polygon([P(part[i], part[i + 1]) for i in range(1, len(part), 2)], fill=fill)
        elif kind == "t":
            cx, cy, text, px = part[1:]
            f = None
            for candidate in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
                try:
                    f = ImageFont.truetype(candidate, int(px * unit))
                    break
                except OSError:
                    continue
            f = f or ImageFont.load_default()
            draw.text(P(cx, cy), text, font=f, fill=fill, anchor="mm")
        elif kind == "moon":
            mask = Image.new("L", (big, big), 0)
            md = ImageDraw.Draw(mask)
            md.ellipse([*P(3, 3), *P(21, 21)], fill=255)
            md.ellipse([*P(9, -1), *P(25, 15)], fill=0)
            inner = Image.new("L", (big, big), 0)
            idr = ImageDraw.Draw(inner)
            idr.ellipse([P(3, 3)[0] + stroke, P(3, 3)[1] + stroke, P(21, 21)[0] - stroke, P(21, 21)[1] - stroke], fill=255)
            idr.ellipse([P(9, -1)[0] - stroke, P(9, -1)[1] - stroke, P(25, 15)[0] + stroke, P(25, 15)[1] + stroke], fill=0)
            from PIL import ImageChops
            ring = ImageChops.subtract(mask, inner)
            image.paste(Image.new("RGBA", (big, big), fill), (0, 0), ring)
    return image.resize((size, size), Image.LANCZOS)


def icon(name, size, color):
    """Icone PhotoImage pour Tkinter (en cache)."""
    from PIL import ImageTk
    key = ("i", name, int(size), color)
    if key in _image_cache:
        return _image_cache[key]
    return _cache_put(key, ImageTk.PhotoImage(icon_pil(name, int(size), color)))


# ------------------------------------------------------------------ animation et suivi du theme

def animate(widget, duration_ms, step, done=None, frames=None):
    """Appelle step(f) avec f de 0 a 1 (adouci) pendant duration_ms, sans bloquer l'interface."""
    frames = frames or max(3, duration_ms // 16)
    state = {"i": 0, "id": None}

    def tick():
        try:
            if not widget.winfo_exists():
                return
        except Exception:
            return
        state["i"] += 1
        f = min(1.0, state["i"] / frames)
        f = 1 - (1 - f) ** 3                            # ease-out
        step(f)
        if state["i"] < frames:
            state["id"] = widget.after(max(1, duration_ms // frames), tick)
        elif done:
            done()
    tick()
    return state


_themed = []
_registered = {}


def themed(component):
    """Le composant sera redessine (component.retheme(t)) quand la palette change."""
    _themed.append(component)
    if not _registered:
        _registered["ok"] = True
        theme.on_change(_retheme_all)
    return component


def _retheme_all(t):
    alive = []
    for component in _themed:
        try:
            if component.winfo_exists():
                component.retheme(t)
                alive.append(component)
        except Exception:
            pass
    _themed[:] = alive


def parent_bg(widget, default="bg"):
    """Couleur de fond du parent (pour que les coins arrondis se fondent dedans)."""
    try:
        return widget.master.cget("bg") or theme.current()[default]
    except Exception:
        return theme.current()[default]


# ------------------------------------------------------------------ bouton moderne

class Button(tk.Canvas):
    """Bouton arrondi avec icone, survol anime et etats (primary, secondary, ghost, danger, success, ai).
    bg : role du fond qui l'entoure ('bg', 'surface', 'toolbar'...)."""

    VARIANTS = ("primary", "secondary", "ghost", "danger", "success", "ai", "outline")
    align = "center"            # "left" pour les listes deroulantes (Select)

    def __init__(self, master, text="", icon_name=None, command=None, variant="secondary", size="md", bg="bg",
                 tooltip=None, width=None, radius=None, icon_right=False, **kw):
        super().__init__(master, highlightthickness=0, bd=0, cursor="hand2", takefocus=1, **kw)
        self.text, self.icon_name, self.command = text, icon_name, command
        self.variant, self.size, self.bg_role = variant, size, bg
        self.fixed_width, self.icon_right = width, icon_right
        self.radius = radius
        self.state = "normal"
        self.enabled = True
        self._hover = 0.0
        self._anim = None
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Return>", lambda e: self.invoke())
        self.bind("<space>", lambda e: self.invoke())
        self.bind("<FocusIn>", lambda e: self.draw())
        self.bind("<FocusOut>", lambda e: self.draw())
        if tooltip:
            Tooltip(self, tooltip)
        themed(self)
        self.draw()

    # dimensions
    def _metrics(self):
        h = {"sm": 30, "md": 36, "lg": 44, "xl": 52}[self.size]
        icon_px = {"sm": 16, "md": 18, "lg": 20, "xl": 22}[self.size]
        pad = {"sm": 10, "md": 14, "lg": 18, "xl": 22}[self.size]
        return S(self, h), S(self, icon_px), S(self, pad)

    def colors(self, t):
        v = self.variant
        if v == "primary":
            return t["accent"], t["accent_hover"], t["accent_text"], None
        if v == "ai":
            return t["accent"], t["accent_hover"], t["accent_text"], (t["accent"], t["accent2"])
        if v == "danger":
            return t["danger"], theme.mix(t["danger"], t["text"], 0.15), theme.text_on(t["danger"]), None
        if v == "success":
            return t["success"], theme.mix(t["success"], t["text"], 0.15), theme.text_on(t["success"]), None
        if v == "ghost":
            back = t.get(self.bg_role, t["bg"])
            return back, theme.mix(back, t["text"], 0.08), t["text"], None
        if v == "outline":
            back = t.get(self.bg_role, t["bg"])
            return back, theme.mix(back, t["accent"], 0.12), t["text"], None
        return t["button"], t["hover"], t["button_text"], None

    def draw(self):
        t = theme.current()
        h, icon_px, pad = self._metrics()
        back = t.get(self.bg_role, t["bg"])
        f = font("button" if self.size != "sm" else "label")
        if self.align == "left":
            f = font("body") if self.size != "sm" else font("small")
        measure = measure_font(f) if not isinstance(f, tuple) else None
        text = self.text
        text_w = measure.measure(text) if text and measure else len(text) * 8
        gap = S(self, 8) if self.text and self.icon_name else 0
        w = self.fixed_width and S(self, self.fixed_width) or None
        if w and measure and text:
            room = w - 2 * pad - (icon_px + gap if self.icon_name else 0)
            text = ellipsize(text, measure, room)
            text_w = measure.measure(text)
        content = (icon_px if self.icon_name else 0) + gap + text_w
        w = w or (content + 2 * pad if self.text else h)
        self.configure(width=w, height=h, bg=back)
        self.delete("all")
        fill, hover, fg, gradient = self.colors(t)
        if not self.enabled:
            fill, fg, gradient = theme.mix(fill, back, 0.55), theme.mix(fg, back, 0.5), None
        color = theme.mix(fill, hover, self._hover)
        if self.state == "pressed":
            color = theme.mix(hover, t["text"], 0.08)
        outline, width = None, 0
        if self.variant in ("secondary", "outline"):
            outline, width = theme.mix(t["border"], t["accent"], self._hover * 0.6), 1
        if self.focus_displayof() == self and self.enabled:
            outline, width = t["highlight"], 2
        radius = S(self, self.radius if self.radius is not None else (12 if self.size in ("lg", "xl") else 10))
        if gradient and self.enabled:
            g1, g2 = (theme.mix(c, "#FFFFFF", 0.12 * self._hover) for c in gradient)
            self._img = rounded(w, h, radius, None, outline, width, bg=back, gradient=(g1, g2))
        else:
            self._img = rounded(w, h, radius, color, outline, width, bg=back)
        self.create_image(0, 0, image=self._img, anchor="nw")
        x = (w - content) / 2 if self.align == "center" else pad - S(self, 6)
        offset = S(self, 1) if self.state == "pressed" else 0
        if self.icon_name and not self.icon_right:
            self._icon = icon(self.icon_name, icon_px, fg)
            self.create_image(x, h / 2 + offset, image=self._icon, anchor="w")
            x += icon_px + gap
        if self.text:
            self.create_text(x, h / 2 + offset, text=text, fill=fg, font=f, anchor="w")
            x += text_w + gap
        if self.icon_name and self.icon_right:
            self._icon = icon(self.icon_name, icon_px, fg)
            self.create_image(x, h / 2 + offset, image=self._icon, anchor="w")

    def retheme(self, t):
        self.draw()

    def _set_hover(self, inside):
        if not self.enabled:
            return
        target = 1.0 if inside else 0.0
        start = self._hover

        def step(f):
            self._hover = start + (target - start) * f
            self.draw()
        animate(self, 150, step, frames=5)

    def _press(self, _event):
        if self.enabled:
            self.state = "pressed"
            self.draw()

    def _release(self, event):
        if not self.enabled:
            return
        inside = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
        self.state = "normal"
        self.draw()
        if inside:
            self.invoke()

    def invoke(self):
        if self.enabled and self.command:
            self.command()

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        self.configure(cursor="hand2" if enabled else "arrow")
        self.draw()

    def set_text(self, text=None, icon_name=None, variant=None):
        if text is not None:
            self.text = text
        if icon_name is not None:
            self.icon_name = icon_name
        if variant is not None:
            self.variant = variant
        self.draw()


def ellipsize(text, measure, room):
    """Raccourcit text avec « … » pour tenir dans room pixels (police measure)."""
    if measure.measure(text) <= room:
        return text
    while text and measure.measure(text + "…") > room:
        text = text[:-1]
    return text.rstrip() + "…"


def IconButton(master, icon_name, command=None, tooltip=None, size="md", variant="ghost", bg="bg", **kw):
    """Bouton carre ne montrant qu'une icone (avec infobulle)."""
    return Button(master, "", icon_name, command, variant=variant, size=size, bg=bg, tooltip=tooltip, **kw)


# ------------------------------------------------------------------ interrupteur

class Toggle(tk.Canvas):
    """Interrupteur moderne (remplace une case a cocher). variable : tk.BooleanVar."""

    def __init__(self, master, variable=None, command=None, bg="bg", **kw):
        super().__init__(master, highlightthickness=0, bd=0, cursor="hand2", takefocus=1, **kw)
        self.var = variable or tk.BooleanVar(value=False)
        self.command, self.bg_role = command, bg
        self._pos = 1.0 if self.var.get() else 0.0
        self.bind("<Button-1>", lambda e: self.toggle())
        self.bind("<space>", lambda e: self.toggle())
        self.var.trace_add("write", lambda *a: self._follow())
        themed(self)
        self.draw()

    def toggle(self):
        self.var.set(not self.var.get())
        if self.command:
            self.command()

    def _follow(self):
        target = 1.0 if self.var.get() else 0.0
        start = self._pos

        def step(f):
            self._pos = start + (target - start) * f
            self.draw()
        animate(self, 160, step, frames=6)

    def draw(self):
        t = theme.current()
        w, h = S(self, 40), S(self, 22)
        back = t.get(self.bg_role, t["bg"])
        self.configure(width=w, height=h, bg=back)
        self.delete("all")
        track = theme.mix(theme.mix(t["surface2"], t["border"], 0.5), t["accent"], self._pos)
        self._track = rounded(w, h, h // 2, track, bg=back)
        self.create_image(0, 0, image=self._track, anchor="nw")
        knob = h - S(self, 6)
        x = S(self, 3) + (w - knob - S(self, 6)) * self._pos
        self._knob = rounded(knob, knob, knob // 2, "#FFFFFF", bg=None)
        self.create_image(x, S(self, 3), image=self._knob, anchor="nw")

    def retheme(self, t):
        self.draw()


# ------------------------------------------------------------------ selecteur segmente

class Segmented(tk.Canvas):
    """Selecteur segmente : items = [(valeur, libelle, icone ou None)] ; la pastille glisse (180 ms)."""

    def __init__(self, master, items, variable, command=None, bg="bg", segment_width=None, size="md", **kw):
        super().__init__(master, highlightthickness=0, bd=0, cursor="hand2", **kw)
        self.items, self.var, self.command, self.bg_role = items, variable, command, bg
        self.segment_width, self.size = segment_width, size
        self._pos = self._index()
        self._hover = None
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda e: self._set_hover(None))
        self.var.trace_add("write", lambda *a: self._slide())
        themed(self)
        self.draw()

    def _index(self):
        values = [item[0] for item in self.items]
        return float(values.index(self.var.get())) if self.var.get() in values else 0.0

    def _seg(self):
        f = font("label")
        widest = max((measure_font(f).measure(label) for _, label, _ in self.items), default=40)
        return S(self, self.segment_width) if self.segment_width else widest + S(self, 54)

    def draw(self):
        t = theme.current()
        seg, h = self._seg(), S(self, 40 if self.size == "md" else 34)
        w = seg * len(self.items) + S(self, 8)
        back = t.get(self.bg_role, t["bg"])
        self.configure(width=w, height=h, bg=back)
        self.delete("all")
        self._track = rounded(w, h, S(self, 12), t["surface2"], t["border"], 1, bg=back)
        self.create_image(0, 0, image=self._track, anchor="nw")
        pill_x = S(self, 4) + seg * self._pos
        pill = theme.mix(t["accent"], t["surface"], 0.0)
        self._pill = rounded(seg, h - S(self, 8), S(self, 9), pill, bg=None, shadow=0)
        self.create_image(pill_x, S(self, 4), image=self._pill, anchor="nw")
        self._icons = []
        for i, (value, label, icon_name) in enumerate(self.items):
            selected = abs(self._pos - i) < 0.5
            fg = t["accent_text"] if selected else (t["text"] if self._hover == i else t["muted"])
            cx = S(self, 4) + seg * i + seg / 2
            f = font("label")
            tw = measure_font(f).measure(label)
            ip = S(self, 16)
            total = tw + (ip + S(self, 7) if icon_name else 0)
            x = cx - total / 2
            if icon_name:
                image = icon(icon_name, ip, fg)
                self._icons.append(image)
                self.create_image(x, h / 2, image=image, anchor="w")
                x += ip + S(self, 7)
            self.create_text(x, h / 2, text=label, fill=fg, font=f, anchor="w")

    def _click(self, event):
        i = int((event.x - S(self, 4)) // self._seg())
        if 0 <= i < len(self.items):
            self.var.set(self.items[i][0])
            if self.command:
                self.command()

    def _motion(self, event):
        i = int((event.x - S(self, 4)) // self._seg())
        self._set_hover(i if 0 <= i < len(self.items) else None)

    def _set_hover(self, index):
        if index != self._hover:
            self._hover = index
            self.draw()

    def _slide(self):
        target, start = self._index(), self._pos

        def step(f):
            self._pos = start + (target - start) * f
            self.draw()
        animate(self, 180, step, frames=7)

    def retheme(self, t):
        self.draw()


# ------------------------------------------------------------------ carte

class Card(tk.Canvas):
    """Carte arrondie (fond 'surface', bordure fine, ombre douce). Mettre les enfants dans card.body.
    La hauteur suit le contenu ; la largeur suit le pack/grid de la carte."""

    def __init__(self, master, padding=16, radius=14, bg="bg", fill="surface", shadow=True, border=True,
                 stretch=False, **kw):
        super().__init__(master, highlightthickness=0, bd=0, **kw)
        self.stretch = stretch                     # True : le contenu prend toute la hauteur de la carte
        self.bg_role, self.fill_role = bg, fill
        self.pad, self.radius, self.shadow, self.border = padding, radius, shadow, border
        self.body = tk.Frame(self, bd=0, highlightthickness=0)
        self._window = self.create_window(0, 0, window=self.body, anchor="nw")
        self.body.bind("<Configure>", self._fit)
        self.bind("<Configure>", self._resize)
        self._size = (0, 0)
        themed(self)
        self.retheme(theme.current())

    def _fit(self, _event=None):
        if self.stretch:
            return
        h = self.body.winfo_reqheight() + 2 * S(self, self.pad) + S(self, 3 if self.shadow else 0)
        if int(float(self.cget("height"))) != h:
            self.configure(height=h)

    def _resize(self, event):
        p = S(self, self.pad)
        self.coords(self._window, p, p)
        self.itemconfigure(self._window, width=max(1, event.width - 2 * p))
        if self.stretch:
            self.itemconfigure(self._window, height=max(1, event.height - 2 * p - S(self, 3 if self.shadow else 0)))
        self._size = (event.width, event.height)
        # un seul dessin quand la taille ne bouge plus (la mise en page envoie plusieurs tailles de suite)
        if getattr(self, "_draw_job", None):
            self.after_cancel(self._draw_job)
        self._draw_job = self.after(12, self._draw_back)

    def _draw_back(self):
        self._draw_job = None
        t = theme.current()
        w, h = self._size
        if w < 4 or h < 4:
            return
        back = t.get(self.bg_role, t["bg"])
        fill = t.get(self.fill_role, t["surface"])
        s = S(self, 3) if self.shadow else 0          # marge laissee a l'ombre autour de la carte
        image = rounded_pil_large(w - 2 * s, h - 2 * s, S(self, self.radius), fill,
                            t["border"] if self.border else None, 1 if self.border else 0, bg=None,
                            shadow=s, shadow_color=t["shadow"], shadow_alpha=0.22 if t["mode"] == "sombre" else 0.10)
        from PIL import Image, ImageTk
        canvas = Image.new("RGBA", (w, h), _rgba(back))
        # l'image fait (w + 2s) : le rectangle y commence a 2s ; on le place a s dans la carte.
        canvas.alpha_composite(image.crop((s, s, s + w, s + h)))
        self._img = ImageTk.PhotoImage(canvas)
        self.delete("back")
        self.create_image(0, 0, image=self._img, anchor="nw", tags="back")
        self.tag_lower("back")

    def retheme(self, t):
        self.configure(bg=t.get(self.bg_role, t["bg"]))
        self.body.configure(bg=t.get(self.fill_role, t["surface"]))
        self._draw_back()


# ------------------------------------------------------------------ barre de defilement fine

class Scrollbar(tk.Canvas):
    """Barre de defilement fine et arrondie, qui s'elargit au survol. A brancher comme une ttk.Scrollbar :
    widget.configure(yscrollcommand=bar.set) ; bar.command = widget.yview."""

    def __init__(self, master, command=None, orient="vertical", bg="bg", autohide=True, **kw):
        super().__init__(master, highlightthickness=0, bd=0, **kw)
        self.command, self.orient, self.bg_role, self.autohide = command, orient, bg, autohide
        self.first, self.last = 0.0, 1.0
        self._wide = 0.0
        self._drag = None
        size = S(self, 12)
        self.configure(width=size) if orient == "vertical" else self.configure(height=size)
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Enter>", lambda e: self._grow(1.0))
        self.bind("<Leave>", lambda e: self._grow(0.0))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._move)
        self.bind("<ButtonRelease-1>", lambda e: setattr(self, "_drag", None))
        themed(self)

    def set(self, first, last):
        self.first, self.last = float(first), float(last)
        self.draw()

    def _grow(self, target):
        start = self._wide

        def step(f):
            self._wide = start + (target - start) * f
            self.draw()
        animate(self, 150, step, frames=5)

    def draw(self):
        t = theme.current()
        back = t.get(self.bg_role, t["bg"])
        self.configure(bg=back)
        self.delete("all")
        if self.autohide and self.first <= 0.0 and self.last >= 1.0:
            return
        length = self.winfo_height() if self.orient == "vertical" else self.winfo_width()
        thick = S(self, 5) + S(self, 4) * self._wide
        cross = self.winfo_width() if self.orient == "vertical" else self.winfo_height()
        a = self.first * length
        b = max(a + S(self, 28), self.last * length)
        color = theme.mix(theme.mix(t["border"], t["muted"], 0.3), t["accent"], self._wide * 0.6)
        off = (cross - thick) / 2
        if self.orient == "vertical":
            self._img = rounded(thick, b - a, int(thick // 2), color, bg=None)
            self.create_image(off, a, image=self._img, anchor="nw")
        else:
            self._img = rounded(b - a, thick, int(thick // 2), color, bg=None)
            self.create_image(a, off, image=self._img, anchor="nw")

    def _press(self, event):
        length = self.winfo_height() if self.orient == "vertical" else self.winfo_width()
        pos = (event.y if self.orient == "vertical" else event.x) / max(1, length)
        if self.first <= pos <= self.last:
            self._drag = (pos, self.first)
        elif self.command:
            self.command("moveto", max(0.0, pos - (self.last - self.first) / 2))

    def _move(self, event):
        if not self._drag or not self.command:
            return
        length = self.winfo_height() if self.orient == "vertical" else self.winfo_width()
        pos = (event.y if self.orient == "vertical" else event.x) / max(1, length)
        self.command("moveto", max(0.0, self._drag[1] + pos - self._drag[0]))

    def retheme(self, t):
        self.draw()


def bind_wheel(area, target):
    """Molette de la souris : fait defiler target tant que le pointeur est au-dessus de area."""
    def wheel(event):
        target.yview_scroll(int(-event.delta / 120) * 3 if event.delta else 0, "units")
        return "break"

    def enter(_event):
        area.bind_all("<MouseWheel>", wheel)

    def leave(_event):
        area.unbind_all("<MouseWheel>")
    area.bind("<Enter>", enter, add="+")
    area.bind("<Leave>", leave, add="+")


class ScrollArea(tk.Frame):
    """Zone qui defile verticalement (contenu dans .inner) avec la barre fine de GUELAGLOU."""

    def __init__(self, master, bg="bg", **kw):
        super().__init__(master, bd=0, highlightthickness=0, **kw)
        self.bg_role = bg
        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0)
        self.bar = Scrollbar(self, command=self.canvas.yview, bg=bg)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bd=0, highlightthickness=0)
        self._win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        bind_wheel(self, self.canvas)
        themed(self)
        self.retheme(theme.current())

    def retheme(self, t):
        color = t.get(self.bg_role, t["bg"])
        for widget in (self, self.canvas, self.inner):
            widget.configure(bg=color)


# ------------------------------------------------------------------ infobulle

class Tooltip:
    """Infobulle moderne (apparait apres 450 ms)."""

    def __init__(self, widget, text):
        self.widget, self.text, self.win, self.job = widget, text, None, None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event=None):
        self._cancel()
        self.job = self.widget.after(450, self._show)

    def _cancel(self):
        if self.job:
            try:
                self.widget.after_cancel(self.job)
            except Exception:
                pass
            self.job = None

    def _show(self):
        if self.win or not self.text:
            return
        t = theme.current()
        self.win = tk.Toplevel(self.widget)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        back = t["text"] if t["mode"] == "clair" else t["surface2"]
        fg = t["surface"] if t["mode"] == "clair" else t["text"]
        frame = tk.Frame(self.win, bg=back, highlightthickness=1,
                         highlightbackground=theme.mix(back, t["border"], 0.5))
        frame.pack()
        tk.Label(frame, text=self.text, bg=back, fg=fg, font=font("small"), padx=S(self.widget, 9),
                 pady=S(self.widget, 5), wraplength=S(self.widget, 280), justify="left").pack()
        self.win.update_idletasks()
        x = self.widget.winfo_rootx() + self.widget.winfo_width() // 2 - self.win.winfo_width() // 2
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + S(self.widget, 6)
        screen_w = self.widget.winfo_screenwidth()
        x = max(4, min(x, screen_w - self.win.winfo_width() - 4))
        if y + self.win.winfo_height() > self.widget.winfo_screenheight() - 40:
            y = self.widget.winfo_rooty() - self.win.winfo_height() - S(self.widget, 6)
        self.win.geometry(f"+{x}+{y}")
        try:
            self.win.attributes("-alpha", 0.0)
            animate(self.win, 150, lambda f: self.win.attributes("-alpha", f), frames=5)
        except Exception:
            pass

    def _hide(self, _event=None):
        self._cancel()
        if self.win:
            try:
                self.win.destroy()
            except Exception:
                pass
            self.win = None


# ------------------------------------------------------------------ badge

class Badge(tk.Canvas):
    """Petite pastille de texte (horodatage, « Recommandé »...). kind : 'accent', 'muted', 'success'..."""

    def __init__(self, master, text, kind="accent", bg="surface", **kw):
        super().__init__(master, highlightthickness=0, bd=0, **kw)
        self.text, self.kind, self.bg_role = text, kind, bg
        themed(self)
        self.draw()

    def draw(self):
        t = theme.current()
        back = t.get(self.bg_role, t["surface"])
        base = {"accent": t["accent"], "muted": t["muted"], "success": t["success"], "warning": t["warning"],
                "danger": t["danger"], "info": t["info"]}.get(self.kind, t["accent"])
        fill = theme.mix(base, back, 0.84)
        fg = theme.readable(base, fill, 4.5)
        f = font("badge")
        w = measure_font(f).measure(self.text) + S(self, 16)
        h = S(self, 22)
        self.configure(width=w, height=h, bg=back)
        self.delete("all")
        self._img = rounded(w, h, h // 2, fill, bg=back)
        self.create_image(0, 0, image=self._img, anchor="nw")
        self.create_text(w / 2, h / 2, text=self.text, fill=fg, font=f)

    def set(self, text=None, kind=None):
        self.text = text if text is not None else self.text
        self.kind = kind or self.kind
        self.draw()

    def retheme(self, t):
        self.draw()


# ------------------------------------------------------------------ barre de titre Windows 11 assortie

def style_titlebar(window, t=None):
    """Windows 11 : barre de titre sombre ou claire, couleur du fond de GUELAGLOU (sinon : ne fait rien)."""
    import sys
    if sys.platform != "win32":
        return
    t = t or theme.current()
    try:
        import ctypes
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        dark = ctypes.c_int(1 if t["mode"] == "sombre" else 0)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))

        def colorref(color):
            r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
            return ctypes.c_int(r | (g << 8) | (b << 16))
        caption, text = colorref(t["toolbar"]), colorref(t["text"])
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text), ctypes.sizeof(text))
    except Exception:
        pass


def follow_titlebar(window):
    """Garde la barre de titre de window assortie a la palette (et a ses changements)."""
    style_titlebar(window)

    def update(t):
        try:
            if not window.winfo_exists():
                return "oublier"
        except Exception:
            return "oublier"
        style_titlebar(window, t)
    theme.on_change(update)


# ------------------------------------------------------------------ notifications « toast »

_toasts = []


def toast(root, text, kind="success", duration=3200):
    """Notification discrete en bas a droite de la fenetre (glisse et s'efface toute seule)."""
    try:
        t = theme.current()
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        key = "#010203"
        try:
            win.attributes("-transparentcolor", key)
        except tk.TclError:
            key = t["surface"]
        win.configure(bg=key)
        icon_name = {"success": "success", "error": "error", "warning": "alert", "info": "info"}.get(kind, "info")
        color = {"success": t["success"], "error": t["danger"], "warning": t["warning"]}.get(kind, t["info"])
        f = font("body")
        text_w = min(measure_font(f).measure(text), S(root, 340))
        w, h = text_w + S(root, 70), S(root, 50)
        canvas = tk.Canvas(win, width=w, height=h, bg=key, highlightthickness=0, bd=0)
        canvas.pack()
        canvas._img = keyed(w, h, S(root, 14), t["surface"], t["border"], 1, key, t["bg"])
        canvas.create_image(0, 0, image=canvas._img, anchor="nw")
        canvas._bar = rounded(S(root, 4), h - S(root, 18), S(root, 2), color, bg=t["surface"])
        canvas.create_image(S(root, 9), S(root, 9), image=canvas._bar, anchor="nw")
        canvas._icon = icon(icon_name, S(root, 20), color)
        canvas.create_image(S(root, 22), h / 2, image=canvas._icon, anchor="w")
        canvas.create_text(S(root, 50), h / 2, text=text, fill=t["text"], font=f, anchor="w", width=text_w + 4)
        root.update_idletasks()
        index = len(_toasts)
        x = root.winfo_rootx() + root.winfo_width() - w - S(root, 20)
        y_end = root.winfo_rooty() + root.winfo_height() - (h + S(root, 10)) * (index + 1) - S(root, 14)
        y_start = y_end + S(root, 24)
        win.geometry(f"+{x}+{y_start}")
        _toasts.append(win)
        try:
            win.attributes("-alpha", 0.0)
        except tk.TclError:
            pass

        def enter(f):
            win.geometry(f"+{x}+{int(y_start + (y_end - y_start) * f)}")
            try:
                win.attributes("-alpha", 0.97 * f)
            except tk.TclError:
                pass

        def leave():
            def fade(f):
                try:
                    win.attributes("-alpha", 0.97 * (1 - f))
                except tk.TclError:
                    pass
            animate(win, 220, fade, done=close, frames=8)

        def close():
            if win in _toasts:
                _toasts.remove(win)
            try:
                win.destroy()
            except Exception:
                pass
        canvas.bind("<Button-1>", lambda e: close())
        animate(win, 220, enter, frames=8)
        win.after(duration, leave)
        return win
    except Exception:
        return None


# ------------------------------------------------------------------ fenetres de dialogue

KINDS = {"success": ("success", "success"), "error": ("error", "danger"), "warning": ("alert", "warning"),
         "info": ("info", "info"), "question": ("question", "accent")}


class Dim:
    """Voile sombre (et flou si possible) pose sur une fenetre pendant une fenetre modale."""

    def __init__(self, root, blur=True, strength=0.45):
        self.win = None
        self.canvas = None
        try:
            root.update_idletasks()
            x, y, w, h = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
            self.win = tk.Toplevel(root)
            self.win.overrideredirect(True)
            self.win.geometry(f"{w}x{h}+{x}+{y}")
            shown = False
            if blur:
                try:
                    from PIL import ImageGrab, ImageFilter, ImageEnhance, ImageTk
                    shot = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
                    small = shot.resize((max(1, w // 4), max(1, h // 4))).filter(ImageFilter.GaussianBlur(3))
                    shot = ImageEnhance.Brightness(small.resize((w, h))).enhance(1 - strength)
                    self._img = ImageTk.PhotoImage(shot)
                    # Canvas (et pas Label) : on peut y dessiner des confettis (fenetre de reussite).
                    self.canvas = tk.Canvas(self.win, width=w, height=h, highlightthickness=0, bd=0)
                    self.canvas.pack(fill="both", expand=True)
                    self.canvas.create_image(0, 0, image=self._img, anchor="nw")
                    shown = True
                except Exception:
                    shown = False
            if not shown:
                self.win.configure(bg="#000000")
                self.win.attributes("-alpha", strength)
            self.win.attributes("-topmost", True)
        except Exception:
            self.close()

    def close(self):
        if self.win:
            try:
                self.win.destroy()
            except Exception:
                pass
            self.win = None


class Modal(tk.Toplevel):
    """Fenetre modale sans cadre Windows : carte arrondie centree sur la fenetre parente, fond voile.
    Mettre le contenu dans self.body. close(valeur) la ferme ; self.result garde la valeur."""

    def __init__(self, root, width=460, dim=True, blur=True, radius=22, closable=True):
        self.root_window = root.winfo_toplevel()
        self.dim = Dim(self.root_window, blur=blur) if dim else None
        super().__init__(self.root_window)
        self.result = None
        t = theme.current()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        key = "#010203"
        try:
            self.attributes("-transparentcolor", key)
        except tk.TclError:
            key = t["bg"]
        self.key = key
        self.configure(bg=key)
        self.width = S(root, width)
        self.radius = S(root, radius)
        self.canvas = tk.Canvas(self, bg=key, highlightthickness=0, bd=0, width=self.width)
        self.canvas.pack(fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=t["surface"], bd=0, highlightthickness=0)
        self.pad = S(root, 24)
        self._win = self.canvas.create_window(self.pad, self.pad, window=self.body, anchor="nw",
                                              width=self.width - 2 * self.pad)
        self.body.bind("<Configure>", lambda e: self._layout())
        if closable:
            self.bind("<Escape>", lambda e: self.close(None))
        self.protocol("WM_DELETE_WINDOW", lambda: self.close(None))
        self._drag = None
        self.canvas.bind("<ButtonPress-1>", self._start_drag)
        self.canvas.bind("<B1-Motion>", self._do_drag)

    def _start_drag(self, event):
        self._drag = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())

    def _do_drag(self, event):
        if self._drag:
            self.geometry(f"+{event.x_root - self._drag[0]}+{event.y_root - self._drag[1]}")

    def _layout(self):
        t = theme.current()
        h = self.body.winfo_reqheight() + 2 * self.pad
        self.canvas.configure(height=h)
        edge = theme.mix(t["bg"], "#000000", 0.5)            # a peu pres la couleur du voile derriere
        self._img = keyed(self.width, h, self.radius, t["surface"], t["border"], 1, self.key, edge)
        self.canvas.delete("back")
        self.canvas.create_image(0, 0, image=self._img, anchor="nw", tags="back")
        self.canvas.tag_lower("back")

    def show(self, animate_in=True):
        """Centre la carte, l'anime (apparition + leger glissement) et attend sa fermeture."""
        self.update_idletasks()
        self._layout()
        self.update_idletasks()
        root = self.root_window
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        x = root.winfo_rootx() + (root.winfo_width() - w) // 2
        y_end = root.winfo_rooty() + max(10, (root.winfo_height() - h) // 2)
        if animate_in:
            try:
                self.attributes("-alpha", 0.0)
            except tk.TclError:
                pass
            y_start = y_end + S(root, 18)

            def step(f):
                self.geometry(f"+{x}+{int(y_start + (y_end - y_start) * f)}")
                try:
                    self.attributes("-alpha", f)
                except tk.TclError:
                    pass
            self.geometry(f"+{x}+{y_start}")
            animate(self, 220, step, frames=9)
        else:
            self.geometry(f"+{x}+{y_end}")
        self.focus_force()
        try:
            self.grab_set()
        except tk.TclError:
            pass
        self.wait_window()
        return self.result

    def close(self, value=None):
        self.result = value
        try:
            self.grab_release()
        except Exception:
            pass
        if self.dim:
            self.dim.close()
        self.destroy()


def message(root, kind, title, text, details=None, buttons=None, default=None):
    """Fenetre de message moderne. kind : success, error, warning, info, question.
    buttons = [(libelle, variante)] ; renvoie le libelle clique (ou None si fermee par Echap).
    details : texte technique, cache derriere « Afficher les détails techniques »."""
    t = theme.current()
    buttons = buttons or [("OK", "primary")]
    modal = Modal(root, width=480)
    body = modal.body
    icon_name, role = KINDS.get(kind, KINDS["info"])
    color = t[role]
    head = tk.Frame(body, bg=t["surface"])
    head.pack(fill="x")
    badge = tk.Canvas(head, width=S(root, 48), height=S(root, 48), bg=t["surface"], highlightthickness=0, bd=0)
    badge.pack(side="left", anchor="n")
    badge._c = rounded(S(root, 48), S(root, 48), S(root, 24), theme.mix(color, t["surface"], 0.82), bg=t["surface"])
    badge.create_image(0, 0, image=badge._c, anchor="nw")
    badge._i = icon(icon_name, S(root, 24), color)
    badge.create_image(S(root, 24), S(root, 24), image=badge._i)
    words = tk.Frame(head, bg=t["surface"])
    words.pack(side="left", fill="x", expand=True, padx=(S(root, 14), 0))
    tk.Label(words, text=title, bg=t["surface"], fg=t["text"], font=font("section"), anchor="w", justify="left",
             wraplength=S(root, 360)).pack(fill="x")
    tk.Label(words, text=text, bg=t["surface"], fg=t["muted"], font=font("body"), anchor="w", justify="left",
             wraplength=S(root, 360)).pack(fill="x", pady=(S(root, 4), 0))
    if details:
        box = tk.Frame(body, bg=t["surface"])
        box.pack(fill="x", pady=(S(root, 12), 0))
        area = tk.Text(box, height=7, wrap="word", bg=t["surface2"], fg=t["text"], relief="flat", font=font("mono"),
                       padx=S(root, 10), pady=S(root, 8), highlightthickness=0)
        area.insert("1.0", details)
        area.configure(state="disabled")
        shown = {"v": False}

        def toggle():
            shown["v"] = not shown["v"]
            link.set_text(("Masquer" if shown["v"] else "Afficher") + " les détails techniques",
                          "chevron-up" if shown["v"] else "chevron-down")
            if shown["v"]:
                area.pack(fill="x", pady=(S(root, 6), 0))
            else:
                area.pack_forget()
        link = Button(box, "Afficher les détails techniques", "chevron-down", toggle, variant="ghost", size="sm",
                      bg="surface", icon_right=True)
        link.pack(anchor="w")
    row = tk.Frame(body, bg=t["surface"])
    row.pack(fill="x", pady=(S(root, 20), 0))
    first = None
    for label, variant in reversed(buttons):
        b = Button(row, label, None, lambda l=label: modal.close(l), variant=variant, bg="surface")
        b.pack(side="right", padx=(S(root, 8), 0))
        if label == default or (first is None and variant == "primary"):
            first = b
    if first is not None:
        modal.bind("<Return>", lambda e: first.invoke())
    return modal.show()


def ask_long_text(root, title, text, value="", ok="Valider", height=12):
    """Fenetre de saisie sur plusieurs lignes (paroles d'un chant...). Renvoie le texte (peut etre vide) ou None."""
    t = theme.current()
    modal = Modal(root, width=620)
    tk.Label(modal.body, text=title, bg=t["surface"], fg=t["text"], font=font("section"), anchor="w").pack(fill="x")
    tk.Label(modal.body, text=text, bg=t["surface"], fg=t["muted"], font=font("body"), anchor="w", justify="left",
             wraplength=S(root, 560)).pack(fill="x", pady=(S(root, 4), S(root, 10)))
    area = tk.Text(modal.body, height=height, wrap="word", bg=t["surface2"], fg=t["text"], relief="flat",
                   font=font("body"), insertbackground=t["text"], padx=S(root, 8), pady=S(root, 6))
    area.pack(fill="both", expand=True)
    area.insert("1.0", value)
    area.after(50, area.focus_set)
    row = tk.Frame(modal.body, bg=t["surface"])
    row.pack(fill="x", pady=(S(root, 14), 0))
    Button(row, ok, "check", lambda: modal.close(area.get("1.0", "end").strip()), variant="primary",
           bg="surface").pack(side="right")
    Button(row, "Annuler", None, lambda: modal.close(None), bg="surface").pack(side="right", padx=(0, S(root, 8)))
    return modal.show()


def ask_text(root, title, text, value="", ok="Valider"):
    """Petite fenetre de saisie (nom d'une palette...). Renvoie le texte ou None."""
    t = theme.current()
    modal = Modal(root, width=440)
    tk.Label(modal.body, text=title, bg=t["surface"], fg=t["text"], font=font("section"), anchor="w").pack(fill="x")
    tk.Label(modal.body, text=text, bg=t["surface"], fg=t["muted"], font=font("body"), anchor="w", justify="left",
             wraplength=S(root, 380)).pack(fill="x", pady=(S(root, 4), S(root, 10)))
    var = tk.StringVar(value=value)
    entry = ttk.Entry(modal.body, textvariable=var, font=font("body"))
    entry.pack(fill="x")
    entry.select_range(0, "end")
    entry.after(50, entry.focus_set)
    row = tk.Frame(modal.body, bg=t["surface"])
    row.pack(fill="x", pady=(S(root, 18), 0))
    Button(row, ok, "check", lambda: modal.close(var.get().strip() or None), variant="primary", bg="surface").pack(side="right")
    Button(row, "Annuler", None, lambda: modal.close(None), bg="surface").pack(side="right", padx=(0, S(root, 8)))
    modal.bind("<Return>", lambda e: modal.close(var.get().strip() or None))
    return modal.show()


# ------------------------------------------------------------------ curseur (volume, reglages)

class Slider(tk.Canvas):
    """Curseur moderne : piste arrondie, partie remplie a la couleur d'accent, bouton rond qui grossit au survol."""

    def __init__(self, master, from_=0.0, to=1.0, variable=None, command=None, length=120, bg="bg", step=None, **kw):
        super().__init__(master, highlightthickness=0, bd=0, cursor="hand2", takefocus=1, **kw)
        self.from_, self.to, self.command, self.bg_role, self.step = float(from_), float(to), command, bg, step
        self.var = variable or tk.DoubleVar(value=from_)
        self.length = length
        self._hover = 0.0
        self.bind("<Enter>", lambda e: self._grow(1.0))
        self.bind("<Leave>", lambda e: self._grow(0.0))
        self.bind("<Button-1>", self._drag)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<MouseWheel>", self._wheel)
        self.bind("<Left>", lambda e: self.set(self.var.get() - (self.step or (self.to - self.from_) / 20)))
        self.bind("<Right>", lambda e: self.set(self.var.get() + (self.step or (self.to - self.from_) / 20)))
        self.var.trace_add("write", lambda *a: self.draw())
        themed(self)
        self.draw()

    def get(self):
        return float(self.var.get())

    def set(self, value, notify=True):
        value = max(self.from_, min(self.to, float(value)))
        if self.step:
            value = round(value / self.step) * self.step
        self.var.set(value)
        if notify and self.command:
            self.command(value)

    def _grow(self, target):
        start = self._hover

        def step(f):
            self._hover = start + (target - start) * f
            self.draw()
        animate(self, 150, step, frames=5)

    def _drag(self, event):
        w = self.winfo_width()
        pad = S(self, 9)
        f = (event.x - pad) / max(1, w - 2 * pad)
        self.focus_set()
        self.set(self.from_ + max(0.0, min(1.0, f)) * (self.to - self.from_))

    def _wheel(self, event):
        delta = (self.step or (self.to - self.from_) / 20) * (1 if event.delta > 0 else -1)
        self.set(self.var.get() + delta)
        return "break"

    def draw(self):
        t = theme.current()
        w, h = S(self, self.length), S(self, 24)
        back = t.get(self.bg_role, t["bg"])
        self.configure(width=w, height=h, bg=back)
        self.delete("all")
        pad = S(self, 9)
        thick = S(self, 4) + int(S(self, 2) * self._hover)
        f = (self.get() - self.from_) / max(1e-9, self.to - self.from_)
        x = pad + f * (w - 2 * pad)
        self._track = rounded(w - 2 * pad + thick, thick, thick // 2, theme.mix(t["surface2"], t["border"], 0.5), bg=None)
        self.create_image(pad - thick // 2, (h - thick) / 2, image=self._track, anchor="nw")
        if x - pad > 1:
            self._fill = rounded(int(x - pad) + thick, thick, thick // 2, t["progress"], bg=None)
            self.create_image(pad - thick // 2, (h - thick) / 2, image=self._fill, anchor="nw")
        r = S(self, 6) + int(S(self, 2) * self._hover)
        self._knob = rounded(2 * r, 2 * r, r, "#FFFFFF", t["progress"], 2, bg=None)
        self.create_image(x - r, h / 2 - r, image=self._knob, anchor="nw")

    def retheme(self, t):
        self.draw()


# ------------------------------------------------------------------ liste deroulante moderne

class Dropdown:
    """Menu flottant arrondi (options avec coche). options = [(valeur, libelle)] ou [(valeur, libelle, icone)]
    ou [(valeur, libelle, icone ou None, indication)]. L'indication (18/12/2026) s'affiche en petit et en gris a
    droite (ex. ce qui marche pour une langue : « texte · écoute Whisper · voix Piper ») ; la recherche la lit aussi.
    Au-dela de max_rows options : champ de recherche en haut. Se ferme au clic a l'exterieur ou avec Echap."""

    _open = None

    def __init__(self, anchor, options, selected=None, command=None, width=None, title=None, max_rows=12):
        if Dropdown._open is not None:
            Dropdown._open.close()
        Dropdown._open = self
        self.command = command
        t = theme.current()
        root = anchor.winfo_toplevel()
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        key = "#010203"
        try:
            self.win.attributes("-transparentcolor", key)
        except tk.TclError:
            key = t["surface"]
        self.win.configure(bg=key)
        f = font("body")
        measure = measure_font(f)
        row_h = S(root, 34)
        widest = max([measure.measure(o[1]) for o in options] + [measure.measure(title or "")])
        # Indications a droite (4e element des options) : place en plus pour la plus longue.
        small = font("small")
        hint_w = max([measure_font(small).measure(o[3]) for o in options if len(o) > 3 and o[3]] + [0])
        w = width or widest + S(root, 74) + (hint_w + S(root, 24) if hint_w else 0)
        w = max(w, anchor.winfo_width())
        rows = min(len(options), max_rows)
        searchable = len(options) > max_rows          # longue liste : champ de recherche en haut
        top = (S(root, 30) if title else 0) + (S(root, 40) if searchable else 0)
        h = rows * row_h + S(root, 12) + top
        self.canvas = tk.Canvas(self.win, width=w, height=h, bg=key, highlightthickness=0, bd=0)
        self.canvas.pack()
        self._bg = keyed(w, h, S(root, 12), t["surface"], t["border"], 1, key, t["bg"])
        self.canvas.create_image(0, 0, image=self._bg, anchor="nw")
        title_h = S(root, 30) if title else 0
        if title:
            self.canvas.create_text(S(root, 14), S(root, 6) + title_h / 2, text=title, anchor="w", font=font("small"),
                                    fill=t["muted"])
        query = tk.StringVar()
        if searchable:
            box = tk.Frame(self.canvas, bg=t["surface2"], highlightthickness=1, highlightbackground=t["border"],
                           highlightcolor=t["accent"])
            glass = icon("search", S(root, 15), t["muted"])
            self._glass = glass
            tk.Label(box, image=glass, bg=t["surface2"]).pack(side="left", padx=(S(root, 8), S(root, 4)))
            entry = tk.Entry(box, textvariable=query, relief="flat", bd=0, font=f, bg=t["surface2"], fg=t["text"],
                             insertbackground=t["text"])
            entry.pack(side="left", fill="x", expand=True, ipady=S(root, 5))
            self.canvas.create_window(S(root, 10), S(root, 4) + title_h, window=box, anchor="nw", width=w - S(root, 20),
                                      height=S(root, 32))
            placeholder = "Rechercher une langue…" if title and "angue" in title else "Rechercher…"
            hint = tk.Label(box, text=placeholder, font=f, bg=t["surface2"], fg=t["muted"])
            hint.place(x=S(root, 31), rely=0.5, anchor="w")
            hint.bind("<Button-1>", lambda e: entry.focus_set())
            query.trace_add("write", lambda *a: hint.place_forget() if query.get() else
                            hint.place(x=S(root, 31), rely=0.5, anchor="w"))
        inner = tk.Frame(self.canvas, bg=t["surface"])
        self.canvas.create_window(S(root, 6), S(root, 6) + top, window=inner, anchor="nw", width=w - S(root, 12),
                                  height=rows * row_h)
        list_canvas = tk.Canvas(inner, bg=t["surface"], highlightthickness=0, bd=0, height=rows * row_h)
        if len(options) > max_rows:
            # barre placee AVANT la liste : sinon la liste prend toute la largeur et la barre disparait
            bar = Scrollbar(inner, command=list_canvas.yview, bg="surface")
            bar.pack(side="right", fill="y")
            list_canvas.configure(yscrollcommand=bar.set)
            bind_wheel(list_canvas, list_canvas)
        list_canvas.pack(side="left", fill="both", expand=True)
        all_options = list(options)

        def plain(text):
            import unicodedata
            return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
        self._imgs = []
        hover = {"i": None}
        lw = w - S(root, 12) - (S(root, 14) if len(all_options) > max_rows else 0)

        def draw():
            list_canvas.delete("all")
            if not options:
                list_canvas.create_text(lw / 2, row_h, text="Aucun résultat", font=f, fill=t["muted"])
            for i, option in enumerate(options):
                value, label = option[0], option[1]
                icon_name = option[2] if len(option) > 2 else None
                y = i * row_h
                if hover["i"] == i:
                    img = rounded(lw - S(root, 4), row_h - S(root, 4), S(root, 8), t["hover"], bg=t["surface"])
                    self._imgs.append(img)
                    list_canvas.create_image(S(root, 2), y + S(root, 2), image=img, anchor="nw")
                fg = t["hover_text"] if hover["i"] == i else t["text"]
                x = S(root, 12)
                if icon_name:
                    ic = icon(icon_name, S(root, 16), fg)
                    self._imgs.append(ic)
                    list_canvas.create_image(x, y + row_h / 2, image=ic, anchor="w")
                    x += S(root, 24)
                list_canvas.create_text(x, y + row_h / 2, text=label, anchor="w", font=f, fill=fg)
                if len(option) > 3 and option[3]:        # indication grise a droite, avant la coche
                    list_canvas.create_text(lw - S(root, 34), y + row_h / 2, text=option[3], anchor="e", font=small,
                                            fill=fg if hover["i"] == i else t["muted"])
                if value == selected:
                    ic = icon("check", S(root, 16), t["accent"] if hover["i"] != i else fg)
                    self._imgs.append(ic)
                    list_canvas.create_image(lw - S(root, 14), y + row_h / 2, image=ic, anchor="e")
            list_canvas.configure(scrollregion=(0, 0, lw, len(options) * row_h))

        def motion(event):
            i = int(list_canvas.canvasy(event.y) // row_h)
            if 0 <= i < len(options) and i != hover["i"]:
                hover["i"] = i
                draw()

        def click(event):
            i = int(list_canvas.canvasy(event.y) // row_h)
            if 0 <= i < len(options):
                self.close()
                if self.command:
                    self.command(options[i][0])
        list_canvas.bind("<Motion>", motion)
        list_canvas.bind("<Button-1>", click)

        def filtered(*_args):
            words = plain(query.get()).split()
            # on cherche dans le nom ET dans l'indication (« whisper », « piper », « texte »...)
            found = [o for o in all_options
                     if all(word in plain(o[1] + " " + (o[3] if len(o) > 3 and o[3] else "")) for word in words)]
            # les noms qui commencent par le texte tape d'abord (« an » : Anglais avant Français)
            options[:] = sorted(found, key=lambda o: not (words and plain(o[1]).startswith(words[0])))
            hover["i"] = 0 if words and options else None
            list_canvas.yview_moveto(0)
            draw()

        def choose_first(_event=None):
            index = hover["i"] if hover["i"] is not None else 0
            if options:
                self.close()
                if self.command:
                    self.command(options[index][0])
        options = list(options)
        query.trace_add("write", filtered)
        if searchable:
            entry.bind("<Return>", choose_first)
            entry.bind("<Escape>", lambda e: self.close())
        draw()
        if selected is not None:
            values = [o[0] for o in options]
            if selected in values and len(options) > max_rows:
                list_canvas.yview_moveto(max(0, values.index(selected) - 3) / len(options))
        root.update_idletasks()
        x, y = anchor.winfo_rootx(), anchor.winfo_rooty() + anchor.winfo_height() + S(root, 4)
        if y + h > anchor.winfo_screenheight() - 40:
            y = anchor.winfo_rooty() - h - S(root, 4)
        x = max(0, min(x, anchor.winfo_screenwidth() - w - 4))
        self.win.geometry(f"+{x}+{y}")
        self.win.bind("<Escape>", lambda e: self.close())
        self.win.bind("<FocusOut>", lambda e: self.win.after(80, self._focus_check))
        self.win.focus_force()
        if searchable:
            entry.focus_set()                         # on peut taper directement « fra », « ang »…
        try:
            self.win.attributes("-alpha", 0.0)
            animate(self.win, 150, lambda fr: self.win.attributes("-alpha", fr), frames=5)
        except tk.TclError:
            pass

    def _focus_check(self):
        try:
            focus = self.win.focus_get()
        except Exception:
            focus = None
        if focus is None or not str(focus).startswith(str(self.win)):
            self.close()

    def close(self):
        if Dropdown._open is self:
            Dropdown._open = None
        try:
            self.win.destroy()
        except Exception:
            pass


class Select(Button):
    align = "left"
    """Liste deroulante moderne : bouton avec chevron qui ouvre un Dropdown. values = [(valeur, libelle)].
    .get() / .set(valeur) / .current() (index), comme une Combobox. command(valeur) a chaque choix."""

    def __init__(self, master, values, value=None, command=None, bg="bg", width=None, label=None, icon_name=None,
                 size="md", title=None, **kw):
        self.values = list(values)
        self.value = value if value is not None else (self.values[0][0] if self.values else None)
        self.label_prefix, self.on_select, self.title = label, command, title
        super().__init__(master, self._text(), icon_name, self._open_menu, variant="outline", size=size, bg=bg,
                         width=width, icon_right=False, **kw)
        self._chevron = True

    def _text(self):
        label = dict((v[0], v[1]) for v in self.values).get(self.value, "")
        return f"{self.label_prefix} {label}".strip() if self.label_prefix else label

    def draw(self):
        if not hasattr(self, "values"):
            return
        super().draw()
        t = theme.current()
        h = int(float(self.cget("height")))
        w = int(float(self.cget("width")))
        fg = t["muted"] if self.enabled else theme.mix(t["muted"], t.get(self.bg_role, t["bg"]), 0.5)
        self._chev = icon("chevron-down", S(self, 14), fg)
        self.create_image(w - S(self, 12), h / 2, image=self._chev, anchor="e")

    def _metrics(self):
        h, icon_px, pad = super()._metrics()
        return h, icon_px, pad + S(self, 8)

    def _open_menu(self):
        Dropdown(self, self.values, self.value, self._chosen, title=self.title)

    def _chosen(self, value):
        self.set(value)
        if self.on_select:
            self.on_select(value)

    def get(self):
        return self.value

    def set(self, value):
        self.value = value
        self.text = self._text()
        self.draw()

    def current(self, index=None):
        if index is None:
            values = [v[0] for v in self.values]
            return values.index(self.value) if self.value in values else 0
        self.set(self.values[index][0])
        return index

    def set_values(self, values, value=None):
        self.values = list(values)
        self.set(value if value is not None else (self.values[0][0] if self.values else None))
