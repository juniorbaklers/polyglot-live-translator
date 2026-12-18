# GUIDE -- Phase 5 : fenetre « Enregistrer la video traduite » de GUELAGLOU Video.
#  - Onglet Style : choix du style, reglages (police, taille, couleurs, contour, ombre, fond, position,
#    caracteres par ligne...), enregistrement de ses propres styles.
#  - Onglet Texte des sous-titres : correction de l'original et de la traduction avant l'export
#    (double-clic sur une ligne). Les corrections sont aussi gardees dans le lecteur.
#  - Apercu : vraie image de la video avec le sous-titre dessine exactement comme dans l'export.
#  - Bas : choix des fichiers (MP4 incruste, .srt, .ass), barre de progression, Annuler.
# Le travail lourd est dans export_video.py ; cette fenetre ne fait que l'interface.
"""Fenetre d'export video (Tkinter)."""
import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import export_video as ev
import glou_theme as theme
import glou_ui as ui
from glou_ui import S, font

# Libelles des reglages affiches (cle du style -> texte, type, bornes).
SETTINGS = [
    ("font", "Police", "font", None),
    ("size", "Taille du texte (%)", "float", (1.5, 16, 0.5)),
    ("color", "Couleur du texte", "color", None),
    ("gradient", "Dégradé sur le texte", "bool", None),
    ("gradient_color", "2ᵉ couleur du dégradé", "color", None),
    ("gradient_direction", "Sens du dégradé", "choice", ("vertical", "horizontal", "diagonal")),
    ("_gradients", "Dégradés prêts", "gradients", None),
    ("highlight", "Couleur du mot prononcé", "color", None),
    ("outline", "Contour (épaisseur)", "int", (0, 25, 1)),
    ("outline_color", "Couleur du contour", "color", None),
    ("shadow", "Ombre (0 = aucune)", "int", (0, 10, 1)),
    ("background", "Fond derrière le texte", "bool", None),
    ("background_color", "Couleur du fond", "color", None),
    ("background_opacity", "Opacité du fond (%)", "int", (0, 100, 5)),
    ("position", "Position", "choice", ("bas", "milieu", "haut")),
    ("max_chars", "Caractères max par ligne", "int", (10, 90, 1)),
    ("max_lines", "Lignes max à l'écran", "int", (1, 3, 1)),
    ("words", "Mots à la fois (Réseaux sociaux)", "int", (1, 6, 1)),
    ("uppercase", "Texte en majuscules", "bool", None),
    ("original_size", "Taille de l'original (% , Bilingue)", "int", (30, 100, 5)),
]
# Les reglages faits ici sont gardes sous ce nom : « Exporter ma vidéo » les utilise automatiquement.
LIVE_STYLE = "Réglages de l'aperçu"
LAYOUTS = {"phrase": "1 à 2 lignes", "bilingue": "Bilingue (original au-dessus)", "mots": "Quelques mots à la fois"}


class ExportWindow:
    """Fenetre « Aperçu de la traduction » de GUELAGLOU Video (style, texte des sous-titres, enregistrement rapide).
    app = la fenetre principale (App) : on y lit la video, les phrases, les langues.
    Interface aux composants GUELAGLOU (glou_ui) : cartes arrondies, onglets, curseurs, interrupteurs, pastilles."""

    def __init__(self, master, app, video, items, language, target, duration, start_time=0.0):
        self.app, self.video, self.items = app, video, items
        self.language, self.target, self.duration = language, target, duration
        self.styles = ev.load_styles()
        self.style = dict(self.styles["Classique"])
        self.frame = None              # image de la video pour l'apercu (numpy)
        self.frame_time = None
        self.preview_job = None
        self.worker = None
        self.cancel = threading.Event()
        self.events = queue.Queue()
        self.root = master
        self.win = tk.Toplevel(master)
        self.win.title(f"{theme.APP_NAME} Vidéo — Aperçu de la traduction")
        theme.paint(self.win, bg="bg")
        sw, sh = master.winfo_screenwidth(), master.winfo_screenheight()
        w, h = min(S(master, 1380), sw - 40), min(S(master, 860), sh - 80)
        self.win.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 20)}")
        self.win.minsize(S(master, 980), S(master, 620))
        ui.follow_titlebar(self.win)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.vars = {}
        self.build()
        self.time_var.set(self.first_time(start_time))
        self.load_style(LIVE_STYLE if LIVE_STYLE in self.styles else "Classique")
        self.fill_table()
        self.win.after(100, self.refresh_preview)

    # ---------------------------------------------------------------- construction
    def build(self):
        root = self.root
        outer = theme.paint(tk.Frame(self.win), bg="bg")
        outer.pack(fill="both", expand=True, padx=S(root, 18), pady=(S(root, 14), S(root, 14)))
        head = theme.paint(tk.Frame(outer), bg="bg")
        head.pack(fill="x")
        theme.paint(tk.Label(head, text="Aperçu de la traduction", font=font("title"), anchor="w"), bg="bg", fg="text").pack(fill="x")
        theme.paint(tk.Label(head, text=f"{Path(self.video).name} · réglez le style, corrigez le texte, puis enregistrez",
                             font=font("small"), anchor="w"), bg="bg", fg="muted").pack(fill="x")
        # Barre du bas creee d'abord (pack side=bottom) : toujours visible, meme dans une petite fenetre.
        self.build_bottom(outer)
        body = theme.paint(tk.Frame(outer), bg="bg")
        body.pack(fill="both", expand=True, pady=(S(root, 12), S(root, 12)))
        right = theme.paint(tk.Frame(body, width=S(root, 520)), bg="bg")
        right.pack(side="right", fill="y", padx=(S(root, 14), 0))
        right.pack_propagate(False)
        left = ui.Card(body, padding=12, radius=16, stretch=True)
        left.pack(side="left", fill="both", expand=True)
        lb = left.body
        # Cadre de taille fixe en pixels : l'image d'apercu est reduite pour y tenir entierement.
        self.picture_box = theme.paint(tk.Frame(lb, width=S(root, 620), height=S(root, 400)), bg="video")
        self.picture_box.pack(fill="both", expand=True)
        self.picture_box.pack_propagate(False)
        self.picture = theme.paint(tk.Label(self.picture_box), bg="video")
        self.picture.pack(fill="both", expand=True)
        self.picture_box.bind("<Configure>", lambda e: self.schedule_preview())
        nav = theme.paint(tk.Frame(lb), bg="surface")
        nav.pack(fill="x", pady=(S(root, 10), 0))
        # Lecture de la video ici meme, avec les sous-titres du style choisi (et le son de GUELAGLOU).
        self.play_button = ui.IconButton(nav, "play", self.toggle_play, "Lire la vidéo avec ces réglages (Espace)",
                                         variant="primary", bg="surface")
        self.play_button.pack(side="left", padx=(0, S(root, 8)))
        self.win.bind("<space>", lambda e: (self.toggle_play(), "break")[1]
                      if not isinstance(e.widget, (tk.Entry, ttk.Entry)) else None)
        ui.Button(nav, "Phrase précédente", "chevron-left", lambda: self.step(-1), bg="surface", size="sm").pack(side="left")
        ui.Button(nav, "Phrase suivante", "chevron-right", lambda: self.step(1), bg="surface", size="sm").pack(
            side="left", padx=(S(root, 6), 0))
        self.time_label = theme.paint(tk.Label(nav, font=font("label"), width=6, anchor="e"), bg="surface", fg="text")
        self.time_label.pack(side="right")
        self.time_var = tk.DoubleVar(value=0.0)
        self.time_slider = ui.Slider(nav, 0, max(1.0, self.duration), self.time_var,
                                     command=lambda _v: self.slider_moved(), length=S(root, 300), bg="surface")
        self.time_slider.pack(side="left", fill="x", expand=True, padx=S(root, 12))
        self.format_label = theme.paint(tk.Label(lb, font=font("small"), anchor="w", justify="left"), bg="surface", fg="muted")
        self.format_label.pack(fill="x", pady=(S(root, 6), 0))
        lb.bind("<Configure>", lambda e: self.format_label.configure(wraplength=max(200, e.width - 8)))

        card = ui.Card(right, padding=14, radius=16, stretch=True)
        card.pack(fill="both", expand=True)
        self.tab_var = tk.StringVar(value="style")
        ui.Segmented(card.body, [("style", "Style", "palette"), ("texte", "Texte des sous-titres", "edit")], self.tab_var,
                     command=self.show_tab, bg="surface").pack(fill="x")
        self.tabs = {"style": theme.paint(tk.Frame(card.body), bg="surface"),
                     "texte": theme.paint(tk.Frame(card.body), bg="surface")}
        self.build_style_tab(self.tabs["style"])
        self.build_text_tab(self.tabs["texte"])
        self.show_tab()

    def show_tab(self):
        for name, frame in self.tabs.items():
            frame.pack_forget()
        self.tabs[self.tab_var.get()].pack(fill="both", expand=True, pady=(S(self.root, 12), 0))

    def build_bottom(self, outer):
        root = self.root
        card = ui.Card(outer, padding=14, radius=16)
        card.pack(side="bottom", fill="x")
        b = card.body
        files = theme.paint(tk.Frame(b), bg="surface")
        files.pack(fill="x")
        self.want_mp4 = tk.BooleanVar(value=True)
        self.want_srt = tk.BooleanVar(value=True)
        self.want_ass = tk.BooleanVar(value=False)
        for var, label in ((self.want_mp4, "Vidéo MP4 avec sous-titres incrustés"), (self.want_srt, "Fichier .srt"),
                           (self.want_ass, "Fichier .ass (avec le style)")):
            ui.Toggle(files, var, bg="surface").pack(side="left")
            theme.paint(tk.Label(files, text=label, font=font("body")), bg="surface", fg="text").pack(
                side="left", padx=(S(root, 6), S(root, 18)))
        self.save_button = ui.Button(files, "Exporter la vidéo", "download", self.start_export, bg="surface",
                                     tooltip="Fabrique la vidéo sous-titrée (et les fichiers cochés). Peut être long.")
        self.save_button.pack(side="right")
        # Le plus courant : seulement changer le style et revenir a la fenetre principale, sans rien fabriquer.
        self.apply_button = ui.Button(files, "Appliquer le style et fermer", "check", self.apply_and_close,
                                      variant="primary", bg="surface",
                                      tooltip="Le style s'applique tout de suite aux sous-titres de la fenêtre principale "
                                              "et à « Exporter ma vidéo ». Rien n'est enregistré sur le disque.")
        self.apply_button.pack(side="right", padx=(0, S(root, 8)))
        self.cancel_button = ui.Button(files, "Annuler", "x", self.cancel_export, bg="surface")
        self.cancel_button.pack(side="right", padx=(0, S(root, 8)))
        self.cancel_button.set_enabled(False)
        # Doublage vocal (doublage.py) : la voix traduite est enregistree dans la video.
        dub_row = theme.paint(tk.Frame(b), bg="surface")
        dub_row.pack(fill="x", pady=(S(root, 10), 0))
        self.want_dub = tk.BooleanVar(value=False)
        ui.Toggle(dub_row, self.want_dub, bg="surface").pack(side="left")
        theme.paint(tk.Label(dub_row, text="Doubler la voix dans la langue traduite", font=font("body")),
                    bg="surface", fg="text").pack(side="left", padx=(S(root, 6), S(root, 12)))
        import doublage
        modes = list(doublage.MODES.items())
        self.dub_mode = ui.Select(dub_row, modes, modes[0][0], bg="surface", width=S(root, 300), title="Voix d'origine")
        self.dub_mode.pack(side="left")
        # Phase 1 : voix d'homme ou de femme (reglage commun a tout GUELAGLOU, moteur-local/voix_genre.py)
        import voix_genre
        ui.Select(dub_row, list(voix_genre.GENRES.items()), voix_genre.genre(), bg="surface", width=S(root, 170),
                  title="Voix du doublage", command=self.voice_genre_changed).pack(side="left", padx=(S(root, 8), 0))
        self.voice_info = tk.StringVar(value=self.voice_text())
        theme.paint(tk.Label(dub_row, textvariable=self.voice_info, font=font("small")), bg="surface", fg="muted").pack(
            side="left", padx=(S(root, 12), 0))
        self.progress = tk.Canvas(b, height=S(root, 8), highlightthickness=0, bd=0)
        theme.paint(self.progress, bg="surface")
        self.progress.pack(fill="x", pady=(S(root, 12), 0))
        self.progress.bind("<Configure>", lambda e: self.draw_progress())
        self.progress_value = 0.0
        self.status = tk.StringVar(value="La vidéo d'origine n'est jamais modifiée : un nouveau fichier est créé à côté.")
        theme.paint(tk.Label(b, textvariable=self.status, font=font("small"), anchor="w"), bg="surface", fg="muted").pack(
            fill="x", pady=(S(root, 6), 0))

    def voice_text(self):
        try:
            import doublage
            return "Voix : " + doublage.Voices().describe(self.target)
        except Exception:
            return "Voix : ?"

    def voice_genre_changed(self, value):
        import voix_genre
        voix_genre.set_genre(value)
        self.voice_info.set(self.voice_text())
        try:
            self.app.voice_genre_changed()          # la voix en direct suit le meme choix
        except Exception:
            pass

    def draw_progress(self, value=None):
        if value is not None:
            self.progress_value = max(0.0, min(1.0, value))
        t = theme.current()
        c = self.progress
        w, h = max(10, c.winfo_width()), int(float(c.cget("height")))
        c.delete("all")
        self._track = ui.rounded(w, h, h // 2, t["surface2"], bg=t["surface"])
        c.create_image(0, 0, image=self._track, anchor="nw")
        fw = int(w * self.progress_value)
        if fw >= h:
            self._fill = ui.rounded(fw, h, h // 2, t["progress"], bg=None, gradient=(t["progress"], t["accent2"]))
            c.create_image(0, 0, image=self._fill, anchor="nw")

    def build_style_tab(self, tab):
        root = self.root
        row = theme.paint(tk.Frame(tab), bg="surface")
        row.pack(fill="x")
        self.style_box = ui.Select(row, [(n, n) for n in self.styles], "Classique", command=self.load_style, bg="surface",
                                   width=S(root, 210), title="Style des sous-titres")
        self.style_box.pack(side="left")
        ui.Button(row, "Enregistrer ce style", "save", self.save_style, bg="surface", size="sm").pack(side="right")
        self.layout_label = theme.paint(tk.Label(tab, font=font("small"), anchor="w"), bg="surface", fg="muted")
        self.layout_label.pack(fill="x", pady=(S(root, 6), S(root, 6)))
        area = ui.ScrollArea(tab, bg="surface")
        area.pack(fill="both", expand=True)
        grid = area.inner
        theme.paint(grid, bg="surface")
        fonts = ev.available_fonts() or ["arialbd.ttf", "arial.ttf"]
        self.color_buttons, self.value_labels = {}, {}
        for key, label, kind, extra in SETTINGS:
            line = theme.paint(tk.Frame(grid), bg="surface")
            line.pack(fill="x", pady=S(root, 4), padx=(0, S(root, 8)))
            theme.paint(tk.Label(line, text=label, font=font("body"), anchor="w"), bg="surface", fg="text").pack(side="left")
            holder = theme.paint(tk.Frame(line), bg="surface")
            holder.pack(side="right")
            if kind == "font":
                var = tk.StringVar()
                widget = ui.Select(holder, [(f, f.rsplit(".", 1)[0]) for f in fonts], fonts[0],
                                   command=lambda v, var=var: (var.set(v), self.changed()), bg="surface",
                                   width=S(root, 200), title="Police")
                widget.pack()
                self.font_select = widget
            elif kind in ("int", "float"):
                var = tk.DoubleVar()
                low, high, step = extra
                value = theme.paint(tk.Label(holder, font=font("label"), width=4, anchor="e"), bg="surface", fg="text")
                value.pack(side="right", padx=(S(root, 8), 0))
                ui.Slider(holder, low, high, var, command=lambda v: self.changed(), length=S(root, 150), bg="surface",
                          step=step).pack(side="right")
                self.value_labels[key] = (value, kind)
                var.trace_add("write", lambda *a, k=key: self.show_value(k))
            elif kind == "bool":
                var = tk.BooleanVar()
                ui.Toggle(holder, var, command=self.changed, bg="surface").pack()
            elif kind == "choice":
                var = tk.StringVar(value=extra[0])
                ui.Segmented(holder, [(c, c.capitalize(), None) for c in extra], var, command=self.changed,
                             bg="surface", size="sm").pack()
            elif kind == "gradients":
                self.build_gradient_presets(holder)
                continue
            else:  # couleur : pastille arrondie qui ouvre la palette GUELAGLOU
                var = tk.StringVar()
                swatch = tk.Canvas(holder, width=S(root, 64), height=S(root, 28), highlightthickness=0, bd=0, cursor="hand2")
                theme.paint(swatch, bg="surface")
                swatch.pack(side="right")
                swatch.bind("<Button-1>", lambda e, k=key: self.pick_color(k))
                ui.IconButton(holder, "reset", lambda k=key: self.reset_color(k),
                              "Rétablir la couleur de base du style", size="sm", bg="surface").pack(
                    side="right", padx=(0, S(root, 6)))
                self.color_buttons[key] = swatch
            self.vars[key] = var

    GRADIENTS = [("Or", "#FFF3B0", "#F4A100"), ("Coucher de soleil", "#FFD200", "#F7516C"),
                 ("Océan", "#7FE3FF", "#1C6DF2"), ("Menthe", "#E8FFB0", "#2BD98F"), ("Feu", "#FFE259", "#FF4E1A"),
                 ("Lavande", "#F3D1FF", "#8E6CFF"), ("Argent", "#FFFFFF", "#AEB6C2"), ("Arc-en-ciel", "#FF5F6D", "#4AC6FF")]

    def build_gradient_presets(self, holder):
        """Pastilles de degrades tout faits : un clic met les deux couleurs et active le degrade."""
        root = self.root
        t = theme.current()
        w, h = S(root, 30), S(root, 22)
        for name, c1, c2 in self.GRADIENTS:
            chip = tk.Canvas(holder, width=w, height=h, highlightthickness=0, bd=0, cursor="hand2")
            theme.paint(chip, bg="surface")
            chip._img = self.gradient_pill(w, h, c1, c2, t)
            chip.create_image(0, 0, image=chip._img, anchor="nw")
            chip.pack(side="left", padx=(S(root, 3), 0))
            chip.bind("<Button-1>", lambda e, a=c1, b=c2: self.use_gradient(a, b))
            ui.Tooltip(chip, f"{name} ({c1} → {c2})")

    @staticmethod
    def gradient_pill(w, h, c1, c2, t):
        from PIL import Image, ImageTk
        import numpy as np
        a, b = (np.array(theme.rgb(c), dtype=np.float32) * 255 for c in (c1, c2))
        x = np.linspace(0, 1, w, dtype=np.float32)[None, :, None]
        colors = np.repeat((a * (1 - x) + b * x), h, axis=0).astype(np.uint8)
        mask = ui.rounded_pil(w, h, h // 2, "#FFFFFF").split()[3]
        pill = Image.new("RGBA", (w, h), ui._rgba(t["surface"]))
        pill.paste(Image.fromarray(colors, "RGB"), (0, 0), mask)
        return ImageTk.PhotoImage(pill)

    def use_gradient(self, c1, c2):
        self.style["color"], self.style["gradient_color"], self.style["gradient"] = c1, c2, True
        for key in ("color", "gradient_color", "gradient"):
            self.vars[key].set(self.style[key])
        for key in ("color", "gradient_color"):
            self.paint_swatch(key)
        self.schedule_preview()

    def show_value(self, key):
        label, kind = self.value_labels[key]
        try:
            value = self.vars[key].get()
        except (tk.TclError, ValueError):
            return
        label.configure(text=(f"{value:.1f}".replace(".", ",") if kind == "float" else f"{int(round(value))}"))

    def paint_swatch(self, key):
        t = theme.current()
        canvas = self.color_buttons[key]
        w, h = int(float(canvas.cget("width"))), int(float(canvas.cget("height")))
        canvas.delete("all")
        canvas._img = ui.rounded(w, h, S(self.root, 8), self.style[key], t["border"], 1, bg=t["surface"])
        canvas.create_image(0, 0, image=canvas._img, anchor="nw")

    def build_text_tab(self, tab):
        root = self.root
        theme.paint(tk.Label(tab, text="Cliquez une ligne pour la voir, double-cliquez pour corriger le texte.",
                             font=font("small"), anchor="w"), bg="surface", fg="muted").pack(fill="x")
        frame = theme.paint(tk.Frame(tab), bg="surface")
        frame.pack(fill="both", expand=True, pady=(S(root, 8), 0))
        self.table = ttk.Treeview(frame, columns=("time", "translation", "original"), show="headings")
        for column, title, width in (("time", "Début", 60), ("translation", "Traduction", 190), ("original", "Original", 150)):
            self.table.heading(column, text=title)
            self.table.column(column, width=S(root, width), stretch=column != "time")
        scroll = ui.Scrollbar(frame, command=self.table.yview, bg="surface")
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.table.pack(side="left", fill="both", expand=True)
        self.table.bind("<Double-1>", self.edit_line)
        self.table.bind("<<TreeviewSelect>>", self.table_selected)
        ui.Button(tab, "Corriger la ligne choisie", "edit", self.edit_line, bg="surface", size="sm").pack(
            anchor="e", pady=(S(root, 8), 0))

    # ---------------------------------------------------------------- styles
    def load_style(self, name):
        self.style = dict(self.styles[name])
        self.style_box.set(name)
        for key, var in self.vars.items():
            var.set(self.style[key])
        if hasattr(self, "font_select"):
            self.font_select.set(self.style["font"])
        for key in self.color_buttons:
            self.paint_swatch(key)
        self.layout_label.configure(text="Disposition : " + LAYOUTS.get(self.style["layout"], self.style["layout"]))
        self.schedule_preview()

    def read_settings(self):
        """Lit les reglages de l'ecran dans self.style (une valeur en cours de frappe est ignoree)."""
        for key, var in self.vars.items():
            try:
                value = var.get()
            except (tk.TclError, ValueError):
                continue
            if key == "font" and not value:
                continue
            kind = next(k for s_key, _l, k, _e in SETTINGS if s_key == key)
            if kind == "int":
                value = int(round(value))
            elif kind == "float":
                value = round(float(value), 2)
            self.style[key] = value

    def changed(self):
        self.read_settings()
        self.schedule_preview()

    def pick_color(self, key):
        import glou_apparence
        label = next(l for k, l, _kind, _e in SETTINGS if k == key)
        chosen = glou_apparence.ColorPicker(self.win, self.style[key], label).show()
        if chosen:
            self.style[key] = chosen.upper()
            self.vars[key].set(self.style[key])
            self.paint_swatch(key)
            self.schedule_preview()

    def reset_color(self, key):
        """Remet une seule couleur a sa valeur de base (celle du style choisi), sans toucher au reste."""
        base = self.styles.get(self.style_box.get(), {}).get(key) or ev.DEFAUT.get(key)
        if not base:
            return
        self.style[key] = base.upper()
        self.vars[key].set(self.style[key])
        self.paint_swatch(key)
        self.schedule_preview()

    def save_style(self):
        self.read_settings()
        name = ui.ask_text(self.win, "Enregistrer le style", "Nom de votre style :")
        if not name or not name.strip():
            return
        name = name.strip()[:40]
        ev.save_custom_style(name, self.style)
        self.styles = ev.load_styles()
        self.style_box.set_values([(n, n) for n in self.styles], name)
        ui.toast(self.win, f"Style « {name} » enregistré : il sera proposé à chaque export.")

    # ---------------------------------------------------------------- apercu
    # ---------------------------------------------------------------- lecture dans l'apercu
    def slider_moved(self):
        if getattr(self, "playing", False):
            self.start_play(self.time_var.get())
        else:
            self.schedule_preview(new_frame=True)

    def toggle_play(self):
        if getattr(self, "playing", False):
            self.stop_play()
        else:
            self.start_play(self.time_var.get())

    def start_play(self, t):
        """Lit la video a partir de t : un fil decode les images a la taille de l'apercu, les sous-titres sont
        dessines avec le style en cours (changer un reglage pendant la lecture se voit tout de suite).
        Le son vient de la fenetre principale de GUELAGLOU (son d'origine et doublage selon ses reglages)."""
        self.stop_play(keep_button=True)
        self.playing = True
        self.play_stop = threading.Event()
        self.play_frames = queue.Queue(maxsize=12)
        self.play_renderer = None
        self.play_image = None
        box_w = max(320, self.picture_box.winfo_width() - 4)
        box_h = max(200, self.picture_box.winfo_height() - 4)
        self.play_thread = threading.Thread(target=self._decode, args=(t, box_w, box_h, self.play_stop, self.play_frames),
                                            daemon=True)
        self.play_thread.start()
        self.play_button.set_text(icon_name="pause")
        self.sound = False
        app = self.app
        try:
            if app is not None and getattr(app, "audio", None) and str(app.video) == str(self.video):
                app.seek(t)
                if not app.audio.playing:
                    app.toggle()
                self.sound = True
        except Exception:
            self.sound = False
        self.play_origin = (time.monotonic(), t)
        self.win.after(15, self._play_tick)

    def stop_play(self, keep_button=False):
        if getattr(self, "playing", False):
            self.play_stop.set()
            self.playing = False
            if getattr(self, "sound", False):
                try:
                    if self.app.audio.playing:
                        self.app.toggle()
                except Exception:
                    pass
        if not keep_button and hasattr(self, "play_button"):
            self.play_button.set_text(icon_name="play")

    def _clock(self):
        if getattr(self, "sound", False):
            try:
                return self.app.audio.position()
            except Exception:
                pass
        started, t = self.play_origin
        return t + time.monotonic() - started

    def _decode(self, t, box_w, box_h, stop, frames):
        import av
        import numpy as np
        try:
            if str(self.video).lower().endswith(".lien"):
                import source_lien
                container = source_lien.open_media(self.video, "video", until=t + 20, stop=stop.is_set)
            else:
                container = av.open(str(self.video))
            with container:
                stream = container.streams.video[0]
                stream.thread_type = "AUTO"
                container.seek(int(max(0.0, t) / stream.time_base), stream=stream, backward=True)
                size = None
                for frame in container.decode(stream):
                    if stop.is_set():
                        return
                    if frame.time is None or frame.time < t - 0.04:
                        continue
                    if size is None:
                        rotation = ev.rotation_of(frame, stream)
                        fw, fh = (frame.height, frame.width) if rotation % 2 else (frame.width, frame.height)
                        k = min(box_w / fw, box_h / fh, 1.0)
                        size = (max(2, int(frame.width * k) // 2 * 2), max(2, int(frame.height * k) // 2 * 2), rotation)
                    image = frame.to_ndarray(format="rgb24", width=size[0], height=size[1])
                    if size[2]:
                        image = np.ascontiguousarray(np.rot90(image, size[2]))
                    while not stop.is_set():
                        try:
                            frames.put((frame.time, image), timeout=0.2)
                            break
                        except queue.Full:
                            continue
        except Exception as error:
            frames.put(("erreur", str(error)))
        frames.put(("fin", None))

    def _play_tick(self):
        from PIL import Image, ImageTk
        if not getattr(self, "playing", False):
            return
        try:
            now = self._clock()
            shown = None
            while True:
                try:
                    head = self.play_frames.queue[0]
                except IndexError:
                    break
                if head[0] == "fin" or head[0] == "erreur":
                    if shown is None:
                        self.play_frames.get_nowait()
                        self.stop_play()
                        if head[0] == "erreur":
                            self.status.set(f"Lecture impossible : {head[1]}")
                        return
                    break
                if head[0] <= now + 0.02:
                    shown = self.play_frames.get_nowait()
                else:
                    break
            if shown is not None:
                when, image = shown
                h, w = image.shape[:2]
                if self.play_renderer is None or self.play_renderer[0] != (w, h):
                    self.play_renderer = ((w, h), ev.SubtitleRenderer(self.style, w, h, self.target, self.language),
                                          ev.build_cues(self.items, self.style, w, h, self.target, self.language))
                _size, renderer, cues = self.play_renderer
                index = ev.cue_at(cues, when)
                if index is not None:
                    image = renderer.compose(image.copy(), cues[index], when)
                self.photo = ImageTk.PhotoImage(Image.fromarray(image))
                self.picture.configure(image=self.photo)
                self.time_var.set(when)
                self.time_label.configure(text=f"{int(when) // 60}:{int(when) % 60:02}")
        except Exception as error:
            self.stop_play()
            self.status.set(f"Lecture impossible : {error}")
            return
        self.win.after(15, self._play_tick)

    def first_time(self, t):
        if self.items and not any(i["start"] <= t < i["end"] for i in self.items):
            return float(self.items[0]["start"]) + 0.3
        return t

    def step(self, delta):
        if getattr(self, "playing", False):
            self.stop_play()
        t = self.time_var.get()
        starts = [float(i["start"]) for i in self.items]
        if not starts:
            return
        current = max([n for n, s in enumerate(starts) if s <= t + 0.01] or [0])
        index = max(0, min(len(starts) - 1, current + delta))
        self.time_var.set(starts[index] + 0.3)
        self.schedule_preview(new_frame=True)

    def apply_and_close(self):
        if getattr(self, "remember_job", None):
            self.win.after_cancel(self.remember_job)
        self.read_settings()
        self.remember_style()
        self.close()

    def remember_style(self):
        """Garde le style en cours (tous les reglages de cette fenetre) pour l'export de « Exporter ma vidéo »,
        et l'applique tout de suite aux sous-titres de la fenetre principale."""
        self.remember_job = None
        try:
            ev.save_custom_style(LIVE_STYLE, ev.full_style(self.style))
            self.styles[LIVE_STYLE] = ev.full_style(self.style)
            import centre_export
            prefs = centre_export.load_json(centre_export.PREFS, {})
            prefs.setdefault("derniers", {})["style"] = LIVE_STYLE
            centre_export.save_json(centre_export.PREFS, prefs)
            center = getattr(centre_export.ExportCenter, "_open", None)
            if center is not None and hasattr(center, "state"):      # centre d'export deja ouvert : il suit aussi
                center.state["style"] = LIVE_STYLE
        except Exception:
            pass
        try:                                   # fenetre principale : la phrase affichee prend le style tout de suite
            if self.app is not None and hasattr(self.app, "show_subtitle_text") and getattr(self.app, "_sub_text", ""):
                self.app.show_subtitle_text(self.app._sub_text)
        except Exception:
            pass

    def schedule_preview(self, new_frame=False):
        if getattr(self, "remember_job", None):
            self.win.after_cancel(self.remember_job)
        self.remember_job = self.win.after(600, self.remember_style)
        if getattr(self, "playing", False):
            self.play_renderer = None                 # le prochain sous-titre prend le nouveau style
            return
        if new_frame:
            self.frame_time = None
        if self.preview_job:
            self.win.after_cancel(self.preview_job)
        self.preview_job = self.win.after(180, self.refresh_preview)

    def refresh_preview(self):
        from PIL import ImageTk
        self.preview_job = None
        t = self.time_var.get()
        self.time_label.configure(text=f"{int(t) // 60}:{int(t) % 60:02}")
        try:
            if self.frame is None or self.frame_time is None or abs(self.frame_time - t) > 0.05:
                self.frame = ev.grab_frame(self.video, t)
                self.frame_time = t
            image = ev.preview(self.frame, self.items, self.style, t, self.target, self.language)
        except Exception as error:
            self.status.set(f"Aperçu impossible : {error}")
            return
        height, width = self.frame.shape[:2]
        shape = "verticale 9:16 (TikTok, Reels, Shorts)" if ev.is_vertical(width, height) else "horizontale 16:9"
        self.format_label.configure(text=f"Format détecté : vidéo {shape} — {width}×{height}. "
                                         "Taille et position du texte adaptées automatiquement.")
        box_w = max(320, self.picture_box.winfo_width() - 4)
        box_h = max(200, self.picture_box.winfo_height() - 4)
        image.thumbnail((box_w, box_h))
        self.photo = ImageTk.PhotoImage(image)
        self.picture.configure(image=self.photo)

    # ---------------------------------------------------------------- texte
    def fill_table(self):
        self.table.delete(*self.table.get_children())
        for index, item in enumerate(self.items):
            start = float(item["start"])
            self.table.insert("", "end", iid=str(index),
                              values=(f"{int(start) // 60}:{int(start) % 60:02}", item["translation"], item["original"]))

    def table_selected(self, _event=None):
        selection = self.table.selection()
        if selection:
            self.time_var.set(float(self.items[int(selection[0])]["start"]) + 0.3)
            self.schedule_preview(new_frame=True)

    def edit_line(self, _event=None):
        selection = self.table.selection()
        if not selection:
            return
        index = int(selection[0])
        item = self.items[index]
        t = theme.current()
        modal = ui.Modal(self.win, width=620)
        tk.Label(modal.body, text="Corriger le sous-titre", font=font("section"), bg=t["surface"], fg=t["text"],
                 anchor="w").pack(fill="x")
        fields = {}
        for key, label in (("translation", "Traduction"), ("original", "Original")):
            tk.Label(modal.body, text=label, font=font("label"), bg=t["surface"], fg=t["muted"], anchor="w").pack(
                fill="x", pady=(S(self.root, 10), S(self.root, 4)))
            box = tk.Text(modal.body, height=3, wrap="word", font=font("body"), relief="flat", bg=t["surface2"],
                          fg=t["text"], insertbackground=t["text"], padx=S(self.root, 8), pady=S(self.root, 6),
                          highlightthickness=1, highlightbackground=t["border"], highlightcolor=t["accent"])
            box.insert("1.0", item[key])
            box.pack(fill="x")
            fields[key] = box

        def apply():
            for key, box in fields.items():
                item[key] = " ".join(box.get("1.0", "end").split())
            self.table.item(str(index), values=(self.table.item(str(index))["values"][0], item["translation"], item["original"]))
            self.save_corrections()
            modal.close("ok")
            self.schedule_preview()
        row = tk.Frame(modal.body, bg=t["surface"])
        row.pack(fill="x", pady=(S(self.root, 16), 0))
        ui.Button(row, "Enregistrer", "check", apply, variant="primary", bg="surface").pack(side="right")
        ui.Button(row, "Annuler", None, lambda: modal.close(None), bg="surface").pack(side="right", padx=(0, S(self.root, 8)))
        modal.show()

    def save_corrections(self):
        """Les corrections sont aussi visibles dans le lecteur et gardees dans le cache de la video."""
        try:
            self.app.dirty = True
            self.app.save_cache(force=True)
            self.app.rebuild_transcript()
        except Exception:
            pass

    # ---------------------------------------------------------------- export
    def start_export(self):
        if not (self.want_mp4.get() or self.want_srt.get() or self.want_ass.get()):
            ui.message(self.win, "info", "Rien à enregistrer", "Activez au moins un fichier : vidéo MP4, .srt ou .ass.")
            return
        self.read_settings()
        self.cancel.clear()
        self.save_button.set_enabled(False)
        self.cancel_button.set_enabled(True)
        self.draw_progress(0.0)
        style, items = dict(self.style), [dict(i) for i in self.items]
        dub = None
        if self.want_dub.get() and self.want_mp4.get():
            import doublage
            dub = {"mode": self.dub_mode.get()}
        # choix lus ici (fil principal) : les variables Tk ne se lisent pas depuis le fil d'enregistrement
        wants = {"srt": self.want_srt.get(), "ass": self.want_ass.get(), "mp4": self.want_mp4.get()}
        self.worker = threading.Thread(target=self.run_export, args=(style, items, dub, wants), daemon=True)
        self.worker.start()
        self.win.after(200, self.poll)

    def run_export(self, style, items, dub=None, wants=None):
        wants = wants or {"srt": True, "ass": False, "mp4": True}
        made = []
        try:
            height, width = (self.frame.shape[:2] if self.frame is not None else ev.grab_frame(self.video, 0).shape[:2])
            if wants["srt"]:
                made.append(ev.write_srt(ev.output_path(self.video, self.target, ".srt"), items,
                                         bilingual=style["layout"] == "bilingue"))
            if wants["ass"]:
                made.append(ev.write_ass(ev.output_path(self.video, self.target, ".ass"), items, style, width, height,
                                         self.target, self.language))
            if wants["mp4"]:
                started = time.time()
                video = self.video
                if str(video).lower().endswith(".lien"):
                    # video en ligne : copie temporaire le temps de l'export, effacee juste apres
                    import source_lien
                    self.events.put(("progress", 0.0, "Récupération de la vidéo en ligne…"))
                    video = source_lien.local_copy(video, progress=lambda f, sp, eta: self.events.put(
                        ("progress", f * 0.3, f"Récupération de la vidéo en ligne : {int(f * 100)} %")), cancel=self.cancel)
                path, label = ev.export_video(video, items, style, self.target, self.language,
                                              ev.output_path(self.video, self.target, ".mp4"),
                                              progress=lambda f, text: self.events.put(("progress", f, text)),
                                              cancel=self.cancel, dub=dub)
                made.append(path)
                if video != self.video:
                    import source_lien
                    source_lien.forget_copies()
                self.events.put(("info", f"Encodé avec : {label} en {int(time.time() - started)} s"))
            self.events.put(("done", made))
        except InterruptedError:
            self.events.put(("cancelled", made))
        except Exception as error:
            import traceback
            self.events.put(("error", f"{error}\n\n{traceback.format_exc()[-600:]}"))

    def poll(self):
        finished = False
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            kind = event[0]
            if kind == "progress":
                self.draw_progress(event[1])
                self.status.set(f"Enregistrement : {event[1] * 100:.0f} %  ({event[2]})")
            elif kind == "info":
                self.last_info = event[1]
            elif kind == "done":
                finished = True
                self.draw_progress(1.0)
                try:
                    import mes_travaux                 # « Mes travaux » : retrouver plus tard les fichiers exportes
                    mes_travaux.add_exports(self.app.video, event[1])
                except Exception:
                    pass
                names = "\n".join(str(p) for p in event[1])
                self.status.set("Terminé. " + getattr(self, "last_info", ""))
                choice = ui.message(self.win, "success", "Votre vidéo est prête !",
                                    f"{len(event[1])} fichier{'s' if len(event[1]) > 1 else ''} enregistré"
                                    f"{'s' if len(event[1]) > 1 else ''} à côté de la vidéo d'origine. {getattr(self, 'last_info', '')}",
                                    details=names, buttons=[("Fermer", "secondary"), ("Ouvrir le dossier", "primary")])
                if choice == "Ouvrir le dossier" and event[1]:
                    import subprocess
                    subprocess.Popen(["explorer", "/select,", str(event[1][-1])])
            elif kind == "cancelled":
                finished = True
                self.draw_progress(0.0)
                self.status.set("Enregistrement annulé : la vidéo incomplète a été supprimée.")
            elif kind == "error":
                finished = True
                self.status.set("Erreur pendant l'enregistrement.")
                ui.message(self.win, "error", "L'enregistrement n'a pas abouti", event[1].split("\n\n")[0],
                           details=event[1])
        if finished:
            self.save_button.set_enabled(True)
            self.cancel_button.set_enabled(False)
        else:
            self.win.after(200, self.poll)

    def cancel_export(self):
        self.cancel.set()
        self.status.set("Annulation…")

    def close(self):
        if self.worker and self.worker.is_alive():
            choice = ui.message(self.win, "warning", "Une vidéo est en cours de fabrication",
                                "Vous avez cliqué « Exporter la vidéo ». Pour seulement changer le style, arrêtez "
                                "la fabrication : le style reste appliqué.",
                                buttons=[("Continuer la fabrication", "secondary"), ("Arrêter et fermer", "danger")])
            if choice != "Arrêter et fermer":
                return
            self.cancel.set()
        self.stop_play()
        if getattr(self, "remember_job", None):          # dernier reglage pas encore garde : on le garde maintenant
            self.win.after_cancel(self.remember_job)
            self.remember_style()
        self.win.destroy()
