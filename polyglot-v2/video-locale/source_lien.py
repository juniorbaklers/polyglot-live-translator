# GUIDE -- « Lire en ligne » : une video d'un lien est lue SANS etre enregistree sur le PC.
#  - Un petit fichier « <titre> [id].lien » (quelques Ko, JSON) remplace la video : adresses directes de l'image et
#    des pistes son (une par langue : originale, doublages du site), sous-titres du site, duree, taille.
#    Il est range dans %LOCALAPPDATA%\GUELAGLOU\liens, avec la traduction (<...>.lien.polyglot.json).
#  - Lecture : yt-dlp recoit l'image et le son au fil de l'eau dans un dossier TEMPORAIRE (%TEMP%\GUELAGLOU-liens),
#    la lecture commence des que les premieres secondes sont arrivees, et tout est EFFACE quand on ferme la video ou
#    GUELAGLOU (rien ne reste sur le disque). Lire directement le flux avec FFmpeg ne marche pas avec YouTube
#    (les sauts dans la video restent bloques), d'ou ce choix.
#  - open_media(path, "video"|"audio", track) / ensure(...) : attend que le passage demande soit arrive.
#  - probe / audio_tracks : comme pour un fichier, mais lus dans le .lien (aucun telechargement).
#  - site_subtitles(...) : sous-titres du site (ecrits par l'auteur, ou automatiques) recuperes en texte (quelques Ko).
#    18/12/2026 : gardes 7 jours dans %LOCALAPPDATA%\GUELAGLOU\sous_titres_site (une video rouverte ne redemande
#    rien au site) ; si le site repond « 429 » (trop de demandes), plus aucune demande pendant PAUSE_SITE secondes
#    (exception SiteBusy) : insister prolongeait le blocage de YouTube.
#  - local_copy(...) : pour EXPORTER, copie temporaire dans %TEMP%\GUELAGLOU-liens, effacee apres l'export
#    et a la fermeture (cleanup_temp).
#  - trim_saved(...) : mode « Enregistrer sur le PC » : Videos\GUELAGLOU - liens limite en taille (les plus anciennes
#    sont effacees en premier).
"""Lecture en ligne (sans enregistrement) des videos d'un lien, et menage des copies."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import lien_video as lv

LINKS = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "GUELAGLOU" / "liens"
TEMP = Path(tempfile.gettempdir()) / "GUELAGLOU-liens"
_COPIES = {}
SITE_CACHE = LINKS.parent / "sous_titres_site"    # sous-titres deja recus du site (texte, quelques Ko chacun)
SITE_CACHE_DAYS = 7
PAUSE_SITE = 600                                  # secondes sans demande au site apres un « 429 »
_BUSY_UNTIL = 0.0


class SiteBusy(RuntimeError):
    """Le site (YouTube...) limite le nombre de demandes (erreur HTTP 429) : il faut patienter."""


def site_busy_remaining():
    """Secondes avant de pouvoir redemander quelque chose au site (0 = tout de suite)."""
    return max(0.0, _BUSY_UNTIL - time.time())


def is_link(path):
    return str(path).lower().endswith(".lien")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _save(path, data):
    tmp = Path(path).with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _headers(fmt, raw):
    headers = dict(raw.get("http_headers") or {})
    headers.update(fmt.get("http_headers") or {})
    return headers


def _expire(url):
    match = re.search(r"[?&/]expire[=/](\d{9,11})", url or "")
    return int(match.group(1)) if match else None


def _codec_rank(vcodec):
    """Decodage le plus leger d'abord : H.264, puis VP9, puis le reste (AV1 est lourd sans carte recente)."""
    vcodec = (vcodec or "").lower()
    return 0 if vcodec.startswith(("avc1", "h264")) else 1 if vcodec.startswith(("vp9", "vp09", "vp8")) else 2


def choose(raw, height):
    """Choisit, dans la reponse de yt-dlp, l'image (hauteur <= height) et toutes les pistes son par langue."""
    formats = [f for f in raw.get("formats") or [] if f.get("url") and f.get("protocol", "https").startswith("http")
               and "m3u8" not in (f.get("protocol") or "")]
    if not formats:                                   # certains sites n'ont que du HLS (m3u8) : FFmpeg sait le lire
        formats = [f for f in raw.get("formats") or [] if f.get("url")]
    video_only = [f for f in formats if f.get("vcodec") not in (None, "none") and f.get("acodec") in (None, "none")]
    audio_only = [f for f in formats if f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none")]
    combined = [f for f in formats if f.get("vcodec") not in (None, "none") and f.get("acodec") not in (None, "none")]

    def fits(f):
        return not height or (f.get("height") or 0) <= height

    def video_key(f):
        return ((f.get("height") or 0), -_codec_rank(f.get("vcodec")), f.get("fps") or 0, f.get("tbr") or 0)
    if video_only and audio_only:
        pool = [f for f in video_only if fits(f)] or sorted(video_only, key=lambda f: f.get("height") or 0)[:1]
        video = max(pool, key=video_key)
        # une piste par langue : la meilleure de chaque langue ; l'originale (ou celle par defaut) en premier
        originals = [(f.get("language") or "und").split("-")[0] for f in audio_only
                     if (f.get("language_preference") or -1) >= 10 or "original" in (f.get("format_note") or "").lower()]
        original_lang = originals[0] if originals else None
        by_lang = {}
        for f in audio_only:
            lang = (f.get("language") or "und").split("-")[0]
            score = (f.get("abr") or f.get("tbr") or 0) + (50 if (f.get("ext") == "m4a") else 0)
            if lang not in by_lang or score > by_lang[lang][0]:
                by_lang[lang] = (score, f)
        audios = []
        for lang, (_score, f) in by_lang.items():
            original = original_lang is None or lang == original_lang
            # selecteur yt-dlp par langue (les numeros de format changent d'une demande a l'autre)
            prefix = f.get("language") or ""
            selector = (f"ba[language^={prefix}][ext=m4a][protocol=https]/ba[language^={prefix}][protocol=https]/ba[language^={prefix}]"
                        if prefix else "ba[ext=m4a]/ba")
            notes = " ".join((g.get("format_note") or "").lower() for g in raw.get("formats") or []
                             if (g.get("language") or "").split("-")[0] == lang)
            audios.append({"url": f["url"], "headers": _headers(f, raw), "language": lang, "original": original,
                           "dubbed": not original, "auto_dub": (not original) and "auto" in notes,
                           "ext": f.get("ext"), "format_id": f.get("format_id"), "selector": selector})
        audios.sort(key=lambda a: (not a["original"], a["dubbed"], a["language"]))
    else:
        pool = [f for f in combined if fits(f)] or combined or formats
        video = max(pool, key=video_key)
        audios = [{"url": video["url"], "headers": _headers(video, raw), "language": (video.get("language") or "und").split("-")[0],
                   "original": True, "dubbed": False, "ext": video.get("ext"), "format_id": video.get("format_id")}]
    h = video.get("height") or height or 0
    if video_only and audio_only:
        selector = (f"bv*[height<={h}][vcodec^=avc1][protocol=https]/bv*[height<={h}][protocol=https]/bv*[height<={h}]"
                    if h else "bv*")
    else:
        selector = f"b[height<={h}]/b" if h else "b"
        for audio in audios:
            audio["selector"] = selector
    return {"url": video["url"], "headers": _headers(video, raw), "width": video.get("width"), "height": video.get("height"),
            "vcodec": video.get("vcodec"), "fps": video.get("fps"), "format_id": video.get("format_id"), "selector": selector}, audios


def create(raw, height):
    """Ecrit le fichier .lien d'une video (rien n'est telecharge). Renvoie son chemin."""
    LINKS.mkdir(parents=True, exist_ok=True)
    video, audios = choose(raw, height)
    subtitles = {k.split("-")[0]: v for k, v in (raw.get("subtitles") or {}).items() if k != "live_chat" and v}
    automatic = sorted({k.split("-")[0] for k in (raw.get("automatic_captions") or {})})
    data = {"format": 1, "page": raw.get("webpage_url") or raw.get("original_url"), "id": raw.get("id"),
            "titre": raw.get("title") or "Vidéo", "site": raw.get("extractor_key") or "", "duree": raw.get("duration") or 0,
            "hauteur_choisie": height, "video": video, "audios": audios, "sous_titres": sorted(subtitles),
            "sous_titres_auto": automatic, "langue": (raw.get("language") or "").split("-")[0], "recupere": time.time()}
    path = LINKS / f"{lv.safe_name(data['titre'])} [{data['id'] or 'lien'}].lien"
    _save(path, data)
    return path


def refresh(path):
    """Redemande des adresses neuves au site (elles expirent) en gardant la meme qualite."""
    data = load(path)
    raw = json.loads(lv._run(["-J", "--no-playlist", "--no-warnings", data["page"]], timeout=90))
    video, audios = choose(raw, data.get("hauteur_choisie"))
    data.update(video=video, audios=audios, recupere=time.time())
    _save(path, data)
    return data


def _fresh(path):
    data = load(path)
    expire = _expire(data["video"]["url"])
    if (expire and expire - time.time() < 300) or (not expire and time.time() - data.get("recupere", 0) > 4 * 3600):
        data = refresh(path)
    return data


def _options(headers):
    options = {"reconnect": "1", "reconnect_streamed": "1", "reconnect_on_network_error": "1", "reconnect_delay_max": "10",
               "rw_timeout": "20000000", "multiple_requests": "1"}
    agent = headers.pop("User-Agent", None) if headers else None
    if agent:
        options["user_agent"] = agent
    if headers:
        options["headers"] = "".join(f"{k}: {v}\r\n" for k, v in headers.items())
    return options


class Feed:
    """Reception au fil de l'eau d'une piste (image ou son) dans le dossier temporaire, par yt-dlp."""

    def __init__(self, link, kind, track):
        import threading
        data = load(link)
        self.duration = float(data.get("duree") or 0)
        source = data["video"] if kind == "video" else data["audios"][max(0, min(track, len(data["audios"]) - 1))]
        # dossier propre a chaque ouverture : l'effacement de l'ancien (fermeture, « Actualiser ») ne touche jamais
        # les fichiers de la nouvelle reception (avant : meme dossier -> fichiers effaces pendant la lecture, blocage)
        self.folder = TEMP / f"lecture-{data.get('id') or 'lien'}-{_SESSION[0]}"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.name = f"{kind}{track}"
        self.fraction, self.done, self.error, self.process = 0.0, False, None, None
        self.stopped = False
        args = [lv.python(), "-m", "yt_dlp", *lv.js_args(), "--no-playlist", "--no-warnings", "--newline", "--progress",
                "--no-part", "--no-continue", "--retries", "10", "--fragment-retries", "10",
                "-f", source.get("selector") or source.get("format_id") or "b",
                "-o", str(self.folder / f"{self.name}.%(ext)s"),
                "--progress-template", "download:GLOU %(progress._percent_str)s %(progress._speed_str)s %(progress._eta_str)s",
                data["page"]]
        self.thread = threading.Thread(target=self._run, args=(args,), daemon=True)
        self.thread.start()

    def _run(self, args):
        for attempt in range(3):                      # coupure ou refus passager du site : on reessaie
            if self.stopped:
                return
            other = []
            self.process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                            encoding="utf-8", errors="replace", creationflags=lv.NO_WINDOW)
            for line in self.process.stdout:
                match = lv.PROGRESS.search(line)
                if match:
                    try:
                        self.fraction = max(self.fraction if attempt == 0 else 0.0, float(match.group(1)) / 100)
                    except ValueError:
                        pass
                elif line.strip():
                    other.append(line.strip())
            self.process.wait()
            if self.process.returncode == 0:
                self.fraction, self.done = 1.0, True
                return
            self.error = lv.friendly("\n".join(other))
            time.sleep(2)

    def file(self):
        found = [f for f in self.folder.glob(self.name + ".*") if not f.name.endswith((".part", ".ytdl"))]
        return found[0] if found else None

    def available(self):
        """Secondes deja recues (estimation prudente)."""
        if self.done:
            return self.duration or 1e9
        return max(0.0, self.fraction * self.duration * 0.97 - 2.0)

    def stop(self):
        self.stopped = True
        if self.process and self.process.poll() is None:
            try:
                self.process.kill()
            except OSError:
                pass


_FEEDS = {}
_SESSION = [1]                                         # numero de la reception en cours (change a chaque arret)
_LINKED = {}                                           # id(conteneur PyAV) -> (lien, nature, piste)


def feed(link, kind, track=0):
    data = load(link)
    if kind == "audio":
        audio = data["audios"][max(0, min(track, len(data["audios"]) - 1))]
        if audio.get("format_id") and audio.get("format_id") == data["video"].get("format_id"):
            kind, track = "video", 0                   # image et son dans le meme fichier (TikTok...)
    key = (str(link), kind, track if kind == "audio" else 0)
    if key not in _FEEDS:
        _FEEDS[key] = Feed(link, kind, track)
    return _FEEDS[key]


def ensure(link, kind, until, track=0, stop=None, timeout=None):
    """Attend que le passage [0, until] soit arrive ; renvoie le fichier temporaire."""
    current = feed(link, kind, track)
    started = time.monotonic()
    import threading
    if timeout is None and threading.current_thread() is threading.main_thread():
        timeout = 40                    # jamais de fenetre figee : au pire un message clair apres 40 s
    while True:
        path = current.file()
        if path is not None and path.exists() and (current.done or (current.available() >= until and path.stat().st_size > 200_000)):
            return path
        if current.error and not current.thread.is_alive():
            raise RuntimeError(current.error)
        if stop and stop():
            raise InterruptedError("arrêté")
        if timeout and time.monotonic() - started > timeout:
            raise TimeoutError("La vidéo en ligne arrive trop lentement (connexion lente ?).")
        time.sleep(0.15)


def progress_of(link):
    """(fraction recue de l'image, fraction recue du son) pour l'affichage."""
    data = [f for (path, _k, _t), f in _FEEDS.items() if path == str(link)]
    return [round(f.fraction, 3) for f in data]


def _open_growing(link, kind, until, track, stop=None):
    """Ouvre le fichier temporaire ; tant que son en-tete n'est pas complet (debut de la reception), on reessaie."""
    import av
    for attempt in range(60):
        local = ensure(link, kind, until, track, stop)
        try:
            return av.open(str(local))
        except av.error.InvalidDataError:
            if feed(link, kind, track).done or attempt == 59:
                raise
            time.sleep(0.5)
            until += 2.0                                   # attendre un peu plus de donnees


def open_media(path, kind="video", track=0, until=3.0, stop=None):
    """Conteneur PyAV : fichier local, ou fichier temporaire d'une video en ligne (attend les premieres secondes)."""
    import av
    if not is_link(path):
        return av.open(str(path))
    container = _open_growing(path, kind, until, track, stop)
    _LINKED[id(container)] = (str(path), kind, track)
    return container


def linked(container):
    return _LINKED.get(id(container))


def reopen(container, until, stop=None):
    """Pour un conteneur d'une video en ligne : attend le passage voulu et rouvre le fichier (qui a grandi)."""
    import av
    link, kind, track = _LINKED.pop(id(container))
    try:
        container.close()
    except Exception:
        pass
    fresh = _open_growing(link, kind, until, track, stop)
    _LINKED[id(fresh)] = (link, kind, track)
    return fresh


def fresh(container, kind_until):
    """Conteneur neuf (non enregistre) sur le fichier temporaire, une fois le passage voulu arrive."""
    import av
    link, kind, track = _LINKED[id(container)]
    return _open_growing(link, kind, kind_until, track)


def feed_done(container):
    info = _LINKED.get(id(container))
    if not info:
        return True
    return feed(info[0], info[1], info[2]).done


def stop_feeds():
    """Arrete les receptions en cours et efface leurs fichiers (video fermee)."""
    import threading
    stopped = list(_FEEDS.values())
    for current in stopped:
        current.stop()
    _FEEDS.clear()
    _LINKED.clear()
    _SESSION[0] += 1

    def finish():                      # en arriere-plan : la fenetre ne reste jamais figee pendant l'arret
        for current in stopped:
            try:
                if current.process:
                    current.process.wait(timeout=5)
            except Exception:
                pass
        _remove_later([current.folder for current in stopped])
    threading.Thread(target=finish, daemon=False).start()


def _remove_later(folders):
    """Windows garde un fichier verrouille tant qu'un lecteur l'a ouvert : on reessaie pendant quelques secondes
    (fil non « daemon » : GUELAGLOU attend la fin du menage avant de se fermer)."""
    import threading

    def work():
        for _ in range(20):
            for folder in list(folders):
                shutil.rmtree(folder, ignore_errors=True)
                if not folder.exists():
                    folders.remove(folder)
            if not folders:
                return
            time.sleep(0.5)
    if folders:
        threading.Thread(target=work, daemon=False).start()


def probe(path):
    data = load(path)
    video = data["video"]
    size = (video["width"], video["height"]) if video.get("width") and video.get("height") else None
    duration = float(data.get("duree") or 0)
    if not duration or not size:                      # le site n'a pas tout donne : on lit l'en-tete du flux
        with open_media(path, "video") as container:
            if container.duration:
                duration = duration or container.duration / 1_000_000
            if container.streams.video and not size:
                ctx = container.streams.video[0].codec_context
                size = (ctx.width, ctx.height)
    return duration, size, bool(data["audios"])


def audio_tracks(path):
    names = []
    for i, audio in enumerate(load(path)["audios"]):
        parts = [f"Piste {i + 1}"]
        if audio["language"] and audio["language"] != "und":
            parts.append(audio["language"])
        if audio.get("original"):
            parts.append("originale")
        elif audio.get("dubbed"):
            parts.append("doublage du site")
        names.append(" · ".join(parts))
    return names


def dub_info(path, language):
    """(numero de piste, doublage automatique ?) du doublage du site dans cette langue, ou None."""
    for i, audio in enumerate(load(path)["audios"]):
        if audio["language"] == language and not audio.get("original"):
            return i, bool(audio.get("auto_dub"))
    return None


def dub_tracks(path):
    """{langue: numero de piste} des doublages proposes par le site."""
    return {a["language"]: i for i, a in enumerate(load(path)["audios"]) if not a.get("original")}


# ------------------------------------------------------------------ sous-titres du site

def parse_vtt(text, automatic=False):
    """Sous-titres WebVTT -> [{start, end, text}] (balises retirees). automatic : sous-titres automatiques de YouTube,
    ou chaque bloc repete la ligne precedente (« karaoke ») ; on ne garde que la ligne nouvelle."""
    def seconds(stamp):
        parts = stamp.replace(",", ".").split(":")
        parts = [0] * (3 - len(parts)) + parts
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])

    def clean(line):
        line = re.sub(r"<[^>]+>", "", line).replace("&nbsp;", " ").replace("&amp;", "&").replace("&gt;", ">").replace("&lt;", "<")
        line = re.sub("[\u200b-\u200f\u2060\ufeff]", "", line)        # caracteres invisibles
        line = re.sub(r"^\s*[-–—]\s+", "", line)                           # tiret de dialogue
        return re.sub(r"\s+", " ", line).strip()
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r", "")):
        lines = [l for l in block.strip().split("\n") if l.strip()]
        timing = next((l for l in lines if "-->" in l), None)
        if not timing:
            continue
        body_lines = [clean(l) for l in lines[lines.index(timing) + 1:]]
        body_lines = [l for l in body_lines if l]
        if not body_lines:
            continue
        try:
            a, b = [seconds(p.strip().split(" ")[0]) for p in timing.split("-->")]
        except (ValueError, IndexError):
            continue
        if automatic:
            if b - a < 0.05:                              # bloc de transition de 10 ms : ignore
                continue
            body = body_lines[-1]
            if cues and cues[-1]["text"] == body:
                cues[-1]["end"] = b
                continue
        else:
            body = " ".join(body_lines)
        cues.append({"start": a, "end": b, "text": body})
    return cues


def site_subtitles(page, language, automatic=False):
    """Recupere les sous-titres du site dans une langue (texte seulement, quelques Ko). [] si absents.
    Deja recus depuis moins de SITE_CACHE_DAYS jours : relus sur le disque, sans rien demander au site.
    Le site limite les demandes (429) : SiteBusy, et aucune nouvelle demande pendant PAUSE_SITE secondes."""
    global _BUSY_UNTIL
    import hashlib
    key = hashlib.sha1(f"{page}|{language}|{bool(automatic)}".encode("utf-8")).hexdigest()[:20]
    cached = SITE_CACHE / f"{key}.json"
    try:
        if time.time() - cached.stat().st_mtime < SITE_CACHE_DAYS * 86400:
            return json.loads(cached.read_text(encoding="utf-8"))["cues"]
    except (OSError, ValueError, KeyError):
        pass
    if site_busy_remaining() > 0:
        raise SiteBusy(f"HTTP Error 429: Too Many Requests (pause encore {int(site_busy_remaining() // 60) + 1} min)")
    TEMP.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=TEMP, prefix="st-"))
    try:
        # langue exacte (fr, fr-FR, fr-orig...) : « fr.* » prendrait aussi les traductions automatiques (fr-ar...)
        langs = f"{language},{language}-orig,{language}-[A-Z][A-Z]" + ("" if automatic else f",{language}-[A-Z][a-z]+")
        args = ["--skip-download", "--no-playlist", "--no-warnings", "--sub-format", "vtt/best", "--sub-langs", langs,
                "--write-auto-subs" if automatic else "--write-subs", "-o", str(folder / "st.%(ext)s"), page]
        for attempt in range(2):
            try:
                lv._run(args, timeout=90)
                break
            except RuntimeError as error:
                if "429" not in str(error):
                    raise
                if attempt == 1:
                    # deux refus de suite : on laisse le site tranquille un moment (insister prolonge le blocage)
                    _BUSY_UNTIL = time.time() + PAUSE_SITE
                    raise SiteBusy(str(error)) from error
                time.sleep(8)                         # un seul nouvel essai, apres une courte pause
        files = sorted(folder.glob("st.*.vtt"), key=lambda p: (("-orig" in p.name), len(p.name)))
        cues = parse_vtt(files[0].read_text(encoding="utf-8", errors="replace"), automatic) if files else []
        try:
            SITE_CACHE.mkdir(parents=True, exist_ok=True)
            cached.write_text(json.dumps({"page": page, "langue": language, "auto": bool(automatic), "cues": cues},
                                         ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
        return cues
    finally:
        shutil.rmtree(folder, ignore_errors=True)


# ------------------------------------------------------------------ copies pour l'export, menage

def local_copy(path, progress=None, cancel=None):
    """Fichier video local d'un .lien, pour l'export : on attend la fin de la reception (image + son d'origine),
    puis on les assemble dans le dossier temporaire (efface apres l'export)."""
    if not is_link(path):
        return Path(path)
    key = str(path)
    if key in _COPIES and _COPIES[key].is_file():
        return _COPIES[key]
    data = load(path)
    image, sound = feed(path, "video"), feed(path, "audio", 0)
    while not (image.done and sound.done):
        for current in (image, sound):
            if current.error and not current.thread.is_alive():
                raise RuntimeError(current.error)
        if cancel is not None and cancel.is_set():
            raise InterruptedError("Récupération annulée")
        if progress:
            progress((image.fraction * 0.85 + sound.fraction * 0.15), "", "")
        time.sleep(0.3)
    target = TEMP / f"export-{data.get('id') or 'lien'}.mp4"
    if image.file() == sound.file():
        shutil.copyfile(image.file(), target.with_suffix(image.file().suffix))
        result = target.with_suffix(image.file().suffix)
    else:
        result = lv.merge(image.file(), sound.file(), target)
    _COPIES[key] = Path(result)
    if progress:
        progress(1.0, "", "")
    return Path(result)


def clip_copy(path, start, end, progress=None, cancel=None):
    """Petit passage [start, end] d'une video en ligne dans un fichier local (pour la previsualisation d'export) :
    on attend seulement que ce passage soit arrive, sans attendre toute la video. Les temps d'origine sont gardes."""
    import av
    data = load(path)
    image, sound = feed(path, "video"), feed(path, "audio", 0)
    need = end + 3.0
    while True:
        ready = [f.done or f.available() >= need for f in (image, sound)]
        if all(ready):
            break
        for current in (image, sound):
            if current.error and not current.thread.is_alive():
                raise RuntimeError(current.error)
        if cancel is not None and cancel.is_set():
            raise InterruptedError("Récupération annulée")
        if progress:
            got = min(1.0 if f.done else f.available() / need for f in (image, sound))
            progress(max(0.0, min(0.99, got)))
        time.sleep(0.3)
    sources = [(image, "video")] + ([] if sound.file() == image.file() else [(sound, "audio")])
    target = TEMP / f"apercu-{data.get('id') or 'lien'}-{int(start)}.mkv"
    TEMP.mkdir(parents=True, exist_ok=True)
    out = av.open(str(target), "w")
    inputs = []
    try:
        pairs = []
        for current, kind in sources:
            container = _open_growing(path, kind, need, 0)
            inputs.append(container)
            streams = [container.streams.video[0]] if kind == "video" else []
            if container.streams.audio and (kind == "audio" or len(sources) == 1):
                streams.append(container.streams.audio[0])
            for stream in streams:
                pairs.append((container, stream, out.add_stream_from_template(stream)))
        for container, stream, copy in pairs:
            container.seek(int(max(0.0, start - 1.0) / stream.time_base), stream=stream, backward=True, any_frame=False)
            for packet in container.demux(stream):
                if packet.dts is None:
                    continue
                if packet.pts is not None and float(packet.pts * stream.time_base) > end + 1.0:
                    break
                packet.stream = copy
                out.mux(packet)
    finally:
        out.close()
        for container in inputs:
            container.close()
    if progress:
        progress(1.0)
    return target


def forget_copies():
    """Efface les copies temporaires faites pour l'export."""
    for copy in list(_COPIES.values()):
        try:
            copy.unlink()
        except OSError:
            pass
    _COPIES.clear()


def cleanup_temp():
    """Au demarrage et a la fermeture : plus aucune copie temporaire ne reste sur le disque."""
    stop_feeds()
    forget_copies()
    _remove_later([TEMP])


def saved_size():
    folder = lv.FOLDER
    return sum(f.stat().st_size for f in folder.glob("*") if f.is_file()) if folder.exists() else 0


def trim_saved(limit_bytes, keep=None):
    """Mode « Enregistrer sur le PC » : garde le dossier sous la limite en effacant les videos les plus anciennes."""
    folder = lv.FOLDER
    if not folder.exists() or not limit_bytes:
        return []
    files = sorted((f for f in folder.glob("*") if f.is_file() and f.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov")),
                   key=lambda f: f.stat().st_mtime)
    total, removed = sum(f.stat().st_size for f in files), []
    for f in files:
        if total <= limit_bytes:
            break
        if keep and Path(keep) == f:
            continue
        try:
            size = f.stat().st_size
            f.unlink()
            for extra in f.parent.glob(f.name + ".polyglot.json"):
                extra.unlink()
            total -= size
            removed.append(f.name)
        except OSError:
            pass
    return removed
