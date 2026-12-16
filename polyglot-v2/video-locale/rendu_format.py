# GUIDE -- formats de sortie et cadrage : logique COMMUNE a l'apercu et a l'export (meme resultat garanti).
#  - DESTINATIONS : prereglages (TikTok, Reels, YouTube, ordinateurs, televisions...) avec leurs dimensions.
#  - RATIOS / RESOLUTIONS : choix independants ; output_size() calcule les dimensions reelles (paires).
#  - FRAMINGS : ajuster (bandes), remplir (recadrage central), manuel (zoom + position), intelligent
#    (suit le mouvement du sujet), arriere-plan flou / colore / degrade, etirement (deconseille).
#  - Framer : transforme une image de la video source en image du format de sortie (numpy RGB).
#  - SubjectTracker : analyse rapide de la video (petites images) pour le recadrage intelligent.
#  - SAFE_ZONES : marges que les boutons des plateformes recouvrent (sous-titres places en dehors).
#  - text_layout() : adapte les sous-titres (taille, caracteres par ligne, marges) au cadre de sortie.
# Aucune dependance nouvelle : Pillow + numpy (deja installes).
"""Formats, resolutions et cadrage de GUELAGLOU Video (apercu et export)."""
import math
from pathlib import Path

# ------------------------------------------------------------------ destinations (prereglages modifiables)
# (identifiant, libelle, largeur, hauteur, icone, zone de securite)
DESTINATIONS = [
    ("Format original", [("original", "Format de la vidéo source", 0, 0, "film", None)]),
    ("Réseaux sociaux", [
        ("tiktok", "TikTok", 1080, 1920, "music", "TikTok"),
        ("reels", "Instagram Reels", 1080, 1920, "image", "Instagram Reels"),
        ("ig_story", "Instagram Stories", 1080, 1920, "image", "Instagram Reels"),
        ("ig_post", "Instagram Publication", 1080, 1350, "image", "Générale"),
        ("fb_reels", "Facebook Reels", 1080, 1920, "share", "Instagram Reels"),
        ("fb_story", "Facebook Stories", 1080, 1920, "share", "Instagram Reels"),
        ("fb_post", "Facebook Publication", 1080, 1080, "share", "Générale"),
        ("shorts", "YouTube Shorts", 1080, 1920, "play-circle", "YouTube Shorts"),
        ("youtube", "YouTube classique", 1920, 1080, "play-circle", None),
        ("youtube4k", "YouTube 4K", 3840, 2160, "play-circle", None),
        ("whatsapp", "WhatsApp Status", 1080, 1920, "share", "Générale"),
        ("snapchat", "Snapchat", 1080, 1920, "image", "TikTok"),
        ("linkedin", "LinkedIn", 1920, 1080, "share", None),
        ("x", "X / Twitter", 1920, 1080, "share", None),
    ]),
    ("Smartphones et tablettes", [
        ("phone_v", "Smartphone vertical", 1080, 1920, "monitor", None),
        ("phone_h", "Smartphone horizontal", 1920, 1080, "monitor", None),
        ("phone_v_hd", "Smartphone vertical HD", 720, 1280, "monitor", None),
        ("phone_v_4k", "Smartphone vertical 4K", 2160, 3840, "monitor", None),
        ("tablet_h", "Tablette horizontale", 2048, 1536, "monitor", None),
        ("tablet_v", "Tablette verticale", 1536, 2048, "monitor", None),
    ]),
    ("Ordinateurs", [
        ("pc_hd", "Ordinateur HD", 1280, 720, "monitor", None),
        ("pc_fhd", "Ordinateur Full HD", 1920, 1080, "monitor", None),
        ("pc_qhd", "Ordinateur QHD", 2560, 1440, "monitor", None),
        ("pc_4k", "Ordinateur 4K", 3840, 2160, "monitor", None),
        ("ultrawide", "Écran ultralarge", 2560, 1080, "monitor", None),
    ]),
    ("Télévisions", [
        ("tv_hd", "Télévision HD", 1280, 720, "monitor", None),
        ("tv_fhd", "Télévision Full HD", 1920, 1080, "monitor", None),
        ("tv_4k", "Télévision 4K", 3840, 2160, "monitor", None),
        ("tv_8k", "Télévision 8K", 7680, 4320, "monitor", None),
    ]),
    ("Autres formats", [
        ("square", "Format carré", 1080, 1080, "crop", "Générale"),
        ("portrait", "Format portrait", 1080, 1350, "crop", "Générale"),
        ("panorama", "Format panoramique", 2560, 1080, "crop", None),
        ("presentation", "Format présentation", 1440, 1080, "crop", None),
        ("custom", "Format personnalisé", 0, 0, "edit", None),
    ]),
]
DESTINATION_INDEX = {d[0]: d for _group, entries in DESTINATIONS for d in entries}

RATIOS = [("original", "Original", None), ("9:16", "9:16", 9 / 16), ("16:9", "16:9", 16 / 9), ("1:1", "1:1", 1.0),
          ("4:5", "4:5", 4 / 5), ("5:4", "5:4", 5 / 4), ("4:3", "4:3", 4 / 3), ("3:4", "3:4", 3 / 4),
          ("3:2", "3:2", 3 / 2), ("2:3", "2:3", 2 / 3), ("21:9", "21:9", 21 / 9), ("custom", "Personnalisé", None)]
RESOLUTIONS = [("original", "Originale", None), ("144", "144p", 144), ("240", "240p", 240), ("360", "360p", 360),
               ("480", "480p", 480), ("720", "720p HD", 720), ("1080", "1080p Full HD", 1080),
               ("1440", "1440p QHD", 1440), ("2160", "2160p 4K UHD", 2160), ("4320", "4320p 8K UHD", 4320),
               ("custom", "Personnalisée", None)]

FRAMINGS = [("fit", "Ajuster à l'écran", "Toute l'image est visible ; bandes sur les côtés si besoin."),
            ("fill", "Remplir l'écran", "L'image remplit tout le cadre ; les bords qui dépassent sont coupés."),
            ("center", "Recadrage central", "Garde le centre de l'image, au format de sortie."),
            ("manual", "Recadrage manuel", "Vous choisissez le zoom et la position de l'image."),
            ("smart", "Recadrage intelligent", "Le cadre suit le sujet qui bouge (analyse de la vidéo)."),
            ("blur", "Arrière-plan flouté", "Image entière au centre, la même image floutée derrière."),
            ("color", "Arrière-plan coloré", "Image entière au centre, sur une couleur unie."),
            ("gradient", "Arrière-plan dégradé", "Image entière au centre, sur un dégradé de deux couleurs."),
            ("stretch", "Étirer (déconseillé)", "Déforme l'image pour remplir le cadre.")]

# Zones recouvertes par l'interface des plateformes (haut, bas, gauche, droite) en fraction du cadre.
SAFE_ZONES = {"TikTok": (0.10, 0.20, 0.04, 0.12), "Instagram Reels": (0.11, 0.20, 0.04, 0.10),
              "YouTube Shorts": (0.10, 0.18, 0.04, 0.12), "Générale": (0.05, 0.06, 0.05, 0.05)}


def even(value):
    return max(2, int(round(value / 2)) * 2)


def ratio_value(key, custom=None):
    for k, _label, value in RATIOS:
        if k == key:
            return custom if k == "custom" else value
    return None


def output_size(src_w, src_h, ratio=None, resolution=None, orientation=None, custom=None):
    """Dimensions reelles de sortie (paires).
    ratio : largeur/hauteur (None = celui de la source) ; resolution : hauteur du « p » (cote court) ou None ;
    orientation : 'portrait' / 'paysage' / None (celle du ratio) ; custom : (w, h) impose."""
    if custom:
        return even(custom[0]), even(custom[1])
    r = ratio or (src_w / src_h)
    if orientation == "portrait" and r > 1:
        r = 1 / r
    elif orientation == "paysage" and r < 1:
        r = 1 / r
    if resolution:
        short = resolution
    else:
        # resolution d'origine : meme nombre de pixels sur le cote court que la source
        short = min(src_w, src_h)
    if r >= 1:
        h = short
        w = h * r
    else:
        w = short
        h = w / r
    return even(w), even(h)


def describe_ratio(w, h):
    g = math.gcd(int(w), int(h)) or 1
    a, b = int(w) // g, int(h) // g
    known = {(16, 9): "16:9", (9, 16): "9:16", (1, 1): "1:1", (4, 5): "4:5", (5, 4): "5:4", (4, 3): "4:3", (3, 4): "3:4",
             (3, 2): "3:2", (2, 3): "2:3", (64, 27): "21:9", (32, 9): "32:9"}
    if (a, b) in known:
        return known[(a, b)]
    value = w / h
    for (x, y), label in known.items():
        if abs(value - x / y) < 0.02:
            return "≈ " + label
    return f"{value:.2f}:1"


# ------------------------------------------------------------------ cadrage

class Framer:
    """Image source (numpy RGB) -> image de sortie (numpy RGB, out_w x out_h) selon le cadrage.
    params : zoom (1 = remplit le cadre ; < 1 en mode manuel = image plus petite que le cadre, avec un fond),
    x / y (-1 a 1 : position), fond (manuel dezoome : "blur", "color" ou "gradient"), color, color2 (degrade),
    blur (force du flou), track (fonction t -> x du sujet entre 0 et 1, recadrage intelligent)."""

    def __init__(self, src_w, src_h, out_w, out_h, mode="fit", params=None):
        self.src_w, self.src_h, self.out_w, self.out_h = src_w, src_h, out_w, out_h
        self.mode = mode
        self.params = dict(params or {})
        self._background = None

    def identity(self):
        return self.mode in ("fit", "fill", "center", "blur", "color", "gradient", "stretch", "manual", "smart") and \
            self.src_w == self.out_w and self.src_h == self.out_h and self.mode != "manual"

    def content_box(self):
        """(x, y, w, h) de la zone d'image video dans le cadre de sortie (pour les modes « fit »)."""
        scale = min(self.out_w / self.src_w, self.out_h / self.src_h)
        w, h = even(self.src_w * scale), even(self.src_h * scale)
        return (self.out_w - w) // 2, (self.out_h - h) // 2, min(w, self.out_w), min(h, self.out_h)

    def _resize(self, image, w, h):
        """Redimensionne avec swscale (FFmpeg, via PyAV : rapide, surtout en 4K / 8K), sinon Pillow."""
        import numpy as np
        if image.shape[1] == w and image.shape[0] == h:
            return image
        w, h = max(2, int(w)), max(2, int(h))
        try:
            import av
            frame = av.VideoFrame.from_ndarray(np.ascontiguousarray(image), format="rgb24")
            return frame.reformat(width=w, height=h, format="rgb24", interpolation="BILINEAR").to_ndarray()
        except Exception:
            from PIL import Image
            return np.asarray(Image.fromarray(np.ascontiguousarray(image)).resize((w, h), Image.BILINEAR))

    def _cover(self, image, zoom=1.0, fx=0.0, fy=0.0):
        """Remplit le cadre (avec zoom) ; fx / fy de -1 (gauche/haut) a 1 (droite/bas).
        On decoupe d'abord la partie visible dans l'image source, puis on la met a la taille de sortie
        (beaucoup plus rapide que d'agrandir toute l'image)."""
        src_h, src_w = image.shape[:2]
        scale = max(self.out_w / src_w, self.out_h / src_h) * max(1.0, zoom)
        crop_w = min(src_w, self.out_w / scale)
        crop_h = min(src_h, self.out_h / scale)
        x = (src_w - crop_w) * (max(-1.0, min(1.0, fx)) + 1) / 2
        y = (src_h - crop_h) * (max(-1.0, min(1.0, fy)) + 1) / 2
        x0, y0 = int(round(x)), int(round(y))
        x1, y1 = min(src_w, int(round(x + crop_w))), min(src_h, int(round(y + crop_h)))
        return self._resize(image[y0:y1, x0:x1], self.out_w, self.out_h)

    def _backdrop(self, image):
        import numpy as np
        p = self.params
        kind = p.get("fond", "blur") if self.mode == "manual" else self.mode
        if kind == "color":
            if self._background is None:
                r, g, b = _rgb(p.get("color", "#000000"))
                self._background = np.empty((self.out_h, self.out_w, 3), np.uint8)
                self._background[:] = (r, g, b)
            return self._background.copy()
        if kind == "gradient":
            if self._background is None:
                c1, c2 = np.array(_rgb(p.get("color", "#1A1B2E")), np.float32), np.array(_rgb(p.get("color2", "#6D5BA6")), np.float32)
                f = np.linspace(0, 1, self.out_h, dtype=np.float32)[:, None, None]
                self._background = np.broadcast_to(c1 + (c2 - c1) * f, (self.out_h, self.out_w, 3)).astype(np.uint8)
            return self._background.copy()
        if kind == "blur":
            from PIL import Image, ImageFilter, ImageEnhance
            small_w, small_h = max(8, self.out_w // 12), max(8, self.out_h // 12)
            # la meme image, en tout petit, qui remplit le cadre ; floutee puis agrandie (rapide)
            scale = max(small_w / self.src_w, small_h / self.src_h)
            w, h = max(small_w, int(math.ceil(self.src_w * scale))), max(small_h, int(math.ceil(self.src_h * scale)))
            tiny = Image.fromarray(image).resize((w, h), Image.BILINEAR)
            x, y = (w - small_w) // 2, (h - small_h) // 2
            tiny = tiny.crop((x, y, x + small_w, y + small_h)).filter(ImageFilter.GaussianBlur(max(1, int(p.get("blur", 6)) / 3)))
            tiny = ImageEnhance.Brightness(tiny).enhance(0.72)
            return np.asarray(tiny.resize((self.out_w, self.out_h), Image.BILINEAR)).copy()
        return np.zeros((self.out_h, self.out_w, 3), np.uint8)

    def apply(self, image, t=0.0):
        import numpy as np
        mode = self.mode
        p = self.params
        if self.identity() and mode not in ("smart",):
            return image
        if mode == "stretch":
            return self._resize(image, self.out_w, self.out_h)
        if mode in ("fill", "center"):
            return np.ascontiguousarray(self._cover(image))
        if mode == "manual":
            zoom = float(p.get("zoom", 1.0))
            fx, fy = max(-1.0, min(1.0, float(p.get("x", 0.0)))), max(-1.0, min(1.0, float(p.get("y", 0.0))))
            if zoom >= 1.0:
                return np.ascontiguousarray(self._cover(image, zoom, fx, fy))
            # dezoom : toute l'image, plus petite que le cadre, posee sur un fond (flou, couleur ou degrade)
            scale = max(self.out_w / self.src_w, self.out_h / self.src_h) * max(0.05, zoom)
            w, h = min(self.out_w, even(self.src_w * scale)), min(self.out_h, even(self.src_h * scale))
            if w >= self.out_w and h >= self.out_h:
                return self._resize(image, self.out_w, self.out_h)
            canvas = self._backdrop(image)
            x = int(round((self.out_w - w) * (fx + 1) / 2))
            y = int(round((self.out_h - h) * (fy + 1) / 2))
            if w < self.out_w and h < self.out_h:
                canvas[y:y + h, x:x + w] = self._resize(image, w, h)
            else:                                       # un cote deborde : on recoupe ce cote-la
                full = self._resize(image, even(self.src_w * scale), even(self.src_h * scale))
                fh, fw = full.shape[:2]
                cx = int(round((fw - w) * (fx + 1) / 2)) if fw > w else 0
                cy = int(round((fh - h) * (fy + 1) / 2)) if fh > h else 0
                canvas[y:y + h, x:x + w] = full[cy:cy + h, cx:cx + w]
            return canvas
        if mode == "smart":
            track = p.get("track")
            fx = 0.0
            if track is not None:
                # position du sujet (0..1) -> decalage du cadre (-1..1), en restant dans l'image
                fx = max(-1.0, min(1.0, (track(t) - 0.5) * 2 / max(1e-6, 1 - self._visible_fraction())))
            return np.ascontiguousarray(self._cover(image, float(p.get("zoom", 1.0)), fx, 0.0))
        # fit / blur / color / gradient : image entiere au centre
        x, y, w, h = self.content_box()
        if w >= self.out_w and h >= self.out_h:            # meme proportions : pas de fond a dessiner
            return self._resize(image, self.out_w, self.out_h)
        canvas = self._backdrop(image)
        canvas[y:y + h, x:x + w] = self._resize(image, w, h)
        return canvas

    def _visible_fraction(self):
        """Part de la largeur de la source visible quand on remplit le cadre (recadrage intelligent)."""
        scale = max(self.out_w / self.src_w, self.out_h / self.src_h)
        return min(1.0, self.out_w / (self.src_w * scale))


def _rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


# ------------------------------------------------------------------ recadrage intelligent

class SubjectTracker:
    """Repere ou se trouve le sujet (horizontalement) en analysant de petites images de la video :
    mouvement d'une image a l'autre + details (contours), puis lissage sur ~1,5 s pour un cadre stable.
    Si OpenCV et le modele YuNet sont installes, les VISAGES detectes par IA guident le cadre en priorite ;
    sinon (ou sans visage) c'est le mouvement qui le guide."""

    MODEL = Path(__file__).resolve().parent.parent / "moteur-local" / "models" / "yunet" / "face_detection_yunet_2023mar.onnx"

    def __init__(self):
        self.times, self.xs = [], []
        self.faces_found = 0          # nombre d'images ou un visage a guide le cadre
        self.detector = None
        try:
            # Detection des visages par IA (OpenCV, Apache-2.0 ; modele YuNet, MIT) si installee.
            import cv2
            if self.MODEL.is_file():
                self.detector = cv2.FaceDetectorYN.create(str(self.MODEL), "", (320, 180), 0.6)
        except Exception:
            self.detector = None

    def _face_x(self, frame):
        """Centre horizontal (0..1) des visages, pondere par leur taille ; None si aucun visage."""
        if self.detector is None:
            return None
        image = frame.reformat(width=480, height=max(2, int(480 * frame.height / max(1, frame.width)) // 2 * 2),
                               format="bgr24").to_ndarray()
        self.detector.setInputSize((image.shape[1], image.shape[0]))
        _ok, faces = self.detector.detect(image)
        if faces is None or len(faces) == 0:
            return None
        weights = faces[:, 2] * faces[:, 3] * faces[:, 14]          # surface x confiance
        centers = (faces[:, 0] + faces[:, 2] / 2) / image.shape[1]
        return float((centers * weights).sum() / max(1e-6, weights.sum()))

    def analyse(self, video, progress=None, cancel=None, start=0.0, end=None, step=0.2):
        import av
        import numpy as np
        previous = None
        with av.open(str(video)) as container:
            stream = container.streams.video[0]
            stream.thread_type = "AUTO"
            duration = end or (container.duration / 1_000_000 if container.duration else 0) or 1.0
            if start:
                container.seek(int(start * 1_000_000), backward=True)
            last = -1.0
            for frame in container.decode(stream):
                if cancel is not None and cancel.is_set():
                    raise InterruptedError("Analyse annulée")
                t = float(frame.time or 0.0)
                if t < start - 0.05:
                    continue
                if end is not None and t > end:
                    break
                if t - last < step:
                    continue
                last = t
                small = frame.reformat(width=96, height=54, format="gray").to_ndarray().astype(np.float32)
                edges = np.abs(np.diff(small, axis=1))[:, :95]
                energy = edges.sum(axis=0) * 0.4
                if previous is not None:
                    energy = energy + np.abs(small - previous)[:, :95].sum(axis=0) * 1.6
                previous = small
                total = energy.sum()
                x = float((energy * np.arange(95)).sum() / total / 94) if total > 1e-3 else 0.5
                face = self._face_x(frame)
                if face is not None:            # un visage passe avant le simple mouvement
                    x = face
                    self.faces_found += 1
                self.times.append(t)
                self.xs.append(x)
                if progress and len(self.times) % 10 == 0:
                    progress(min(1.0, (t - start) / max(0.1, duration - start)))
        self._smooth()
        return self

    def _smooth(self, window=1.5):
        import numpy as np
        if not self.xs:
            return
        times, xs = np.array(self.times), np.array(self.xs)
        smoothed = []
        for t in times:
            mask = np.abs(times - t) <= window
            weights = 1.0 - np.abs(times[mask] - t) / (window + 1e-6)
            smoothed.append(float((xs[mask] * weights).sum() / weights.sum()))
        self.xs = smoothed

    def __call__(self, t):
        if not self.times:
            return 0.5
        import bisect
        i = bisect.bisect_left(self.times, t)
        if i <= 0:
            return self.xs[0]
        if i >= len(self.times):
            return self.xs[-1]
        t0, t1 = self.times[i - 1], self.times[i]
        f = (t - t0) / max(1e-6, t1 - t0)
        return self.xs[i - 1] + (self.xs[i] - self.xs[i - 1]) * f


# ------------------------------------------------------------------ adaptation des sous-titres au cadre

def text_layout(style, out_w, out_h, safe=None, auto=True, content_box=None):
    """Reglages des sous-titres adaptes au cadre de sortie. Renvoie (style adapte, marges).
    - auto : caracteres par ligne et taille recalcules pour la largeur reelle (le texte ne deborde jamais) ;
      sinon les reglages de l'utilisateur sont gardes tels quels (seule la taille suit la resolution, en %).
    - safe : zone de securite (haut, bas, gauche, droite) : le texte reste dans la zone visible.
    - content_box : en mode « ajuster », zone de l'image video (le texte reste sur l'image)."""
    import copy
    s = copy.deepcopy(style)
    margins = {"top": 0.05, "bottom": 0.06, "left": 0.04, "right": 0.04}
    if safe:
        margins = {"top": safe[0], "bottom": safe[1], "left": safe[2], "right": safe[3]}
    if content_box and s.get("position", "bas") != "milieu":
        # Texte sur l'image video (pas dans les bandes) quand l'image ne remplit pas le cadre.
        x, y, w, h = content_box
        if h < out_h * 0.9:
            margins["bottom"] = max(margins["bottom"], (out_h - (y + h)) / out_h + 0.03)
            margins["top"] = max(margins["top"], y / out_h + 0.03)
    if auto:
        vertical = out_h > out_w * 1.05
        unit = out_w if vertical else out_h
        font_px = max(12, s.get("size", 5.5) / 100 * unit * (1.12 if vertical else 1.0))
        usable = out_w * (1 - margins["left"] - margins["right"]) * 0.96
        fit_chars = max(10, int(usable / (font_px * 0.56)))
        if s.get("layout") != "mots":
            s["max_chars"] = min(int(s.get("max_chars", 42)), fit_chars)
        # tres petit cadre (144p, 240p) : texte un peu plus grand en proportion pour rester lisible
        if min(out_w, out_h) < 400:
            s["size"] = s.get("size", 5.5) * 1.15
    return s, margins
