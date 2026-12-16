# GUIDE -- fenetre « Apparence » de GUELAGLOU (remplace l'ancienne ; l'ancienne reste dans glou_theme.py en secours).
#  - AppearanceDialog : mode Clair / Sombre / Automatique (selecteur segmente), grille adaptative de cartes
#    de palettes (apercu miniature de l'interface, pastilles, coche, survol anime), import / export JSON,
#    restauration par defaut, palettes personnelles (modifier, dupliquer, exporter, supprimer).
#  - ThemeEditor : « Créer mon thème » -> 12 couleurs modifiables (EDITABLE de glou_theme), pour le mode
#    sombre et pour le mode clair, apercu en temps reel et verification de lisibilite.
#  - ColorPicker : selecteur de couleurs (carre teinte/saturation, HEX, RVB, TSL, pipette, historique, favoris).
"""Fenetres Apparence, Créer mon thème et sélecteur de couleurs de GUELAGLOU."""
import colorsys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, ttk

import glou_theme as theme
import glou_ui as ui
from glou_ui import S, font, measure_font as ui_measure


# ------------------------------------------------------------------ apercu miniature d'une interface

def preview_pil(t, w, h, radius=10):
    """Miniature de l'interface GUELAGLOU Video dessinee avec les couleurs t (image PIL RGBA)."""
    from PIL import Image, ImageDraw
    k = 2
    W, H = w * k, h * k
    image = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], radius=radius * k, fill=255)
    layer = Image.new("RGBA", (W, H), ui._rgba(t["bg"]))
    d = ImageDraw.Draw(layer)
    bar = int(H * 0.16)
    d.rectangle([0, 0, W, bar], fill=ui._rgba(t["toolbar"]))
    d.rounded_rectangle([int(W * 0.03), int(bar * 0.25), int(W * 0.03) + bar // 2, int(bar * 0.75)],
                        radius=bar // 6, fill=ui._rgba(t["accent"]))
    d.rounded_rectangle([int(W * 0.72), int(bar * 0.25), int(W * 0.96), int(bar * 0.75)], radius=bar // 4,
                        fill=ui._rgba(t["accent"]))
    d.rounded_rectangle([int(W * 0.48), int(bar * 0.25), int(W * 0.68), int(bar * 0.75)], radius=bar // 4,
                        fill=ui._rgba(t["button"]))
    top, bottom = bar + int(H * 0.06), H - int(H * 0.07)
    split = int(W * 0.6)
    d.rounded_rectangle([int(W * 0.03), top, split - int(W * 0.015), bottom], radius=6 * k, fill=(5, 6, 10, 255))
    d.rounded_rectangle([int(W * 0.18), bottom - int(H * 0.17), split - int(W * 0.17), bottom - int(H * 0.11)],
                        radius=3 * k, fill=(240, 240, 240, 230))
    right = split + int(W * 0.015)
    rows = 3
    row_h = (bottom - top - (rows - 1) * 4 * k) // rows
    for i in range(rows):
        y = top + i * (row_h + 4 * k)
        fill = t["current"] if i == 1 else t["surface"]
        d.rounded_rectangle([right, y, W - int(W * 0.03), y + row_h], radius=5 * k, fill=ui._rgba(fill),
                            outline=ui._rgba(t["border"]), width=k)
        if i == 1:
            d.rectangle([right, y + 3 * k, right + 2 * k, y + row_h - 3 * k], fill=ui._rgba(t["accent"]))
        text = t["current_text"] if i == 1 else t["text"]
        d.rounded_rectangle([right + 6 * k, y + row_h * 0.25, right + (W - right) * 0.55, y + row_h * 0.25 + 3 * k],
                            radius=k, fill=ui._rgba(t["accent2"]))
        d.rounded_rectangle([right + 6 * k, y + row_h * 0.55, W - int(W * 0.08), y + row_h * 0.55 + 3 * k],
                            radius=k, fill=ui._rgba(text))
    image.paste(layer, (0, 0), mask)
    border = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(border).rounded_rectangle([0, 0, W - 1, H - 1], radius=radius * k, outline=ui._rgba(t["border"]),
                                             width=k)
    image = Image.alpha_composite(image, border)
    return image.resize((w, h), Image.LANCZOS)


# ------------------------------------------------------------------ carte de palette selectionnable

class PaletteCard(tk.Canvas):
    """Carte selectionnable : apercu de l'interface, nom, pastilles, coche ; actions au survol."""

    W, H = 236, 168

    def __init__(self, master, dialog, name):
        super().__init__(master, highlightthickness=0, bd=0, cursor="hand2", takefocus=1)
        self.dialog, self.name = dialog, name
        self.width_px = None                       # largeur reelle choisie par la grille
        self._hover, self._pop = 0.0, 1.0
        self._actions = []
        self.bind("<Enter>", lambda e: self._animate_hover(1.0))
        self.bind("<Leave>", lambda e: self._animate_hover(0.0))
        self.bind("<Button-1>", self._click)
        self.bind("<Return>", lambda e: self.dialog.choose(self.name))
        self.bind("<space>", lambda e: self.dialog.choose(self.name))
        self.bind("<FocusIn>", lambda e: self.draw())
        self.bind("<FocusOut>", lambda e: self.draw())
        self._preview_key = None
        self.tooltip = None
        self.draw()

    def selected(self):
        return self.name == self.dialog.palette

    def _animate_hover(self, target):
        start = self._hover

        def step(f):
            self._hover = start + (target - start) * f
            self.draw()
        ui.animate(self, 150, step, frames=5)

    def pop(self):
        """Petite animation de la coche quand la carte devient selectionnee."""
        def step(f):
            self._pop = 0.4 + 0.6 * f
            self.draw()
        ui.animate(self, 200, step, frames=7)

    def draw(self):
        t = theme.current()
        w, h = self.width_px or S(self, self.W), S(self, self.H)
        back = t["surface"]
        self.configure(width=w, height=h, bg=back)
        self.delete("all")
        selected = self.selected()
        lift = S(self, 2) * self._hover
        border = t["accent"] if selected else theme.mix(t["border"], t["accent"], 0.55 * self._hover)
        width = 2 if selected else 1
        fill = theme.mix(t["surface"], t["accent"], 0.06 if selected else 0.03 * self._hover)
        if self.focus_displayof() == self:
            border, width = t["highlight"], 2
        self._card = ui.rounded(w - S(self, 6), h - S(self, 8), S(self, 14), fill, border, width, bg=None,
                                shadow=S(self, 3) if (self._hover > 0.05 or selected) else 0,
                                shadow_color=t["shadow"], shadow_alpha=0.18 + 0.12 * self._hover)
        offset = -S(self, 6) if (self._hover > 0.05 or selected) else 0
        self.create_image(S(self, 3) + offset, S(self, 3) + offset - lift, image=self._card, anchor="nw")
        # apercu miniature (dans le mode affiche)
        pt, tones, custom = self.dialog.info(self.name)
        pw, ph = w - S(self, 30), S(self, 86)
        key = (self.name, pt["mode"], pw, ph, pt["accent"], pt["bg"], pt["current"])
        if key != self._preview_key:
            from PIL import ImageTk
            self._preview = ImageTk.PhotoImage(preview_pil(pt, pw, ph, radius=S(self, 9)))
            self._preview_key = key
        self.create_image(S(self, 12), S(self, 12) - lift, image=self._preview, anchor="nw")
        # nom + pastilles
        y_name = S(self, 12) + ph + S(self, 16) - lift
        self.create_text(S(self, 14), y_name, text=self.name, anchor="w", font=font("label"),
                         fill=t["text"] if selected or self._hover > 0.5 else t["text"])
        self._dots = []
        y_dots = y_name + S(self, 21)
        for i, tone in enumerate(tones):
            r = S(self, 7)
            dot = ui.rounded(2 * r, 2 * r, r, tone, theme.mix(tone, t["text"], 0.25), 1, bg=None)
            self._dots.append(dot)
            self.create_image(S(self, 14) + i * (2 * r + S(self, 5)), y_dots - r, image=dot, anchor="nw")
        if custom:
            self._badge = ui.rounded(S(self, 44), S(self, 18), S(self, 9), theme.mix(t["accent2"], t["surface"], 0.8), bg=None)
            self.create_image(w - S(self, 16), y_name, image=self._badge, anchor="e")
            self.create_text(w - S(self, 38), y_name, text="Perso", font=font("tiny"),
                             fill=theme.readable(t["accent2"], theme.mix(t["accent2"], t["surface"], 0.8), 4.5))
        # coche de selection
        if selected:
            r = int(S(self, 12) * self._pop)
            cx, cy = w - S(self, 24), S(self, 22) - lift
            self._check_bg = ui.rounded(2 * r, 2 * r, r, t["accent"], t["surface"], 2, bg=None)
            self.create_image(cx - r, cy - r, image=self._check_bg, anchor="nw")
            self._check = ui.icon("check", max(6, int(r * 1.2)), t["accent_text"])
            self.create_image(cx, cy, image=self._check)
        # actions au survol
        self._actions = []
        if self._hover > 0.6:
            names = [("copy", "Dupliquer pour personnaliser", "dupliquer")]
            if custom:
                names = [("edit", "Modifier", "modifier"), ("copy", "Dupliquer", "dupliquer"),
                         ("download", "Exporter (JSON)", "exporter"), ("trash", "Supprimer", "supprimer")]
            size = S(self, 26)
            x = w - S(self, 14) - size * len(names) - S(self, 4) * (len(names) - 1)
            y = y_dots - size // 2
            self._action_imgs = []
            for icon_name, tip, action in names:
                bg_img = ui.rounded(size, size, S(self, 8), t["surface2"], t["border"], 1, bg=None)
                ic = ui.icon(icon_name, S(self, 15), t["danger"] if action == "supprimer" else t["text"])
                self._action_imgs += [bg_img, ic]
                self.create_image(x, y, image=bg_img, anchor="nw")
                self.create_image(x + size / 2, y + size / 2, image=ic)
                self._actions.append((x, y, x + size, y + size, action, tip))
                x += size + S(self, 4)

    def _click(self, event):
        self.focus_set()
        for x1, y1, x2, y2, action, _tip in self._actions:
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self.dialog.card_action(self.name, action)
                return
        self.dialog.choose(self.name)


class NewThemeCard(tk.Canvas):
    """Carte « Créer mon thème » (bordure en pointilles)."""

    def __init__(self, master, command):
        super().__init__(master, highlightthickness=0, bd=0, cursor="hand2")
        self.command, self._hover = command, 0.0
        self.width_px = None
        self.bind("<Button-1>", lambda e: command())
        self.bind("<Enter>", lambda e: self._set(1.0))
        self.bind("<Leave>", lambda e: self._set(0.0))
        self.draw()

    def _set(self, v):
        self._hover = v
        self.draw()

    def draw(self):
        t = theme.current()
        w, h = self.width_px or S(self, PaletteCard.W), S(self, PaletteCard.H)
        self.configure(width=w, height=h, bg=t["surface"])
        self.delete("all")
        color = theme.mix(t["border"], t["accent"], 0.4 + 0.6 * self._hover)
        self.create_rectangle(S(self, 4), S(self, 4), w - S(self, 4), h - S(self, 6), outline=color, dash=(6, 4), width=2)
        r = S(self, 22)
        self._circle = ui.rounded(2 * r, 2 * r, r, theme.mix(t["accent"], t["surface"], 0.85 - 0.25 * self._hover), bg=None)
        self.create_image(w / 2 - r, h / 2 - r - S(self, 12), image=self._circle, anchor="nw")
        self._plus = ui.icon("plus", S(self, 22), t["accent"])
        self.create_image(w / 2, h / 2 - S(self, 12), image=self._plus)
        self.create_text(w / 2, h / 2 + S(self, 26), text="Créer mon thème", font=font("label"), fill=t["text"])
        self.create_text(w / 2, h / 2 + S(self, 46), text="12 couleurs à votre goût", font=font("small"), fill=t["muted"])


# ------------------------------------------------------------------ fenetre Apparence

class AppearanceDialog:
    """Fenetre « Apparence » : mode, palettes (fournies et personnelles), themes JSON."""

    _open = None

    def __init__(self, root):
        if AppearanceDialog._open is not None:
            try:
                AppearanceDialog._open.win.deiconify()
                AppearanceDialog._open.win.lift()
                AppearanceDialog._open.win.focus_force()
                return
            except Exception:
                AppearanceDialog._open = None
        AppearanceDialog._open = self
        self.root = root
        ui.init_fonts(root)
        shown = theme.current()
        self.palette = shown["palette"]
        self.win = tk.Toplevel(root)
        self.win.title(f"{theme.APP_NAME} — Apparence")
        self.win.transient(root)
        self.win.minsize(S(root, 640), S(root, 520))
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w, h = min(S(root, 1080), sw - 80), min(S(root, 820), sh - 100)
        self.win.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 20)}")
        try:
            self.win.iconbitmap(str(theme.ROOT / "video-locale" / "glou.ico"))
        except Exception:
            pass
        theme.paint(self.win, bg="bg")
        ui.follow_titlebar(self.win)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.bind("<Escape>", lambda e: self.close())

        outer = tk.Frame(self.win)
        theme.paint(outer, bg="bg")
        outer.pack(fill="both", expand=True, padx=S(root, 24), pady=(S(root, 20), S(root, 16)))
        # en-tete
        head = tk.Frame(outer)
        theme.paint(head, bg="bg")
        head.pack(fill="x")
        words = tk.Frame(head)
        theme.paint(words, bg="bg")
        words.pack(side="left", fill="x", expand=True)
        theme.paint(tk.Label(words, text="Apparence", font=font("title"), anchor="w"), bg="bg", fg="text").pack(fill="x")
        theme.paint(tk.Label(words, text="Choisissez une palette et un mode : le changement s'applique tout de suite "
                                         "à toutes les fenêtres de GUELAGLOU et il est mémorisé.",
                             font=font("body"), anchor="w", justify="left", wraplength=S(root, 560)),
                    bg="bg", fg="muted").pack(fill="x", pady=(S(root, 2), 0))
        tools = tk.Frame(head)
        theme.paint(tools, bg="bg")
        tools.pack(side="right", anchor="n")
        ui.IconButton(tools, "reset", self.reset, "Restaurer l'apparence par défaut (Nuit corail, sombre)",
                      variant="secondary").pack(side="right", padx=(S(root, 8), 0))
        ui.Button(tools, "Exporter", "download", self.export_current, size="md",
                  tooltip="Enregistrer la palette affichée dans un fichier .json").pack(side="right", padx=(S(root, 8), 0))
        ui.Button(tools, "Importer", "upload", self.import_file, size="md",
                  tooltip="Ajouter un thème GUELAGLOU depuis un fichier .json").pack(side="right")
        # mode
        mode_row = tk.Frame(outer)
        theme.paint(mode_row, bg="bg")
        mode_row.pack(fill="x", pady=(S(root, 18), S(root, 6)))
        theme.paint(tk.Label(mode_row, text="Mode", font=font("section"), anchor="w"), bg="bg", fg="text").pack(side="left")
        self.mode = tk.StringVar(value=theme.load_prefs()["mode"])
        ui.Segmented(mode_row, [("clair", "Clair", "sun"), ("sombre", "Sombre", "moon"), ("auto", "Automatique", "monitor")],
                     self.mode, command=self.mode_changed).pack(side="left", padx=(S(root, 18), 0))
        self.mode_hint = tk.Label(mode_row, font=font("small"), anchor="w")
        theme.paint(self.mode_hint, bg="bg", fg="muted")
        self.mode_hint.pack(side="left", padx=(S(root, 14), 0))
        # grille des palettes (dans une carte qui defile)
        frame = ui.Card(outer, padding=0, radius=16, shadow=False)
        frame.pack(fill="both", expand=True, pady=(S(root, 12), 0))
        frame.bind("<Configure>", lambda e: self.area.place(x=S(root, 2), y=S(root, 2), width=e.width - S(root, 4),
                                                             height=e.height - S(root, 4)), add="+")
        self.area = ui.ScrollArea(frame, bg="surface")
        self.area.inner.configure(padx=S(root, 16), pady=S(root, 10))
        self.area.canvas.bind("<Configure>", lambda e: self.relayout(), add="+")
        self.cards = {}
        # pied
        foot = tk.Frame(outer)
        theme.paint(foot, bg="bg")
        foot.pack(fill="x", pady=(S(root, 14), 0))
        self.status = tk.Label(foot, font=font("small"), anchor="w")
        theme.paint(self.status, bg="bg", fg="muted")
        self.status.pack(side="left")
        ui.Button(foot, "Terminé", "check", self.close, variant="primary").pack(side="right")
        self.build_cards()
        self.update_hint()
        theme.on_change(self.retheme)

    def info(self, name):
        """(couleurs de l'apercu, 5 teintes, personnelle ?) d'une palette, gardees en memoire."""
        key = (name, self.mode.get())
        cache = self.__dict__.setdefault("_cache", {})
        if key not in cache:
            cache[key] = (theme.tokens(name, self.mode.get()), theme.all_palettes().get(name, []), theme.is_custom(name))
        return cache[key]

    # ---- construction
    def build_cards(self):
        self._cache = {}
        for child in self.area.inner.winfo_children():
            child.destroy()
        self.cards = {}
        self.sections = []
        groups = [("Palettes d'origine", list(theme.ORIGINAL_10)),
                  ("Nouvelles palettes", list(theme.BUILTIN[len(theme.ORIGINAL_10):])),
                  ("Mes thèmes", list(theme.custom_palettes()))]
        for title, names in groups:
            label = tk.Label(self.area.inner, text=title, font=font("card"), anchor="w")
            theme.paint(label, bg="surface", fg="text")
            sub = None
            if title == "Mes thèmes":
                sub = tk.Label(self.area.inner, text="Vos palettes personnelles : modifiables, exportables et supprimables.",
                               font=font("small"), anchor="w")
                theme.paint(sub, bg="surface", fg="muted")
            grid = tk.Frame(self.area.inner)
            theme.paint(grid, bg="surface")
            widgets = [PaletteCard(grid, self, name) for name in names]
            for widget, name in zip(widgets, names):
                self.cards[name] = widget
            if title == "Mes thèmes":
                widgets.append(NewThemeCard(grid, lambda: self.open_editor(None)))
            self.sections.append((label, sub, grid, widgets))
        self.relayout(force=True)

    def relayout(self, force=False):
        width = self.area.canvas.winfo_width()
        if width < 50:
            return
        gap = S(self.win, 12)
        usable = width - S(self.win, 36)
        columns = max(1, (usable + gap) // (S(self.win, PaletteCard.W) + gap))
        card_px = min(S(self.win, 300), (usable + gap) // columns - gap)
        if not force and getattr(self, "_columns", None) == (columns, card_px):
            return
        self._columns = (columns, card_px)
        for _l, _s, _g, widgets in self.sections:
            for widget in widgets:
                widget.width_px = card_px
                widget._preview_key = None
                widget.draw()
        row = 0
        for label, sub, grid, widgets in self.sections:
            label.grid(row=row, column=0, sticky="w", pady=(S(self.win, 12), S(self.win, 2)))
            row += 1
            if sub is not None:
                sub.grid(row=row, column=0, sticky="w", pady=(0, S(self.win, 4)))
                row += 1
            grid.grid(row=row, column=0, sticky="w")
            row += 1
            for i, widget in enumerate(widgets):
                widget.grid(row=i // columns, column=i % columns, padx=(0, S(self.win, 12)), pady=S(self.win, 6))

    # ---- actions
    def choose(self, name):
        old = self.palette
        self.palette = name
        theme.save_prefs(name, self.mode.get())
        self._flash()
        theme.apply(self.root, name, self.mode.get())
        if name in self.cards:
            self.cards[name].pop()
        if old in self.cards:
            self.cards[old].draw()
        self.status.configure(text=f"Palette « {name} » appliquée et mémorisée.")
        ui.toast(self.win, "Le thème a été appliqué avec succès.")

    def _flash(self):
        """Animation de changement de theme : la fenetre s'adoucit puis revient (220 ms)."""
        try:
            def step(f):
                self.win.attributes("-alpha", 0.82 + 0.18 * f)
            self.win.attributes("-alpha", 0.82)
            ui.animate(self.win, 220, step, frames=8)
        except Exception:
            pass

    def mode_changed(self):
        self._cache = {}
        theme.save_prefs(self.palette, self.mode.get())
        self._flash()
        theme.apply(self.root, self.palette, self.mode.get())
        self.update_hint()
        labels = {"clair": "Mode clair activé.", "sombre": "Mode sombre activé.",
                  "auto": "Le mode suit maintenant celui de Windows."}
        ui.toast(self.win, labels[self.mode.get()])

    def update_hint(self):
        if self.mode.get() == "auto":
            self.mode_hint.configure(text=f"Windows est actuellement en mode {theme.system_mode()}.")
        else:
            self.mode_hint.configure(text="")

    def retheme(self, t):
        try:
            if not self.win.winfo_exists():
                return "oublier"
        except Exception:
            return "oublier"
        self.palette = t["palette"]
        self._cache = {}
        if self.mode.get() != t["mode_choisi"]:
            self.mode.set(t["mode_choisi"])
        for widget in self.cards.values():
            widget.draw()
        for _l, _s, _g, widgets in self.sections:
            for widget in widgets:
                if isinstance(widget, NewThemeCard):
                    widget.draw()
        self.update_hint()

    def card_action(self, name, action):
        if action == "dupliquer":
            new = theme.duplicate(name)
            if new:
                self.build_cards()
                ui.toast(self.win, f"« {new} » a été créée : vous pouvez la modifier.")
                self.open_editor(new)
        elif action == "modifier":
            self.open_editor(name)
        elif action == "exporter":
            self.export(name)
        elif action == "supprimer":
            choice = ui.message(self.win, "warning", "Supprimer cette palette ?",
                                f"La palette personnelle « {name} » sera supprimée définitivement. "
                                "Les palettes fournies avec GUELAGLOU ne sont pas concernées.",
                                buttons=[("Annuler", "secondary"), ("Supprimer", "danger")])
            if choice == "Supprimer" and theme.delete_custom(name):
                self.build_cards()
                theme.apply(self.root)
                ui.toast(self.win, f"La palette « {name} » a été supprimée.", kind="info")

    def open_editor(self, name):
        ThemeEditor(self, name)

    def export_current(self):
        self.export(self.palette)

    def export(self, name):
        safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in name).strip() or "theme"
        path = filedialog.asksaveasfilename(parent=self.win, title="Exporter le thème", defaultextension=".json",
                                            initialfile=f"GUELAGLOU-theme-{safe}.json",
                                            filetypes=[("Thème GUELAGLOU (JSON)", "*.json")])
        if not path:
            return
        try:
            theme.export_theme(name, path)
            ui.toast(self.win, "Votre thème a été exporté.")
        except OSError as error:
            ui.message(self.win, "error", "Export impossible",
                       "Le fichier n'a pas pu être enregistré à cet endroit. Choisissez un autre dossier.",
                       details=str(error))

    def import_file(self):
        path = filedialog.askopenfilename(parent=self.win, title="Importer un thème GUELAGLOU",
                                          filetypes=[("Thème GUELAGLOU (JSON)", "*.json"), ("Tous les fichiers", "*.*")])
        if not path:
            return
        try:
            name = theme.import_theme(path)
        except (OSError, ValueError) as error:
            ui.message(self.win, "error", "Ce fichier n'est pas un thème GUELAGLOU",
                       "Choisissez un fichier .json exporté depuis la fenêtre Apparence de GUELAGLOU.", details=str(error))
            return
        if not name:
            ui.message(self.win, "error", "Import impossible", "Le thème n'a pas pu être enregistré.")
            return
        self.build_cards()
        self.choose(name)
        ui.toast(self.win, f"Thème « {name} » importé et appliqué.")

    def reset(self):
        choice = ui.message(self.win, "question", "Restaurer l'apparence par défaut ?",
                            "GUELAGLOU reviendra à la palette Nuit corail en mode sombre. Vos palettes personnelles "
                            "sont conservées.", buttons=[("Annuler", "secondary"), ("Restaurer", "primary")])
        if choice != "Restaurer":
            return
        theme.reset_prefs()
        self.mode.set(theme.DEFAULT["mode"])
        self.choose(theme.DEFAULT["palette"])

    def close(self):
        AppearanceDialog._open = None
        try:
            self.win.destroy()
        except Exception:
            pass


# ------------------------------------------------------------------ editeur « Créer mon thème »

class ThemeEditor:
    """Creation / modification d'une palette personnelle (12 couleurs, mode sombre et clair)."""

    def __init__(self, dialog, name=None):
        self.dialog, self.root = dialog, dialog.root
        custom = theme.custom_palettes().get(name or "", {})
        self.old_name = name if custom else None
        base = custom.get("base") or (dialog.palette if dialog.palette in theme.BUILTIN else theme.DEFAULT["palette"])
        self.tones = list(custom.get("tones") or theme.all_palettes().get(base, theme.PALETTES[theme.DEFAULT["palette"]]))
        self.overrides = {m: dict((custom.get("overrides") or {}).get(m) or {}) for m in ("sombre", "clair")}
        self.win = tk.Toplevel(dialog.win)
        self.win.title(f"{theme.APP_NAME} — Créer mon thème")
        self.win.transient(dialog.win)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w, h = min(S(self.root, 1040), sw - 60), min(S(self.root, 780), sh - 90)
        self.win.geometry(f"{w}x{h}+{max(0, (sw - w) // 2 + 30)}+{max(0, (sh - h) // 2)}")
        self.win.minsize(S(self.root, 820), S(self.root, 600))
        theme.paint(self.win, bg="bg")
        ui.follow_titlebar(self.win)
        outer = tk.Frame(self.win)
        theme.paint(outer, bg="bg")
        outer.pack(fill="both", expand=True, padx=S(self.root, 24), pady=S(self.root, 18))
        theme.paint(tk.Label(outer, text="Modifier mon thème" if self.old_name else "Créer mon thème", font=font("title"),
                             anchor="w"), bg="bg", fg="text").pack(fill="x")
        theme.paint(tk.Label(outer, text="Partez d'une palette, puis changez les couleurs une à une. L'aperçu se met à "
                                         "jour en temps réel. Les sous-titres incrustés dans la vidéo ne changent pas.",
                             font=font("body"), anchor="w", justify="left", wraplength=S(self.root, 760)),
                    bg="bg", fg="muted").pack(fill="x", pady=(S(self.root, 2), S(self.root, 12)))
        main = tk.Frame(outer)
        theme.paint(main, bg="bg")
        main.pack(fill="both", expand=True)
        left = ui.Card(main, padding=18, stretch=True)
        left.pack(side="left", fill="both", expand=True)
        right = tk.Frame(main)
        theme.paint(right, bg="bg")
        right.pack(side="left", fill="y", padx=(S(self.root, 16), 0))
        b = left.body
        # nom et base
        row = tk.Frame(b)
        theme.paint(row, bg="surface")
        row.pack(fill="x")
        theme.paint(tk.Label(row, text="Nom de la palette", font=font("label")), bg="surface", fg="text").grid(row=0, column=0, sticky="w")
        self.name = tk.StringVar(value=self.old_name or theme.unique_name("Mon thème"))
        ttk.Entry(row, textvariable=self.name, width=26).grid(row=1, column=0, sticky="we", pady=(S(self.root, 4), 0))
        theme.paint(tk.Label(row, text="Partir de", font=font("label")), bg="surface", fg="text").grid(
            row=0, column=1, sticky="w", padx=(S(self.root, 16), 0))
        self.base = tk.StringVar(value=base if base in theme.all_palettes() else theme.DEFAULT["palette"])
        combo = ttk.Combobox(row, textvariable=self.base, values=list(theme.all_palettes()), state="readonly", width=22)
        combo.grid(row=1, column=1, sticky="we", padx=(S(self.root, 16), 0), pady=(S(self.root, 4), 0))
        combo.bind("<<ComboboxSelected>>", lambda e: self.change_base())
        row.columnconfigure(0, weight=1)
        # mode edite
        mode_row = tk.Frame(b)
        theme.paint(mode_row, bg="surface")
        mode_row.pack(fill="x", pady=(S(self.root, 14), S(self.root, 6)))
        theme.paint(tk.Label(mode_row, text="Couleurs pour le mode", font=font("label")), bg="surface", fg="text").pack(side="left")
        self.mode = tk.StringVar(value=theme.current()["mode"])
        ui.Segmented(mode_row, [("sombre", "Sombre", "moon"), ("clair", "Clair", "sun")], self.mode,
                     command=self.refresh, bg="surface", size="sm").pack(side="left", padx=(S(self.root, 12), 0))
        # les 12 couleurs (zone qui defile)
        area = ui.ScrollArea(b, bg="surface", height=S(self.root, 380))
        area.pack(fill="both", expand=True, pady=(S(self.root, 6), 0))
        self.rows = {}
        for key, label in theme.EDITABLE:
            line = tk.Frame(area.inner)
            theme.paint(line, bg="surface")
            line.pack(fill="x", pady=S(self.root, 3))
            swatch = tk.Canvas(line, width=S(self.root, 34), height=S(self.root, 34), highlightthickness=0, bd=0, cursor="hand2")
            swatch.pack(side="left")
            swatch.bind("<Button-1>", lambda e, k=key: self.pick(k))
            words = tk.Frame(line)
            theme.paint(words, bg="surface")
            words.pack(side="left", fill="x", expand=True, padx=(S(self.root, 12), 0))
            theme.paint(tk.Label(words, text=label, font=font("label"), anchor="w"), bg="surface", fg="text").pack(fill="x")
            value = tk.Label(words, font=font("small"), anchor="w")
            theme.paint(value, bg="surface", fg="muted")
            value.pack(fill="x")
            reset = ui.IconButton(line, "reset", lambda k=key: self.reset_role(k), "Revenir à la couleur calculée",
                                  size="sm", bg="surface")
            reset.pack(side="right")
            ui.Button(line, "Choisir", "pipette", lambda k=key: self.pick(k), size="sm", bg="surface").pack(
                side="right", padx=(0, S(self.root, 6)))
            self.rows[key] = (swatch, value, reset)
        # apercu + lisibilite
        theme.paint(tk.Label(right, text="Aperçu en temps réel", font=font("card"), anchor="w"), bg="bg", fg="text").pack(fill="x")
        self.preview = tk.Canvas(right, width=S(self.root, 360), height=S(self.root, 230), highlightthickness=0, bd=0)
        theme.paint(self.preview, bg="bg")
        self.preview.pack(pady=(S(self.root, 8), S(self.root, 12)))
        self.check = tk.Label(right, font=font("small"), anchor="w", justify="left", wraplength=S(self.root, 360))
        theme.paint(self.check, bg="bg", fg="muted")
        self.check.pack(fill="x")
        foot = tk.Frame(outer)
        theme.paint(foot, bg="bg")
        foot.pack(fill="x", pady=(S(self.root, 14), 0))
        ui.Button(foot, "Enregistrer et appliquer", "check", lambda: self.save(True), variant="primary").pack(side="right")
        ui.Button(foot, "Enregistrer", "save", lambda: self.save(False)).pack(side="right", padx=(0, S(self.root, 8)))
        ui.Button(foot, "Annuler", None, self.win.destroy, variant="ghost").pack(side="right", padx=(0, S(self.root, 8)))
        self.refresh()

    def preview_tokens(self, mode=None):
        return theme.tokens("__apercu__", mode or self.mode.get(), preview={"tones": self.tones, "overrides": self.overrides})

    def refresh(self):
        t = self.preview_tokens()
        current = theme.current()
        for key, (swatch, value, reset) in self.rows.items():
            color = t[key]
            swatch.configure(bg=current["surface"])
            swatch.delete("all")
            swatch._img = ui.rounded(S(self.root, 34), S(self.root, 34), S(self.root, 10), color,
                                     theme.mix(color, current["text"], 0.3), 1, bg=current["surface"])
            swatch.create_image(0, 0, image=swatch._img, anchor="nw")
            chosen = key in self.overrides[self.mode.get()]
            value.configure(text=f"{color}  ·  {'choisie par vous' if chosen else 'calculée automatiquement'}")
            reset.set_enabled(chosen)
        from PIL import ImageTk
        self._prev = ImageTk.PhotoImage(preview_pil(t, S(self.root, 360), S(self.root, 230), radius=S(self.root, 14)))
        self.preview.delete("all")
        self.preview.create_image(0, 0, image=self._prev, anchor="nw")
        problems = theme.check_readability(t)
        if problems:
            self.check.configure(text="⚠ Lisibilité à améliorer : " + " ; ".join(
                f"{label} (contraste {ratio}:1, 4,5:1 conseillé)" for label, ratio in problems), fg=current["warning"])
        else:
            self.check.configure(text="✓ Tous les textes sont bien lisibles (contraste conforme WCAG AA).", fg=current["success"])

    def change_base(self):
        self.tones = list(theme.all_palettes()[self.base.get()])
        source = theme.custom_palettes().get(self.base.get())
        if source:
            self.overrides = {m: dict(source["overrides"].get(m) or {}) for m in ("sombre", "clair")}
        self.refresh()

    def pick(self, key):
        start = self.preview_tokens()[key]
        mode = self.mode.get()
        before = self.overrides[mode].get(key)

        def live(color):
            self.overrides[mode][key] = color
            self.refresh()
        result = ColorPicker(self.win, start, title=dict(theme.EDITABLE)[key], on_change=live).show()
        if result:
            self.overrides[mode][key] = result
        elif before:
            self.overrides[mode][key] = before
        else:
            self.overrides[mode].pop(key, None)
        self.refresh()

    def reset_role(self, key):
        self.overrides[self.mode.get()].pop(key, None)
        self.refresh()

    def save(self, apply_now):
        name = self.name.get().strip()
        if not name:
            ui.message(self.win, "warning", "Nom manquant", "Donnez un nom à votre palette.")
            return
        if name in theme.BUILTIN:
            ui.message(self.win, "warning", "Nom déjà utilisé",
                       f"« {name} » est une palette fournie avec GUELAGLOU. Choisissez un autre nom.")
            return
        if name != self.old_name and name in theme.custom_palettes():
            choice = ui.message(self.win, "question", "Remplacer la palette ?",
                                f"Une palette personnelle s'appelle déjà « {name} ».",
                                buttons=[("Annuler", "secondary"), ("Remplacer", "danger")])
            if choice != "Remplacer":
                return
        # pastilles de la carte : les couleurs principales du theme (de la plus foncee a la plus claire)
        t = self.preview_tokens("sombre")
        tones = sorted({self.tones[0], t["accent"], t["accent2"], t["highlight"], self.tones[-1]}, key=theme.luminance)
        while len(tones) < 5:
            tones.insert(1, theme.mix(tones[0], tones[-1], 0.5 + 0.1 * len(tones)))
        saved = theme.save_custom(name, tones[:5], self.overrides, base=self.base.get(), old_name=self.old_name)
        if not saved:
            ui.message(self.win, "error", "Enregistrement impossible",
                       "La palette n'a pas pu être enregistrée dans le dossier de GUELAGLOU.")
            return
        self.win.destroy()
        self.dialog.build_cards()
        if apply_now:
            self.dialog.choose(saved)
        else:
            theme.apply(self.root)
            ui.toast(self.dialog.win, f"Palette « {saved} » enregistrée.")


# ------------------------------------------------------------------ selecteur de couleurs

def _hex(r, g, b):
    return "#%02X%02X%02X" % (max(0, min(255, round(r))), max(0, min(255, round(g))), max(0, min(255, round(b))))


# Palettes toutes faites du selecteur de couleurs (7 couleurs chacune).
PALETTES = [
    ("Sous-titres", ["#FFFFFF", "#FFD400", "#FFE66D", "#00E5FF", "#7CFC00", "#FF8C00", "#000000"]),
    ("Vives", ["#FF3B30", "#FF9500", "#FFCC00", "#34C759", "#007AFF", "#5856D6", "#FF2D55"]),
    ("Pastel", ["#FFB3BA", "#FFDFBA", "#FFFFBA", "#BAFFC9", "#BAE1FF", "#D7BAFF", "#F1F1F1"]),
    ("Néon", ["#39FF14", "#FF073A", "#0FF0FC", "#FE53BB", "#F5D300", "#BC13FE", "#FF6EC7"]),
    ("Terre et wax", ["#8B4513", "#D2691E", "#F4A460", "#E2725B", "#C19A6B", "#556B2F", "#FFD700"]),
    ("Océan", ["#03045E", "#0077B6", "#00B4D8", "#48CAE4", "#90E0EF", "#CAF0F8", "#FFFFFF"]),
    ("Gris", ["#000000", "#333333", "#666666", "#999999", "#CCCCCC", "#EEEEEE", "#FFFFFF"]),
]


class ColorPicker:
    """Selecteur de couleurs : carre saturation / luminosite, barre de teinte, HEX, RVB, TSL,
    pipette (n'importe quel point de l'ecran), historique et favoris (gardes dans glou_theme.json)."""

    SIZE = 230

    def __init__(self, parent, color="#6D5BA6", title="Couleur", on_change=None):
        self.parent, self.on_change = parent, on_change
        self.original = color.upper()
        r, g, b = theme.rgb(color)
        self.h, self.s, self.v = colorsys.rgb_to_hsv(r, g, b)
        self.result = None
        self._lock = False
        t = theme.current()
        self.win = tk.Toplevel(parent)
        self.win.title(f"Couleur — {title}")
        self.win.transient(parent)
        self.win.resizable(False, False)
        theme.paint(self.win, bg="surface")
        ui.follow_titlebar(self.win)
        pad = S(parent, 18)
        body = tk.Frame(self.win, bg=t["surface"])
        body.pack(padx=pad, pady=pad)
        theme.paint(tk.Label(body, text=title, font=font("card"), anchor="w"), bg="surface", fg="text").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, S(parent, 10)))
        size = S(parent, self.SIZE)
        self.square = tk.Canvas(body, width=size, height=size, highlightthickness=0, bd=0, cursor="crosshair")
        self.square.grid(row=1, column=0, sticky="nw")
        self.square.bind("<Button-1>", self._square_click)
        self.square.bind("<B1-Motion>", self._square_click)
        self.hue = tk.Canvas(body, width=size, height=S(parent, 16), highlightthickness=0, bd=0, cursor="hand2")
        self.hue.grid(row=2, column=0, sticky="w", pady=(S(parent, 10), 0))
        self.hue.bind("<Button-1>", self._hue_click)
        self.hue.bind("<B1-Motion>", self._hue_click)
        side = tk.Frame(body, bg=t["surface"])
        side.grid(row=1, column=1, rowspan=2, sticky="n", padx=(S(parent, 16), 0))
        self.swatch = tk.Canvas(side, width=S(parent, 150), height=S(parent, 44), highlightthickness=0, bd=0,
                                bg=t["surface"])
        self.swatch.pack(anchor="w")
        theme.paint(tk.Label(side, text="avant  ·  après", font=font("tiny"), anchor="w"), bg="surface", fg="muted").pack(anchor="w")
        self.vars = {k: tk.StringVar() for k in ("hex", "r", "g", "b", "H", "S", "L")}
        grid = tk.Frame(side, bg=t["surface"])
        grid.pack(anchor="w", pady=(S(parent, 8), 0))

        def field(row, col, label, key, width):
            theme.paint(tk.Label(grid, text=label, font=font("small")), bg="surface", fg="muted").grid(
                row=row, column=col, sticky="w", padx=(0 if col == 0 else S(parent, 6), S(parent, 4)))
            e = ttk.Entry(grid, textvariable=self.vars[key], width=width)
            e.grid(row=row, column=col + 1, sticky="w", pady=S(parent, 2))
            e.bind("<Return>", lambda ev, k=key: self._typed(k))
            e.bind("<FocusOut>", lambda ev, k=key: self._typed(k))
        field(0, 0, "HEX", "hex", 9)
        field(1, 0, "R", "r", 5)
        field(1, 2, "V", "g", 5)
        field(1, 4, "B", "b", 5)
        field(2, 0, "T", "H", 5)
        field(2, 2, "S", "S", 5)
        field(2, 4, "L", "L", 5)
        ui.Button(side, "Pipette", "pipette", self.pipette, size="sm", bg="surface",
                  tooltip="Prendre une couleur n'importe où sur l'écran").pack(anchor="w", pady=(S(parent, 10), 0))
        ui.Button(side, "Ajouter aux favoris", "star", self.add_favorite, size="sm", bg="surface").pack(
            anchor="w", pady=(S(parent, 6), 0))
        self.history_row = tk.Frame(body, bg=t["surface"])
        self.history_row.grid(row=3, column=0, columnspan=2, sticky="w", pady=(S(parent, 14), 0))
        self.favorite_row = tk.Frame(body, bg=t["surface"])
        self.favorite_row.grid(row=4, column=0, columnspan=2, sticky="w", pady=(S(parent, 6), 0))
        # Palettes toutes faites : on choisit la palette, un clic sur une couleur la prend.
        palette_line = tk.Frame(body, bg=t["surface"])
        palette_line.grid(row=5, column=0, columnspan=2, sticky="w", pady=(S(parent, 10), 0))
        tk.Label(palette_line, text="Palettes", font=font("small"), bg=t["surface"], fg=t["muted"], width=9,
                 anchor="w").pack(side="left")
        chosen = theme.load_prefs().get("palette_couleurs")
        names = [n for n, _c in PALETTES]
        self.palette_select = ui.Select(palette_line, [(n, n) for n in names], chosen if chosen in names else names[0],
                                        command=self._palette_changed, bg="surface", width=170, size="sm",
                                        title="Palette de couleurs")
        self.palette_select.pack(side="left", padx=(0, S(parent, 8)))
        self.palette_row = tk.Frame(palette_line, bg=t["surface"])
        self.palette_row.pack(side="left")
        self._draw_palette()
        buttons = tk.Frame(body, bg=t["surface"])
        buttons.grid(row=6, column=0, columnspan=2, sticky="e", pady=(S(parent, 16), 0))
        ui.Button(buttons, "Choisir", "check", self.ok, variant="primary", bg="surface").pack(side="right")
        ui.Button(buttons, "Annuler", None, self.cancel, bg="surface").pack(side="right", padx=(0, S(parent, 8)))
        self.win.bind("<Return>", lambda e: self.ok())
        self.win.bind("<Escape>", lambda e: self.cancel())
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)
        self._draw_hue_bar()
        self._draw_rows()
        self.update(from_typing=None)

    # ---- dessin
    def color(self):
        r, g, b = colorsys.hsv_to_rgb(self.h, self.s, self.v)
        return _hex(r * 255, g * 255, b * 255)

    def _draw_square(self):
        from PIL import Image, ImageTk
        size = S(self.parent, self.SIZE)
        r, g, b = colorsys.hsv_to_rgb(self.h, 1, 1)
        pure = Image.new("RGB", (size, size), (round(r * 255), round(g * 255), round(b * 255)))
        white = Image.new("RGB", (size, size), (255, 255, 255))
        black = Image.new("RGB", (size, size), (0, 0, 0))
        horizontal = Image.linear_gradient("L").rotate(90).resize((size, size))   # 255 a gauche -> 0 a droite
        sat = Image.composite(white, pure, horizontal)
        vertical = Image.linear_gradient("L").resize((size, size))                  # 0 en haut -> 255 en bas
        image = Image.composite(black, sat, vertical)
        self._square_img = ImageTk.PhotoImage(image)
        self.square.delete("all")
        self.square.create_image(0, 0, image=self._square_img, anchor="nw")
        x, y = self.s * size, (1 - self.v) * size
        rad = S(self.parent, 7)
        self.square.create_oval(x - rad, y - rad, x + rad, y + rad, outline="#FFFFFF", width=2)
        self.square.create_oval(x - rad - 1, y - rad - 1, x + rad + 1, y + rad + 1, outline="#000000", width=1)

    def _draw_hue_bar(self):
        from PIL import Image, ImageTk
        w, h = S(self.parent, self.SIZE), S(self.parent, 16)
        image = Image.new("RGB", (w, 1))
        for x in range(w):
            r, g, b = colorsys.hsv_to_rgb(x / max(1, w - 1), 1, 1)
            image.putpixel((x, 0), (round(r * 255), round(g * 255), round(b * 255)))
        mask = ui.rounded_pil(w, h, h // 2, "#FFFFFF").split()[3]
        bar = Image.new("RGBA", (w, h), ui._rgba(theme.current()["surface"]))
        bar.paste(image.resize((w, h)), (0, 0), mask)
        self._hue_img = ImageTk.PhotoImage(bar)

    def _draw_hue_marker(self):
        w, h = S(self.parent, self.SIZE), S(self.parent, 16)
        self.hue.delete("all")
        self.hue.create_image(0, 0, image=self._hue_img, anchor="nw")
        x = self.h * (w - 1)
        self.hue.create_rectangle(x - 3, 0, x + 3, h - 1, outline="#FFFFFF", width=2)

    def _draw_rows(self):
        t = theme.current()
        prefs = theme.load_prefs()
        for frame, key, label in ((self.history_row, "historique_couleurs", "Récentes"),
                                  (self.favorite_row, "favoris_couleurs", "Favoris")):
            for child in frame.winfo_children():
                child.destroy()
            tk.Label(frame, text=label, font=font("small"), bg=t["surface"], fg=t["muted"], width=9, anchor="w").pack(side="left")
            colors = [c for c in prefs.get(key, []) if theme._is_hex(c)][:12]
            if not colors:
                tk.Label(frame, text="aucune pour l'instant" if key == "historique_couleurs"
                         else "cliquez « Ajouter aux favoris » (clic droit sur un favori pour le retirer)",
                         font=font("tiny"), bg=t["surface"], fg=t["muted"]).pack(side="left")
            for c in colors:
                chip = tk.Canvas(frame, width=S(self.parent, 22), height=S(self.parent, 22), highlightthickness=0, bd=0,
                                 bg=t["surface"], cursor="hand2")
                chip._img = ui.rounded(S(self.parent, 22), S(self.parent, 22), S(self.parent, 6), c,
                                       theme.mix(c, t["text"], 0.3), 1, bg=t["surface"])
                chip.create_image(0, 0, image=chip._img, anchor="nw")
                chip.pack(side="left", padx=(0, S(self.parent, 4)))
                chip.bind("<Button-1>", lambda e, col=c: self.set_hex(col))
                ui.Tooltip(chip, c)
                if key == "favoris_couleurs":
                    chip.bind("<Button-3>", lambda e, col=c: self.remove_favorite(col))

    def _palette_changed(self, name):
        theme.save_prefs(palette_couleurs=name)
        self._draw_palette()

    def _draw_palette(self):
        t = theme.current()
        for child in self.palette_row.winfo_children():
            child.destroy()
        colors = dict(PALETTES).get(self.palette_select.get(), PALETTES[0][1])
        size = S(self.parent, 22)
        for c in colors:
            chip = tk.Canvas(self.palette_row, width=size, height=size, highlightthickness=0, bd=0, bg=t["surface"],
                             cursor="hand2")
            chip._img = ui.rounded(size, size, S(self.parent, 6), c, theme.mix(c, t["text"], 0.3), 1, bg=t["surface"])
            chip.create_image(0, 0, image=chip._img, anchor="nw")
            chip.pack(side="left", padx=(0, S(self.parent, 4)))
            chip.bind("<Button-1>", lambda e, col=c: self.set_hex(col))
            ui.Tooltip(chip, c)

    def update(self, from_typing=None):
        color = self.color()
        r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        self._lock = True
        values = {"hex": color, "r": r, "g": g, "b": b, "H": round(h * 360), "S": round(s * 100), "L": round(l * 100)}
        for key, value in values.items():
            if key != from_typing:
                self.vars[key].set(str(value))
        self._lock = False
        self._draw_square()
        self._draw_hue_marker()
        t = theme.current()
        self.swatch.delete("all")
        w2 = S(self.parent, 75)
        self._sw1 = ui.rounded(w2, S(self.parent, 44), S(self.parent, 10), self.original, t["border"], 1, bg=t["surface"])
        self._sw2 = ui.rounded(w2, S(self.parent, 44), S(self.parent, 10), color, t["border"], 1, bg=t["surface"])
        self.swatch.create_image(0, 0, image=self._sw1, anchor="nw")
        self.swatch.create_image(w2, 0, image=self._sw2, anchor="nw")
        if self.on_change:
            try:
                self.on_change(color)
            except Exception:
                pass

    # ---- interactions
    def _square_click(self, event):
        size = S(self.parent, self.SIZE)
        self.s = min(1, max(0, event.x / size))
        self.v = min(1, max(0, 1 - event.y / size))
        self.update()

    def _hue_click(self, event):
        self.h = min(1, max(0, event.x / max(1, S(self.parent, self.SIZE) - 1)))
        self.update()

    def set_hex(self, color):
        r, g, b = theme.rgb(color)
        self.h, self.s, self.v = colorsys.rgb_to_hsv(r, g, b)
        self.update()

    def _typed(self, key):
        if self._lock:
            return
        try:
            if key == "hex":
                value = self.vars["hex"].get().strip()
                value = value if value.startswith("#") else "#" + value
                if len(value) == 4:
                    value = "#" + "".join(c * 2 for c in value[1:])
                if not theme._is_hex(value.upper()):
                    raise ValueError
                self.set_hex(value.upper())
                return
            if key in ("r", "g", "b"):
                r, g, b = (max(0, min(255, int(float(self.vars[k].get())))) for k in ("r", "g", "b"))
                self.h, self.s, self.v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            else:
                hh = max(0, min(360, float(self.vars["H"].get()))) / 360
                ss = max(0, min(100, float(self.vars["S"].get()))) / 100
                ll = max(0, min(100, float(self.vars["L"].get()))) / 100
                r, g, b = colorsys.hls_to_rgb(hh, ll, ss)
                self.h, self.s, self.v = colorsys.rgb_to_hsv(r, g, b)
            self.update(from_typing=key)
        except ValueError:
            self.update()

    def pipette(self):
        """Fige l'ecran, puis un clic prend la couleur du point vise (Echap pour annuler)."""
        try:
            from PIL import ImageGrab, ImageTk
            self.win.withdraw()
            self.parent.update()
            self.win.after(180)
            shot = ImageGrab.grab()
        except Exception as error:
            self.win.deiconify()
            ui.message(self.win, "error", "Pipette indisponible", "La capture de l'écran n'a pas fonctionné.",
                       details=str(error))
            return
        cover = tk.Toplevel(self.win)
        cover.overrideredirect(True)
        cover.attributes("-topmost", True)
        cover.geometry(f"{shot.width}x{shot.height}+0+0")
        image = ImageTk.PhotoImage(shot)
        canvas = tk.Canvas(cover, width=shot.width, height=shot.height, highlightthickness=0, bd=0, cursor="crosshair")
        canvas.pack()
        canvas.create_image(0, 0, image=image, anchor="nw")
        canvas._img = image
        lens = canvas.create_rectangle(0, 0, 0, 0, outline="#FFFFFF", width=2)
        label = canvas.create_text(0, 0, text="", fill="#FFFFFF", anchor="nw", font=font("small"))
        back = canvas.create_rectangle(0, 0, 0, 0, fill="#000000", outline="")
        canvas.tag_raise(label)

        def move(event):
            x, y = min(shot.width - 1, max(0, event.x)), min(shot.height - 1, max(0, event.y))
            c = _hex(*shot.getpixel((x, y))[:3])
            canvas.coords(lens, x + 16, y + 16, x + 52, y + 52)
            canvas.itemconfigure(lens, fill=c)
            canvas.coords(label, x + 58, y + 26)
            canvas.itemconfigure(label, text=c + "  (clic pour prendre, Échap pour annuler)")
            bbox = canvas.bbox(label)
            if bbox:
                canvas.coords(back, bbox[0] - 4, bbox[1] - 2, bbox[2] + 4, bbox[3] + 2)

        def done(color=None):
            cover.destroy()
            self.win.deiconify()
            self.win.lift()
            if color:
                self.set_hex(color)
        canvas.bind("<Motion>", move)
        canvas.bind("<Button-1>", lambda e: done(_hex(*shot.getpixel((min(shot.width - 1, e.x),
                                                                       min(shot.height - 1, e.y)))[:3])))
        cover.bind("<Escape>", lambda e: done())
        cover.focus_force()

    def add_favorite(self):
        prefs = theme.load_prefs()
        favorites = [c for c in prefs.get("favoris_couleurs", []) if c != self.color()]
        theme.save_prefs(favoris_couleurs=[self.color()] + favorites[:23])
        self._draw_rows()
        ui.toast(self.win, f"{self.color()} ajoutée aux favoris.")

    def remove_favorite(self, color):
        prefs = theme.load_prefs()
        theme.save_prefs(favoris_couleurs=[c for c in prefs.get("favoris_couleurs", []) if c != color])
        self._draw_rows()

    def ok(self):
        self.result = self.color()
        history = [c for c in theme.load_prefs().get("historique_couleurs", []) if c != self.result]
        theme.save_prefs(historique_couleurs=[self.result] + history[:11])
        self.win.destroy()

    def cancel(self):
        self.result = None
        self.win.destroy()

    def show(self):
        self.win.update_idletasks()
        x = self.parent.winfo_rootx() + S(self.parent, 60)
        y = self.parent.winfo_rooty() + S(self.parent, 40)
        self.win.geometry(f"+{x}+{y}")
        try:
            self.win.grab_set()
        except tk.TclError:
            pass
        self.win.wait_window()
        return self.result
