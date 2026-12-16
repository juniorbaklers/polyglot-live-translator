# GUIDE -- sous-titres deja presents dans une video (Phase 3 : lecture de texte sur image).
#  - find_files() / read_tracks() : fichier .srt / .vtt pose a cote de la video, ou piste de sous-titres du fichier.
#  - detect_burned() : regarde 8 images reparties dans la video : y a-t-il des sous-titres incrustes ?
#  - read_burned()   : lit tous les sous-titres incrustes avec l'OCR de Windows (Windows.Media.Ocr, fourni
#                      avec Windows : aucun composant en plus). Les lettres blanches au contour sombre sont
#                      isolees avant la lecture (isoler) ; plusieurs images du meme sous-titre « votent ».
#  - align()         : associe ces sous-titres aux phrases reconnues par GUELAGLOU (par leurs horaires).
#  - same_language() : les sous-titres sont-ils dans la langue parlee (transcription) ou traduits ?
# Resultat : une liste de « cues » [{start, end, text}].
"""Sous-titres deja presents dans une video : fichier, piste ou incrustes (OCR de Windows)."""
import difflib
import json
import re
import subprocess
import sys
import tempfile
import threading
from collections import Counter
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
OCR_SCRIPT = APP_DIR / "ocr_windows.ps1"
NO_WINDOW = 0x08000000


# ------------------------------------------------------------------ fichiers et pistes

def _parse_time(value):
    value = value.strip().replace(",", ".")
    parts = value.split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
    except ValueError:
        pass
    return None


def parse_srt(text):
    """SRT ou WebVTT -> cues."""
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r", "")):
        lines = [l for l in block.split("\n") if l.strip()]
        for i, line in enumerate(lines):
            if "-->" in line:
                a, _, b = line.partition("-->")
                start, end = _parse_time(a), _parse_time(b.split()[0] if b.split() else b)
                body = " ".join(re.sub(r"<[^>]+>|\{[^}]+\}", "", l).strip() for l in lines[i + 1:])
                if start is not None and end is not None and body.strip():
                    cues.append({"start": start, "end": end, "text": body.strip()})
                break
    return cues


REGISTRE = APP_DIR.parent / "moteur-local" / "fichiers_ecrits_par_glou.json"


def register_written(paths):
    """Note les fichiers ecrits par GUELAGLOU (chemin, taille) : ils ne seront jamais pris pour de vrais sous-titres."""
    try:
        data = json.loads(REGISTRE.read_text(encoding="utf-8")) if REGISTRE.exists() else {}
    except (OSError, ValueError):
        data = {}
    for path in paths:
        try:
            data[str(Path(path).resolve()).lower()] = Path(path).stat().st_size
        except OSError:
            pass
    if len(data) > 20000:
        data = dict(list(data.items())[-20000:])
    try:
        REGISTRE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def written_by_glou(path):
    try:
        data = json.loads(REGISTRE.read_text(encoding="utf-8")) if REGISTRE.exists() else {}
        return str(Path(path).resolve()).lower() in data
    except (OSError, ValueError):
        return False


def glob_escape(text):
    """Echappe [ ] * ? dans un nom de fichier pour glob."""
    return re.sub(r"([\[\]*?])", r"[\1]", text)


def find_files(video, own_texts=()):
    """Fichiers de sous-titres poses a cote de la video, sauf ceux ecrits par GUELAGLOU lui-meme."""
    video = Path(video)
    found = []
    own = {re.sub(r"\W+", "", t.lower())[:60] for t in own_texts if t}
    glou_cache = Path(f"{video}.polyglot.json").exists()
    exported = set()
    if glou_cache:
        try:
            exported = set(json.loads(Path(f"{video}.polyglot.json").read_text(encoding="utf-8")).get("exports", []))
        except (OSError, ValueError):
            exported = set()
    for path in sorted(video.parent.glob(glob_escape(video.stem) + "*")):
        if path.suffix.lower() not in (".srt", ".vtt") or any(m in path.name for m in (".original-", ".traduit-", ".traduction-")):
            continue
        # <video>.srt est le fichier que GUELAGLOU ecrit lui-meme (« Exporter ») : jamais appris.
        if path.name in exported or (glou_cache and path.stem == video.stem) or written_by_glou(path):
            continue
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        cues = parse_srt(text)
        if not cues:
            continue
        # Fichier exporte par GUELAGLOU (memes phrases que sa propre traduction) : on ne s'apprend pas a soi-meme.
        sample = [re.sub(r"\W+", "", c["text"].lower())[:60] for c in cues[:8]]
        if own and sum(s in own for s in sample) >= max(1, len(sample) // 2):
            continue
        found.append((path, cues))
    return found


def read_tracks(video):
    """Pistes de sous-titres texte contenues dans le fichier video : [(langue, cues)]."""
    import av
    result = []
    try:
        with av.open(str(video)) as container:
            for stream in list(container.streams.subtitles):
                cues = []
                try:
                    container.seek(0)
                except Exception:
                    pass
                for packet in container.demux(stream):
                    if packet.pts is None or not packet.size:
                        continue
                    start = float(packet.pts * stream.time_base)
                    end = start + float((packet.duration or 0) * stream.time_base) if packet.duration else start + 2.5
                    raw = bytes(packet).decode("utf-8", errors="replace")
                    if stream.codec_context.name == "mov_text" and len(raw) > 2:
                        raw = bytes(packet)[2:].decode("utf-8", errors="replace")
                    if stream.codec_context.name in ("ass", "ssa") and raw.count(",") >= 8:
                        raw = raw.split(",", 8)[-1]
                    text = re.sub(r"\{[^}]*\}|<[^>]+>", "", raw).replace("\\N", " ").replace("\\n", " ").strip()
                    if text:
                        cues.append({"start": start, "end": end, "text": text})
                if cues:
                    result.append(((stream.metadata or {}).get("language", "und"), cues))
    except Exception:
        pass
    return result


# ------------------------------------------------------------------ OCR des sous-titres incrustes

def isoler(img, scale=2):
    """Garde seulement le texte clair entoure d'un contour sombre (sous-titres) : texte noir sur blanc.
    Les panneaux, logos et decors (texte sans contour noir) disparaissent."""
    import numpy as np
    from PIL import Image, ImageFilter
    a = np.asarray(img.convert("RGB")).astype(np.int32)
    lum = (a[..., 0] * 299 + a[..., 1] * 587 + a[..., 2] * 114) // 1000
    sat = a.max(axis=2) - a.min(axis=2)
    blanc = (lum > 175) & (sat < 70)
    sombre = lum < 75
    size = 6 * scale + 3                     # toujours impair (exige par MaxFilter) ; assez large pour remplir les lettres
    proche = np.asarray(Image.fromarray((sombre * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(size))) > 0
    texte = blanc & proche
    texte = np.asarray(Image.fromarray((texte * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3))) > 0
    return Image.fromarray(np.where(texte, 0, 255).astype(np.uint8)), float(texte.mean())


class WindowsOCR:
    """OCR de Windows, garde ouvert pendant toute la lecture (un seul PowerShell)."""

    def __init__(self, language="fr"):
        if sys.platform != "win32":
            raise RuntimeError("La lecture des sous-titres incrustés utilise l'OCR de Windows.")
        self.process = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(OCR_SCRIPT),
                                         "-Lang", language], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, encoding="utf-8", creationflags=NO_WINDOW)
        first = self.process.stdout.readline().strip()
        if not first.startswith("PRET"):
            self.close()
            raise RuntimeError("L'OCR de Windows n'a pas démarré.")
        self.language = first[5:]
        self.lock = threading.Lock()

    def read(self, path):
        with self.lock:
            self.process.stdin.write(str(path) + "\n")
            self.process.stdin.flush()
            data = json.loads(self.process.stdout.readline() or "{}")
        return [line for line in (data.get("lignes") or []) if line.strip()]

    def close(self):
        try:
            self.process.stdin.write("\n")
            self.process.stdin.flush()
            self.process.wait(3)
        except Exception:
            try:
                self.process.kill()
            except Exception:
                pass


class RapidReader:
    """Second lecteur : RapidOCR (Apache-2.0, modeles ONNX PaddleOCR « latin »). Sert seulement quand la lecture
    de Windows a l'air abimee. Absent ou en erreur : GUELAGLOU garde la lecture de Windows (aucune difference)."""
    _engine = None
    _failed = False

    @classmethod
    def get(cls):
        if cls._engine is None and not cls._failed:
            try:
                try:                                        # rapidocr 3.x : modele de reconnaissance francais (accents)
                    from rapidocr import RapidOCR
                    cls._engine = ("v3", RapidOCR(params={"Rec.lang_type": "fr"}))   # PP-OCRv6, modele francais
                except ImportError:
                    from rapidocr_onnxruntime import RapidOCR
                    cls._engine = ("v1", RapidOCR())
            except Exception:
                cls._failed = True
        return cls._engine

    @classmethod
    def read(cls, image):
        """Texte d'une image PIL (lignes de haut en bas), ou None si RapidOCR est indisponible."""
        engine = cls.get()
        if engine is None:
            return None
        import numpy as np
        array = np.asarray(image.convert("RGB"))
        try:
            if engine[0] == "v3":
                result = engine[1](array)
                boxes, texts = getattr(result, "boxes", None), getattr(result, "txts", None) or ()
                items = list(zip([b[0][1] for b in boxes] if boxes is not None else range(len(texts)), texts))
            else:
                found, _ = engine[1](array)
                items = [(box[0][1], text) for box, text, _score in (found or [])]
        except Exception:
            return None
        return " ".join(text for _y, text in sorted(items, key=lambda x: x[0]) if text.strip())


ALLOWED = re.compile(r"[^\w\s'’.,!?;:«»\"()\-–—…%€$&/]", re.UNICODE)


ELISIONS = [(r"\b([CcJjDdLlMmNnSsTt])est\b", r"\1'est"), (r"\b([Jj])ai\b", r"\1'ai"), (r"\b([Qq]u)il\b", r"\1'il"),
            (r"\b([Qq]u)elle\b(?= )", r"\1elle"), (r"\b([Nn])est\b", r"\1'est"), (r"\b([Cc])etait\b", r"\1'était")]


def clean(text):
    """Nettoie une lecture : signes parasites, espaces, apostrophes francaises oubliees par l'OCR."""
    text = text.replace("’", "'").replace("•", " ").replace("¯", " ").replace("|", "I")
    text = ALLOWED.sub(" ", text)
    for pattern, repl in ELISIONS:
        text = re.sub(pattern, repl, text)
    text = re.sub(r"\s+([,.!?;:…])", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip(" -—–_'").lstrip(".")
    return text


def _weirdness(text):
    """Plus c'est haut, plus la lecture a l'air abimee (melange de casse, chiffres dans les mots...)."""
    words = text.split()
    bad = sum(1 for w in words if re.search(r"[a-zà-ÿ][A-Z]|[A-Za-z]\d|\d[A-Za-z]", w))
    long_words = sum(1 for w in words if len(w) > 16)
    return bad * 2 + long_words * 2 + len(re.findall(r"[^\w\s'.,!?;:\-]", text))


def _similar(a, b):
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()


def read_frames(video, times, region=(0.55, 1.0), width=1600):
    """Images de la bande du bas aux temps donnes : [(t, image PIL)]."""
    import av
    from PIL import Image
    result, wanted = [], sorted(times)
    index = 0
    with av.open(str(video)) as container:
        stream = container.streams.video[0]
        stream.thread_type = "AUTO"
        for frame in container.decode(stream):
            if index >= len(wanted):
                break
            t = float(frame.time or 0.0)
            if t + 1e-3 < wanted[index]:
                continue
            while index < len(wanted) and wanted[index] <= t + 1e-3:
                index += 1
            image = frame.to_image()
            w, h = image.size
            band = image.crop((0, int(h * region[0]), w, int(h * region[1])))
            scale = min(3.0, max(1.0, width / w))
            band = band.resize((int(band.width * scale), int(band.height * scale)), Image.LANCZOS)
            result.append((t, band, scale))
    return result


def _ocr_frames(ocr, frames, tmpdir):
    import numpy as np
    readings = []
    previous = None                              # (masque, lecture) de l'image precedente
    for t, band, scale in frames:
        mask, coverage = isoler(band, max(1, round(scale)))
        if coverage < 0.002:                    # pas de texte au contour sombre : pas de sous-titre
            readings.append((t, ""))
            previous = None
            continue
        current = np.asarray(mask) < 128
        if previous is not None and previous[0].shape == current.shape and \
                np.count_nonzero(previous[0] ^ current) < 0.015 * current.size:
            readings.append((t, previous[1]))   # meme sous-titre, meme image de texte : meme lecture
            continue
        path = Path(tmpdir) / f"o{t:08.2f}.png"
        mask.save(path)
        text = clean(" ".join(ocr.read(path)))
        if text and not reliable(text):
            # lecture douteuse : deuxieme avis de RapidOCR, garde s'il est propre
            other = RapidReader.read(mask)
            if other:
                other = clean(other)
                if reliable(other) and _similar(other, text) >= 0.5:
                    text = other
        previous = (current, text)
        try:
            path.unlink()
        except OSError:
            pass
    return readings


def detect_burned(video, duration, language="fr"):
    """Vrai si la video semble avoir des sous-titres incrustes (8 images reparties)."""
    times = [duration * k / 10 for k in range(1, 9)]
    ocr = WindowsOCR(language)
    try:
        with tempfile.TemporaryDirectory(prefix="glou-ocr-") as tmp:
            readings = _ocr_frames(ocr, read_frames(video, times), tmp)
    finally:
        ocr.close()
    texts = [r for _, r in readings if len(r.split()) >= 2]
    return len(texts) >= 3, texts


def read_burned(video, duration, language="fr", fps=4.0, progress=None, cancel=None):
    """Lit tous les sous-titres incrustes. Renvoie des cues [{start, end, text}]."""
    step = 1.0 / fps
    times = [round(i * step, 3) for i in range(int(duration / step) + 1)]
    ocr = WindowsOCR(language)
    readings = []
    try:
        with tempfile.TemporaryDirectory(prefix="glou-ocr-") as tmp:
            # par paquets de 30 s (memoire et progression)
            chunk = int(30 * fps)
            for i in range(0, len(times), chunk):
                if cancel is not None and cancel.is_set():
                    raise InterruptedError("Lecture annulée")
                readings += _ocr_frames(ocr, read_frames(video, times[i:i + chunk]), tmp)
                if progress:
                    progress(min(1.0, (i + chunk) / len(times)))
    finally:
        ocr.close()
    return assemble(readings, step)


def _word_quality(word):
    """Un mot « propre » : lettres d'un seul tenant, majuscule seulement au debut, pas de chiffre colle."""
    core = word.strip(".,!?;:«»\"()…")
    if not core:
        return 0
    bad = len(re.findall(r"[^\w'\-]", core)) + len(re.findall(r"(?<=[a-zà-ÿ])[A-ZÀ-Ý]", core)) + len(re.findall(r"\d", core))
    return 2 - bad


def vote_words(base, readings):
    """Vote mot a mot : pour chaque mot de la lecture de base, on regarde le mot qui lui correspond dans
    toutes les autres lectures du meme sous-titre ; la forme la plus frequente (et la plus propre) gagne."""
    base_words = base.split()
    if len(readings) < 3 or not base_words:
        return base
    votes = [Counter({w: 1}) for w in base_words]
    for reading in readings:
        words = reading.split()
        matcher = difflib.SequenceMatcher(None, [w.lower() for w in base_words], [w.lower() for w in words], autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
                for k in range(i2 - i1):
                    votes[i1 + k][words[j1 + k]] += 1
            elif tag == "replace" and i2 - i1 == 1 and j2 - j1 == 2:
                # « nousallons » lu ailleurs « nous allons » : garder la forme en deux mots si elle revient souvent
                votes[i1][words[j1] + " " + words[j1 + 1]] += 1
    out = []
    for counter in votes:
        word = max(counter, key=lambda w: (counter[w] * 2 + _word_quality(w.split()[0]) + (_word_quality(w.split()[-1]) if " " in w else 0), -len(w)))
        out.append(word)
    return clean(" ".join(out))


SHORT_OK = {"à", "a", "y", "ô", "je", "tu", "il", "on", "un", "le", "la", "de", "et", "en", "ou", "ni", "ne", "se", "ce",
            "ça", "du", "au", "si", "va", "eh", "oh", "ah", "ok", "les", "des", "une", "nous", "vous", "mais", "qui", "que",
            "i", "an", "and", "the", "is", "it", "we", "he", "she", "so", "oui", "non", "bon", "et", "est", "son", "sa", "ma",
            "mon", "ton", "ta", "toi", "moi", "lui", "elle", "pas", "par", "pour", "sur", "dans", "avec", "el", "lo", "los", "las"}


def trim_debris(text):
    """Enleve les debris lus au bord de l'image (« Ill Et voilà », « 1 par les », « r À présent »)."""
    words = text.split()

    def debris(word):
        core = word.strip(".,!?;:«»\"()…'")
        if not core:
            return True
        if re.search(r"\d", core) and not re.fullmatch(r"\d+([.,]\d+)?%?", core):
            return True
        if re.search(r"[^\w'\-]", core):
            return True
        if re.fullmatch(r"[Il1|]{3,4}", core):          # barres verticales lues « Ill », « Il1 »
            return True
        return len(core) <= 2 and core.lower() not in SHORT_OK
    while len(words) > 2 and debris(words[0]) and any(not debris(w) for w in words[1:4]):
        words.pop(0)
    while len(words) > 2 and debris(words[-1]) and not debris(words[-2]) and \
            not re.fullmatch(r"[^\W\d_]+[.,!?…]*", words[-1]):
        words.pop()                              # en fin de ligne : seulement chiffres et signes parasites
    # tirets et chiffres isoles colles a un mot (« 1 -déux », « un -avec ») : restes du contour
    text = " ".join(words)
    text = re.sub(r"(?<=\w) \d -(?=\w)", " ", text)
    return re.sub(r" -(?=[^\W\d_])", " ", text)


def reliable(text):
    """Vrai si la lecture a l'air propre (on peut l'apprendre) : aucun signe parasite, mots bien formes,
    pas de lettres accentuees improbables au milieu des mots (ü, ï, ë hors des mots qui les ont vraiment)."""
    words = [w for w in text.split() if w.strip(".,!?;:«»\"()…")]
    if len(words) < 2 or _weirdness(text) > 0:
        return False
    good = sum(1 for w in words if _word_quality(w) == 2)
    for w in words:
        core = w.strip(".,!?;:«»\"()…")
        if core.startswith("'") or (len(core) >= 3 and core.islower() and not re.search(r"[aeiouyàâäéèêëîïôöùûü]", core)):
            return False                         # « 'vous », « bhnc » : mot mal lu
    rare = len(re.findall(r"[üïëÿõ]", text.lower())) - len(re.findall(r"no[ëe]l|na[ïi]f|ma[ïi]s|ha[ïi]|égo[ïi]ste|aigu[ëe]", text.lower()))
    return good / len(words) >= 0.95 and rare <= 0 and not re.search(r"\w[()€%_]|[()€%_]\w", text)


def assemble(readings, step):
    """Regroupe les lectures successives d'un meme sous-titre et choisit la meilleure (vote)."""
    groups, current = [], None
    for t, text in readings:
        if len(text) < 2 or not re.search(r"[^\W\d_]{2}", text):
            current = None
            continue
        if current is not None and (_similar(text, current["texts"][-1]) >= 0.55 or
                                    text.lower() in current["texts"][-1].lower()):
            current["texts"].append(text)
            current["end"] = t + step
        else:
            current = {"start": t, "end": t + step, "texts": [text]}
            groups.append(current)
    cues = []
    for g in groups:
        counts = Counter(g["texts"])
        best = max(counts, key=lambda x: (counts[x] * 3 - _weirdness(x), len(x)))
        # une lecture partielle (sous-titre qui apparait en fondu) ne doit pas l'emporter
        longest = max(g["texts"], key=len)
        if len(best) < 0.7 * len(longest) and _weirdness(longest) <= _weirdness(best) + 1:
            best = longest
        best = trim_debris(vote_words(best, g["texts"]))
        if g["end"] - g["start"] >= step * 1.5 or len(g["texts"]) >= 2:
            cues.append({"start": round(g["start"], 2), "end": round(g["end"], 2), "text": best})
    # deux sous-titres identiques colles (une lecture vide entre les deux) : on les fusionne
    merged = []
    for cue in cues:
        if merged and _similar(merged[-1]["text"], cue["text"]) > 0.85 and cue["start"] - merged[-1]["end"] < 0.8:
            merged[-1]["end"] = cue["end"]
        else:
            merged.append(cue)
    return merged


# ------------------------------------------------------------------ alignement

def assign(items, cues):
    """Chaque sous-titre va a UNE seule phrase : celle qu'il recouvre le plus (ou la plus proche).
    Renvoie, pour chaque phrase, la liste des numeros de sous-titres."""
    import bisect
    result = [[] for _ in items]
    if not items:
        return result
    starts = [float(i["start"]) for i in items]
    for index, cue in enumerate(cues):
        middle = (cue["start"] + cue["end"]) / 2
        k = bisect.bisect_right(starts, cue["end"])
        best, best_score = None, None
        for j in range(max(0, k - 4), min(len(items), k + 1)):
            a, b = float(items[j]["start"]), float(items[j]["end"])
            overlap = min(b, cue["end"]) - max(a, cue["start"])
            distance = 0 if a <= middle <= b else min(abs(middle - a), abs(middle - b))
            score = (overlap, -distance)
            if overlap > -0.6 and (best_score is None or score > best_score):
                best, best_score = j, score
        if best is not None:
            result[best].append(index)
    return result


def align(items, cues):
    """Texte des sous-titres de la video pour chaque phrase ('' si rien)."""
    return [" ".join(cues[i]["text"] for i in group).strip() for group in assign(items, cues)]


def reference_for(items, cues):
    """Pour chaque phrase : (texte de la video, part lue proprement 0..1, tout est propre ?)."""
    out = []
    for group in assign(items, cues):
        texts = [cues[i]["text"] for i in group]
        if not texts:
            out.append(("", 0.0, False))
            continue
        clean_chars = sum(len(t) for t in texts if reliable(t))
        total = sum(len(t) for t in texts)
        out.append((" ".join(texts).strip(), clean_chars / max(1, total), clean_chars == total))
    return out


CREDITS = re.compile(r"^\s*(traducteur|traductrice|translator|relecteur|relectrice|reviewer|sous-titr|subtitle|transcri)",
                     re.IGNORECASE)


def drop_credits(cues):
    """Retire les lignes de credits (« Traducteur : … Relecteur : … ») des sous-titres d'un site."""
    return [c for c in cues if not CREDITS.match(c["text"])]


def estimate_offset(cues, items):
    """Decalage (s) entre les sous-titres d'un site dans la LANGUE PARLEE et les phrases reconnues par GUELAGLOU :
    on cherche, pour chaque phrase, le sous-titre qui commence pareil ; la mediane des ecarts est le decalage.
    None si pas assez de reperes (il en faut 3). Sert a recaler les sous-titres traduits du meme site."""
    import difflib
    import statistics

    def words(text):
        return " ".join(re.findall(r"\w+", text.lower()))
    diffs = []
    for item in items:
        head = words(item.get("original", ""))[:45]
        if len(head) < 15:
            continue
        best, best_ratio = None, 0.0
        for index, cue in enumerate(cues):
            if abs(cue["start"] - item["start"]) > 40:
                continue
            text = words(cue["text"] + " " + (cues[index + 1]["text"] if index + 1 < len(cues) else ""))[:len(head)]
            ratio = difflib.SequenceMatcher(None, head, text).ratio()
            if ratio > best_ratio:
                best, best_ratio = cue, ratio
        if best is not None and best_ratio >= 0.6:
            diffs.append(best["start"] - item["start"])
    if len(diffs) < 3:
        return None
    return statistics.median(diffs)


def track_offset(cues, spoken):
    """Decalage (s) entre deux pistes de sous-titres du meme site (traduite / langue parlee) : beaucoup de debuts de
    sous-titres coincident ; on cherche le decalage qui en fait coincider le plus. 0 si rien de net."""
    if not cues or not spoken:
        return 0.0
    import bisect
    starts = sorted(c["start"] for c in spoken)

    def hits(delta):
        count = 0
        for cue in cues:
            t = cue["start"] - delta
            k = bisect.bisect_left(starts, t - 0.25)
            if k < len(starts) and abs(starts[k] - t) <= 0.25:
                count += 1
        return count
    best, best_hits = 0.0, hits(0.0)
    for step in range(-300, 301):
        delta = step / 10
        h = hits(delta)
        if h > best_hits * 1.3 and h >= 5:
            best, best_hits = delta, h
    return best


def shifted(cues, offset):
    """Copie des sous-titres decales : un sous-titre a t passe a t - offset."""
    return [dict(c, start=max(0.0, c["start"] - offset), end=max(0.0, c["end"] - offset)) for c in cues]


def same_language(references, originals):
    """Vrai si les sous-titres sont dans la langue parlee (ce sont alors une transcription, pas une traduction)."""
    ref_words = Counter(w for r in references for w in re.findall(r"\w{3,}", r.lower()))
    org_words = Counter(w for o in originals for w in re.findall(r"\w{3,}", o.lower()))
    if not ref_words or not org_words:
        return False
    common = sum(min(ref_words[w], org_words[w]) for w in ref_words)
    return common / max(1, sum(ref_words.values())) > 0.35
