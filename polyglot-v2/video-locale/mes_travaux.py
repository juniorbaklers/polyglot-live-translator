# GUIDE -- « Mes travaux » : les videos deja ouvertes dans GUELAGLOU Video (fichiers du PC et liens en ligne).
#  - La liste est gardee sur ce PC dans glou_travaux.json (dossier du logiciel) : elle reste apres la fermeture.
#    Rien n'est copie : chaque travail pointe vers la video et vers sa traduction deja enregistree
#    (<video>.polyglot.json, ou <...>.lien.polyglot.json dans %LOCALAPPDATA%\GUELAGLOU\liens pour un lien).
#  - record(...) est appele par polyglot_video.py a l'ouverture, a chaque sauvegarde de la traduction et a la fermeture
#    (position de lecture, nombre de lignes, part traduite). add_exports(...) note les fichiers exportes.
#  - WorksWindow : fenetre « Mes travaux » (recherche, Reprendre, dossier, page du lien, retirer de la liste).
#    « Retirer de la liste » n'efface AUCUN fichier.
#  - find_old_works() : retrouve les travaux faits avant cette liste (traductions .polyglot.json deja sur le PC).
"""Liste des travaux de GUELAGLOU Video (videos deja traduites) et fenetre pour les reprendre."""
import json
import os
import subprocess
import threading
import time
import tkinter as tk
from tkinter import ttk
from pathlib import Path

import glou_theme as theme
import glou_ui as ui

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "glou_travaux.json"
LINKS = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "GUELAGLOU" / "liens"
LIMIT = 300                                   # au-dela, les plus anciens sortent de la liste (fichiers gardes)
_lock = threading.Lock()


def _read():
    try:
        data = json.loads(FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(data):
    try:
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, FILE)
    except OSError:
        pass


def exists():
    return FILE.is_file()


def entries():
    """Travaux du plus recent au plus ancien."""
    with _lock:
        works = _read().get("travaux", {})
    return sorted(works.values(), key=lambda w: w.get("ouvert", 0), reverse=True)


def settings():
    with _lock:
        return _read().get("reglages", {})


def set_setting(key, value):
    with _lock:
        data = _read()
        data.setdefault("reglages", {})[key] = value
        _write(data)


def record(video, **fields):
    """Cree ou met a jour le travail d'une video (champs donnes seulement)."""
    key = str(video)
    with _lock:
        data = _read()
        works = data.setdefault("travaux", {})
        work = works.get(key) or {"chemin": key, "cree": time.time(), "exports": []}
        work.update({k: v for k, v in fields.items() if v is not None})
        works[key] = work
        if len(works) > LIMIT:
            for old in sorted(works.values(), key=lambda w: w.get("ouvert", 0))[:len(works) - LIMIT]:
                works.pop(old["chemin"], None)
        _write(data)


def add_exports(video, paths):
    """Fichiers exportes (video MP4, .srt...) : gardes avec le travail pour les retrouver plus tard."""
    if not video or not paths:
        return
    key = str(video)
    with _lock:
        data = _read()
        work = data.setdefault("travaux", {}).get(key)
        if work is None:
            return
        known = [p for p in work.get("exports", []) if p not in map(str, paths)]
        work["exports"] = (known + [str(p) for p in paths])[-30:]
        work["exporte"] = time.time()
        _write(data)


def forget(video):
    """Retire un travail de la liste (aucun fichier n'est efface)."""
    with _lock:
        data = _read()
        data.setdefault("travaux", {}).pop(str(video), None)
        _write(data)


def is_link(path):
    return str(path).lower().endswith(".lien")


def available(work):
    return Path(work["chemin"]).is_file()


def _from_cache(cache):
    """Travail retrouve a partir d'une traduction deja enregistree (<video>.polyglot.json)."""
    video = Path(str(cache)[:-len(".polyglot.json")])
    if not video.is_file():
        return None
    try:
        data = json.loads(cache.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    items = data.get("items") or []
    if not items:
        return None
    work = {"chemin": str(video), "ouvert": cache.stat().st_mtime, "cree": cache.stat().st_mtime,
            "titre": video.stem, "type": "lien" if is_link(video) else "fichier", "cible": data.get("target"),
            "langue": data.get("language"), "lignes": len(items), "termine": bool(data.get("complete")),
            "position": 0.0, "exports": [], "retrouve": True}
    if is_link(video):
        try:
            info = json.loads(video.read_text(encoding="utf-8"))
            work.update(titre=info.get("titre") or video.stem, page=info.get("page"), site=info.get("site"),
                        duree=info.get("duree") or 0)
        except (OSError, ValueError):
            pass
    covered = sum(max(0.0, b - a) for a, b in data.get("covered", []))
    if work.get("duree"):
        work["couvert"] = min(1.0, covered / work["duree"])
    elif items:
        work["duree"] = items[-1].get("end", 0)
        work["couvert"] = 1.0 if data.get("complete") else None
    return work


def find_old_works(extra_folders=(), stop=None):
    """Cherche les traductions deja faites (liens en ligne, Videos, Telechargements, Bureau, Documents...).
    Ajoute a la liste celles qui n'y sont pas encore. Renvoie le nombre de travaux ajoutes."""
    home = Path.home()
    folders = [LINKS] + [home / name for name in ("Videos", "Vidéos", "Downloads", "Téléchargements", "Desktop",
                                                  "Bureau", "Documents", "Music", "Musique")] + list(extra_folders)
    found, seen = [], set()
    for folder in folders:
        try:
            if not folder.is_dir() or folder.resolve() in seen:
                continue
            seen.add(folder.resolve())
        except OSError:
            continue
        for current, dirs, files in os.walk(folder):
            if stop is not None and stop.is_set():
                return 0
            # dossiers lourds et sans videos traduites : ignores (environnements Python, caches...)
            dirs[:] = [d for d in dirs if not d.startswith((".", "__")) and d not in ("node_modules", "AppData")]
            if current.count(os.sep) - str(folder).count(os.sep) > 6:
                dirs[:] = []
            for name in files:
                if name.endswith(".polyglot.json"):
                    work = _from_cache(Path(current) / name)
                    if work:
                        found.append(work)
    added = 0
    with _lock:
        data = _read()
        works = data.setdefault("travaux", {})
        for work in found:
            if work["chemin"] not in works:
                works[work["chemin"]] = work
                added += 1
        data.setdefault("reglages", {})["recherche_faite"] = time.time()
        _write(data)
    return added


# ------------------------------------------------------------------ affichage

def clock(seconds):
    seconds = int(max(0, seconds or 0))
    h, rest = divmod(seconds, 3600)
    return f"{h}:{rest // 60:02d}:{rest % 60:02d}" if h else f"{rest // 60}:{rest % 60:02d}"


def when(stamp):
    if not stamp:
        return ""
    now = time.localtime()
    then = time.localtime(stamp)
    hour = time.strftime("%H:%M", then)
    if then.tm_yday == now.tm_yday and then.tm_year == now.tm_year:
        return f"aujourd'hui à {hour}"
    yesterday = time.localtime(time.time() - 86400)
    if then.tm_yday == yesterday.tm_yday and then.tm_year == yesterday.tm_year:
        return f"hier à {hour}"
    months = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
    year = f" {then.tm_year}" if then.tm_year != now.tm_year else ""
    return f"le {then.tm_mday} {months[then.tm_mon - 1]}{year} à {hour}"


class WorksWindow:
    """Fenetre « Mes travaux » : chaque video deja traduite, a reprendre la ou on s'etait arrete."""

    def __init__(self, app, language_name, resume):
        self.app, self.root = app, app.root
        self.language_name, self.resume = language_name, resume
        self.modal = None
        self.search_var = tk.StringVar()
        self.searching = None

    def show(self):
        t = theme.current()
        root = self.root
        S = lambda px: ui.S(root, px)
        self.modal = modal = ui.Modal(root, width=780, radius=22)
        b = modal.body
        head = tk.Frame(b, bg=t["surface"])
        head.pack(fill="x")
        badge = tk.Canvas(head, width=S(44), height=S(44), bg=t["surface"], highlightthickness=0, bd=0)
        badge.pack(side="left", anchor="n")
        badge._c = ui.rounded(S(44), S(44), S(22), theme.mix(t["accent"], t["surface"], 0.82), bg=t["surface"])
        badge.create_image(0, 0, image=badge._c, anchor="nw")
        badge._i = ui.icon("clock", S(22), t["accent"])
        badge.create_image(S(22), S(22), image=badge._i)
        words = tk.Frame(head, bg=t["surface"])
        words.pack(side="left", fill="x", expand=True, padx=(S(12), 0))
        tk.Label(words, text="Mes travaux", bg=t["surface"], fg=t["text"], font=ui.font("section"),
                 anchor="w").pack(fill="x")
        tk.Label(words, text="Vos vidéos déjà traduites, gardées même après la fermeture de GUELAGLOU. "
                             "« Reprendre » rouvre la vidéo avec sa traduction, à l'endroit où vous vous étiez arrêté.",
                 bg=t["surface"], fg=t["muted"], font=ui.font("body"), anchor="w", justify="left",
                 wraplength=S(600)).pack(fill="x", pady=(S(2), 0))
        ui.IconButton(head, "x", lambda: modal.close(None), "Fermer", bg="surface").pack(side="right", anchor="n")

        bar = tk.Frame(b, bg=t["surface"])
        bar.pack(fill="x", pady=(S(14), S(8)))
        entry = ttk.Entry(bar, textvariable=self.search_var, font=ui.font("body"))
        entry.pack(side="left", fill="x", expand=True, ipady=S(3))
        ui.Tooltip(entry, "Rechercher par titre, dossier ou langue")
        self.search_var.trace_add("write", lambda *_a: self.fill())
        self.find_button = ui.Button(bar, "Retrouver d'anciens travaux", "search", self.find_old, size="sm",
                                     bg="surface", tooltip="Cherche sur ce PC les traductions faites avant cette liste "
                                                           "(Vidéos, Téléchargements, Bureau, Documents, liens en ligne)")
        self.find_button.pack(side="left", padx=(S(8), 0))
        self.count = tk.Label(b, bg=t["surface"], fg=t["muted"], font=ui.font("small"), anchor="w")
        self.count.pack(fill="x")

        height = min(S(470), int(root.winfo_height() * 0.6) or S(470))
        self.area = ui.ScrollArea(b, bg="surface", height=height)
        self.area.pack(fill="both", expand=True, pady=(S(6), 0))
        self.area.canvas.configure(height=height)

        foot = tk.Frame(b, bg=t["surface"])
        foot.pack(fill="x", pady=(S(14), 0))
        self.startup_var = tk.BooleanVar(value=settings().get("au_demarrage", True))
        ui.Toggle(foot, self.startup_var, command=lambda: set_setting("au_demarrage", self.startup_var.get()),
                  bg="surface").pack(side="left")
        tk.Label(foot, text="Afficher au démarrage", bg=t["surface"], fg=t["text"],
                 font=ui.font("label")).pack(side="left", padx=(S(8), 0))
        self.missing_button = ui.Button(foot, "Retirer les vidéos introuvables", "trash", self.forget_missing,
                                        size="sm", bg="surface", variant="ghost")
        ui.Button(foot, "Fermer", None, lambda: modal.close(None), bg="surface").pack(side="right")
        self.fill()
        entry.after(80, entry.focus_set)
        if not settings().get("recherche_faite") and not entries():
            self.root.after(300, self.find_old)
        modal.bind("<Return>", lambda e: self.resume_first())
        return modal.show()

    # ---- liste
    def visible(self):
        words = self.search_var.get().lower().split()
        out = []
        for work in entries():
            text = " ".join(str(work.get(k, "")) for k in ("titre", "chemin", "site", "page")).lower()
            text += " " + self.languages(work).lower()
            if all(w in text for w in words):
                out.append(work)
        return out

    def languages(self, work):
        source = work.get("langue")
        target = work.get("cible")
        parts = [self.language_name(source) if source else "", self.language_name(target) if target else ""]
        return " → ".join(p for p in parts if p)

    def fill(self):
        t = theme.current()
        S = lambda px: ui.S(self.root, px)
        inner = self.area.inner
        for child in inner.winfo_children():
            child.destroy()
        works = self.visible()
        total = len(entries())
        missing = [w for w in entries() if not available(w)]
        self.count.configure(text=(f"{len(works)} sur {total} travaux" if len(works) != total else
                                   "1 travail" if total == 1 else f"{total} travaux") if total else "")
        if missing:
            self.missing_button.pack(side="right", padx=(0, S(8)))
        else:
            self.missing_button.pack_forget()
        if not works:
            text = ("Aucun travail pour l'instant. Importez une vidéo ou collez un lien : elle apparaîtra ici, avec sa "
                    "traduction, même après la fermeture de GUELAGLOU.") if not total else "Aucun travail ne correspond."
            tk.Label(inner, text=text, bg=t["surface"], fg=t["muted"], font=ui.font("body"), wraplength=S(640),
                     justify="center").pack(pady=S(40))
            return
        for work in works[:120]:
            self.row(inner, work)
        self.area.canvas.yview_moveto(0)

    def row(self, parent, work):
        t = theme.current()
        S = lambda px: ui.S(self.root, px)
        ok = available(work)
        current = self.app.video is not None and str(self.app.video) == work["chemin"]
        fill = theme.mix(t["accent"], t["surface2"], 0.88) if current else t["surface2"]
        card = tk.Frame(parent, bg=fill, padx=S(12), pady=S(10))
        card.pack(fill="x", pady=(0, S(8)))
        link = work.get("type") == "lien" or is_link(work["chemin"])
        audio_only = work.get("image") is False
        icon_name = "link" if link else "music" if audio_only else "film"
        pic = tk.Label(card, bg=fill)
        pic._i = ui.icon(icon_name, S(22), t["accent"] if ok else t["muted"])
        pic.configure(image=pic._i)
        pic.pack(side="left", anchor="n", padx=(0, S(12)), pady=(S(2), 0))
        right = tk.Frame(card, bg=fill)
        right.pack(side="right", anchor="center")
        words = tk.Frame(card, bg=fill)
        words.pack(side="left", fill="x", expand=True)
        title = work.get("titre") or Path(work["chemin"]).stem
        tk.Label(words, text=title, bg=fill, fg=t["text"] if ok else t["muted"], font=ui.font("label"), anchor="w",
                 justify="left", wraplength=S(430)).pack(fill="x")
        where = (f"En ligne · {work.get('site') or 'lien'}" if link else str(Path(work["chemin"]).parent))
        details = [where]
        langs = self.languages(work)
        if langs:
            details.append(langs)
        tk.Label(words, text="  ·  ".join(details), bg=fill, fg=t["muted"], font=ui.font("small"), anchor="w",
                 justify="left", wraplength=S(430)).pack(fill="x", pady=(S(2), 0))
        state = []
        if not ok:
            state.append("Vidéo introuvable (déplacée, renommée ou effacée)")
        else:
            if work.get("termine"):
                state.append("Traduction terminée")
            elif work.get("couvert") is not None:
                state.append(f"Traduit à {int(round(100 * work['couvert']))} %")
            if work.get("lignes"):
                state.append(f"{work['lignes']} ligne{'s' if work['lignes'] > 1 else ''}")
            if work.get("position", 0) > 2:
                state.append(f"arrêté à {clock(work['position'])}" +
                             (f" sur {clock(work['duree'])}" if work.get("duree") else ""))
            if work.get("exports"):
                n = len(work["exports"])
                state.append(f"{n} export{'s' if n > 1 else ''}")
        state.append(("ouvert " if not work.get("retrouve") else "traduit ") + when(work.get("ouvert")))
        tk.Label(words, text="  ·  ".join(s for s in state if s), bg=fill,
                 fg=t["warning"] if not ok else t["muted"], font=ui.font("small"), anchor="w", justify="left",
                 wraplength=S(430)).pack(fill="x", pady=(S(2), 0))
        if ok and work.get("couvert") is not None and not work.get("termine"):
            bar = tk.Canvas(words, height=S(4), bg=fill, highlightthickness=0, bd=0)
            bar.pack(fill="x", pady=(S(6), 0))

            def draw(_e=None, c=bar, f=float(work["couvert"])):
                c.delete("all")
                w = max(10, c.winfo_width())
                c.create_rectangle(0, 0, w, S(4), fill=t["border"], outline="")
                c.create_rectangle(0, 0, int(w * max(0.0, min(1.0, f))), S(4), fill=t["progress"], outline="")
            bar.bind("<Configure>", draw)
        if ok:
            label = "Ouverte" if current else "Reprendre"
            ui.Button(right, label, "play", lambda w=work: self.open(w), variant="primary" if not current else "secondary",
                      size="sm", bg="surface2").pack(side="left")
        if link and work.get("page"):
            ui.IconButton(right, "globe", lambda w=work: self.open_page(w), "Ouvrir la page du site",
                          size="sm", bg="surface2").pack(side="left", padx=(S(6), 0))
        elif ok:
            ui.IconButton(right, "folder", lambda w=work: self.show_folder(w), "Afficher dans le dossier",
                          size="sm", bg="surface2").pack(side="left", padx=(S(6), 0))
        exports = [p for p in work.get("exports", []) if Path(p).is_file()]
        if exports:
            ui.IconButton(right, "download", lambda p=exports[-1]: self.select(p),
                          "Afficher la dernière vidéo exportée", size="sm", bg="surface2").pack(side="left", padx=(S(6), 0))
        ui.IconButton(right, "trash", lambda w=work: self.remove(w),
                      "Retirer de la liste (aucun fichier n'est effacé)", size="sm",
                      bg="surface2").pack(side="left", padx=(S(6), 0))
        for widget in (card, words, pic):
            widget.bind("<Double-Button-1>", lambda e, w=work: ok and self.open(w))

    # ---- actions
    def open(self, work):
        self.modal.close("reprendre")
        self.root.after(50, lambda: self.resume(work))

    def resume_first(self):
        works = [w for w in self.visible() if available(w)]
        if works:
            self.open(works[0])

    def remove(self, work):
        forget(work["chemin"])
        self.fill()
        ui.toast(self.root, "Retiré de la liste. La vidéo et sa traduction restent sur le PC.", "info")

    def forget_missing(self):
        gone = [w for w in entries() if not available(w)]
        for work in gone:
            forget(work["chemin"])
        self.fill()
        ui.toast(self.root, f"{len(gone)} vidéo{'s' if len(gone) > 1 else ''} introuvable{'s' if len(gone) > 1 else ''} "
                            "retirée(s) de la liste.", "info")

    def show_folder(self, work):
        self.select(work["chemin"])

    @staticmethod
    def select(path):
        try:
            subprocess.Popen(["explorer", "/select,", str(Path(path))])
        except Exception:
            pass

    def open_page(self, work):
        try:
            import webbrowser
            webbrowser.open(work["page"])
        except Exception:
            pass

    def find_old(self):
        if self.searching:
            return
        self.find_button.set_enabled(False)
        self.find_button.set_text("Recherche en cours…")
        stop = threading.Event()
        self.searching = stop
        result = {}

        def work():
            try:
                result["added"] = find_old_works(stop=stop)
            except Exception as error:
                result["error"] = str(error)

        def wait():
            if thread.is_alive():
                try:
                    self.root.after(200, wait)
                except tk.TclError:
                    stop.set()
                return
            self.searching = None
            try:
                if not self.modal.winfo_exists():
                    return
            except tk.TclError:
                return
            self.find_button.set_enabled(True)
            self.find_button.set_text("Retrouver d'anciens travaux")
            added = result.get("added", 0)
            self.fill()
            ui.toast(self.root, ("1 ancien travail retrouvé." if added == 1 else f"{added} anciens travaux retrouvés.")
                     if added else
                     "Aucun autre travail trouvé sur ce PC.", "success" if added else "info")
        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        wait()
