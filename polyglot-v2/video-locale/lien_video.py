# GUIDE -- lire une video a partir d'un lien (YouTube, Facebook, TikTok, X, Vimeo... plus de 1000 sites).
#  - yt-dlp (licence Unlicense, domaine public ; accord de l'utilisateur le 16/12/2026) recupere la video.
#  - Tout passe par un PROCESSUS SEPARE (python -m yt_dlp) : le lecteur garde son garde-fou « 100 % hors ligne »,
#    Internet n'est utilise que quand l'utilisateur colle un lien et clique sur « Lire ».
#  - infos(url)            : titre, duree, site, qualites disponibles (sans rien telecharger).
#  - recuperer(...)        : image et son recuperes separement dans la qualite choisie, puis assembles par PyAV
#                            (sans FFmpeg) ; progression reelle (pourcentage, vitesse, temps restant), annulable.
#  - LinkDialog           : fenetre « Lire une vidéo à partir d'un lien » de GUELAGLOU Vidéo.
# Les videos sont rangees dans Videos\GUELAGLOU - liens (le meme lien deja recupere n'est pas retelecharge).
# A utiliser pour ses propres videos ou des videos que l'on a le droit d'utiliser (conditions des sites).
"""Lecture de videos a partir d'un lien (yt-dlp dans un processus separe)."""
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

import glou_theme as theme
import glou_ui as ui
from glou_ui import S, font

FOLDER = Path.home() / "Videos" / "GUELAGLOU - liens"
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
URL = re.compile(r"^(https?://)?([\w-]+\.)+[a-z]{2,}(/\S*)?$", re.I)


def python():
    exe = Path(sys.executable)
    console = exe.with_name("python.exe")             # pythonw n'a pas de sortie lisible
    return str(console if console.is_file() else exe)


def js_args():
    """YouTube demande de resoudre un petit calcul JavaScript avant de donner certaines pistes (sinon : erreur 403).
    yt-dlp utilise Node.js s'il est deja installe sur le PC (sinon, il fait sans : certaines pistes peuvent manquer)."""
    import shutil
    node = shutil.which("node")
    return ["--js-runtimes", f"node:{node}"] if node else []


def installed():
    try:
        import importlib.util
        return importlib.util.find_spec("yt_dlp") is not None
    except Exception:
        return False


def looks_like_url(text):
    text = (text or "").strip()
    return bool(text) and " " not in text and bool(URL.match(text))


def _run(args, timeout=60):
    result = subprocess.run([python(), "-m", "yt_dlp", *js_args(), *args], capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=timeout, creationflags=NO_WINDOW)
    if result.returncode:
        raise RuntimeError(friendly(result.stderr))
    return result.stdout


def friendly(error):
    """Message d'erreur yt-dlp -> phrase claire."""
    text = (error or "").strip().splitlines()
    last = next((line for line in reversed(text) if "ERROR" in line), text[-1] if text else "erreur inconnue")
    low = last.lower()
    if "requested format" in low:
        return "Format demandé indisponible (requested format)."     # le mot « format » sert au repli
    if "unsupported url" in low:
        return "Ce lien n'est pas pris en charge. Vérifiez qu'il mène bien à une vidéo."
    if "private" in low or "sign in" in low or "login" in low or "cookies" in low:
        return "Cette vidéo est privée ou demande d'être connecté au site : elle ne peut pas être lue ici."
    if "unavailable" in low or "removed" in low or "not available" in low:
        return "Cette vidéo n'est plus disponible ou n'est pas accessible depuis votre pays."
    if "getaddrinfo" in low or "network" in low or "timed out" in low or "connection" in low or "resolve" in low:
        return "Pas de connexion Internet (ou le site ne répond pas). Vérifiez votre connexion puis réessayez."
    return re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?", "", last)[:300]


def infos(url):
    """Titre, duree, site et qualites (hauteurs d'image) disponibles."""
    data = json.loads(_run(["-J", "--no-playlist", "--no-warnings", url], timeout=90))
    heights = sorted({int(f["height"]) for f in data.get("formats") or []
                      if f.get("height") and f.get("vcodec") not in (None, "none")}, reverse=True)
    subs = sorted({k.split("-")[0] for k, v in (data.get("subtitles") or {}).items() if v and k != "live_chat"})
    dubs = sorted({(f.get("language") or "").split("-")[0] for f in data.get("formats") or []
                   if f.get("vcodec") in (None, "none") and "dub" in (f.get("format_note") or "").lower() and f.get("language")})
    return {"titre": data.get("title") or "Vidéo", "duree": data.get("duration") or 0, "site": data.get("extractor_key") or "",
            "id": data.get("id") or "", "hauteurs": heights, "url": data.get("webpage_url") or url,
            "sous_titres": subs, "doublages": dubs, "raw": data}


def estimate_size(raw, height):
    """Taille approximative (octets) de l'image (hauteur <= height) + du son, d'apres les infos du site."""
    formats = raw.get("formats") or []
    duration = raw.get("duration") or 0

    def size(f):
        value = f.get("filesize") or f.get("filesize_approx")
        if not value and f.get("tbr") and duration:
            value = f["tbr"] * 1000 / 8 * duration
        return value or 0
    videos = [f for f in formats if f.get("vcodec") not in (None, "none") and (not height or (f.get("height") or 0) <= height)]
    audios = [f for f in formats if f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none")]
    video = max(videos, key=lambda f: ((f.get("height") or 0), -size(f)), default=None)
    audio = max(audios, key=lambda f: f.get("abr") or 0, default=None)
    return (size(video) if video else 0) + (size(audio) if audio and video and video.get("acodec") in (None, "none") else 0)


def safe_name(text):
    text = re.sub(r"[^\w\s\-]", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()[:80] or "Vidéo"


def target_path(info, height):
    FOLDER.mkdir(parents=True, exist_ok=True)
    label = f"{height}p" if height else "max"
    return FOLDER / f"{safe_name(info['titre'])} [{info['id'] or 'lien'}] {label}.mp4"


PROGRESS = re.compile(r"GLOU\s+([\d.]+)%\s+(\S+)\s+(\S+)")


def _download(url, fmt, out_template, progress, cancel, part, parts):
    """Un passage yt-dlp ; progress(fraction totale, vitesse, reste). Renvoie le chemin du fichier obtenu."""
    args = [python(), "-m", "yt_dlp", *js_args(), "--no-playlist", "--no-warnings", "--newline", "--progress", "--no-part",
            "-f", fmt, "-o", out_template,
            "--progress-template", "download:GLOU %(progress._percent_str)s %(progress._speed_str)s %(progress._eta_str)s",
            "--print", "after_move:filepath", url]
    process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                               errors="replace", creationflags=NO_WINDOW)
    path, other = None, []
    for line in process.stdout:
        if cancel.is_set():
            process.kill()
            raise InterruptedError("Récupération annulée")
        match = PROGRESS.search(line)
        if match:
            try:
                fraction = float(match.group(1)) / 100
            except ValueError:
                fraction = 0.0
            progress((part + fraction) / parts, match.group(2), match.group(3))
            continue
        candidate = line.strip()
        if candidate and Path(candidate).is_file():
            path = candidate
        elif candidate:
            other.append(candidate)
    process.wait()
    if process.returncode:
        raise RuntimeError(friendly("\n".join(other)))
    return path


def recuperer(info, height, progress, cancel):
    """Recupere la video dans la qualite choisie et renvoie le chemin du fichier pret a lire."""
    final = target_path(info, height)
    if final.is_file() and final.stat().st_size > 1000:
        progress(1.0, "", "")
        return final
    limit = f"[height<={height}]" if height else ""
    tmp = FOLDER / f".glou-{info['id'] or int(time.time())}"
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        has_separate = True
        try:
            video = _download(info["url"], f"bv*{limit}[vcodec^=avc1]/bv*{limit}", str(tmp / "image.%(ext)s"), progress, cancel, 0, 2)
            audio = _download(info["url"], "ba[ext=m4a]/ba", str(tmp / "son.%(ext)s"), progress, cancel, 1, 2)
        except RuntimeError as error:
            if "format" not in str(error).lower():
                raise
            has_separate = False
        if has_separate:
            video = video or next(iter(tmp.glob("image.*")), None)
            audio = audio or next(iter(tmp.glob("son.*")), None)
            merge(Path(video), Path(audio) if audio else None, final)
        else:
            # sites sans pistes separees (TikTok, Facebook...) : fichier image + son deja assemble
            single = _download(info["url"], f"b{limit}/b", str(tmp / "video.%(ext)s"), progress, cancel, 0, 1)
            single = Path(single or next(iter(tmp.glob("video.*"))))
            if single.suffix.lower() != ".mp4":
                final = final.with_suffix(single.suffix)
            os.replace(single, final)
        progress(1.0, "", "")
        return final
    finally:
        for f in tmp.glob("*"):
            try:
                f.unlink()
            except OSError:
                pass
        try:
            tmp.rmdir()
        except OSError:
            pass


def merge(video, audio, final):
    """Assemble l'image et le son sans les reencoder (PyAV). MP4 si possible, sinon MKV."""
    import av
    with av.open(str(video)) as vin:
        vcodec = vin.streams.video[0].codec_context.name
    acodec = None
    if audio:
        with av.open(str(audio)) as ain:
            acodec = ain.streams.audio[0].codec_context.name
    if not (vcodec in ("h264", "hevc", "av1") and acodec in (None, "aac", "mp3")):
        final = final.with_suffix(".mkv")
    tmp = final.with_name(final.stem + ".tmp" + final.suffix)
    out = av.open(str(tmp), "w")
    inputs = [av.open(str(video))] + ([av.open(str(audio))] if audio else [])
    try:
        pairs = []
        for container, kind in zip(inputs, ("video", "audio")):
            stream = container.streams.video[0] if kind == "video" else container.streams.audio[0]
            pairs.append((container, stream, out.add_stream_from_template(stream)))
        for container, stream, target in pairs:
            for packet in container.demux(stream):
                if packet.dts is None:
                    continue
                packet.stream = target
                out.mux(packet)
    finally:
        out.close()
        for container in inputs:
            container.close()
    os.replace(tmp, final)
    return final


def install(progress=None):
    """Installe yt-dlp dans le Python de GUELAGLOU (Internet necessaire une fois)."""
    result = subprocess.run([python(), "-m", "pip", "install", "--disable-pip-version-check", "-U", "yt-dlp[default]"],
                            capture_output=True, text=True, creationflags=NO_WINDOW)
    if result.returncode:
        raise RuntimeError("Installation de yt-dlp impossible : " + (result.stderr or result.stdout)[-300:])


def human_time(seconds):
    seconds = int(seconds or 0)
    return f"{seconds // 3600}:{seconds % 3600 // 60:02}:{seconds % 60:02}" if seconds >= 3600 else f"{seconds // 60}:{seconds % 60:02}"


# ------------------------------------------------------------------ fenetre

class LinkDialog:
    """« Lire une vidéo à partir d'un lien » : coller le lien, choisir la qualite, recuperer puis ouvrir."""

    def __init__(self, app, url=""):
        self.app, self.root = app, app.root
        self.info = None
        self.cancel = threading.Event()
        t = theme.current()
        self.modal = ui.Modal(self.root, width=600)
        b = self.modal.body
        head = tk.Frame(b, bg=t["surface"])
        head.pack(fill="x")
        img = ui.icon("globe", S(self.root, 22), t["accent"])
        lab = tk.Label(head, image=img, bg=t["surface"])
        lab.image = img
        lab.pack(side="left")
        tk.Label(head, text="Lire une vidéo à partir d'un lien", font=font("section"), bg=t["surface"], fg=t["text"]).pack(
            side="left", padx=(S(self.root, 10), 0))
        tk.Label(b, text="YouTube, Facebook, TikTok, X, Instagram, Vimeo… (connexion Internet nécessaire). "
                         "Par défaut la vidéo est lue en ligne : rien n'est enregistré sur votre PC.",
                 font=font("small"), bg=t["surface"], fg=t["muted"], justify="left", wraplength=S(self.root, 540),
                 anchor="w").pack(fill="x", pady=(S(self.root, 6), S(self.root, 10)))
        box = tk.Frame(b, bg=t["surface2"], highlightthickness=1, highlightbackground=t["border"], highlightcolor=t["accent"])
        box.pack(fill="x")
        self.url = tk.StringVar(value=url)
        self.entry = tk.Entry(box, textvariable=self.url, relief="flat", bd=0, font=font("body"), bg=t["surface2"],
                              fg=t["text"], insertbackground=t["text"])
        self.entry.pack(side="left", fill="x", expand=True, padx=S(self.root, 10), ipady=S(self.root, 8))
        self.entry.bind("<Return>", lambda e: self.search())
        ui.Button(box, "Coller", None, self.paste, size="sm",
                  bg="surface2").pack(side="right", padx=S(self.root, 4), pady=S(self.root, 3))
        self.info_frame = tk.Frame(b, bg=t["surface"])
        self.info_frame.pack(fill="x", pady=(S(self.root, 10), 0))
        self.message = tk.Label(b, text="", font=font("small"), bg=t["surface"], fg=t["muted"], justify="left",
                                wraplength=S(self.root, 540), anchor="w")
        self.message.pack(fill="x", pady=(S(self.root, 6), 0))
        self.bar = tk.Canvas(b, height=S(self.root, 8), bg=t["surface"], highlightthickness=0, bd=0)
        self.fraction = None
        row = tk.Frame(b, bg=t["surface"])
        row.pack(fill="x", pady=(S(self.root, 16), 0))
        self.go = ui.Button(row, "Rechercher la vidéo", "search", self.search, variant="primary", bg="surface")
        self.go.pack(side="right")
        self.close_button = ui.Button(row, "Annuler", None, self.close, bg="surface")
        self.close_button.pack(side="right", padx=(0, S(self.root, 8)))
        tk.Label(b, text="À utiliser pour vos vidéos ou des vidéos que vous avez le droit d'utiliser (conditions de chaque site).",
                 font=font("tiny"), bg=t["surface"], fg=t["muted"], anchor="w").pack(fill="x", pady=(S(self.root, 10), 0))
        # les fils de travail deposent ici ce que la fenetre doit faire (Tk ne s'appelle que depuis le fil principal)
        self.events = queue.Queue()
        self.modal.after(80, self._poll)
        self.modal.after(50, lambda: self.entry.focus_set())
        if url:
            self.modal.after(150, self.search)

    def show(self):
        self.modal.show()

    def later(self, action):
        self.events.put(action)

    def _poll(self):
        try:
            while True:
                self.events.get_nowait()()
        except queue.Empty:
            pass
        try:
            self.modal.after(80, self._poll)
        except tk.TclError:
            pass

    def paste(self):
        try:
            self.url.set(self.root.clipboard_get().strip())
        except tk.TclError:
            pass
        self.search()

    def say(self, text, kind="muted"):
        self.message.configure(text=text, fg=theme.current()[kind])

    def busy(self, on, label=None):
        self.go.set_enabled(not on)
        if label:
            self.go.set_text(label)

    def search(self):
        url = self.url.get().strip()
        if not looks_like_url(url):
            self.say("Collez l'adresse complète de la vidéo (par exemple https://www.youtube.com/watch?v=…).", "warning")
            return
        if not url.startswith("http"):
            url = "https://" + url
        if not installed():
            self.say("Installation du lecteur de liens (yt-dlp, une seule fois)…")
            self.busy(True)
            threading.Thread(target=self._install_then, args=(url,), daemon=True).start()
            return
        self.say("Recherche de la vidéo…")
        self.busy(True)
        threading.Thread(target=self._infos, args=(url,), daemon=True).start()

    def _install_then(self, url):
        try:
            install()
            self.later(lambda: (self.say("Recherche de la vidéo…"), None))
            self._infos(url)
        except Exception as error:
            message = str(error)
            self.later(lambda: (self.say(message, "danger"), self.busy(False)))

    def _infos(self, url):
        try:
            info = infos(url)
            self.later(lambda: self.show_info(info))
        except Exception as error:
            message = str(error)
            self.later(lambda: (self.say(message, "danger"), self.busy(False)))

    def show_info(self, info):
        self.info = info
        t = theme.current()
        for child in self.info_frame.winfo_children():
            child.destroy()
        card = tk.Frame(self.info_frame, bg=t["surface2"], padx=S(self.root, 12), pady=S(self.root, 10))
        card.pack(fill="x")
        tk.Label(card, text=info["titre"], font=font("label"), bg=t["surface2"], fg=t["text"], anchor="w", justify="left",
                 wraplength=S(self.root, 520)).pack(fill="x")
        tk.Label(card, text=" · ".join(x for x in (info["site"], human_time(info["duree"]) if info["duree"] else "") if x),
                 font=font("small"), bg=t["surface2"], fg=t["muted"], anchor="w").pack(fill="x")
        extras = []
        names = getattr(self.app, "lang_names", {}) or {}
        if info["sous_titres"]:
            extras.append("sous-titres du site : " + ", ".join(names.get(c, c) for c in info["sous_titres"][:8]))
        if info["doublages"]:
            extras.append("doublages : " + ", ".join(names.get(c, c) for c in info["doublages"][:8]))
        if extras:
            tk.Label(card, text="✓ " + " · ".join(extras) + " — GUELAGLOU s'en servira pour mieux traduire.",
                     font=font("small"), bg=t["surface2"], fg=t["success"], anchor="w", justify="left",
                     wraplength=S(self.root, 520)).pack(fill="x", pady=(S(self.root, 4), 0))
        heights = [h for h in info["hauteurs"] if h >= 144][:7]
        values = [(h, f"{h}p" + (" (4K)" if h >= 2160 else " (Full HD)" if h == 1080 else " (HD)" if h == 720 else ""))
                  for h in heights] or [(0, "Qualité du site")]
        default = next((h for h, _ in values if h == 720), next((h for h, _ in values if h and h < 720), values[0][0]))
        row = tk.Frame(self.info_frame, bg=t["surface"])
        row.pack(fill="x", pady=(S(self.root, 10), 0))
        tk.Label(row, text="Qualité", font=font("label"), bg=t["surface"], fg=t["text"]).pack(side="left")
        duration = info.get("duree") or 0
        if duration > 3600:
            # video longue : qualite plus basse par defaut (moins de place temporaire, demarrage plus rapide)
            default = next((h for h, _ in values if h and h <= 480), default)
        self.quality = ui.Select(row, values, default, bg="surface", width=S(self.root, 200), title="Qualité de la vidéo",
                                 command=lambda v: self.mode_changed())
        self.quality.pack(side="left", padx=(S(self.root, 10), 0))
        tk.Label(row, text="720p conseillé", font=font("tiny"), bg=t["surface"],
                 fg=t["muted"]).pack(side="left", padx=(S(self.root, 10), 0))
        prefs = getattr(self.app, "prefs", {})
        mode_row = tk.Frame(self.info_frame, bg=t["surface"])
        mode_row.pack(fill="x", pady=(S(self.root, 10), 0))
        self.mode = tk.StringVar(value=prefs.get("lien_mode", "enligne"))
        ui.Segmented(mode_row, [("enligne", "Lire en ligne", "globe"), ("pc", "Enregistrer sur le PC", "download")], self.mode,
                     command=self.mode_changed, bg="surface", size="sm").pack(side="left")
        self.mode_hint = tk.Label(self.info_frame, font=font("small"), bg=t["surface"], fg=t["muted"], anchor="w",
                                  justify="left", wraplength=S(self.root, 540))
        self.mode_hint.pack(fill="x", pady=(S(self.root, 6), 0))
        limit_row = tk.Frame(self.info_frame, bg=t["surface"])
        self.limit_row = limit_row
        tk.Label(limit_row, text="Place maximale pour ces vidéos", font=font("small"), bg=t["surface"], fg=t["text"]).pack(side="left")
        self.limit = ui.Select(limit_row, [(1, "1 Go"), (2, "2 Go"), (5, "5 Go"), (10, "10 Go"), (0, "Sans limite")],
                               prefs.get("lien_limite_go", 2), bg="surface", width=S(self.root, 130), title="Place maximale")
        self.limit.pack(side="left", padx=(S(self.root, 10), 0))
        self.mode_changed()
        self.say("")
        self.go.command = self.fetch
        self.go.set_text("Lire la vidéo", "play")
        self.busy(False)

    def mode_changed(self):
        import source_lien
        size = estimate_size(self.info["raw"], self.quality.get()) / 1024 ** 3 if self.info else 0
        size_text = (f"{size:.1f} Go".replace(".", ",") if size >= 0.1 else f"{size * 1024:.0f} Mo") if size else "?"
        if self.mode.get() == "enligne":
            self.mode_hint.configure(text="Lecture immédiate, rien ne reste sur le PC : la vidéo arrive au fil de la lecture "
                                          f"dans un dossier temporaire (≈ {size_text} pour toute la vidéo dans cette qualité), "
                                          "effacé dès que vous fermez la vidéo. Il faut rester connecté pendant la lecture.")
            self.limit_row.pack_forget()
        else:
            used = source_lien.saved_size() / 1024 ** 3
            self.mode_hint.configure(text=f"La vidéo (≈ {size_text}) est copiée dans « Vidéos\\GUELAGLOU - liens » pour la revoir sans "
                                          f"connexion. Déjà utilisé : {used:.1f} Go. Au-delà de la limite, les plus anciennes "
                                          "sont effacées automatiquement.")
            self.limit_row.pack(fill="x", pady=(S(self.root, 6), 0))

    def fetch(self):
        if not self.info:
            return
        height = self.quality.get()
        prefs = getattr(self.app, "prefs", None)
        if prefs is not None:
            prefs["lien_mode"] = self.mode.get()
            prefs["lien_limite_go"] = self.limit.get()
            try:
                self.app.save_video_prefs()
            except Exception:
                pass
        if self.mode.get() == "enligne":
            import source_lien
            try:
                path = source_lien.create(self.info["raw"], height)
            except Exception as error:
                self.say(f"Lecture en ligne impossible : {error}", "danger")
                return
            self.done(path, online=True)
            return
        self.busy(True, "Récupération…")
        self.bar.pack(fill="x", pady=(S(self.root, 8), 0), before=self.message)
        self.draw_bar(0.0)
        self.say("Connexion au site…")
        self.close_button.set_text("Arrêter")
        threading.Thread(target=self._fetch, args=(height,), daemon=True).start()

    def _fetch(self, height):
        def progress(fraction, speed, eta):
            self.later(lambda: self._progress(fraction, speed, eta))
        try:
            path = recuperer(self.info, height, progress, self.cancel)
            limit = self.limit.get()
            if limit:
                import source_lien
                removed = source_lien.trim_saved(limit * 1024 ** 3, keep=path)
                if removed:
                    log_removed = ", ".join(removed[:3])
                    self.later(lambda: ui.toast(self.root, f"Place libérée : {len(removed)} ancienne(s) vidéo(s) effacée(s) "
                                                           f"({log_removed}…)", "info"))
            self.later(lambda: self.done(path))
        except InterruptedError:
            self.later(lambda: self.say("Récupération arrêtée.", "warning"))
        except Exception as error:
            message = str(error)
            self.later(lambda: (self.say(message, "danger"), self.busy(False, "Réessayer"),
                                        self.close_button.set_text("Fermer")))

    def _progress(self, fraction, speed, eta):
        self.draw_bar(fraction)
        parts = [f"{fraction * 100:.0f} %"]
        if speed and speed not in ("NA", "Unknown"):
            parts.append(speed.replace("MiB/s", " Mo/s").replace("KiB/s", " Ko/s"))
        if eta and eta not in ("NA", "Unknown", "00:00"):
            parts.append(f"reste {eta}")
        self.say("Récupération de la vidéo : " + " · ".join(parts))

    def draw_bar(self, fraction):
        t = theme.current()
        c = self.bar
        c.update_idletasks()
        w, h = max(10, c.winfo_width()), int(float(c.cget("height")))
        c.delete("all")
        c._t = ui.rounded(w, h, h // 2, t["surface2"], bg=t["surface"])
        c.create_image(0, 0, image=c._t, anchor="nw")
        fw = int(w * max(0.0, min(1.0, fraction)))
        if fw >= h:
            c._f = ui.rounded(fw, h, h // 2, t["progress"], bg=None)
            c.create_image(0, 0, image=c._f, anchor="nw")

    def done(self, path, online=False):
        self.modal.close("ok")
        ui.toast(self.root, "Lecture en ligne : rien n'est enregistré sur le PC." if online else "Vidéo récupérée : elle s'ouvre.")
        self.app.open(Path(path))

    def close(self):
        self.cancel.set()
        self.modal.close(None)


def open_dialog(app, url=""):
    LinkDialog(app, url).show()
