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
from tkinter import messagebox, ttk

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
    def __init__(self, master=None, on_saved=None):
        self.on_saved = on_saved
        self.standalone = master is None
        self.window = tk.Tk() if master is None else tk.Toplevel(master)
        self.window.title(f"{theme.APP_NAME} — IA en ligne")
        self.window.geometry("820x860")
        self.window.minsize(640, 600)
        icon = ROOT / "video-locale" / ("glou.ico" if (ROOT / "video-locale" / "glou.ico").exists() else "polyglot.ico")
        if icon.exists():
            try:
                self.window.iconbitmap(str(icon))
            except tk.TclError:
                pass
        if master is not None:
            self.window.transient(master)
        # Theme GUELAGLOU : applique a toute l'application si cette fenetre est seule, sinon herite du programme.
        if self.standalone:
            theme.apply(self.window)
        else:
            theme.paint(self.window, bg="bg")
        buttons = ttk.Frame(self.window, padding=(14, 8, 14, 14))
        buttons.pack(side="bottom", fill="x")
        outer = ttk.Frame(self.window, padding=14)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="IA en ligne (facultatif)", style="Title.TLabel").pack(anchor="w")
        intro = ttk.Label(outer, text=INTRO, wraplength=650, justify="left", style="Muted.TLabel")
        intro.pack(anchor="w", fill="x", pady=(4, 12))
        outer.bind("<Configure>", lambda e: intro.configure(wraplength=max(300, e.width - 30)))
        config = cloud_ai.load_config()
        self.translation = Section(self, outer, "1. Traduction par IA — fluide et naturelle", config["translation"],
                                   cloud_ai.PROVIDERS, speech=False)
        self.speech = Section(self, outer, "2. Reconnaissance vocale en ligne — rend le direct rapide (conseil : Groq)",
                              config["speech"], cloud_ai.SPEECH_PROVIDERS, speech=True)
        self.restart = tk.BooleanVar(value=True)
        ttk.Checkbutton(outer, text="Redémarrer le moteur de l'extension Chrome pour appliquer les réglages",
                        variable=self.restart).pack(anchor="w", pady=(2, 8))
        ttk.Button(buttons, text="Enregistrer", style="Accent.TButton", command=self.save).pack(side="right")
        ttk.Button(buttons, text="Annuler", command=self.window.destroy).pack(side="right", padx=8)
        ttk.Label(buttons, text="Les clés restent sur ce PC, chiffrées pour votre compte Windows.",
                  style="Muted.TLabel").pack(side="left")

    def save(self):
        config = {"version": 1, "translation": self.translation.values(), "speech": self.speech.values()}
        for name, part, section in (("traduction", config["translation"], self.translation), ("reconnaissance", config["speech"], self.speech)):
            if part["enabled"] and not (part["key"] and part["url"] and part["model"]):
                messagebox.showwarning(theme.APP_NAME, f"Pour activer la {name} en ligne, il faut une clé API et un modèle.\n"
                                       "Cliquez « Lister les modèles » puis « Tester ».", parent=self.window)
                return
        try:
            cloud_ai.save_config(config)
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
