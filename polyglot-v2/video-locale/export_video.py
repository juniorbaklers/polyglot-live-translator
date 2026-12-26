# GUIDE -- Phase 5 : enregistrer une video traduite avec sous-titres incrustes (+ .srt / .ass).
#  - STYLES        : les 5 styles proposes (Classique, Bilingue, Reseaux sociaux, Bandeau, Minimal).
#                    Chaque reglage est explique dans DEFAUT. Les styles perso sont dans styles_perso.json.
#  - build_cues()  : transforme les phrases traduites en sous-titres a l'ecran (lignes, groupes de mots).
#  - SubtitleRenderer.overlay() : dessine un sous-titre (Pillow) en image transparente.
#  - export_video(): decode la video (PyAV), incruste les sous-titres, encode avec la carte graphique
#                    (NVIDIA h264_nvenc, AMD h264_amf, Windows h264_mf) ou l'encodeur mpeg4 de FFmpeg
#                    en secours. Le son d'origine est recopie sans perte. La video d'origine n'est jamais modifiee.
#  - write_srt() / write_ass() : fichiers de sous-titres.
# Licences : Pillow (MIT-CMU), PyAV (BSD-3) ; libx264 (GPL) n'est PAS utilise.
"""Export video de Polyglot Video : sous-titres incrustes, styles, formats vertical / horizontal."""
import copy
import json
import math
import os
import re
import sys
import threading
from fractions import Fraction
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
CUSTOM_STYLES = APP_DIR / "styles_perso.json"
FONTS_DIR = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"

# Reglages d'un style. Tailles en % de la hauteur d'une video horizontale (largeur pour une verticale).
DEFAUT = {
    "layout": "phrase",        # phrase = 1 a 2 lignes ; bilingue = original au-dessus ; mots = 2 a 4 mots a la fois
    "font": "arialbd.ttf",     # fichier de police de Windows (C:\Windows\Fonts)
    "size": 5.5,               # taille du texte (%)
    "color": "#FFFFFF",        # couleur du texte
    "gradient": False,         # degrade sur le texte (de « color » vers « gradient_color »)
    "gradient_color": "#FFD400",
    "gradient_direction": "vertical",   # vertical / horizontal / diagonal
    "highlight": "#FFD400",    # couleur du mot prononce (style Reseaux sociaux)
    "outline": 8,              # epaisseur du contour (% de la taille du texte ; 0 = aucun)
    "outline_color": "#000000",
    "shadow": 0,               # ombre douce (0 = aucune, 1 a 10 = force)
    "shadow_color": "#000000",
    "background": False,       # bandeau derriere le texte
    "background_color": "#000000",
    "background_opacity": 60,  # % d'opacite du bandeau
    "position": "bas",         # haut / milieu / bas
    "max_chars": 42,           # caracteres maximum par ligne
    "max_lines": 2,            # lignes maximum (au-dela, la phrase est coupee dans le temps)
    "words": 3,                # mots a la fois (style Reseaux sociaux)
    "uppercase": False,        # texte en majuscules
    "original_size": 60,       # taille de la langue d'origine en % du texte traduit (style Bilingue)
    "original_color": "#E5E7EB",
}

STYLES = {
    "Classique": {"layout": "phrase", "font": "arialbd.ttf", "size": 5.5, "outline": 9, "max_chars": 42},
    "Bilingue": {"layout": "bilingue", "font": "arialbd.ttf", "size": 5.2, "outline": 0, "shadow": 6,
                 "max_chars": 40, "original_size": 72},
    "Réseaux sociaux": {"layout": "mots", "font": "arialbd.ttf", "size": 8.5, "outline": 11, "position": "milieu",
                        "words": 3, "uppercase": True, "highlight": "#FFD400", "max_chars": 22},
    "Bandeau": {"layout": "phrase", "font": "arial.ttf", "size": 5.0, "outline": 0, "background": True,
                "background_opacity": 62, "max_chars": 46},
    "Minimal": {"layout": "phrase", "font": "arial.ttf", "size": 3.8, "outline": 0, "shadow": 3, "max_chars": 56,
                "color": "#F3F4F6"},
}

# Polices de secours selon l'ecriture de la langue cible (les polices latines n'ont pas ces caracteres).
SCRIPT_FONTS = {"zh": "msyh.ttc", "ja": "msgothic.ttc", "ko": "malgun.ttf", "hi": "Nirmala.ttc", "am": "ebrima.ttf"}
# Langues ecrites sans espace : coupe des lignes par caractere (meme liste que moteur-local/langues_nllb.SANS_ESPACE).
NO_SPACE_LANGUAGES = {"zh", "zh-hant", "yue", "ja", "th", "lo", "km", "my", "bo", "dz", "shn"}


def full_style(style):
    """Style complet (les reglages absents prennent la valeur de DEFAUT)."""
    result = copy.deepcopy(DEFAUT)
    result.update(style or {})
    return result


def load_styles():
    """Styles proposes + styles enregistres par l'utilisateur."""
    styles = {name: full_style(value) for name, value in STYLES.items()}
    try:
        for name, value in json.loads(CUSTOM_STYLES.read_text(encoding="utf-8")).items():
            styles[name] = full_style(value)
    except (OSError, ValueError):
        pass
    return styles


def save_custom_style(name, style):
    """Enregistre un style perso dans styles_perso.json (a cote du programme)."""
    try:
        data = json.loads(CUSTOM_STYLES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data[name] = {key: style[key] for key in DEFAUT}
    CUSTOM_STYLES.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def available_fonts():
    """Polices .ttf/.ttc presentes dans Windows (pour la liste de choix)."""
    try:
        return sorted(p.name for p in FONTS_DIR.iterdir() if p.suffix.lower() in (".ttf", ".ttc", ".otf"))
    except OSError:
        return []


def find_font(name, language=None):
    """Chemin de la police : police choisie, sinon police adaptee a l'ecriture, sinon une police presente."""
    candidates = []
    if language in SCRIPT_FONTS:
        candidates.append(SCRIPT_FONTS[language])
    candidates += [name, "arialbd.ttf", "arial.ttf", "segoeui.ttf"]
    for candidate in candidates:
        path = FONTS_DIR / candidate
        if path.is_file():
            return str(path)
    # Hors Windows (tests) : DejaVu / Noto.
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if Path(path).is_file():
            return path
    return None


# ------------------------------------------------------------------ decoupage des sous-titres

def is_vertical(width, height):
    return height > width * 1.05


def wrap(text, max_chars, no_space=False):
    """Coupe un texte en lignes d'au plus max_chars caracteres, sans couper les mots."""
    if no_space:
        return [text[i:i + max_chars] for i in range(0, len(text), max_chars)] or [""]
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > max_chars:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}" if line else word
    if line:
        lines.append(line)
    return lines or [""]


def balance(lines, max_chars, no_space=False):
    """Deux lignes de longueur proche (plus agreable a lire qu'une longue + une courte)."""
    if len(lines) != 2 or no_space:
        return lines
    words = " ".join(lines).split()
    best, best_gap = lines, abs(len(lines[0]) - len(lines[1]))
    for cut in range(1, len(words)):
        a, b = " ".join(words[:cut]), " ".join(words[cut:])
        if len(a) <= max_chars and len(b) <= max_chars and abs(len(a) - len(b)) < best_gap:
            best, best_gap = [a, b], abs(len(a) - len(b))
    return best


def build_cues(items, style, width, height, target=None, language=None):
    """Transforme les phrases en sous-titres a l'ecran : [{start, end, lines, original_lines, words}].
    Une phrase trop longue pour max_lines est repartie dans le temps, au prorata du nombre de caracteres.
    Style Reseaux sociaux : groupes de 2 a 4 mots, avec le minutage estime de chaque mot."""
    style = full_style(style)
    vertical = is_vertical(width, height)
    max_chars = min(style["max_chars"], 26) if vertical and style["layout"] != "mots" else style["max_chars"]
    no_space = target in NO_SPACE_LANGUAGES
    cues = []
    for item in items:
        start, end = float(item["start"]), float(item["end"])
        if end <= start:
            end = start + 1.5
        text = (item.get("translation") or item.get("original") or "").strip()
        original = (item.get("original") or "").strip()
        if not text:
            continue
        if style["uppercase"]:
            text = text.upper()
        if style["layout"] == "mots":
            words = list(text) if no_space else text.split()
            size = max(1, int(style["words"]))
            groups = [words[i:i + size] for i in range(0, len(words), size)]
            weights = [sum(len(w) + 1 for w in g) for g in groups]
            total, cursor = sum(weights), start
            for group, weight in zip(groups, weights):
                span = (end - start) * weight / total
                timed, inner = [], cursor
                for word in group:
                    duration = span * (len(word) + 1) / weight
                    timed.append((word, inner, inner + duration))
                    inner += duration
                cues.append({"start": cursor, "end": cursor + span, "lines": [("" if no_space else " ").join(group)],
                             "original_lines": [], "words": timed})
                cursor += span
            continue
        lines = wrap(text, max_chars, no_space)
        per_cue = max(1, int(style["max_lines"]))
        chunks = [lines[i:i + per_cue] for i in range(0, len(lines), per_cue)]
        weights = [sum(len(l) for l in chunk) for chunk in chunks]
        total, cursor = sum(weights) or 1, start
        original_lines = wrap(original, int(max_chars / (style["original_size"] / 100) * 0.9), language in NO_SPACE_LANGUAGES) \
            if style["layout"] == "bilingue" and original and original != text else []
        # Bilingue : les lignes d'origine sont reparties sur les morceaux de la phrase.
        share = math.ceil(len(original_lines) / len(chunks)) if original_lines else 0
        for number, (chunk, weight) in enumerate(zip(chunks, weights)):
            span = (end - start) * weight / total
            cues.append({"start": cursor, "end": cursor + span, "lines": balance(chunk, max_chars, no_space),
                         "original_lines": original_lines[number * share:(number + 1) * share], "words": []})
            cursor += span
    return cues


def cue_at(cues, t):
    """Sous-titre affiche au temps t (ou None)."""
    for index, cue in enumerate(cues):
        if cue["start"] <= t < cue["end"]:
            return index
    return None


# ------------------------------------------------------------------ dessin (Pillow)

def hex_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


class SubtitleRenderer:
    """Dessine les sous-titres pour une taille de video donnee. Les images sont gardees en cache :
    chaque sous-titre (et chaque mot surligne) n'est dessine qu'une fois."""

    def __init__(self, style, width, height, target=None, language=None, margins=None):
        from PIL import ImageFont
        self.style = full_style(style)
        self.width, self.height = width, height
        # margins (rendu_format.text_layout) : zone ou le texte doit rester (zones de securite, image en « ajuster »).
        # None = ancien comportement (inchange).
        self.margins = margins
        self.vertical = is_vertical(width, height)
        unit = width if self.vertical else height
        scale = 1.12 if self.vertical else 1.0
        self.font_px = max(12, int(self.style["size"] / 100 * unit * scale))
        self.font = ImageFont.truetype(find_font(self.style["font"], target), self.font_px)
        small = max(10, int(self.font_px * self.style["original_size"] / 100))
        self.small = ImageFont.truetype(find_font(self.style["font"], language), small)
        self.cache = {}

    def _y(self, block_height):
        if self.margins:
            top, bottom = int(self.height * self.margins["top"]), int(self.height * self.margins["bottom"])
            position = self.style["position"]
            if position == "haut":
                return top
            if position == "milieu":
                return top + (self.height - top - bottom - block_height) // 2
            return self.height - bottom - block_height
        margin = int(self.height * (0.06 if not self.vertical else 0.05))
        position = self.style["position"]
        if position == "haut":
            return margin + (int(self.height * 0.06) if self.vertical else 0)
        if position == "milieu":
            return (self.height - block_height) // 2
        # bas : en vertical, au-dessus des boutons de TikTok / Reels (25 % du bas libres).
        bottom = int(self.height * 0.25) if self.vertical else margin
        return self.height - bottom - block_height

    def overlay(self, cue, word_index=None):
        """Image RGBA (numpy) du sous-titre et sa position (x, y). Cache par (sous-titre, mot surligne)."""
        key = (id(cue), word_index)
        if key not in self.cache:
            if len(self.cache) > 400:
                self.cache.clear()
            self.cache[key] = self._draw(cue, word_index)
        return self.cache[key]

    def _draw(self, cue, word_index, shrink=1.0):
        import numpy as np
        from PIL import Image, ImageDraw, ImageFilter
        s = self.style
        if shrink < 1.0:
            # Texte trop large pour l'image (video verticale, mot tres long) : on reduit la police.
            saved = self.font, self.small, self.font_px
            self.font = self.font.font_variant(size=max(10, int(self.font.size * shrink)))
            self.small = self.small.font_variant(size=max(8, int(self.small.size * shrink)))
            self.font_px = self.font.size
            try:
                return self._draw(cue, word_index)
            finally:
                self.font, self.small, self.font_px = saved
        stroke = int(self.font_px * s["outline"] / 100) if s["outline"] else 0
        rows = [(line, self.small, s["original_color"]) for line in cue["original_lines"]]
        rows += [(line, self.font, s["color"]) for line in cue["lines"]]
        measure = ImageDraw.Draw(Image.new("L", (1, 1)))
        boxes = [measure.textbbox((0, 0), text, font=font, stroke_width=stroke) for text, font, _ in rows]
        gap = int(self.font_px * 0.18)
        heights = [max(b[3] - b[1], int(font.size * 1.05)) for b, (_, font, _) in zip(boxes, rows)]
        widths = [b[2] - b[0] for b in boxes]
        pad_x, pad_y = (int(self.font_px * 0.45), int(self.font_px * 0.22)) if s["background"] else (0, 0)
        blur = int(s["shadow"] * self.font_px / 40) if s["shadow"] else 0
        margin = stroke + blur * 3 + 4
        limit = int(self.width * (0.92 if not self.margins else
                                  max(0.3, 1 - self.margins["left"] - self.margins["right"])))
        if shrink == 1.0 and max(widths) + 2 * pad_x > limit:
            return self._draw(cue, word_index, shrink=limit / (max(widths) + 2 * pad_x) * 0.97)
        block_w = min(self.width, max(widths) + 2 * (pad_x + margin))
        block_h = sum(heights) + gap * (len(rows) - 1) + 2 * (pad_y + margin)
        image = Image.new("RGBA", (block_w, block_h), (0, 0, 0, 0))
        if s["background"]:
            r, g, b = hex_rgb(s["background_color"])
            band = ImageDraw.Draw(image)
            band.rounded_rectangle([margin, margin, block_w - margin, block_h - margin], radius=int(self.font_px * 0.2),
                                   fill=(r, g, b, int(255 * s["background_opacity"] / 100)))
        text_layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(text_layer)
        y = margin + pad_y
        for (text, font, color), box, row_h, row_w in zip(rows, boxes, heights, widths):
            x = (block_w - row_w) // 2 - box[0]
            if cue["words"] and font is self.font and word_index is not None:
                # Style Reseaux sociaux : chaque mot dessine a sa place, le mot prononce en couleur.
                no_space = " " not in text
                cursor = x
                for index, (word, _, _) in enumerate(cue["words"]):
                    fill = s["highlight"] if index == word_index else color
                    draw.text((cursor, y - box[1]), word, font=font, fill=fill, stroke_width=stroke,
                              stroke_fill=s["outline_color"])
                    cursor += draw.textlength(word + ("" if no_space else " "), font=font)
            else:
                draw.text((x, y - box[1]), text, font=font, fill=color, stroke_width=stroke,
                          stroke_fill=s["outline_color"])
            y += row_h + gap
        if s.get("gradient"):
            self._apply_gradient(text_layer, rows, boxes, heights, widths, block_w, margin + pad_y, gap, cue,
                                 word_index)
        if blur:
            alpha = text_layer.getchannel("A").filter(ImageFilter.GaussianBlur(blur))
            shadow = Image.new("RGBA", image.size, hex_rgb(s["shadow_color"]) + (0,))
            shadow.putalpha(alpha.point(lambda v: int(v * 0.85)))
            offset = max(1, blur // 2)
            image.alpha_composite(shadow, (offset, offset))
        image.alpha_composite(text_layer)
        x0 = (self.width - block_w) // 2
        if self.margins:
            left, right = int(self.width * self.margins["left"]), int(self.width * self.margins["right"])
            x0 = left + (self.width - left - right - block_w) // 2
        y0 = max(0, min(self.height - block_h, self._y(block_h)))
        array = np.asarray(image)
        # Partie visible seulement (une police tres grande ne doit pas deborder de l'image).
        array = array[:self.height - y0, :self.width - max(0, x0)]
        return array, max(0, x0), y0

    def _apply_gradient(self, layer, rows, boxes, heights, widths, block_w, y, gap, cue, word_index):
        """Degrade sur le remplissage du texte traduit (le contour garde sa couleur ; le mot prononce aussi)."""
        import numpy as np
        from PIL import Image, ImageDraw
        s = self.style
        mask = Image.new("L", layer.size, 0)
        draw = ImageDraw.Draw(mask)
        top = bottom = None
        left, right = layer.size[0], 0
        for (text, font, _color), box, row_h, row_w in zip(rows, boxes, heights, widths):
            if font is self.font:
                x = (block_w - row_w) // 2 - box[0]
                if cue["words"] and word_index is not None:
                    no_space = " " not in text
                    cursor = x
                    for index, (word, _, _) in enumerate(cue["words"]):
                        if index != word_index:
                            draw.text((cursor, y - box[1]), word, font=font, fill=255)
                        cursor += draw.textlength(word + ("" if no_space else " "), font=font)
                else:
                    draw.text((x, y - box[1]), text, font=font, fill=255)
                top = y if top is None else top
                bottom = y + row_h
                left, right = min(left, x + box[0]), max(right, x + box[0] + row_w)
            y += row_h + gap
        if top is None:
            return
        w, h = layer.size
        xs = np.arange(w, dtype=np.float32)[None, :]
        ys = np.arange(h, dtype=np.float32)[:, None]
        sense = s.get("gradient_direction", "vertical")
        if sense == "horizontal":
            t = (xs - left) / max(1, right - left) + ys * 0
        elif sense == "diagonal":
            t = ((xs - left) / max(1, right - left) + (ys - top) / max(1, bottom - top)) / 2
        else:
            t = (ys - top) / max(1, bottom - top) + xs * 0
        t = np.clip(t, 0, 1)[:, :, None]
        c1 = np.array(hex_rgb(s["color"]), dtype=np.float32)
        c2 = np.array(hex_rgb(s.get("gradient_color") or s["color"]), dtype=np.float32)
        colors = (c1 * (1 - t) + c2 * t).astype(np.uint8)
        fill = Image.fromarray(np.dstack([colors, np.full((h, w, 1), 255, np.uint8)]), "RGBA")
        layer.paste(fill, (0, 0), mask)

    def compose(self, frame, cue, t):
        """Incruste le sous-titre dans une image RGB numpy (modifiee sur place)."""
        import numpy as np
        word_index = None
        if cue["words"]:
            word_index = next((i for i, (_, a, b) in enumerate(cue["words"]) if a <= t < b), len(cue["words"]) - 1)
        patch, x, y = self.overlay(cue, word_index)
        h, w = patch.shape[:2]
        region = frame[y:y + h, x:x + w]
        h, w = region.shape[:2]
        patch = patch[:h, :w]
        alpha = patch[:, :, 3:4].astype(np.uint16)
        region[:] = ((patch[:, :, :3].astype(np.uint16) * alpha + region.astype(np.uint16) * (255 - alpha)) // 255).astype(np.uint8)
        return frame


def preview(frame, items, style, t, target=None, language=None):
    """Image PIL d'apercu : l'image de la video au temps t avec le sous-titre du style choisi.
    Si aucun sous-titre n'est affiche a ce moment, la phrase la plus proche est montree."""
    from PIL import Image
    height, width = frame.shape[:2]
    cues = build_cues(items, style, width, height, target, language)
    frame = frame.copy()
    if cues:
        index = cue_at(cues, t)
        if index is None:
            index = min(range(len(cues)), key=lambda i: abs(cues[i]["start"] - t))
        cue = cues[index]
        moment = t if cue["start"] <= t < cue["end"] else (cue["start"] + cue["end"]) / 2
        SubtitleRenderer(style, width, height, target, language).compose(frame, cue, moment)
    return Image.fromarray(frame)


# ------------------------------------------------------------------ fichiers .srt / .ass

def srt_time(seconds):
    ms = int(round(seconds * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def write_srt(path, items, bilingual=False):
    """Fichier .srt (traduction ; avec bilingual, l'original au-dessus)."""
    with open(path, "w", encoding="utf-8-sig") as handle:
        for number, item in enumerate(items, 1):
            text = item["translation"]
            if bilingual and item.get("original") and item["original"] != text:
                text = f"{item['original']}\n{text}"
            handle.write(f"{number}\n{srt_time(item['start'])} --> {srt_time(item['end'])}\n{text}\n\n")
    return path


def ass_color(value, opacity=100):
    """Couleur au format ASS : &HAABBGGRR (AA = transparence)."""
    r, g, b = hex_rgb(value)
    return f"&H{255 - int(255 * opacity / 100):02X}{b:02X}{g:02X}{r:02X}"


def ass_time(seconds):
    cs = int(round(seconds * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def write_ass(path, items, style, width, height, target=None, language=None):
    """Fichier .ass avec le style choisi (lisible par VLC, mpv, Aegisub, CapCut...)."""
    s = full_style(style)
    renderer_unit = width if is_vertical(width, height) else height
    size = max(12, int(s["size"] / 100 * renderer_unit * (1.12 if is_vertical(width, height) else 1)))
    alignment = {"bas": 2, "milieu": 5, "haut": 8}[s["position"]]
    margin_v = int(height * (0.25 if is_vertical(width, height) and s["position"] == "bas" else 0.06))
    font_name = {"arialbd.ttf": "Arial", "arial.ttf": "Arial", "impact.ttf": "Impact", "segoeuib.ttf": "Segoe UI",
                 "segoeui.ttf": "Segoe UI"}.get(s["font"], Path(s["font"]).stem)
    bold = -1 if s["font"].lower().endswith(("bd.ttf", "b.ttf")) or s["font"] in ("impact.ttf",) else 0
    border_style = 3 if s["background"] else 1
    outline = max(0, int(size * s["outline"] / 100)) if not s["background"] else int(size * 0.25)
    back = ass_color(s["background_color"], s["background_opacity"]) if s["background"] else ass_color(s["shadow_color"], 70)
    outline_colour = back if s["background"] else ass_color(s["outline_color"])
    shadow = 0 if s["background"] else max(0, int(s["shadow"] / 3))
    small = int(size * s["original_size"] / 100)
    lines = ["[Script Info]", "; Cree par Polyglot Video", "ScriptType: v4.00+", f"PlayResX: {width}", f"PlayResY: {height}",
             "WrapStyle: 0", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
             f"Style: Polyglot,{font_name},{size},{ass_color(s['color'])},{ass_color(s['highlight'])},{outline_colour},{back},"
             f"{bold},0,0,0,100,100,0,0,{border_style},{outline},{shadow},{alignment},40,40,{margin_v},1",
             f"Style: Original,{font_name},{small},{ass_color(s['original_color'])},{ass_color(s['highlight'])},{outline_colour},{back},"
             f"0,0,0,0,100,100,0,0,{border_style},{max(0, outline // 2)},{shadow},{alignment},40,40,{margin_v},1",
             "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for cue in build_cues(items, s, width, height, target, language):
        if cue["words"]:
            # Karaoke : \k = duree de chaque mot en centiemes ; le mot passe a la couleur de surlignage.
            text = (" " if target not in NO_SPACE_LANGUAGES else "").join(
                f"{{\\k{max(1, int(round((b - a) * 100)))}}}{w}" for w, a, b in cue["words"])
        else:
            text = r"\N".join(cue["lines"])
            if cue["original_lines"]:
                # Bilingue : original en petit au-dessus ({\rOriginal}), puis la traduction ({\rPolyglot}).
                text = "{\\rOriginal}" + r"\N".join(cue["original_lines"]) + r"\N{\rPolyglot}" + text
        lines.append(f"Dialogue: 0,{ass_time(cue['start'])},{ass_time(cue['end'])},Polyglot,,0,0,0,,{text}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    return path


# ------------------------------------------------------------------ encodage video (PyAV)

# Ordre d'essai : carte NVIDIA, carte AMD, Windows Media Foundation, puis encodeur de FFmpeg (LGPL).
ENCODERS = [
    ("h264_nvenc", "yuv420p", {"preset": "p5", "rc": "vbr", "cq": "21"}, "carte graphique NVIDIA"),
    ("h264_amf", "nv12", {"quality": "quality"}, "carte graphique AMD"),
    ("h264_mf", "nv12", {"hw_encoding": "1"}, "encodeur de Windows"),
    ("h264_mf", "nv12", {}, "encodeur de Windows (logiciel)"),
    ("mpeg4", "yuv420p", {"qscale": "3"}, "encodeur FFmpeg MPEG-4 (plus lent, fichier plus gros)"),
]
_encoder_choice = {}


def pick_encoder(width, height, fps):
    """Premier encodeur qui fonctionne vraiment sur ce PC (essai sur 3 images en memoire)."""
    import io
    import av
    import numpy as np
    key = (width, height)
    if key in _encoder_choice:
        return _encoder_choice[key]
    for name, pix_fmt, options, label in ENCODERS:
        try:
            buffer = io.BytesIO()
            with av.open(buffer, "w", format="mp4") as out:
                stream = out.add_stream(name, rate=int(round(fps)) or 25, options=dict(options))
                stream.width, stream.height, stream.pix_fmt = width, height, pix_fmt
                for i in range(3):
                    frame = av.VideoFrame.from_ndarray(np.full((height, width, 3), 40 * i, np.uint8), format="rgb24")
                    for packet in stream.encode(frame.reformat(format=pix_fmt)):
                        out.mux(packet)
                for packet in stream.encode():
                    out.mux(packet)
            _encoder_choice[key] = (name, pix_fmt, options, label)
            return _encoder_choice[key]
        except Exception:
            continue
    raise RuntimeError("Aucun encodeur video disponible sur ce PC.")


def output_path(video, target, suffix=".mp4"):
    """video.traduit-fr.mp4 (sans ecraser un fichier existant : (2), (3)...).
    Video en ligne (.lien) : le fichier est cree dans Videos\\GUELAGLOU (pas a cote du petit fichier .lien)."""
    video = Path(video)
    if video.suffix.lower() == ".lien":
        folder = Path.home() / "Videos" / "GUELAGLOU"
        folder.mkdir(parents=True, exist_ok=True)
        video = folder / video.stem
    path = video.with_name(f"{video.stem}.traduit-{target}{suffix}")
    number = 2
    while path.exists():
        path = video.with_name(f"{video.stem}.traduit-{target} ({number}){suffix}")
        number += 1
    return path


def rotation_of(frame, stream):
    """Rotation a appliquer (videos de telephone filmees debout, stockees couchees)."""
    angle = getattr(frame, "rotation", None)
    if angle is None:
        try:
            angle = -int(stream.metadata.get("rotate", 0))
        except (TypeError, ValueError):
            angle = 0
    return int(round((angle or 0) / 90)) % 4


def _encode_mix(av, aout, out, track, original, position):
    """Melange un morceau de son d'origine (canaux, n) avec la voix traduite et l'encode. Renvoie la position suivante."""
    mixed = track.mix(original.astype("float32"), position)
    frame = av.AudioFrame.from_ndarray(mixed, format="fltp", layout="stereo")
    frame.sample_rate = 48000
    frame.pts = position
    frame.time_base = Fraction(1, 48000)
    for encoded in aout.encode(frame):
        out.mux(encoded)
    return position + mixed.shape[1]


def export_video(video, items, style, target, language, destination, progress=None, cancel=None, dub=None):
    """Enregistre une nouvelle video MP4 avec les sous-titres incrustes.
    progress(fraction, texte) est appele regulierement ; cancel (threading.Event) arrete proprement.
    dub = {"mode": "fond" | "remplacer" | "ensemble" | "musique"} ajoute la voix traduite (doublage.py) ;
    None = son d'origine copie.
    Renvoie (chemin, encodeur utilise)."""
    import av
    import numpy as np
    progress = progress or (lambda *_: None)
    cancel = cancel or threading.Event()
    track = None
    if dub:
        # 1) Doublage : synthese de toutes les phrases (40 % de la barre), 2) encodage (60 %).
        #    Mode « musique » (Phase 2) : la separation voix / musique (Demucs) prend d'abord 0-20 %.
        import doublage
        whole = progress
        background, base = None, 0.0
        if dub.get("mode") == "musique":
            background = doublage.prepare_background(video, 0, progress=lambda f, t: whole(f * 0.2, t), cancel=cancel)
            base = 0.2
        track = doublage.build_track(items, target, dub.get("mode", "fond"),
                                     progress=lambda f, t: whole(base + f * (0.4 - base), t), cancel=cancel,
                                     background=background, video=video)
        progress = lambda f, t: whole(0.4 + f * 0.6, t)
    destination = Path(destination)
    temporary = destination.with_name(destination.stem + ".en-cours" + destination.suffix)
    source = av.open(str(video))
    try:
        vin = source.streams.video[0]
        vin.thread_type = "AUTO"
        ain = source.streams.audio[0] if source.streams.audio else None
        fps = float(vin.average_rate or vin.guessed_rate or 25)
        duration = (source.duration / 1_000_000) if source.duration else float(vin.duration * vin.time_base) if vin.duration else 0
        rate = max(1, int(round(fps)))
        # Premiere image lue a part : taille, rotation (telephone). Tous les flux doivent exister
        # avant d'ecrire le moindre paquet dans le fichier de sortie.
        with av.open(str(video)) as probe:
            first = next(probe.decode(video=0))
            rotation = rotation_of(first, probe.streams.video[0])
            first_image = first.to_ndarray(format="rgb24")
        if rotation:
            first_image = np.rot90(first_image, rotation)
        height, width = first_image.shape[:2]
        width, height = width - width % 2, height - height % 2          # H.264 : dimensions paires
        name, pix_fmt, options, label = pick_encoder(width, height, fps)
        out = av.open(str(temporary), "w", format="mp4")
        if track is not None and getattr(track, "timbre", False):   # Phase 4 : doublage avec la voix d'origine
            import timbre_voix
            out.metadata["comment"] = getattr(track, "timbre_mention", timbre_voix.MENTION)
        vout = out.add_stream(name, rate=rate, options=dict(options))
        vout.width, vout.height, vout.pix_fmt = width, height, pix_fmt
        vout.bit_rate = int(min(20_000_000, max(2_500_000, width * height * fps * 0.11)))
        vout.time_base = Fraction(1, rate)
        vout.codec_context.time_base = Fraction(1, rate)
        renderer = SubtitleRenderer(style, width, height, target, language)
        cues = build_cues(items, style, width, height, target, language)
        progress(0.0, f"Encodage avec : {label}")
        aout = audio_mode = resampler = None
        last_pts = -1
        mix_pos = None
        if track is not None:
            # Son exporte = son d'origine (ou silence) melange a la voix traduite, en AAC 48 kHz stereo.
            aout, audio_mode = out.add_stream("aac", rate=48000, layout="stereo"), "mix"
            aout.bit_rate = 192_000
            resampler = av.AudioResampler(format="fltp", layout="stereo", rate=48000) if ain is not None else None
        elif ain is not None:
            if ain.codec_context.name in ("aac", "mp3", "alac", "ac3", "eac3", "opus"):
                aout, audio_mode = out.add_stream_from_template(ain), "copy"
            else:
                aout, audio_mode = out.add_stream("aac", rate=ain.codec_context.sample_rate or 48000), "aac"
                aout.bit_rate = 192_000
                resampler = av.AudioResampler(format="fltp", layout="stereo", rate=aout.codec_context.sample_rate)
        streams = [vin] + ([ain] if ain is not None else [])
        last_report = -1.0
        for packet in source.demux(*streams):
            if cancel.is_set():
                raise InterruptedError("Export annule")
            if packet.stream is ain:
                if audio_mode == "copy":
                    if packet.dts is None:
                        continue
                    packet.stream = aout
                    out.mux(packet)
                elif audio_mode == "mix":
                    for frame in packet.decode():
                        if mix_pos is None:
                            mix_pos = max(0, int(round((frame.time or 0.0) * 48000)))
                        frame.pts = None
                        for converted in resampler.resample(frame):
                            mix_pos = _encode_mix(av, aout, out, track, converted.to_ndarray(), mix_pos)
                else:
                    for frame in packet.decode():
                        frame.pts = None
                        for converted in resampler.resample(frame):
                            for encoded in aout.encode(converted):
                                out.mux(encoded)
                continue
            for frame in packet.decode():
                t = float(frame.time) if frame.time is not None else 0.0
                image = frame.to_ndarray(format="rgb24")
                if rotation:
                    image = np.rot90(image, rotation)
                image = np.ascontiguousarray(image[:height, :width])
                index = cue_at(cues, t)
                if index is not None:
                    image = renderer.compose(image, cues[index], t)
                result = av.VideoFrame.from_ndarray(image, format="rgb24").reformat(format=vout.pix_fmt)
                pts = max(last_pts + 1, int(round(t * rate)))
                result.pts, last_pts = pts, pts
                result.time_base = Fraction(1, rate)
                for encoded in vout.encode(result):
                    out.mux(encoded)
                if duration and t - last_report >= 0.5:
                    last_report = t
                    progress(min(0.999, t / duration), f"{int(t)} s / {int(duration)} s — {label}")
        for encoded in vout.encode():
            out.mux(encoded)
        if audio_mode == "mix":
            if resampler is not None:
                for converted in resampler.resample(None):
                    mix_pos = _encode_mix(av, aout, out, track, converted.to_ndarray(), mix_pos or 0)
            else:
                # Video sans son : la voix traduite seule, sur toute la duree.
                position, total = 0, int(max(duration, 1) * 48000)
                while position < total:
                    count = min(4800, total - position)
                    position = _encode_mix(av, aout, out, track, np.zeros((2, count), np.float32), position)
            for encoded in aout.encode():
                out.mux(encoded)
        if audio_mode == "aac":
            for converted in resampler.resample(None):
                for encoded in aout.encode(converted):
                    out.mux(encoded)
            for encoded in aout.encode():
                out.mux(encoded)
        out.close()
        out = None
        os.replace(temporary, destination)
        progress(1.0, "Video enregistree")
        return destination, label
    except BaseException:
        try:
            if "out" in locals() and out is not None:
                out.close()
        except Exception:
            pass
        try:
            temporary.unlink()
        except OSError:
            pass
        raise
    finally:
        source.close()


def grab_frame(video, t):
    """Image RGB (numpy) de la video au temps t, redressee si besoin (pour l'apercu)."""
    import av
    import numpy as np
    if str(video).lower().endswith(".lien"):           # video en ligne : image lue dans le flux
        import source_lien
        opened = source_lien.open_media(video, "video")
    else:
        opened = av.open(str(video))
    with opened as container:
        stream = container.streams.video[0]
        target = max(0.0, float(t))
        container.seek(int(target / stream.time_base), stream=stream, backward=True)
        chosen = None
        for frame in container.decode(stream):
            chosen = frame
            if frame.time is None or frame.time >= target:
                break
        if chosen is None:
            raise RuntimeError("Image introuvable")
        image = chosen.to_ndarray(format="rgb24")
        rotation = rotation_of(chosen, stream)
        if rotation:
            image = np.ascontiguousarray(np.rot90(image, rotation))
        return image
