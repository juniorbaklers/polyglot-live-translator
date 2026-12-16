# GUIDE -- fenetre Windows (Tkinter) pour choisir le service IA et coller la cle API.
# Lancee par CONFIGURER_IA_EN_LIGNE.vbs et par le bouton 'IA en ligne' de Polyglot Video.
# restart_engine() redemarre le moteur pour appliquer le reglage.
"""Fenetre de reglage de l'IA en ligne de Polyglot (cle API, service, modele, test)."""
import json
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
sys.path.insert(0, str(ENGINE))
import cloud_ai  # noqa: E402
sys.path.insert(0, str(ROOT / "video-locale"))
import glou_theme as theme  # noqa: E402  (palettes et mode sombre / clair de GUELAGLOU)

INTRO = ("Facultatif. Avec une clé API, la traduction devient plus fluide et naturelle, et la reconnaissance "
         "vocale en ligne rend le direct plus rapide et plus précis, même sur un PC modeste.\n"
         "Le texte à traduire (et le son, si la reconnaissance en ligne est activée) est alors envoyé au service "
         "choisi, qui facture selon l'usage. Sans clé, GUELAGLOU reste 100 % local et gratuit. "
         "En cas de panne du service, GUELAGLOU revient tout seul au moteur local.")


INTRO_ACCES = ("Facultatif. Avec l'IA en ligne, la traduction devient plus fluide et naturelle, et la reconnaissance "
               "vocale en ligne rend le direct plus rapide et plus précis, même sur un PC modeste. Collez le code d'accès "
               "que l'administrateur de GUELAGLOU vous a donné. Le texte à traduire (et le son, si la reconnaissance "
               "en ligne est activée) passe alors par le relais GUELAGLOU. Sans code, GUELAGLOU reste 100 % local et "
               "gratuit. En cas de panne, il revient tout seul au moteur local.")


def allow_host(url):
    """Dans un programme ou le blocage Internet est actif (Polyglot Video), autoriser le service teste."""
    guard = sys.modules.get("offline_guard")
    if guard is None:
        return
    from urllib.parse import urlparse
    host = urlparse(url).hostname
    if host:
        guard.ALLOWED_HOSTS.add(host.lower())


def restart_engine():
    """Redemarre seulement le moteur Polyglot de ce dossier pour appliquer les reglages."""
    sys.path.insert(0, str(ROOT / "installation"))
    from windows_installer import stop_installed_engine
    stop_installed_engine(ROOT)
    try:
        config = json.loads((ROOT / "installation.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        config = {}
    python = Path(config.get("python") or ENGINE / ".venv" / "Scripts" / "python.exe")
    pythonw = python.with_name("pythonw.exe")
    subprocess.Popen([str(pythonw), str(ENGINE / "launcher.py")] + (["--light"] if config.get("light") else []),
                     cwd=str(ENGINE), creationflags=0x08000000)


class Section:
    def __init__(self, dialog, parent, title, part, providers, speech):
        self.dialog, self.part, self.providers, self.speech = dialog, part, providers, speech
        frame = ttk.LabelFrame(parent, text=title, padding=10)
        frame.pack(fill="x", pady=(0, 10))
        frame.columnconfigure(1, weight=1)
        self.enabled = tk.BooleanVar(value=part["enabled"])
        text = ("Utiliser la reconnaissance vocale en ligne (Whisper large, très rapide)" if speech
                else "Utiliser l'IA en ligne pour traduire")
        ttk.Checkbutton(frame, text=text, variable=self.enabled).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 6))

        ttk.Label(frame, text="Service").grid(row=1, column=0, sticky="w")
        self.keys = list(providers)
        self.provider = ttk.Combobox(frame, values=[providers[k]["label"] for k in self.keys], state="readonly")
        self.provider.grid(row=1, column=1, columnspan=2, sticky="ew", padx=6, pady=2)
        self.provider.current(self.keys.index(part["provider"]) if part["provider"] in self.keys else 0)
        self.provider.bind("<<ComboboxSelected>>", lambda e: self.provider_changed())
        self.link = theme.paint(tk.Label(frame, text="Obtenir une clé ↗", cursor="hand2", font=("Segoe UI", 9, "underline")),
                                bg="bg", fg="accent2")
        self.link.grid(row=1, column=3, sticky="w")
        self.link.bind("<Button-1>", lambda e: self.open_keys())

        ttk.Label(frame, text="Adresse").grid(row=2, column=0, sticky="w")
        self.url = tk.StringVar(value=part["url"])
        self.url_entry = ttk.Entry(frame, textvariable=self.url)
        self.url_entry.grid(row=2, column=1, columnspan=3, sticky="ew", padx=6, pady=2)

        ttk.Label(frame, text="Clé API").grid(row=3, column=0, sticky="w")
        self.key = tk.StringVar(value=part["key"])
        self.key_entry = ttk.Entry(frame, textvariable=self.key, show="•")
        self.key_entry.grid(row=3, column=1, columnspan=2, sticky="ew", padx=6, pady=2)
        self.reveal = tk.BooleanVar(value=False)
        ttk.Checkbutton(frame, text="Afficher", variable=self.reveal,
                        command=lambda: self.key_entry.configure(show="" if self.reveal.get() else "•")).grid(row=3, column=3, sticky="w")

        ttk.Label(frame, text="Modèle").grid(row=4, column=0, sticky="w")
        self.model = ttk.Combobox(frame, values=[part["model"]] if part["model"] else [])
        self.model.set(part["model"])
        self.model.grid(row=4, column=1, sticky="ew", padx=6, pady=2)
        ttk.Button(frame, text="Lister les modèles", command=self.list_models).grid(row=4, column=2, sticky="ew", padx=(0, 6))
        ttk.Button(frame, text="Tester", command=self.test).grid(row=4, column=3, sticky="ew")

        self.result = theme.paint(tk.Label(frame, text="", font=("Segoe UI", 9), wraplength=560, justify="left", anchor="w"),
                                  bg="bg", fg="muted")
        self.result.grid(row=5, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.update_url_state()

    def provider_key(self):
        return self.keys[self.provider.current()]

    def provider_changed(self):
        preset = self.providers[self.provider_key()]
        self.url.set(preset["url"])
        self.model.configure(values=[preset["model"]] if preset["model"] else [])
        self.model.set(preset["model"])
        self.result.configure(text="Collez la clé de ce service, puis cliquez « Lister les modèles » ou « Tester ».", fg=theme.tokens()["muted"])
        self.update_url_state()

    def update_url_state(self):
        self.url_entry.configure(state="normal" if self.provider_key() == "custom" else "readonly")
        self.link.configure(text="Obtenir une clé ↗" if self.providers[self.provider_key()]["keys"] else "")

    def open_keys(self):
        address = self.providers[self.provider_key()]["keys"]
        if address:
            webbrowser.open(address)

    def values(self):
        return {"enabled": self.enabled.get(), "provider": self.provider_key(), "url": self.url.get().strip().rstrip("/"),
                "model": self.model.get().strip(), "key": self.key.get().strip()}

    def say(self, text, ok=True):
        t = theme.tokens()
        self.result.configure(text=text, fg=theme.readable(t["success"] if ok else t["danger"], t["bg"]))

    def background(self, work, done):
        allow_host(self.url.get().strip())

        def run():
            try:
                value = work()
                self.dialog.window.after(0, lambda: done(value, None))
            except Exception as error:
                message = str(error) or error.__class__.__name__
                self.dialog.window.after(0, lambda: done(None, message))
        threading.Thread(target=run, daemon=True).start()

    def list_models(self):
        part = self.values()
        if not part["key"] or not part["url"]:
            self.say("Collez d'abord la clé API (et l'adresse pour « Autre service »).", False)
            return
        self.say("Recherche des modèles disponibles…", True)

        def done(names, error):
            if error:
                self.say(error, False)
                return
            if self.speech:
                names = [n for n in names if "whisper" in n.lower() or "transcribe" in n.lower()] or names
                best = cloud_ai.pick_speech_model(names)
            else:
                best = cloud_ai.pick_text_model(names)
            self.model.configure(values=names)
            if best and (not self.model.get() or self.model.get() not in names):
                self.model.set(best)
            self.say(f"{len(names)} modèles trouvés. Choisi : {self.model.get() or '—'} "
                     "(un modèle rapide et économique ; vous pouvez en choisir un autre dans la liste).", True)
        self.background(lambda: cloud_ai.list_models(part, "openai" if self.speech else None), done)

    def test(self):
        part = self.values()
        if not part["key"] or not part["url"]:
            self.say("Collez d'abord la clé API.", False)
            return
        if not part["model"]:
            self.say("Choisissez un modèle : cliquez « Lister les modèles ».", False)
            return
        self.say("Test en cours…", True)

        def done(value, error):
            if error:
                self.say("Échec : " + error, False)
            elif self.speech:
                self.say(f"Reconnaissance en ligne opérationnelle (réponse en {value:.1f} s).", True)
            else:
                translation, seconds = value
                self.say(f"Fonctionne ({seconds:.1f} s) : « {translation} »", True)
        self.background(lambda: cloud_ai.test_speech(part) if self.speech else cloud_ai.test_translation(part), done)


class Dialog:
    """Fenetre « IA en ligne ».
    Tout le monde : code d'acces GUELAGLOU donne par l'administrateur (la cle reste sur le relais, jamais sur ce PC).
    Administrateur (mot de passe verifie par le relais) : cles directes de ce PC, cles du relais, testeurs."""

    def __init__(self, master=None, on_saved=None):
        self.on_saved = on_saved
        self.standalone = master is None
        self.admin_password = None
        self.status = None
        self.window = tk.Tk() if master is None else tk.Toplevel(master)
        self.window.title(f"{theme.APP_NAME} — IA en ligne")
        screen = self.window.winfo_screenheight()
        self.window.geometry(f"820x{min(760, screen - 90)}+{max(0, (self.window.winfo_screenwidth() - 820) // 2)}+20")
        self.window.minsize(640, 520)
        icon = ROOT / "video-locale" / ("glou.ico" if (ROOT / "video-locale" / "glou.ico").exists() else "polyglot.ico")
        if icon.exists():
            try:
                self.window.iconbitmap(str(icon))
            except tk.TclError:
                pass
        if master is not None:
            self.window.transient(master)
        if self.standalone:
            theme.apply(self.window)
        else:
            theme.paint(self.window, bg="bg")
        buttons = ttk.Frame(self.window, padding=(14, 8, 14, 14))
        buttons.pack(side="bottom", fill="x")
        # Contenu defilant (molette) : rien n'est jamais coupe, meme en mode administrateur sur un petit ecran.
        holder = ttk.Frame(self.window)
        holder.pack(fill="both", expand=True)
        canvas = tk.Canvas(holder, highlightthickness=0, bd=0, bg=theme.tokens()["bg"])
        bar = ttk.Scrollbar(holder, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        outer = ttk.Frame(canvas, padding=14)
        inside = canvas.create_window(0, 0, window=outer, anchor="nw")
        outer.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(inside, width=e.width))

        def wheel(event):
            if canvas.winfo_height() < outer.winfo_reqheight():
                canvas.yview_scroll(int(-event.delta / 120), "units")
        self.window.bind("<MouseWheel>", wheel, add="+")
        self.canvas = canvas
        self.outer = outer
        ttk.Label(outer, text="IA en ligne (facultatif)", style="Title.TLabel").pack(anchor="w")
        intro = ttk.Label(outer, text=INTRO_ACCES, wraplength=650, justify="left", style="Muted.TLabel")
        intro.pack(anchor="w", fill="x", pady=(4, 12))
        outer.bind("<Configure>", lambda e: intro.configure(wraplength=max(300, e.width - 30)))
        config = cloud_ai.load_config()
        self.config = config

        # --- acces par code (testeurs et administrateur)
        box = ttk.LabelFrame(outer, text="Accès GUELAGLOU — code donné par l'administrateur", padding=10)
        box.pack(fill="x", pady=(0, 10))
        box.columnconfigure(1, weight=1)
        ttk.Label(box, text="Code d'accès").grid(row=0, column=0, sticky="w")
        stored_code = next((config[p]["key"] for p in ("translation", "speech") if cloud_ai.uses_relay(config[p])), "")
        self.code = tk.StringVar(value=stored_code)
        self.code_entry = ttk.Entry(box, textvariable=self.code, show="•")
        self.code_entry.grid(row=0, column=1, sticky="ew", padx=6, pady=2)
        self.reveal = tk.BooleanVar(value=False)
        ttk.Checkbutton(box, text="Afficher", variable=self.reveal,
                        command=lambda: self.code_entry.configure(show="" if self.reveal.get() else "•")).grid(row=0, column=2)
        ttk.Button(box, text="Vérifier", command=self.check_code).grid(row=0, column=3, padx=(6, 0))
        self.use_translation = tk.BooleanVar(value=cloud_ai.uses_relay(config["translation"]) and config["translation"]["enabled"])
        self.use_speech = tk.BooleanVar(value=cloud_ai.uses_relay(config["speech"]) and config["speech"]["enabled"])
        ttk.Checkbutton(box, text="Traduire avec l'IA en ligne (plus fluide)", variable=self.use_translation).grid(
            row=1, column=0, columnspan=4, sticky="w", pady=(8, 0))
        ttk.Checkbutton(box, text="Reconnaissance vocale en ligne (direct plus rapide)", variable=self.use_speech).grid(
            row=2, column=0, columnspan=4, sticky="w")
        self.code_result = theme.paint(tk.Label(box, text="", font=("Segoe UI", 9), wraplength=600, justify="left",
                                                anchor="w"), bg="bg", fg="muted")
        self.code_result.grid(row=3, column=0, columnspan=4, sticky="w", pady=(6, 0))
        box.bind("<Configure>", lambda e: self.code_result.configure(wraplength=max(300, e.width - 30)))
        direct = [name for name, part in (("traduction", config["translation"]), ("voix", config["speech"]))
                  if part["enabled"] and part["key"] and not cloud_ai.uses_relay(part)]
        if direct:
            ttk.Label(outer, text="Ce PC utilise aussi des clés directes réglées par l'administrateur ("
                      + " et ".join(direct) + ").", style="Muted.TLabel").pack(anchor="w", pady=(0, 6))

        # --- partie administrateur (cachee tant que le mot de passe n'est pas donne)
        self.admin_frame = ttk.Frame(outer)
        self.translation = Section(self, self.admin_frame, "Clés directes de ce PC — 1. Traduction par IA",
                                   config["translation"] if not cloud_ai.uses_relay(config["translation"])
                                   else cloud_ai.default_config()["translation"] | {"provider": "anthropic",
                                   "url": cloud_ai.PROVIDERS["anthropic"]["url"], "model": cloud_ai.PROVIDERS["anthropic"]["model"]},
                                   {k: v for k, v in cloud_ai.PROVIDERS.items() if k != "guelaglou"}, speech=False)
        self.speech = Section(self, self.admin_frame, "Clés directes de ce PC — 2. Reconnaissance vocale (conseil : Groq)",
                              config["speech"] if not cloud_ai.uses_relay(config["speech"])
                              else cloud_ai.default_config()["speech"] | {"provider": "groq",
                              "url": cloud_ai.SPEECH_PROVIDERS["groq"]["url"], "model": cloud_ai.SPEECH_PROVIDERS["groq"]["model"]},
                              {k: v for k, v in cloud_ai.SPEECH_PROVIDERS.items() if k != "guelaglou"}, speech=True)
        admin_tools = ttk.Frame(self.admin_frame)
        admin_tools.pack(fill="x", pady=(0, 6))
        ttk.Button(admin_tools, text="Relais et testeurs (codes d'accès, limites, usage)…", style="Accent.TButton",
                   command=lambda: AdminWindow(self)).pack(side="left")
        self.remember = tk.BooleanVar(value=bool(cloud_ai.remembered_admin_password()))
        ttk.Checkbutton(admin_tools, text="Se souvenir du mot de passe sur ce PC", variable=self.remember).pack(
            side="left", padx=12)

        self.restart = tk.BooleanVar(value=True)
        self.restart_check = ttk.Checkbutton(outer, text="Redémarrer le moteur de l'extension Chrome pour appliquer les réglages",
                                             variable=self.restart)
        self.restart_check.pack(anchor="w", pady=(2, 8))
        ttk.Button(buttons, text="Enregistrer", style="Accent.TButton", command=self.save).pack(side="right")
        ttk.Button(buttons, text="Annuler", command=self.window.destroy).pack(side="right", padx=8)
        self.admin_button = ttk.Button(buttons, text="Mode administrateur", command=self.ask_admin)
        self.admin_button.pack(side="left")
        if stored_code:
            self.window.after(300, self.check_code)

    # ---- code d'acces
    def say_code(self, text, ok=True):
        t = theme.tokens()
        self.code_result.configure(text=text, fg=theme.readable(t["success"] if ok else t["danger"], t["bg"]))

    def check_code(self):
        code = self.code.get().strip()
        if not code:
            self.say_code("Collez le code d'accès que l'administrateur vous a donné.", False)
            return
        self.say_code("Vérification du code…", True)
        allow_host(cloud_ai.RELAIS_URL)

        def run():
            try:
                status = cloud_ai.relay_status(code)
                self.window.after(0, lambda: self.show_status(status, None))
            except Exception as error:
                message = str(error) or error.__class__.__name__
                self.window.after(0, lambda: self.show_status(None, message))
        threading.Thread(target=run, daemon=True).start()

    def show_status(self, status, error):
        if error:
            self.status = None
            self.say_code(error, False)
            return
        self.status = status
        parts = [f"Code valide — {status.get('nom', '')}."]
        offers = [name for name, on in (("traduction", status.get("traduction")), ("reconnaissance vocale", status.get("voix"))) if on]
        parts.append("Disponible : " + (", ".join(offers) if offers else "rien pour l'instant (l'administrateur n'a pas encore réglé le relais)") + ".")
        limits = status.get("limites") or {}
        today = status.get("aujourdhui") or {}
        if limits.get("phrases_jour") is not None:
            parts.append(f"Aujourd'hui : {today.get('phrases', 0)} / {limits['phrases_jour']} phrases.")
        if limits.get("minutes_jour") is not None:
            parts.append(f"Voix : {today.get('minutes', 0)} / {limits['minutes_jour']} min.")
        if status.get("expire"):
            parts.append(f"Valable jusqu'au {status['expire']}.")
        self.say_code(" ".join(parts), True)
        if status.get("traduction") and not self.use_translation.get() and not self.config["translation"]["enabled"]:
            self.use_translation.set(True)
        if status.get("voix") and not self.use_speech.get() and not self.config["speech"]["enabled"]:
            self.use_speech.set(True)

    def relay_part(self, enabled, model):
        return {"enabled": bool(enabled), "provider": "guelaglou", "url": cloud_ai.RELAIS_URL,
                "model": model or "auto", "key": self.code.get().strip()}

    # ---- administrateur
    def ask_admin(self):
        if self.admin_password:
            AdminWindow(self)
            return
        remembered = cloud_ai.remembered_admin_password()
        password = remembered or simpledialog.askstring(theme.APP_NAME, "Mot de passe administrateur :", show="•",
                                                         parent=self.window)
        if not password:
            return
        self.admin_button.configure(state="disabled", text="Vérification…")
        allow_host(cloud_ai.RELAIS_URL)

        def run():
            try:
                cloud_ai.relay_admin(password, "etat")
                self.window.after(0, lambda: self.admin_ok(password))
            except Exception as error:
                message = str(error) or error.__class__.__name__
                self.window.after(0, lambda: self.admin_refused(message, bool(remembered)))
        threading.Thread(target=run, daemon=True).start()

    def admin_refused(self, message, was_remembered):
        self.admin_button.configure(state="normal", text="Mode administrateur")
        if was_remembered:
            cloud_ai.remember_admin_password("")
        messagebox.showerror(theme.APP_NAME, message, parent=self.window)

    def admin_ok(self, password):
        self.admin_password = password
        self.admin_button.configure(state="normal", text="Relais et testeurs…")
        self.admin_frame.pack(fill="x", before=self.restart_check)
        height = min(980, self.window.winfo_screenheight() - 90)      # jamais plus grand que l'ecran
        self.window.geometry(f"820x{height}+{self.window.winfo_x()}+20")
        self.window.update_idletasks()
        self.canvas.yview_moveto(0.33)                 # montre les cles directes qui viennent d'apparaitre

    def save(self):
        old = cloud_ai.load_config()
        config = {"version": 1, "translation": dict(old["translation"]), "speech": dict(old["speech"])}
        status = self.status or {}
        for name, section, use, model in (("translation", self.translation, self.use_translation, status.get("modele_traduction")),
                                          ("speech", self.speech, self.use_speech, status.get("modele_voix"))):
            direct = section.values() if self.admin_password else None
            if direct and direct["enabled"]:
                if not (direct["key"] and direct["url"] and direct["model"]):
                    label = "la traduction" if name == "translation" else "la reconnaissance vocale"
                    messagebox.showwarning(theme.APP_NAME, f"Pour activer {label} avec une clé directe, il faut une clé et un "
                                           "modèle.\nCliquez « Lister les modèles » puis « Tester ».", parent=self.window)
                    return
                config[name] = direct
            elif use.get() and self.code.get().strip():
                config[name] = self.relay_part(True, model)
            elif cloud_ai.uses_relay(old[name]) or self.admin_password:
                # code non utilise pour cette partie (ou cles directes desactivees par l'administrateur)
                config[name] = self.relay_part(False, model) if self.code.get().strip() else dict(old[name], enabled=False)
            # sinon : cles directes de l'administrateur gardees telles quelles (un testeur ne peut pas les changer)
        try:
            cloud_ai.save_config(config)
            if self.admin_password:
                cloud_ai.remember_admin_password(self.admin_password if self.remember.get() else "")
        except Exception as error:
            messagebox.showerror(theme.APP_NAME, f"Enregistrement impossible : {error}", parent=self.window)
            return
        message = "Réglages enregistrés."
        if self.restart.get() and sys.platform == "win32":
            try:
                restart_engine()
                message += "\n\nLe moteur de l'extension a redémarré. Actualisez la page de la vidéo dans Chrome avant de relancer la traduction."
            except Exception as error:
                message += f"\n\nRedémarrage du moteur impossible ({error}). Utilisez REDEMARRER_POLYGLOT.vbs."
        summary = cloud_ai.describe(config)
        message += "\n\nActif : " + (summary if summary else "aucune IA en ligne (100 % local).")
        messagebox.showinfo(theme.APP_NAME, message, parent=self.window)
        if self.on_saved:
            self.on_saved()
        self.window.destroy()


class AdminWindow:
    """Administration du relais : cles du relais (jamais envoyees aux testeurs), testeurs et codes, usage."""

    def __init__(self, dialog):
        self.dialog = dialog
        self.password = dialog.admin_password
        self.state = {}
        win = self.window = tk.Toplevel(dialog.window)
        win.title(f"{theme.APP_NAME} — Relais et testeurs")
        win.geometry("980x700")
        win.minsize(760, 520)
        win.transient(dialog.window)
        theme.paint(win, bg="bg")
        tabs = ttk.Notebook(win)
        tabs.pack(fill="both", expand=True, padx=12, pady=12)
        self.build_people(tabs)
        self.build_keys(tabs)
        self.build_password(tabs)
        self.refresh()

    # ---- appels au relais (dans un fil)
    def call(self, action, done, **data):
        allow_host(cloud_ai.RELAIS_URL)

        def run():
            try:
                value = cloud_ai.relay_admin(self.password, action, **data)
                self.window.after(0, lambda: done(value, None))
            except Exception as error:
                message = str(error) or error.__class__.__name__
                self.window.after(0, lambda: done(None, message))
        threading.Thread(target=run, daemon=True).start()

    def fail(self, message):
        messagebox.showerror(theme.APP_NAME, message, parent=self.window)

    # ---- testeurs
    def build_people(self, tabs):
        frame = ttk.Frame(tabs, padding=10)
        tabs.add(frame, text="Testeurs et codes d'accès")
        ttk.Label(frame, text="Chaque testeur a son code. Vous pouvez le couper, limiter son usage par jour et fixer une date "
                  "de fin. L'usage est compté par le relais.", style="Muted.TLabel", wraplength=900,
                  justify="left").pack(anchor="w", pady=(0, 8))
        columns = (("nom", "Testeur", 170), ("code", "Code", 70), ("actif", "Accès", 80), ("expire", "Jusqu'au", 95),
                   ("limites", "Limites / jour", 140), ("jour", "Aujourd'hui", 120), ("mois", "30 derniers jours", 150),
                   ("dernier", "Dernier usage", 130))
        holder = ttk.Frame(frame)
        holder.pack(fill="both", expand=True)
        self.table = ttk.Treeview(holder, columns=[c[0] for c in columns], show="headings", selectmode="browse")
        for key, title, width in columns:
            self.table.heading(key, text=title)
            self.table.column(key, width=width, stretch=key in ("nom", "mois"))
        bar = ttk.Scrollbar(holder, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.table.pack(side="left", fill="both", expand=True)
        self.table.bind("<Double-1>", lambda e: self.edit_person())
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(8, 0))
        ttk.Button(row, text="Nouveau testeur…", style="Accent.TButton", command=self.new_person).pack(side="left")
        for text, command in (("Couper / rétablir l'accès", self.toggle_person), ("Limites et date…", self.edit_person),
                              ("Nouveau code", self.new_code), ("Supprimer", self.delete_person), ("Actualiser", self.refresh)):
            ttk.Button(row, text=text, command=command).pack(side="left", padx=(8, 0))
        self.people_info = ttk.Label(frame, text="", style="Muted.TLabel")
        self.people_info.pack(anchor="w", pady=(6, 0))

    def refresh(self):
        self.people_info.configure(text="Chargement…")

        def done(state, error):
            if error:
                self.people_info.configure(text="")
                self.fail(error)
                return
            self.state = state
            self.table.delete(*self.table.get_children())
            for person in state.get("acces", []):
                limits = []
                if person.get("limite_phrases_jour") is not None:
                    limits.append(f"{person['limite_phrases_jour']} phrases")
                if person.get("limite_minutes_jour") is not None:
                    limits.append(f"{person['limite_minutes_jour']} min")
                today, month = person.get("aujourdhui", {}), person.get("trente_jours", {})
                last = (person.get("dernier_usage") or "")[:16].replace("T", " ")
                self.table.insert("", "end", iid=person["id"], values=(
                    person["nom"], "…" + person["code_fin"], "actif" if person["actif"] else "coupé",
                    person.get("expire") or "sans fin", " · ".join(limits) or "sans limite",
                    f"{today.get('phrases', 0)} phrases · {today.get('minutes', 0)} min",
                    f"{month.get('phrases', 0)} phrases · {month.get('minutes', 0)} min", last or "jamais"))
            count = len(state.get("acces", []))
            self.people_info.configure(text=f"{count} testeur{'s' if count > 1 else ''}. Double-clic : modifier.")
            self.fill_keys()
        self.call("etat", done)

    def selected(self):
        chosen = self.table.selection()
        if not chosen:
            messagebox.showinfo(theme.APP_NAME, "Choisissez d'abord un testeur dans la liste.", parent=self.window)
            return None
        return next((p for p in self.state.get("acces", []) if p["id"] == chosen[0]), None)

    def person_form(self, title, person=None):
        """Petit formulaire : nom, limites par jour, date de fin. Renvoie un dict ou None."""
        form = tk.Toplevel(self.window)
        form.title(title)
        form.transient(self.window)
        theme.paint(form, bg="bg")
        body = ttk.Frame(form, padding=14)
        body.pack(fill="both", expand=True)
        fields = {}
        rows = (("nom", "Nom du testeur", (person or {}).get("nom", "")),
                ("limite_phrases_jour", "Phrases traduites par jour (vide = sans limite)",
                 (person or {}).get("limite_phrases_jour")),
                ("limite_minutes_jour", "Minutes de voix en ligne par jour (vide = sans limite)",
                 (person or {}).get("limite_minutes_jour")),
                ("expire", "Valable jusqu'au (AAAA-MM-JJ, vide = sans fin)", (person or {}).get("expire")))
        for index, (key, label, value) in enumerate(rows):
            ttk.Label(body, text=label).grid(row=index, column=0, sticky="w", pady=3)
            var = tk.StringVar(value="" if value is None else str(value))
            ttk.Entry(body, textvariable=var, width=28).grid(row=index, column=1, sticky="ew", padx=(10, 0), pady=3)
            fields[key] = var
        result = {}

        def ok():
            import datetime
            data = {"nom": fields["nom"].get().strip()}
            if not data["nom"]:
                messagebox.showwarning(theme.APP_NAME, "Donnez un nom au testeur.", parent=form)
                return
            try:
                text = fields["limite_phrases_jour"].get().strip()
                data["limite_phrases_jour"] = int(text) if text else None
                text = fields["limite_minutes_jour"].get().strip().replace(",", ".")
                data["limite_minutes_jour"] = float(text) if text else None
                text = fields["expire"].get().strip()
                data["expire"] = datetime.date.fromisoformat(text).isoformat() if text else None
            except ValueError:
                messagebox.showwarning(theme.APP_NAME, "Limites : des nombres. Date : AAAA-MM-JJ (ex. 2027-01-31).", parent=form)
                return
            result.update(data)
            form.destroy()
        buttons = ttk.Frame(body)
        buttons.grid(row=len(rows), column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text="Valider", style="Accent.TButton", command=ok).pack(side="right")
        ttk.Button(buttons, text="Annuler", command=form.destroy).pack(side="right", padx=8)
        form.grab_set()
        form.wait_window()
        return result or None

    def show_code(self, name, code):
        box = tk.Toplevel(self.window)
        box.title("Code d'accès")
        box.transient(self.window)
        theme.paint(box, bg="bg")
        body = ttk.Frame(box, padding=16)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=f"Code d'accès de {name}", style="Title.TLabel").pack(anchor="w")
        ttk.Label(body, text="Donnez ce code au testeur : il le colle dans « IA en ligne » → Code d'accès. Il ne sera plus "
                  "affiché ensuite (en cas de perte : « Nouveau code »).", style="Muted.TLabel", wraplength=460,
                  justify="left").pack(anchor="w", pady=(4, 10))
        var = tk.StringVar(value=code)
        entry = ttk.Entry(body, textvariable=var, width=36, font=("Consolas", 13))
        entry.pack(fill="x")
        entry.configure(state="readonly")

        def copy():
            box.clipboard_clear()
            box.clipboard_append(code)
            copied.configure(text="Copié dans le presse-papiers.")
        row = ttk.Frame(body)
        row.pack(fill="x", pady=(10, 0))
        ttk.Button(row, text="Copier le code", style="Accent.TButton", command=copy).pack(side="left")
        copied = ttk.Label(row, text="", style="Muted.TLabel")
        copied.pack(side="left", padx=10)
        ttk.Button(row, text="Fermer", command=box.destroy).pack(side="right")

    def new_person(self):
        data = self.person_form("Nouveau testeur")
        if not data:
            return

        def done(value, error):
            if error:
                self.fail(error)
                return
            self.show_code(data["nom"], value["code"])
            self.refresh()
        self.call("creer", done, **data)

    def edit_person(self):
        person = self.selected()
        if not person:
            return
        data = self.person_form(f"Modifier — {person['nom']}", person)
        if data:
            self.call("modifier", lambda v, e: self.fail(e) if e else self.refresh(), id=person["id"], **data)

    def toggle_person(self):
        person = self.selected()
        if person:
            self.call("modifier", lambda v, e: self.fail(e) if e else self.refresh(), id=person["id"],
                      actif=not person["actif"])

    def new_code(self):
        person = self.selected()
        if not person:
            return
        if not messagebox.askyesno(theme.APP_NAME, f"Créer un nouveau code pour {person['nom']} ?\nL'ancien code ne "
                                   "fonctionnera plus.", parent=self.window):
            return

        def done(value, error):
            if error:
                self.fail(error)
                return
            self.show_code(person["nom"], value["code"])
            self.refresh()
        self.call("nouveau_code", done, id=person["id"])

    def delete_person(self):
        person = self.selected()
        if person and messagebox.askyesno(theme.APP_NAME, f"Supprimer {person['nom']} et son historique d'usage ?\n"
                                          "Son code ne fonctionnera plus. Cette action est définitive.", parent=self.window):
            self.call("supprimer", lambda v, e: self.fail(e) if e else self.refresh(), id=person["id"])

    # ---- cles du relais
    def build_keys(self, tabs):
        frame = ttk.Frame(tabs, padding=10)
        tabs.add(frame, text="Clés du relais")
        ttk.Label(frame, text="Ces clés restent sur le relais GUELAGLOU (serveur) : elles servent aux testeurs, mais ne sont "
                  "jamais envoyées sur leur PC. Laissez la clé vide pour garder celle déjà enregistrée.",
                  style="Muted.TLabel", wraplength=900, justify="left").pack(anchor="w", pady=(0, 8))
        self.relay_parts = {}
        for part, title, table in (("traduction", "Traduction par IA", cloud_ai.PROVIDERS),
                                   ("voix", "Reconnaissance vocale (conseil : Groq)", cloud_ai.SPEECH_PROVIDERS)):
            box = ttk.LabelFrame(frame, text=title, padding=10)
            box.pack(fill="x", pady=(0, 10))
            box.columnconfigure(1, weight=1)
            keys = [k for k in table if k != "guelaglou"]
            widgets = {"keys": keys, "table": table}
            widgets["actif"] = tk.BooleanVar(value=True)
            ttk.Checkbutton(box, text="Proposer aux testeurs", variable=widgets["actif"]).grid(row=0, column=0, columnspan=4, sticky="w")
            ttk.Label(box, text="Service").grid(row=1, column=0, sticky="w")
            widgets["provider"] = ttk.Combobox(box, values=[table[k]["label"] for k in keys], state="readonly")
            widgets["provider"].grid(row=1, column=1, columnspan=3, sticky="ew", padx=6, pady=2)
            widgets["provider"].current(0)
            widgets["provider"].bind("<<ComboboxSelected>>", lambda e, p=part: self.relay_provider_changed(p))
            ttk.Label(box, text="Adresse").grid(row=2, column=0, sticky="w")
            widgets["url"] = tk.StringVar(value=table[keys[0]]["url"])
            ttk.Entry(box, textvariable=widgets["url"]).grid(row=2, column=1, columnspan=3, sticky="ew", padx=6, pady=2)
            ttk.Label(box, text="Clé API").grid(row=3, column=0, sticky="w")
            widgets["key"] = tk.StringVar()
            ttk.Entry(box, textvariable=widgets["key"], show="•").grid(row=3, column=1, sticky="ew", padx=6, pady=2)
            widgets["hint"] = ttk.Label(box, text="", style="Muted.TLabel")
            widgets["hint"].grid(row=3, column=2, columnspan=2, sticky="w")
            ttk.Label(box, text="Modèle").grid(row=4, column=0, sticky="w")
            widgets["model"] = ttk.Combobox(box, values=[table[keys[0]]["model"]] if table[keys[0]]["model"] else [])
            widgets["model"].set(table[keys[0]]["model"])
            widgets["model"].grid(row=4, column=1, sticky="ew", padx=6, pady=2)
            ttk.Button(box, text="Lister les modèles", command=lambda p=part: self.relay_models(p)).grid(row=4, column=2, padx=(0, 6))
            ttk.Button(box, text="Enregistrer sur le relais", style="Accent.TButton",
                       command=lambda p=part: self.relay_save(p)).grid(row=4, column=3)
            widgets["result"] = ttk.Label(box, text="", style="Muted.TLabel", wraplength=860, justify="left")
            widgets["result"].grid(row=5, column=0, columnspan=4, sticky="w", pady=(6, 0))
            self.relay_parts[part] = widgets

    def relay_provider_changed(self, part):
        w = self.relay_parts[part]
        preset = w["table"][w["keys"][w["provider"].current()]]
        w["url"].set(preset["url"])
        w["model"].configure(values=[preset["model"]] if preset["model"] else [])
        w["model"].set(preset["model"])

    def fill_keys(self):
        for part, w in self.relay_parts.items():
            stored = self.state.get(part)
            if not stored:
                w["hint"].configure(text="aucune clé enregistrée")
                continue
            if stored.get("provider") in w["keys"]:
                w["provider"].current(w["keys"].index(stored["provider"]))
            w["url"].set(stored.get("url", ""))
            w["model"].set(stored.get("model", ""))
            w["actif"].set(stored.get("actif", True))
            w["hint"].configure(text=f"clé enregistrée {stored.get('cle_fin', '')}")

    def relay_values(self, part):
        w = self.relay_parts[part]
        provider = w["keys"][w["provider"].current()]
        kind = cloud_ai.PROVIDERS.get(provider, {}).get("kind", "openai") if part == "traduction" else "openai"
        return {"partie": part, "actif": w["actif"].get(), "provider": provider, "kind": kind,
                "url": w["url"].get().strip().rstrip("/"), "model": w["model"].get().strip(), "key": w["key"].get().strip()}

    def relay_save(self, part):
        w = self.relay_parts[part]
        w["result"].configure(text="Enregistrement…")

        def saved(value, error):
            if error:
                w["result"].configure(text="Échec : " + error)
                return
            w["key"].set("")
            stored = value.get(part) or {}
            w["hint"].configure(text=f"clé enregistrée {stored.get('cle_fin', '')}")
            if part == "traduction":
                w["result"].configure(text="Enregistré. Test de traduction…")
                self.call("tester", lambda v, e: w["result"].configure(
                    text=("Échec du test : " + e) if e else f"Fonctionne ({v['secondes']:.1f} s) : « {v['texte']} »"),
                    partie=part)
            else:
                w["result"].configure(text="Enregistré. Vérification de la clé…")
                self.call("modeles", lambda v, e: w["result"].configure(
                    text=("Échec : " + e) if e else "Clé acceptée par le service. Les testeurs peuvent l'utiliser."),
                    partie=part)
        self.call("regler", saved, **self.relay_values(part))

    def relay_models(self, part):
        w = self.relay_parts[part]
        values = self.relay_values(part)
        if values["key"]:
            w["result"].configure(text="Cliquez d'abord « Enregistrer sur le relais » avec la nouvelle clé.")
            return
        w["result"].configure(text="Recherche des modèles…")

        def done(value, error):
            if error:
                w["result"].configure(text="Échec : " + error)
                return
            names = value.get("modeles", [])
            if part == "voix":
                names = [n for n in names if "whisper" in n.lower() or "transcribe" in n.lower()] or names
            w["model"].configure(values=names)
            w["result"].configure(text=f"{len(names)} modèles. Choisissez-en un puis « Enregistrer sur le relais ».")
        self.call("modeles", done, partie=part)

    # ---- mot de passe
    def build_password(self, tabs):
        frame = ttk.Frame(tabs, padding=14)
        tabs.add(frame, text="Mot de passe administrateur")
        ttk.Label(frame, text="Ce mot de passe protège les clés et les codes. Gardez-le pour vous (10 caractères au moins).",
                  style="Muted.TLabel").pack(anchor="w", pady=(0, 10))
        self.new_password = tk.StringVar()
        self.new_password2 = tk.StringVar()
        for label, var in (("Nouveau mot de passe", self.new_password), ("Encore une fois", self.new_password2)):
            ttk.Label(frame, text=label).pack(anchor="w")
            ttk.Entry(frame, textvariable=var, show="•", width=40).pack(anchor="w", pady=(0, 8))
        ttk.Button(frame, text="Changer le mot de passe", style="Accent.TButton", command=self.change_password).pack(anchor="w")

    def change_password(self):
        new = self.new_password.get()
        if new != self.new_password2.get():
            self.fail("Les deux mots de passe sont différents.")
            return

        def done(value, error):
            if error:
                self.fail(error)
                return
            self.password = new
            self.dialog.admin_password = new
            if cloud_ai.remembered_admin_password():
                cloud_ai.remember_admin_password(new)
            self.new_password.set("")
            self.new_password2.set("")
            messagebox.showinfo(theme.APP_NAME, "Mot de passe changé.", parent=self.window)
        self.call("mot_de_passe", done, nouveau=new)


def open_dialog(master=None, on_saved=None):
    dialog = Dialog(master, on_saved)
    if dialog.standalone:
        dialog.window.mainloop()
    return dialog


if __name__ == "__main__":
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    open_dialog()
