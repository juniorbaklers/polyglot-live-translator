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
from tkinter import colorchooser, messagebox, simpledialog, ttk

import export_video as ev
import glou_theme as theme

# Libelles des reglages affiches (cle du style -> texte, type, bornes).
SETTINGS = [
    ("font", "Police", "font", None),
    ("size", "Taille du texte (%)", "float", (1.5, 16, 0.5)),
    ("color", "Couleur du texte", "color", None),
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
LAYOUTS = {"phrase": "1 à 2 lignes", "bilingue": "Bilingue (original au-dessus)", "mots": "Quelques mots à la fois"}


class ExportWindow:
    """Fenetre ouverte par le bouton « 🎬 Vidéo traduite » de GUELAGLOU Video.
    app = la fenetre principale (App) : on y lit la video, les phrases, les langues."""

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
        self.win = tk.Toplevel(master)
        self.win.title(f"{theme.APP_NAME} Vidéo — Enregistrer la vidéo traduite")
        theme.paint(self.win, bg="bg")
        self.win.geometry("1340x800")
        self.win.minsize(1080, 640)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.vars = {}
        self.build()
        self.time_var.set(self.first_time(start_time))
        self.load_style("Classique")
        self.fill_table()
        self.win.after(100, self.refresh_preview)

    # ---------------------------------------------------------------- construction
    def build(self):
        # Barre du bas creee d'abord (pack side=bottom) : toujours visible, meme dans une petite fenetre.
        self.build_bottom()
        body = ttk.Frame(self.win, padding=10)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True)
        # Cadre de taille fixe en pixels : l'image d'apercu est reduite pour y tenir entierement.
        self.picture_box = theme.paint(tk.Frame(left, width=620, height=400), bg="video")
        self.picture_box.pack(fill="both", expand=True)
        self.picture_box.pack_propagate(False)
        self.picture = theme.paint(tk.Label(self.picture_box), bg="video")
        self.picture.pack(fill="both", expand=True)
        self.picture_box.bind("<Configure>", lambda e: self.schedule_preview())
        nav = ttk.Frame(left)
        nav.pack(fill="x", pady=(6, 0))
        ttk.Button(nav, text="◀ Phrase précédente", command=lambda: self.step(-1)).pack(side="left")
        ttk.Button(nav, text="Phrase suivante ▶", command=lambda: self.step(1)).pack(side="left", padx=6)
        self.time_var = tk.DoubleVar(value=0.0)
        scale = ttk.Scale(nav, from_=0, to=max(1.0, self.duration), variable=self.time_var,
                          command=lambda _: self.schedule_preview(new_frame=True))
        scale.pack(side="left", fill="x", expand=True, padx=8)
        self.time_label = ttk.Label(nav, width=8)
        self.time_label.pack(side="left")
        self.format_label = ttk.Label(left, style="Muted.TLabel")
        self.format_label.pack(anchor="w", pady=(4, 0))

        right = ttk.Frame(body, width=560)
        right.pack(side="left", fill="y", padx=(12, 0))
        right.pack_propagate(False)
        tabs = ttk.Notebook(right)
        tabs.pack(fill="both", expand=True)
        style_tab = ttk.Frame(tabs, padding=8)
        text_tab = ttk.Frame(tabs, padding=8)
        tabs.add(style_tab, text="Style")
        tabs.add(text_tab, text="Texte des sous-titres")
        self.build_style_tab(style_tab)
        self.build_text_tab(text_tab)


    def build_bottom(self):
        progress_row = ttk.Frame(self.win, padding=(10, 0, 10, 10))
        progress_row.pack(side="bottom", fill="x")
        self.progress = ttk.Progressbar(progress_row, maximum=1000)
        self.progress.pack(fill="x")
        self.status = tk.StringVar(value="La vidéo d'origine n'est jamais modifiée : un nouveau fichier est créé à côté.")
        ttk.Label(progress_row, textvariable=self.status).pack(anchor="w", pady=(4, 0))
        # Doublage vocal (doublage.py) : la voix traduite est enregistree dans la video.
        dub_row = ttk.Frame(self.win, padding=(10, 0, 10, 4))
        dub_row.pack(side="bottom", fill="x")
        self.want_dub = tk.BooleanVar(value=False)
        ttk.Checkbutton(dub_row, text="🔊 Doubler la voix dans la langue traduite", variable=self.want_dub).pack(side="left")
        import doublage
        self.dub_mode = ttk.Combobox(dub_row, state="readonly", values=list(doublage.MODES.values()), width=34)
        self.dub_mode.current(0)
        self.dub_mode.pack(side="left", padx=10)
        try:
            voice = doublage.Voices().describe(self.target)
        except Exception:
            voice = "?"
        ttk.Label(dub_row, text=f"Voix : {voice}", style="Muted.TLabel").pack(side="left")
        bottom = ttk.Frame(self.win, padding=(10, 0, 10, 6))
        bottom.pack(side="bottom", fill="x")
        self.want_mp4 = tk.BooleanVar(value=True)
        self.want_srt = tk.BooleanVar(value=True)
        self.want_ass = tk.BooleanVar(value=False)
        ttk.Checkbutton(bottom, text="Vidéo MP4 avec sous-titres incrustés", variable=self.want_mp4).pack(side="left")
        ttk.Checkbutton(bottom, text="Fichier .srt", variable=self.want_srt).pack(side="left", padx=10)
        ttk.Checkbutton(bottom, text="Fichier .ass (avec le style)", variable=self.want_ass).pack(side="left")
        self.cancel_button = ttk.Button(bottom, text="Annuler", command=self.cancel_export, state="disabled")
        self.cancel_button.pack(side="right")
        self.save_button = ttk.Button(bottom, text="🎬  Enregistrer", style="Accent.TButton", command=self.start_export)
        self.save_button.pack(side="right", padx=8)

    def build_style_tab(self, tab):
        row = ttk.Frame(tab)
        row.pack(fill="x")
        ttk.Label(row, text="Style").pack(side="left")
        self.style_box = ttk.Combobox(row, state="readonly", values=list(self.styles), width=24)
        self.style_box.pack(side="left", padx=6)
        self.style_box.bind("<<ComboboxSelected>>", lambda e: self.load_style(self.style_box.get()))
        ttk.Button(row, text="💾 Enregistrer ce style…", command=self.save_style).pack(side="right")
        self.layout_label = ttk.Label(tab, style="Muted.TLabel")
        self.layout_label.pack(anchor="w", pady=(2, 6))
        canvas = theme.paint(tk.Canvas(tab, highlightthickness=0), bg="bg")
        scroll = ttk.Scrollbar(tab, orient="vertical", command=canvas.yview)
        grid = ttk.Frame(canvas)
        grid.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=grid, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        fonts = ev.available_fonts() or ["arialbd.ttf", "arial.ttf"]
        self.color_buttons = {}
        for row_index, (key, label, kind, extra) in enumerate(SETTINGS):
            ttk.Label(grid, text=label).grid(row=row_index, column=0, sticky="w", pady=3)
            if kind == "font":
                var = tk.StringVar()
                widget = ttk.Combobox(grid, textvariable=var, values=fonts, width=22)
                widget.bind("<<ComboboxSelected>>", lambda e: self.changed())
            elif kind in ("int", "float"):
                var = tk.DoubleVar() if kind == "float" else tk.IntVar()
                low, high, step = extra
                widget = ttk.Spinbox(grid, textvariable=var, from_=low, to=high, increment=step, width=8,
                                     command=self.changed)
                widget.bind("<KeyRelease>", lambda e: self.changed())
            elif kind == "bool":
                var = tk.BooleanVar()
                widget = ttk.Checkbutton(grid, variable=var, command=self.changed)
            elif kind == "choice":
                var = tk.StringVar()
                widget = ttk.Combobox(grid, textvariable=var, values=extra, state="readonly", width=10)
                widget.bind("<<ComboboxSelected>>", lambda e: self.changed())
            else:  # couleur
                var = tk.StringVar()
                widget = tk.Button(grid, width=8, relief="groove", command=lambda k=key: self.pick_color(k))
                self.color_buttons[key] = widget
            widget.grid(row=row_index, column=1, sticky="w", padx=8)
            self.vars[key] = var

    def build_text_tab(self, tab):
        ttk.Label(tab, text="Double-cliquez sur une ligne pour corriger le texte.", style="Muted.TLabel").pack(anchor="w")
        frame = ttk.Frame(tab)
        frame.pack(fill="both", expand=True, pady=(6, 0))
        self.table = ttk.Treeview(frame, columns=("time", "translation", "original"), show="headings")
        for column, title, width in (("time", "Début", 60), ("translation", "Traduction", 190), ("original", "Original", 150)):
            self.table.heading(column, text=title)
            self.table.column(column, width=width, stretch=column != "time")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.table.bind("<Double-1>", self.edit_line)
        self.table.bind("<<TreeviewSelect>>", self.table_selected)

    # ---------------------------------------------------------------- styles
    def load_style(self, name):
        self.style = dict(self.styles[name])
        self.style_box.set(name)
        for key, var in self.vars.items():
            var.set(self.style[key])
        for key, button in self.color_buttons.items():
            button.configure(bg=self.style[key], activebackground=self.style[key])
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
            self.style[key] = value

    def changed(self):
        self.read_settings()
        self.schedule_preview()

    def pick_color(self, key):
        chosen = colorchooser.askcolor(color=self.style[key], parent=self.win, title="Choisir la couleur")[1]
        if chosen:
            self.style[key] = chosen.upper()
            self.vars[key].set(self.style[key])
            self.color_buttons[key].configure(bg=chosen, activebackground=chosen)
            self.schedule_preview()

    def save_style(self):
        self.read_settings()
        name = simpledialog.askstring("Enregistrer le style", "Nom de votre style :", parent=self.win)
        if not name:
            return
        name = name.strip()[:40]
        ev.save_custom_style(name, self.style)
        self.styles = ev.load_styles()
        self.style_box.configure(values=list(self.styles))
        self.style_box.set(name)
        self.status.set(f"Style « {name} » enregistré : il sera proposé à chaque export.")

    # ---------------------------------------------------------------- apercu
    def first_time(self, t):
        if self.items and not any(i["start"] <= t < i["end"] for i in self.items):
            return float(self.items[0]["start"]) + 0.3
        return t

    def step(self, delta):
        t = self.time_var.get()
        starts = [float(i["start"]) for i in self.items]
        if not starts:
            return
        current = max([n for n, s in enumerate(starts) if s <= t + 0.01] or [0])
        index = max(0, min(len(starts) - 1, current + delta))
        self.time_var.set(starts[index] + 0.3)
        self.schedule_preview(new_frame=True)

    def schedule_preview(self, new_frame=False):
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
        dialog = tk.Toplevel(self.win)
        dialog.title("Corriger le sous-titre")
        theme.paint(dialog, bg="bg")
        dialog.transient(self.win)
        dialog.grab_set()
        fields = {}
        for key, label in (("translation", "Traduction"), ("original", "Original")):
            ttk.Label(dialog, text=label).pack(anchor="w", padx=10, pady=(10, 2))
            box = theme.paint(tk.Text(dialog, width=70, height=3, wrap="word", font=("Segoe UI", 11), relief="flat"),
                              bg="surface2", fg="text", insertbackground="text")
            box.insert("1.0", item[key])
            box.pack(padx=10)
            fields[key] = box

        def apply():
            for key, box in fields.items():
                item[key] = " ".join(box.get("1.0", "end").split())
            self.table.item(str(index), values=(self.table.item(str(index))["values"][0], item["translation"], item["original"]))
            self.save_corrections()
            dialog.destroy()
            self.schedule_preview()
        row = ttk.Frame(dialog)
        row.pack(fill="x", padx=10, pady=10)
        ttk.Button(row, text="Enregistrer", command=apply).pack(side="right")
        ttk.Button(row, text="Annuler", command=dialog.destroy).pack(side="right", padx=6)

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
            messagebox.showinfo(f"{theme.APP_NAME} Vidéo", "Cochez au moins un fichier à enregistrer.", parent=self.win)
            return
        self.read_settings()
        self.cancel.clear()
        self.save_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")
        self.progress["value"] = 0
        style, items = dict(self.style), [dict(i) for i in self.items]
        dub = None
        if self.want_dub.get() and self.want_mp4.get():
            import doublage
            dub = {"mode": list(doublage.MODES)[self.dub_mode.current()]}
        self.worker = threading.Thread(target=self.run_export, args=(style, items, dub), daemon=True)
        self.worker.start()
        self.win.after(200, self.poll)

    def run_export(self, style, items, dub=None):
        made = []
        try:
            height, width = (self.frame.shape[:2] if self.frame is not None else ev.grab_frame(self.video, 0).shape[:2])
            if self.want_srt.get():
                made.append(ev.write_srt(ev.output_path(self.video, self.target, ".srt"), items,
                                         bilingual=style["layout"] == "bilingue"))
            if self.want_ass.get():
                made.append(ev.write_ass(ev.output_path(self.video, self.target, ".ass"), items, style, width, height,
                                         self.target, self.language))
            if self.want_mp4.get():
                started = time.time()
                path, label = ev.export_video(self.video, items, style, self.target, self.language,
                                              ev.output_path(self.video, self.target, ".mp4"),
                                              progress=lambda f, text: self.events.put(("progress", f, text)),
                                              cancel=self.cancel, dub=dub)
                made.append(path)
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
                self.progress["value"] = int(event[1] * 1000)
                self.status.set(f"Enregistrement : {event[1] * 100:.0f} %  ({event[2]})")
            elif kind == "info":
                self.last_info = event[1]
            elif kind == "done":
                finished = True
                self.progress["value"] = 1000
                names = "\n".join(str(p) for p in event[1])
                self.status.set("Terminé. " + getattr(self, "last_info", ""))
                messagebox.showinfo(f"{theme.APP_NAME} Vidéo", f"Fichiers enregistrés :\n{names}\n\n{getattr(self, 'last_info', '')}",
                                    parent=self.win)
            elif kind == "cancelled":
                finished = True
                self.progress["value"] = 0
                self.status.set("Enregistrement annulé : la vidéo incomplète a été supprimée.")
            elif kind == "error":
                finished = True
                self.status.set("Erreur pendant l'enregistrement.")
                messagebox.showerror(f"{theme.APP_NAME} Vidéo", event[1], parent=self.win)
        if finished:
            self.save_button.configure(state="normal")
            self.cancel_button.configure(state="disabled")
        else:
            self.win.after(200, self.poll)

    def cancel_export(self):
        self.cancel.set()
        self.status.set("Annulation…")

    def close(self):
        if self.worker and self.worker.is_alive():
            if not messagebox.askyesno(f"{theme.APP_NAME} Vidéo", "Un enregistrement est en cours. L'annuler et fermer ?", parent=self.win):
                return
            self.cancel.set()
        self.win.destroy()
