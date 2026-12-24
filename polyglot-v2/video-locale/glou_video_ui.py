# GUIDE -- composants propres a GUELAGLOU Video (lecteur, frise de lecture, transcription en cartes).
#  - Timeline : frise interactive (partie lue, parties deja traduites, reperes des phrases, curseur rond,
#    heure au survol, clic / glisser pour se deplacer).
#  - TranscriptList : transcription en cartes cliquables, liste virtualisee (seules les cartes visibles
#    sont dessinees : fluide meme avec des milliers de phrases), recherche, copie, modification.
#  - VideoScreen : ecran de la video (zoom, deplacement de l'image, zones de securite, cadre du format
#    de sortie) ; l'image vient du decodeur de polyglot_video.py.
"""Composants du lecteur GUELAGLOU Video."""
import time
import tkinter as tk
import tkinter.font as tkfont
import unicodedata

import glou_theme as theme
import glou_ui as ui
from glou_ui import S, font, measure_font as ui_measure


def clock(seconds):
    s = int(max(0, seconds))
    return f"{s // 3600}:{s % 3600 // 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60:02}:{s % 60:02}"


def fold(text):
    """Texte sans accents ni majuscules (pour la recherche)."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


# ------------------------------------------------------------------ frise de lecture

class Timeline(tk.Canvas):
    """Frise de lecture. on_seek(secondes) au relachement ; on_drag(True/False) pendant le glisser."""

    def __init__(self, master, on_seek, on_drag=None, bg="toolbar"):
        super().__init__(master, highlightthickness=0, bd=0, cursor="hand2", height=1)
        self.on_seek, self.on_drag, self.bg_role = on_seek, on_drag, bg
        self.duration, self.position = 0.0, 0.0
        self.covered, self.segments = [], []
        self._hover, self._hover_x, self._drag = 0.0, None, False
        self._static_key = None
        self.configure(height=S(self, 30))
        self.bind("<Configure>", lambda e: self.redraw(True))
        self.bind("<Enter>", lambda e: self._grow(1.0))
        self.bind("<Leave>", self._leave)
        self.bind("<Motion>", self._motion)
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._move)
        self.bind("<ButtonRelease-1>", self._release)
        ui.themed(self)

    def set_duration(self, duration):
        self.duration = max(0.0, duration)
        self.redraw(True)

    def set_position(self, position):
        if self._drag:
            return
        old = self._px(self.position)
        self.position = position
        if abs(self._px(position) - old) >= 1:
            self.redraw()

    def set_covered(self, covered):
        self.covered = list(covered)
        self.redraw(True)

    def set_segments(self, segments):
        """segments = [(debut, fin)] des phrases (reperes sur la frise)."""
        self.segments = segments
        self.redraw(True)

    def _px(self, seconds):
        pad = S(self, 10)
        return pad + (seconds / self.duration if self.duration else 0) * max(1, self.winfo_width() - 2 * pad)

    def _seconds(self, x):
        pad = S(self, 10)
        return max(0.0, min(1.0, (x - pad) / max(1, self.winfo_width() - 2 * pad))) * self.duration

    def _grow(self, target):
        start = self._hover

        def step(f):
            self._hover = start + (target - start) * f
            self.redraw()
        ui.animate(self, 150, step, frames=5)

    def _leave(self, _event):
        self._hover_x = None
        self._grow(0.0)

    def _motion(self, event):
        self._hover_x = event.x
        self.redraw()

    def _press(self, event):
        self._drag = True
        if self.on_drag:
            self.on_drag(True)
        self.position = self._seconds(event.x)
        self.redraw()

    def _move(self, event):
        self._hover_x = event.x
        self.position = self._seconds(event.x)
        self.redraw()

    def _release(self, event):
        self._drag = False
        if self.on_drag:
            self.on_drag(False)
        self.on_seek(self._seconds(event.x))

    def redraw(self, static=False):
        t = theme.current()
        w, h = self.winfo_width(), self.winfo_height()
        if w < 20:
            return
        back = t.get(self.bg_role, t["toolbar"])
        self.configure(bg=back)
        pad = S(self, 10)
        thick = S(self, 5) + int(S(self, 3) * self._hover)
        y = h / 2 + S(self, 3)
        key = (w, h, thick, t["accent"], t["surface2"], len(self.covered), len(self.segments), self.duration,
               tuple(self.covered[-3:]) if self.covered else ())
        if static or key != self._static_key:
            self._static_key = key
            from PIL import Image, ImageDraw, ImageTk
            k = 2
            image = Image.new("RGBA", (w * k, h * k), ui._rgba(back))
            d = ImageDraw.Draw(image)
            top, bottom = (y - thick / 2) * k, (y + thick / 2) * k
            d.rounded_rectangle([pad * k, top, (w - pad) * k, bottom], radius=thick * k / 2,
                                fill=ui._rgba(theme.mix(t["surface2"], t["border"], 0.6)))
            if self.duration:
                ready = theme.mix(t["accent2"], back, 0.45)
                for a, b in self.covered:
                    d.rectangle([self._px(a) * k, top, self._px(b) * k, bottom], fill=ui._rgba(ready))
                if len(self.segments) < 3000:
                    tick = theme.mix(t["muted"], back, 0.35)
                    last = -10
                    for a, _b in self.segments:
                        x = self._px(a)
                        if x - last >= 3:
                            d.rectangle([x * k, top - 5 * k, x * k + k, top - 2 * k], fill=ui._rgba(tick))
                            last = x
            self._static = ImageTk.PhotoImage(image.resize((w, h), Image.LANCZOS))
        self.delete("all")
        self.create_image(0, 0, image=self._static, anchor="nw")
        x = self._px(self.position)
        if self.duration and x - pad > 1:
            self._played = ui.rounded(int(x - pad) + thick, thick, thick // 2, t["progress"], bg=None)
            self.create_image(pad - thick // 2, y - thick / 2, image=self._played, anchor="nw")
        if self.duration:
            r = S(self, 7) + int(S(self, 2) * self._hover)
            self._knob = ui.rounded(2 * r, 2 * r, r, "#FFFFFF", t["progress"], 3, bg=None,
                                    shadow=S(self, 2), shadow_color="#000000", shadow_alpha=0.25)
            self.create_image(x, y, image=self._knob)
        if self._hover_x is not None and self.duration and self._hover > 0.3:
            label = clock(self._seconds(self._hover_x))
            f = font("tiny")
            tw = ui_measure(f).measure(label) + S(self, 12)
            th = S(self, 16)
            lx = max(tw / 2, min(w - tw / 2, self._hover_x))
            self._tip = ui.rounded(tw, th, th // 2, t["text"], bg=None)
            self.create_image(lx, S(self, 1), image=self._tip, anchor="n")
            self.create_text(lx, S(self, 1) + th / 2, text=label, fill=t["surface"], font=f)

    def retheme(self, t):
        self.redraw(True)


# ------------------------------------------------------------------ transcription en cartes (virtualisee)

# Phase 3 : une couleur par personne qui parle (Personne 1 = bleu, 2 = rose, 3 = vert...).
SPEAKER_COLORS = ["#4F7BFF", "#E0567A", "#2BA672", "#E59A2B", "#8E5CF0", "#1FA3B8", "#C2563B", "#6B7A90"]


class TranscriptList(tk.Frame):
    """Transcription en cartes. app fournit : items (liste de dicts start/end/original/translation),
    show_source (BooleanVar), transcript_click(index), edit_item(index), copy_text(texte)."""

    def __init__(self, master, app, bg="surface"):
        super().__init__(master, bd=0, highlightthickness=0)
        self.app, self.bg_role = app, bg
        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0, cursor="arrow")
        self.bar = ui.Scrollbar(self, command=self._scroll_command, bg=bg)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.heights, self.offsets = [], [0]
        self.layout_width = 0
        self.active, self.hover = None, None
        self.matches, self.match_index = [], -1
        self._imgs = []
        self._actions = []
        self.on_user_scroll = None
        self.canvas.bind("<Configure>", lambda e: self.relayout())
        self.canvas.bind("<Motion>", self._motion)
        self.canvas.bind("<Leave>", lambda e: self._set_hover(None))
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<Double-Button-1>", self._double)
        self.canvas.bind("<MouseWheel>", self._wheel)
        ui.themed(self)
        self.retheme(theme.current())

    # ---- mesures
    def _fonts(self):
        return (ui_measure(font("body")), ui_measure(font("small")), ui_measure(font("badge")))

    def _lines(self, text, measure, width):
        """Nombre de lignes une fois le texte coupe a la largeur width."""
        if width <= 20:
            return 1
        lines, current = 0, ""
        for paragraph in text.split("\n"):
            lines += 1
            current = ""
            for word in paragraph.split(" "):
                trial = f"{current} {word}" if current else word
                if measure.measure(trial) <= width:
                    current = trial
                else:
                    if current:
                        lines += 1
                    current = word
        return max(1, lines)

    def _card_height(self, item, width, fonts):
        body, small, _badge = fonts
        inner = width - S(self, 34)
        h = S(self, 14) + S(self, 22) + S(self, 6)
        h += self._lines(item["translation"], body, inner) * body.metrics("linespace")
        if self.app.show_source.get() and item["original"] != item["translation"]:
            h += S(self, 4) + self._lines(item["original"], small, inner) * small.metrics("linespace")
        return h + S(self, 14)

    def relayout(self, keep=True):
        width = self.canvas.winfo_width()
        if width < 40:
            return
        first = self.canvas.canvasy(0)
        anchor_index = self.index_at(first) if keep and self.offsets[-1] else None
        fonts = self._fonts()
        gap = S(self, 8)
        self.heights = [self._card_height(item, width - S(self, 8), fonts) for item in self.app.items]
        self.offsets = [S(self, 4)]
        for h in self.heights:
            self.offsets.append(self.offsets[-1] + h + gap)
        self.layout_width = width
        total = self.offsets[-1] + S(self, 70)
        self.canvas.configure(scrollregion=(0, 0, width, total))
        if anchor_index is not None and anchor_index < len(self.offsets):
            self.canvas.yview_moveto(self.offsets[anchor_index] / max(1, total))
        self.draw()

    def append(self, index):
        """Ajout d'une phrase a la fin (sans tout recalculer)."""
        if not self.layout_width or index != len(self.heights):
            self.relayout()
            return
        h = self._card_height(self.app.items[index], self.layout_width - S(self, 8), self._fonts())
        self.heights.append(h)
        self.offsets.append(self.offsets[-1] + h + S(self, 8))
        self.canvas.configure(scrollregion=(0, 0, self.layout_width, self.offsets[-1] + S(self, 70)))
        self.draw()

    def index_at(self, y):
        import bisect
        return max(0, min(len(self.heights) - 1, bisect.bisect_right(self.offsets, y) - 1)) if self.heights else 0

    # ---- dessin (seulement les cartes visibles)
    def draw(self):
        t = theme.current()
        c = self.canvas
        c.delete("all")
        self._imgs, self._actions = [], []
        if not self.app.items:
            self._draw_empty(t)
            return
        width = self.canvas.winfo_width()
        top = c.canvasy(0)
        bottom = top + c.winfo_height()
        first = self.index_at(top)
        body_f, small_f, badge_f = font("body"), font("small"), font("badge")
        match_set = set(self.matches)
        current_match = self.matches[self.match_index] if 0 <= self.match_index < len(self.matches) else None
        for index in range(first, len(self.heights)):
            y = self.offsets[index]
            if y > bottom:
                break
            item = self.app.items[index]
            h = self.heights[index]
            active = index == self.active
            hovered = index == self.hover
            past = self.active is not None and index < self.active
            fill = t["current"] if active else (theme.mix(t["surface"], t["accent"], 0.05) if hovered else t["surface"])
            if index in match_set:
                fill = theme.mix(fill, t["warning"], 0.16 if index != current_match else 0.3)
            border = t["accent"] if active else (theme.mix(t["border"], t["accent"], 0.5) if hovered else t["border"])
            card = ui.rounded(width - S(self, 8), h, S(self, 12), fill, border, 1, bg=t["surface"])
            self._imgs.append(card)
            c.create_image(S(self, 2), y, image=card, anchor="nw")
            if active:
                bar = ui.rounded(S(self, 4), h - S(self, 20), S(self, 2), t["accent"], bg=None)
                self._imgs.append(bar)
                c.create_image(S(self, 2) + S(self, 5), y + S(self, 10), image=bar, anchor="nw")
            x = S(self, 18)
            # badge horodatage
            label = clock(item["start"])
            bw = ui_measure(badge_f).measure(label) + S(self, 16)
            bh = S(self, 22)
            badge_fill = t["accent"] if active else theme.mix(t["accent2"], fill, 0.82)
            badge_fg = t["accent_text"] if active else theme.readable(t["accent2"], badge_fill, 4.5)
            badge = ui.rounded(bw, bh, bh // 2, badge_fill, bg=None)
            self._imgs.append(badge)
            by = y + S(self, 12)
            c.create_image(x, by, image=badge, anchor="nw")
            c.create_text(x + bw / 2, by + bh / 2, text=label, fill=badge_fg, font=badge_f)
            after = x + bw + S(self, 8)
            person = item.get("locuteur")
            if person is not None and getattr(self.app, "speakers_visible", lambda: False)():
                # Phase 3 (24/12/2026) : pastille de couleur avec le nom de la personne qui parle.
                # Clic dessus : renommer la personne ou corriger son genre (app.edit_speaker).
                name = item.get("locuteur_nom") or f"Personne {person}"
                color = SPEAKER_COLORS[(int(person) - 1) % len(SPEAKER_COLORS)]
                pill_fill = theme.mix(color, fill, 0.78)
                pw = ui_measure(badge_f).measure(name) + S(self, 16)
                pill = ui.rounded(pw, bh, bh // 2, pill_fill, color, 1, bg=None)
                self._imgs.append(pill)
                c.create_image(after, by, image=pill, anchor="nw")
                c.create_text(after + pw / 2, by + bh / 2, text=name, font=badge_f,
                              fill=theme.readable(color, pill_fill, 4.5))
                self._actions.append((after, by, after + pw, by + bh, "personne", index))
                after += pw + S(self, 8)
            if item.get("modifie"):
                c.create_text(after, by + bh / 2, text="modifiée", anchor="w", font=font("tiny"),
                              fill=t["muted"])
            ty = by + bh + S(self, 6)
            text_color = t["current_text"] if active else (t["muted"] if past else t["text"])
            text_id = c.create_text(x, ty, text=item["translation"], anchor="nw", font=body_f, fill=text_color,
                                    width=width - S(self, 42))
            if self.app.show_source.get() and item["original"] != item["translation"]:
                bbox = c.bbox(text_id)
                oy = (bbox[3] if bbox else ty) + S(self, 4)
                c.create_text(x, oy, text=item["original"], anchor="nw", font=small_f,
                              fill=theme.readable(t["muted"], fill, 4.5), width=width - S(self, 42))
            if hovered:
                self._draw_actions(t, index, width, by, fill)

    def _draw_actions(self, t, index, width, y, fill):
        size = S(self, 26)
        x = width - S(self, 14) - 2 * size - S(self, 4)
        for icon_name, action in (("copy", "copier"), ("edit", "modifier")):
            back = ui.rounded(size, size, S(self, 8), theme.mix(fill, t["text"], 0.06), t["border"], 1, bg=None)
            ic = ui.icon(icon_name, S(self, 14), t["text"])
            self._imgs += [back, ic]
            self.canvas.create_image(x, y - S(self, 2), image=back, anchor="nw")
            self.canvas.create_image(x + size / 2, y - S(self, 2) + size / 2, image=ic)
            self._actions.append((x, y - S(self, 2), x + size, y - S(self, 2) + size, action, index))
            x += size + S(self, 4)

    def _draw_empty(self, t):
        c = self.canvas
        w, h = c.winfo_width(), max(200, c.winfo_height())
        self._empty_icon = ui.icon("captions", S(self, 40), theme.mix(t["muted"], t["surface"], 0.3))
        c.create_image(w / 2, h * 0.36, image=self._empty_icon)
        c.create_text(w / 2, h * 0.36 + S(self, 40), text="La transcription apparaîtra ici", font=font("card"),
                      fill=t["text"])
        c.create_text(w / 2, h * 0.36 + S(self, 66),
                      text="Importez une vidéo : chaque phrase devient une carte.\nCliquez une carte pour aller au passage.",
                      font=font("small"), fill=t["muted"], justify="center")

    # ---- interactions
    def _scroll_command(self, *args):
        self.canvas.yview(*args)
        self._user_scrolled()
        self.draw()

    def _wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120) * 3, "units")
        self._user_scrolled()
        self.draw()
        return "break"

    def _user_scrolled(self):
        if self.on_user_scroll:
            self.on_user_scroll()

    def _set_hover(self, index):
        if index != self.hover:
            self.hover = index
            self.draw()

    def _hit(self, event):
        y = self.canvas.canvasy(event.y)
        if not self.heights:
            return None
        index = self.index_at(y)
        if self.offsets[index] <= y <= self.offsets[index] + self.heights[index]:
            return index
        return None

    def _motion(self, event):
        index = self._hit(event)
        self.canvas.configure(cursor="hand2" if index is not None else "arrow")
        self._set_hover(index)

    def _click(self, event):
        y = self.canvas.canvasy(event.y)
        for x1, y1, x2, y2, action, index in self._actions:
            if x1 <= event.x <= x2 and y1 <= y <= y2:
                if action == "personne":                  # pastille de la personne (Phase 3)
                    self.app.edit_speaker(index)
                elif action == "copier":
                    item = self.app.items[index]
                    text = item["translation"]
                    if self.app.show_source.get() and item["original"] != item["translation"]:
                        text += "\n" + item["original"]
                    self.app.copy_text(text, "Phrase copiée.")
                else:
                    self.app.edit_item(index)
                return
        index = self._hit(event)
        if index is not None:
            self.app.transcript_click(index)

    def _double(self, event):
        index = self._hit(event)
        if index is not None:
            self.app.edit_item(index)

    # ---- suivi de la lecture
    def set_active(self, index, follow=True):
        if index == self.active:
            return
        self.active = index
        if follow and index is not None:
            self.scroll_to(index)
        self.draw()

    def scroll_to(self, index):
        """Garde la carte vers le tiers haut de la liste."""
        if not self.heights or index is None or index >= len(self.heights):
            return
        total = self.offsets[-1] + S(self, 70)
        view = self.canvas.winfo_height()
        target = max(0, self.offsets[index] - view / 3)
        self.canvas.yview_moveto(target / max(1, total))
        self.draw()

    # ---- recherche
    def search(self, query):
        query = fold(query.strip())
        self.matches = []
        if query:
            for index, item in enumerate(self.app.items):
                if query in fold(item["translation"]) or query in fold(item["original"]):
                    self.matches.append(index)
        self.match_index = 0 if self.matches else -1
        if self.matches:
            self.scroll_to(self.matches[0])
        self.draw()
        return len(self.matches)

    def next_match(self, step=1):
        if not self.matches:
            return
        self.match_index = (self.match_index + step) % len(self.matches)
        self.scroll_to(self.matches[self.match_index])

    def retheme(self, t):
        color = t.get(self.bg_role, t["surface"])
        self.configure(bg=color)
        self.canvas.configure(bg=color)
        self.draw()


# ------------------------------------------------------------------ ecran video

SAFE_ZONES = {
    # proportion de la hauteur / largeur masquee par l'interface de la plateforme (haut, bas, gauche, droite)
    "TikTok": (0.10, 0.20, 0.04, 0.12),
    "Instagram Reels": (0.11, 0.20, 0.04, 0.10),
    "YouTube Shorts": (0.10, 0.18, 0.04, 0.12),
    "Générale": (0.05, 0.05, 0.05, 0.05),
}


class VideoScreen(tk.Canvas):
    """Ecran noir de la video : image centree, zoom (molette + Ctrl), deplacement (glisser),
    cadre d'un format de sortie et zones de securite."""

    def __init__(self, master, on_click=None, on_double=None):
        super().__init__(master, highlightthickness=0, bd=0)
        self.on_click, self.on_double = on_click, on_double
        self.zoom, self.pan = 1.0, [0.0, 0.0]
        self.photo = None
        self.frame_ratio = None          # ex. 9/16 : cadre du format de sortie
        self.safe_zone = None            # nom dans SAFE_ZONES
        self.placeholder = True
        self._press = None
        self.image_item = self.create_image(0, 0, anchor="center")
        self.bind("<Configure>", lambda e: self.layout())
        self.bind("<ButtonPress-1>", self._down)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._up)
        self.bind("<Double-Button-1>", lambda e: self.on_double and self.on_double())
        self.bind("<Control-MouseWheel>", self._wheel)
        ui.themed(self)
        self.retheme(theme.current())

    def set_image(self, photo):
        self.photo = photo
        self.placeholder = False
        self.itemconfigure(self.image_item, image=photo)
        self.layout()

    def show_placeholder(self, text=None, icon_name="upload"):
        self.placeholder = True
        self.photo = None
        self.itemconfigure(self.image_item, image="")
        self._placeholder_text = text
        self._placeholder_icon = icon_name
        self.layout()

    def image_box(self):
        """(x, y, largeur, hauteur) de l'image affichee dans l'ecran."""
        if not self.photo:
            return None
        w, h = self.photo.width(), self.photo.height()
        cx = self.winfo_width() / 2 + self.pan[0]
        cy = self.winfo_height() / 2 + self.pan[1]
        return cx - w / 2, cy - h / 2, w, h

    def layout(self):
        t = theme.current()
        self.delete("overlay")
        W, H = self.winfo_width(), self.winfo_height()
        self.coords(self.image_item, W / 2 + self.pan[0], H / 2 + self.pan[1])
        if self.placeholder:
            text = getattr(self, "_placeholder_text", None) or "Importer une vidéo"
            r = S(self, 34)
            self._ph_circle = ui.rounded(2 * r, 2 * r, r, theme.mix(t["accent"], "#05060A", 0.55), bg=None)
            self.create_image(W / 2, H / 2 - S(self, 30), image=self._ph_circle, tags="overlay")
            self._ph_icon = ui.icon(getattr(self, "_placeholder_icon", "upload"), S(self, 28), "#FFFFFF")
            self.create_image(W / 2, H / 2 - S(self, 30), image=self._ph_icon, tags="overlay")
            self.create_text(W / 2, H / 2 + S(self, 22), text=text, fill="#F3F4F6", font=font("section"), tags="overlay",
                             justify="center")
            if not getattr(self, "_placeholder_text", None):
                self.create_text(W / 2, H / 2 + S(self, 50), text="Cliquez ici pour une vidéo de l'ordinateur · ou collez un lien YouTube… avec Ctrl+V",
                                 fill="#9CA3AF", font=font("small"), tags="overlay")
            self.configure(cursor="hand2")
            return
        self.configure(cursor="fleur" if self.zoom > 1.01 else "hand2")
        box = self.image_box()
        if not box:
            return
        x, y, w, h = box
        if self.frame_ratio:
            # cadre du format de sortie (ce qui sera garde) ; le reste est assombri
            if w / h > self.frame_ratio:
                fw, fh = h * self.frame_ratio, h
            else:
                fw, fh = w, w / self.frame_ratio
            fx, fy = x + (w - fw) / 2, y + (h - fh) / 2
            for rect in ((x, y, fx, y + h), (fx + fw, y, x + w, y + h), (fx, y, fx + fw, fy), (fx, fy + fh, fx + fw, y + h)):
                if rect[2] - rect[0] > 0.5 and rect[3] - rect[1] > 0.5:
                    self.create_rectangle(*rect, fill="#000000", stipple="gray50", outline="", tags="overlay")
            self.create_rectangle(fx, fy, fx + fw, fy + fh, outline=t["accent"], width=2, tags="overlay")
            x, y, w, h = fx, fy, fw, fh
        if self.safe_zone:
            top, bottom, left, right = SAFE_ZONES.get(self.safe_zone, SAFE_ZONES["Générale"])
            self.create_rectangle(x + w * left, y + h * top, x + w * (1 - right), y + h * (1 - bottom),
                                  outline="#FBBF24", width=1, dash=(6, 4), tags="overlay")
            self.create_text(x + w * left + S(self, 6), y + h * top + S(self, 4), anchor="nw",
                             text=f"Zone sûre · {self.safe_zone}", fill="#FBBF24", font=font("tiny"), tags="overlay")

    # ---- zoom et deplacement
    def set_zoom(self, zoom):
        self.zoom = max(1.0, min(4.0, zoom))
        if self.zoom <= 1.0:
            self.pan = [0.0, 0.0]
        self.event_generate("<<ZoomChanged>>")
        self.layout()

    def _wheel(self, event):
        self.set_zoom(self.zoom * (1.15 if event.delta > 0 else 1 / 1.15))
        return "break"

    def _down(self, event):
        self._press = (event.x, event.y, list(self.pan), time.monotonic())

    def _drag(self, event):
        if not self._press or self.zoom <= 1.01 or not self.photo:
            return
        x0, y0, pan, _ = self._press
        w, h = self.photo.width(), self.photo.height()
        limit_x = max(0, (w - self.winfo_width()) / 2)
        limit_y = max(0, (h - self.winfo_height()) / 2)
        self.pan = [max(-limit_x, min(limit_x, pan[0] + event.x - x0)), max(-limit_y, min(limit_y, pan[1] + event.y - y0))]
        self.layout()

    def _up(self, event):
        if not self._press:
            return
        x0, y0, _pan, started = self._press
        self._press = None
        moved = abs(event.x - x0) + abs(event.y - y0)
        if moved < 6 and self.on_click:
            self.on_click()

    def retheme(self, t):
        self.configure(bg=t["video"])
        self.layout()
