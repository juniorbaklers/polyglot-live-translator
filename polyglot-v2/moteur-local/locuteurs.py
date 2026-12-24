# GUIDE -- Phase 3 (24/12/2026) : DISTINGUER LES PERSONNES QUI PARLENT (« qui parle quand »).
#  Outils (acceptes par l'utilisateur le 24/12/2026, aucun n'est GPL / AGPL / non commercial) :
#   - sherpa-onnx (Apache-2.0) : fait tourner le tout sur le processeur, sans carte NVIDIA ;
#   - pyannote segmentation-3.0 (MIT, (c) CNRS) : repere les changements de personne (6 Mo) ;
#   - WeSpeaker CAM++ VoxCeleb (Apache-2.0, poids CC BY 4.0) : « empreinte » de chaque voix (29 Mo).
#  Installation : moteur-local\INSTALLER_LOCUTEURS.cmd (installer_locuteurs.py), modeles dans models\locuteurs.
#  Fonctions :
#   - installed()               : outils et modeles presents ?
#   - diarize(audio, ...)       : son 16 kHz mono -> tours de parole [(debut, fin, personne)], personnes 1, 2, 3...
#                                 numerotees dans l'ordre ou elles parlent pour la premiere fois.
#   - guess_genre(audio, tours) : {personne: "homme" | "femme" | None} d'apres la hauteur de la voix (F0).
#   - assign(items, tours)      : met « locuteur » sur chaque phrase (la personne qui parle le plus pendant la phrase).
#   - reglage() / set_reglage() : « non » | « oui » | « oui_exports » (noms aussi dans les fichiers exportes),
#                                 garde dans glou_video_prefs.json (cle « personnes »).
#   - with_names(items)         : copies des phrases avec « Nom : » devant (exports texte et sous-titres).
#   - calculer_a_part(audio, dossier, progress, stop) : fait diarize + guess_genre dans un PROGRAMME SEPARE
#                                 (24/12/2026). sherpa-onnx apporte son propre onnxruntime.dll, different de celui
#                                 des voix Kokoro et de la lecture d'image : les deux dans le meme programme
#                                 faisaient planter GUELAGLOU Video sans message. Lance « python locuteurs.py
#                                 calculer <son.npy> <resultat.json> » ; un plantage n'arrete plus que ce calcul.
#   - merge_similar(audio, tours) : regroupe les personnes trop decoupees (voix qui se ressemblent) et rattache
#                                 les tout petits morceaux a leurs voisins (24/12/2026).
#  Reglages fins : THRESHOLD (plus haut = moins de personnes trouvees), MERGE_SIMILARITY (fusion des voix
#  ressemblantes), SMALL_SHARE / SMALL_SECONDS (petits morceaux), PITCH_LIMIT (Hz, homme / femme).
"""Reconnaissance des personnes qui parlent (diarisation) avec sherpa-onnx, hors ligne."""
import importlib.util
import json
from pathlib import Path

import numpy as np

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
MODELS = ENGINE / "models" / "locuteurs"
SEGMENTATION = MODELS / "sherpa-onnx-pyannote-segmentation-3-0" / "model.onnx"
EMBEDDING = MODELS / "wespeaker_en_voxceleb_CAM++.onnx"
PREFS = ROOT / "glou_video_prefs.json"
RATE = 16000
THRESHOLD = 0.5          # seuil de regroupement des voix (valeur conseillee par sherpa-onnx)
PITCH_LIMIT = 165.0      # hauteur moyenne de la voix : en dessous -> voix d'homme, au-dessus -> voix de femme
MERGE_SIMILARITY = 0.5  # regroupement (24/12/2026) : deux « personnes » dont les voix se ressemblent plus que ce
                        # seuil (cosinus des empreintes, 0 a 1) sont fusionnees. Plus haut = moins de fusions.
SMALL_SHARE = 0.01      # une « personne » qui parle moins de 1 % du temps (et moins de 20 s) est rattachee
SMALL_SECONDS = 20.0    # a la personne qui parle juste avant ou juste apres
REGLAGES = {"non": "Désactivé", "oui": "Activé", "oui_exports": "Activé + noms dans les exports"}


def installed():
    """sherpa-onnx et les deux modeles sont-ils installes ?"""
    return (importlib.util.find_spec("sherpa_onnx") is not None and SEGMENTATION.is_file()
            and EMBEDDING.is_file())


def reglage():
    """Reglage de l'utilisateur ; par defaut « oui » une fois les outils installes."""
    try:
        value = json.loads(PREFS.read_text(encoding="utf-8")).get("personnes")
    except (OSError, ValueError, AttributeError):
        value = None
    return value if value in REGLAGES else ("oui" if installed() else "non")


def set_reglage(value, prefs=None):
    """Enregistre le reglage dans le dictionnaire des preferences (prefs) de GUELAGLOU Video s'il est donne,
    sinon directement dans glou_video_prefs.json."""
    if value not in REGLAGES:
        raise ValueError(value)
    if prefs is not None:
        prefs["personnes"] = value
        return
    try:
        data = json.loads(PREFS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data["personnes"] = value
    PREFS.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def names_in_exports():
    return reglage() == "oui_exports"


def diarize(audio, num_speakers=None, progress=None, cancel=None):
    """audio : tableau float32 mono a 16 kHz. num_speakers : nombre de personnes s'il est connu (sinon trouve
    tout seul). progress(fraction) ; cancel : threading.Event pour arreter. Renvoie [(debut, fin, personne)]."""
    import os
    import sherpa_onnx
    # Coeurs du processeur utilises (24/12/2026) : par defaut sherpa-onnx n'en prend qu'UN (68 min de son :
    # 6 min rien que pour le decoupage sur un PC a 8 coeurs). On en laisse un libre pour la lecture video.
    threads = _threads()
    config = sherpa_onnx.OfflineSpeakerDiarizationConfig(
        segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
            pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(model=str(SEGMENTATION)),
            num_threads=threads),
        embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(EMBEDDING), num_threads=threads),
        clustering=sherpa_onnx.FastClusteringConfig(num_clusters=int(num_speakers or -1), threshold=THRESHOLD),
        min_duration_on=0.3,          # morceau de parole plus court : ignore
        min_duration_off=0.5)         # silence plus court : la meme personne continue
    if not config.validate():
        raise RuntimeError("Modèles de reconnaissance des personnes incomplets : relancez INSTALLER_LOCUTEURS.cmd.")
    engine = sherpa_onnx.OfflineSpeakerDiarization(config)
    audio = np.ascontiguousarray(audio, dtype=np.float32)

    def callback(done, total):
        if progress and total:
            progress(done / total)
        return 1 if cancel is not None and cancel.is_set() else 0     # 1 = arreter
    result = engine.process(audio, callback=callback).sort_by_start_time()
    if cancel is not None and cancel.is_set():
        raise InterruptedError("Reconnaissance des personnes arrêtée")
    numbers, turns = {}, []
    for turn in result:
        number = numbers.setdefault(turn.speaker, len(numbers) + 1)   # Personne 1 = la premiere qui parle
        turns.append((round(float(turn.start), 2), round(float(turn.end), 2), number))
    return turns


def _threads():
    import os
    return max(1, min(8, (os.cpu_count() or 2) - 1))


def merge_similar(audio, turns, log=None):
    """Regroupe les personnes trop decoupees (24/12/2026). Sur 68 min d'interview, sherpa-onnx avait trouve
    18 « personnes » pour 2 vraies : le journaliste etait coupe en une quinzaine de morceaux.
    1. Empreinte moyenne de chaque personne (ses passages les plus longs, 60 s au plus).
    2. Fusion des deux personnes les plus ressemblantes tant que leur ressemblance depasse MERGE_SIMILARITY.
    3. Petites personnes restantes (< SMALL_SHARE du temps et < SMALL_SECONDS) : chaque passage va a la personne
       du passage voisin le plus proche dans le temps.
    4. Renumerotation : Personne 1 = la premiere qui parle. Renvoie la nouvelle liste de tours."""
    import sherpa_onnx
    log = log or (lambda m: None)
    if len({t[2] for t in turns}) <= 1:
        return turns
    extractor = sherpa_onnx.SpeakerEmbeddingExtractor(
        sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(EMBEDDING), num_threads=_threads()))

    def embedding(segment):
        stream = extractor.create_stream()
        stream.accept_waveform(sample_rate=RATE, waveform=np.ascontiguousarray(segment, dtype=np.float32))
        stream.input_finished()
        if not extractor.is_ready(stream):
            return None
        vector = np.asarray(extractor.compute(stream), dtype=np.float32)
        norm = float(np.linalg.norm(vector))
        return vector / norm if norm > 0 else None
    talk, vectors = {}, {}
    for start, end, person in turns:
        talk[person] = talk.get(person, 0.0) + (end - start)
    for person in talk:
        parts = sorted(((b - a, a, b) for a, b, p in turns if p == person and b - a >= 1.0), reverse=True)
        total, sums = 0.0, []
        for length, a, b in parts:
            if total >= 60.0:
                break
            vector = embedding(audio[int(a * RATE):int(min(b, a + 15.0) * RATE)])
            if vector is not None:
                sums.append(vector * min(length, 15.0))
                total += min(length, 15.0)
        if sums:
            mean = np.sum(sums, axis=0)
            vectors[person] = mean / max(1e-9, float(np.linalg.norm(mean)))
    # 2. fusion des plus ressemblantes
    owner = {p: p for p in talk}                        # personne -> groupe
    groups = {p: (vectors[p], talk[p]) for p in vectors}
    while len(groups) > 1:
        keys = list(groups)
        best, pair = -1.0, None
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                similarity = float(np.dot(groups[a][0], groups[b][0]))
                if similarity > best:
                    best, pair = similarity, (a, b)
        if best < MERGE_SIMILARITY:
            log(f"Regroupement : arrêt (ressemblance la plus forte {best:.2f} < {MERGE_SIMILARITY})")
            break
        a, b = pair if groups[pair[0]][1] >= groups[pair[1]][1] else (pair[1], pair[0])
        (va, ta), (vb, tb) = groups[a], groups[b]
        mixed = va * ta + vb * tb
        groups[a] = (mixed / max(1e-9, float(np.linalg.norm(mixed))), ta + tb)
        del groups[b]
        for person, group in owner.items():
            if group == b:
                owner[person] = a
        log(f"Regroupement : {b} fusionnée avec {a} (ressemblance {best:.2f})")
    merged = [(a, b, owner[p]) for a, b, p in turns]
    # 3. petites personnes -> passage voisin
    total_talk = sum(talk.values()) or 1.0
    share = {}
    for a, b, p in merged:
        share[p] = share.get(p, 0.0) + (b - a)
    small = {p for p, t in share.items() if t < SMALL_SECONDS and t / total_talk < SMALL_SHARE}
    if small and len(small) < len(share):
        big = [(a, b, p) for a, b, p in merged if p not in small]
        result = []
        for a, b, p in merged:
            if p in small:
                middle = (a + b) / 2
                p = min(big, key=lambda t: 0 if t[0] <= middle <= t[1] else min(abs(t[0] - middle), abs(t[1] - middle)))[2]
            result.append((a, b, p))
        merged = result
        log(f"Regroupement : {len(small)} petite(s) personne(s) rattachée(s) à leurs voisins")
    # 4. renumerotation dans l'ordre d'apparition
    numbers = {}
    final = []
    for a, b, p in sorted(merged):
        final.append((a, b, numbers.setdefault(p, len(numbers) + 1)))
    return final


def _pitch(samples):
    """Hauteur moyenne (Hz) des passages voises d'un morceau de son, par autocorrelation. None si pas de voix."""
    frame, hop = int(0.04 * RATE), int(0.02 * RATE)
    if len(samples) < frame * 5:
        return None
    count = 1 + (len(samples) - frame) // hop
    index = np.arange(frame)[None, :] + hop * np.arange(count)[:, None]
    frames = samples[index] * np.hanning(frame)[None, :]
    energy = (frames ** 2).mean(axis=1)
    frames = frames[energy > max(1e-6, np.percentile(energy, 60))]     # passages les plus forts (voix)
    if not len(frames):
        return None
    spectrum = np.fft.rfft(frames, n=2 * frame, axis=1)
    corr = np.fft.irfft(np.abs(spectrum) ** 2, axis=1)[:, :frame]
    low, high = int(RATE / 350), int(RATE / 70)                          # voix humaine : 70 a 350 Hz
    lags = corr[:, low:high]
    best = lags.argmax(axis=1) + low
    clear = lags.max(axis=1) > 0.3 * corr[:, 0]                          # trame vraiment voisee
    if clear.sum() < 5:
        return None
    return float(np.median(RATE / best[clear]))


def guess_genre(audio, turns, seconds=40.0):
    """Genre probable de chaque personne d'apres la hauteur de sa voix (jusqu'a 40 s de parole chacune).
    C'est une estimation : l'utilisateur peut la corriger (clic sur le nom de la personne)."""
    pieces = {}
    for start, end, person in turns:
        have = sum(len(p) for p in pieces.get(person, [])) / RATE
        if have >= seconds:
            continue
        a, b = int(start * RATE), int(min(end, start + seconds - have) * RATE)
        if b > a:
            pieces.setdefault(person, []).append(audio[a:b])
    genres = {}
    for person, parts in pieces.items():
        pitch = _pitch(np.concatenate(parts)) if parts else None
        genres[person] = None if pitch is None else ("homme" if pitch < PITCH_LIMIT else "femme")
    return genres


def assign(items, turns):
    """Met item["locuteur"] = la personne qui parle le plus longtemps pendant la phrase (inchange si personne)."""
    import bisect
    starts = [t[0] for t in turns]
    changed = 0
    for item in items:
        a, b = float(item["start"]), float(item.get("end", item["start"]))
        shares = {}
        first = max(0, bisect.bisect_left(starts, a) - 20)
        for start, end, person in turns[first:]:
            if start >= b:
                break
            overlap = min(b, end) - max(a, start)
            if overlap > 0:
                shares[person] = shares.get(person, 0.0) + overlap
        if shares:
            person = max(shares, key=shares.get)
            if item.get("locuteur") != person:
                item["locuteur"] = person
                changed += 1
    return changed


def with_names(items, names=None):
    """Copies des phrases avec « Nom : » devant le texte quand la personne change (exports TXT, DOCX, PDF, SRT...).
    Le nom vient de la phrase (« locuteur_nom », mis par GUELAGLOU Video), sinon de names {personne: nom}."""
    names = names or {}
    result, previous = [], None
    for item in items:
        copy = dict(item)
        person = item.get("locuteur")
        if person is not None and person != previous:
            name = item.get("locuteur_nom") or names.get(person) or names.get(str(person)) or f"Personne {person}"
            for key in ("translation", "original"):
                if copy.get(key):
                    copy[key] = f"{name} : {copy[key]}"
        previous = person if person is not None else previous
        result.append(copy)
    return result


def calculer_a_part(audio, dossier, progress=None, stop=None):
    """Calcule tours de parole et genres dans un programme separe (voir le GUIDE). audio : float32 16 kHz mono ;
    dossier : dossier temporaire ; progress(fraction) ; stop : threading.Event. Renvoie (tours, genres)."""
    import subprocess
    import sys
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    son, resultat = dossier / "personnes_son.npy", dossier / "personnes_resultat.json"
    np.save(son, np.ascontiguousarray(audio, dtype=np.float32))
    resultat.unlink(missing_ok=True)
    process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "calculer", str(son), str(resultat)],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                               errors="replace", cwd=str(ENGINE), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    lignes = []
    try:
        for line in process.stdout:
            if stop is not None and stop.is_set():
                process.kill()
                raise InterruptedError("Reconnaissance des personnes arrêtée")
            if line.startswith("AVANCEMENT ") and progress:
                try:
                    progress(float(line.split()[1]))
                except ValueError:
                    pass
            elif line.strip():
                lignes.append(line.rstrip())
        process.wait()
    finally:
        son.unlink(missing_ok=True)
    if process.returncode != 0 or not resultat.is_file():
        detail = "\n".join(lignes[-15:]) or f"code de sortie {process.returncode}"
        raise RuntimeError("Le calcul des personnes a échoué (programme séparé) :\n" + detail)
    data = json.loads(resultat.read_text(encoding="utf-8"))
    resultat.unlink(missing_ok=True)
    return [tuple(t) for t in data["tours"]], {int(k): v for k, v in data["genres"].items()}


CALC_LOG = ROOT / "polyglot-locuteurs.log"     # journal du programme separe (etapes, temps, erreurs)


def _log(message):
    import time
    try:
        with open(CALC_LOG, "a", encoding="utf-8") as handle:
            handle.write(time.strftime("%Y-%m-%d %H:%M:%S ") + message + "\n")
    except OSError:
        pass


def _main(argv):
    """Programme separe : python locuteurs.py calculer <son.npy> <resultat.json>"""
    import time
    import traceback
    if len(argv) != 4 or argv[1] != "calculer":
        print(__doc__)
        return 2
    started = time.monotonic()
    try:
        audio = np.load(argv[2])
        _log(f"Calcul : son chargé ({len(audio) / RATE / 60:.1f} min)")
        last = [-1.0]

        def progress(fraction):
            print(f"AVANCEMENT {fraction:.3f}", flush=True)
            if fraction - last[0] >= 0.1:
                last[0] = fraction
                _log(f"Calcul : {fraction:.0%} ({time.monotonic() - started:.0f} s)")
        turns = diarize(audio, progress=progress)
        _log(f"Calcul : découpage terminé, {len({t[2] for t in turns})} personne(s) ({time.monotonic() - started:.0f} s)")
        turns = merge_similar(audio, turns, _log)
        _log(f"Calcul : après regroupement, {len({t[2] for t in turns})} personne(s) ({time.monotonic() - started:.0f} s)")
        genres = guess_genre(audio, turns)
    except BaseException:
        _log("Calcul : ERREUR\n" + traceback.format_exc())
        raise
    Path(argv[3]).write_text(json.dumps({"tours": turns, "genres": {str(k): v for k, v in genres.items()}}),
                             encoding="utf-8")
    print(f"{len({t[2] for t in turns})} personnes", flush=True)
    _log(f"Calcul : terminé en {time.monotonic() - started:.0f} s")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(_main(sys.argv))
