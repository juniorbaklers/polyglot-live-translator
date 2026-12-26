# GUIDE -- installe Chatterbox Multilingual (Phase 4 bis, 26/12/2026), voix d'origine plus naturelle, en option.
#  Accord de l'utilisateur le 26/12/2026 : Chatterbox (MIT) dans un environnement separe, SANS pykakasi (GPL-3+,
#  prononciation du japonais seulement) ni gradio (interface de demonstration inutile ici).
#  Etapes :
#   1. Environnement Python a part : moteur-local\.venv-chatterbox (le moteur et ses paquets ne sont pas touches).
#   2. torch 2.6.0 + torchaudio 2.6.0 (BSD) : version carte NVIDIA (CUDA 12.4) si une carte est vue, sinon processeur.
#   3. chatterbox-tts 0.1.7 sans ses dependances, puis ses dependances une par une (sans pykakasi ni gradio).
#   4. Controle des licences de TOUS les paquets de l'environnement : arret si l'un est GPL (hors LGPL), AGPL ou non
#      commercial. Liste ecrite dans moteur-local\installation-chatterbox-licences.txt.
#   5. Si Chatterbox reclame pykakasi au demarrage : petit module de remplacement qui refuse le japonais
#      (le japonais garde sa voix Piper dans GUELAGLOU).
#   6. Telechargement du modele (moteur-local\models\chatterbox) et essai : une phrase en francais.
# Usage : INSTALLER_CHATTERBOX.cmd (Internet une seule fois, environ 5 a 6 Go en tout).
"""Installation de Chatterbox Multilingual dans un environnement Python separe."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
VENV = ENGINE / ".venv-chatterbox"
VPY = VENV / "Scripts" / "python.exe"
MODELS = ENGINE / "models" / "chatterbox"
LICENCES = ENGINE / "installation-chatterbox-licences.txt"
DEPENDANCES = ["numpy>=1.24,<2", "librosa==0.11.0", "s3tokenizer", "transformers==5.2.0", "diffusers==0.29.0",
               "resemble-perth", "conformer==0.3.2", "safetensors==0.5.3", "spacy-pkuseg", "pyloudnorm", "omegaconf",
               "huggingface_hub", "soundfile"]


def interdit(text):
    """Licence non autorisee ? GPL ou AGPL (la LGPL est acceptee, comme pour FFmpeg) ou usage non commercial."""
    s = text.upper()
    for allowed in ("LGPL", "LESSER GENERAL PUBLIC", "LIBRARY GENERAL PUBLIC"):
        s = s.replace(allowed, "")
    return any(word in s for word in ("GPL", "GENERAL PUBLIC LICENSE", "AFFERO", "NON-COMMERCIAL", "NONCOMMERCIAL",
                                      "CC-BY-NC", "CC BY-NC"))

LICENCE_SCRIPT = r'''
import importlib.metadata as m, json
out = []
for d in m.distributions():
    meta = d.metadata
    lic = meta.get("License-Expression") or ""
    if not lic:
        lic = (meta.get("License") or "").strip().splitlines()[0][:120] if meta.get("License") else ""
    classes = [c.split("::")[-1].strip() for c in (meta.get_all("Classifier") or []) if c.startswith("License ::")]
    out.append([meta.get("Name"), d.version, lic, classes])
print(json.dumps(out))
'''

STUB_PYKAKASI = '''# Remplacement de pykakasi installe par GUELAGLOU (installer_chatterbox.py, 26/12/2026).
# Le vrai pykakasi est sous licence GPL-3+ : il n'est pas installe. Chatterbox ne s'en sert que pour le japonais,
# qui garde sa voix Piper dans GUELAGLOU. Toute tentative d'utiliser le japonais leve une erreur claire.
class kakasi:
    def __init__(self, *args, **kwargs):
        raise RuntimeError("Japonais non pris en charge par Chatterbox dans GUELAGLOU (pykakasi = GPL, non installe).")
'''


def run(*args, check=True):
    print(">", " ".join(str(a) for a in args), flush=True)
    result = subprocess.run([str(a) for a in args])
    if check and result.returncode != 0:
        raise SystemExit(f"Échec de : {' '.join(str(a) for a in args)}")
    return result.returncode


def has_nvidia():
    return shutil.which("nvidia-smi") is not None and subprocess.run(["nvidia-smi"], capture_output=True).returncode == 0


def check_licences():
    data = json.loads(subprocess.run([str(VPY), "-c", LICENCE_SCRIPT], capture_output=True, text=True,
                                     encoding="utf-8", check=True).stdout)
    lines, bad = [], []
    for name, version, lic, classes in sorted(data, key=lambda r: (r[0] or "").lower()):
        text = " ; ".join(x for x in [lic] + classes if x) or "(non indiquée)"
        lines.append(f"{name} {version} : {text}")
        if interdit(text):
            bad.append(f"{name} ({text})")
    LICENCES.write_text("Licences des paquets de .venv-chatterbox\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    if bad:
        raise SystemExit("Paquets à licence non autorisée trouvés : " + ", ".join(bad) +
                         ". Installation arrêtée (voir installation-chatterbox-licences.txt).")
    print(f"Licences vérifiées : {len(lines)} paquets, aucun GPL / AGPL / non commercial.", flush=True)


def main():
    base = getattr(sys, "_base_executable", sys.executable)
    if not VPY.is_file():
        print("Création de l'environnement séparé .venv-chatterbox…", flush=True)
        run(base, "-m", "venv", VENV)
    run(VPY, "-m", "pip", "install", "--disable-pip-version-check", "--upgrade", "pip")
    nvidia = has_nvidia()
    index = "https://download.pytorch.org/whl/cu124" if nvidia else "https://download.pytorch.org/whl/cpu"
    print("Carte NVIDIA : " + ("oui, torch pour CUDA 12.4" if nvidia else "non, torch pour processeur"), flush=True)
    run(VPY, "-m", "pip", "install", "--disable-pip-version-check", "torch==2.6.0", "torchaudio==2.6.0",
        "--index-url", index)
    run(VPY, "-m", "pip", "install", "--disable-pip-version-check", "--no-deps", "chatterbox-tts==0.1.7")
    run(VPY, "-m", "pip", "install", "--disable-pip-version-check", *DEPENDANCES)
    check_licences()
    # pykakasi : remplace par un module qui refuse le japonais, seulement si Chatterbox le reclame
    probe = subprocess.run([str(VPY), "-c", "import chatterbox.mtl_tts"], capture_output=True, text=True)
    if "pykakasi" in (probe.stderr or ""):
        site = Path(subprocess.run([str(VPY), "-c", "import sysconfig;print(sysconfig.get_paths()['purelib'])"],
                                   capture_output=True, text=True, check=True).stdout.strip())
        (site / "pykakasi").mkdir(exist_ok=True)
        (site / "pykakasi" / "__init__.py").write_text(STUB_PYKAKASI, encoding="utf-8")
        print("pykakasi (GPL) remplacé par un module qui refuse le japonais.", flush=True)
        probe = subprocess.run([str(VPY), "-c", "import chatterbox.mtl_tts"], capture_output=True, text=True)
    if probe.returncode != 0:
        raise SystemExit("Chatterbox ne démarre pas :\n" + (probe.stderr or "")[-2000:])
    # modele + essai (le programme separe telecharge le modele au premier lancement)
    MODELS.mkdir(parents=True, exist_ok=True)
    test_dir = MODELS / "_essai"
    test_dir.mkdir(exist_ok=True)
    job = {"phrases": [{"texte": "Bonjour, ceci est un essai de GUELAGLOU.", "langue": "fr",
                        "sortie": str(test_dir / "essai.wav")}]}
    (test_dir / "travail.json").write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
    print("Téléchargement du modèle Chatterbox Multilingual et essai (plusieurs minutes la première fois)…", flush=True)
    run(VPY, ENGINE / "chatterbox_travail.py", test_dir / "travail.json")
    if not (test_dir / "essai.wav").is_file():
        raise SystemExit("Essai raté : aucun son produit.")
    cuda = subprocess.run([str(VPY), "-c", "import torch;print(torch.cuda.is_available())"], capture_output=True,
                          text=True).stdout.strip() == "True"
    (MODELS / "polyglot-model.json").write_text(json.dumps(
        {"format": 1, "model": "ResembleAI/chatterbox (Multilingual)", "package": "chatterbox-tts 0.1.7",
         "license": "MIT", "cuda": cuda, "sans": ["pykakasi (GPL-3+)", "gradio"]}, indent=2), encoding="utf-8")
    print(f"Chatterbox prêt ({'carte NVIDIA' if cuda else 'processeur : trop lent, GUELAGLOU gardera OpenVoice'}).")
    print("L'essai est dans moteur-local\\models\\chatterbox\\_essai\\essai.wav.")
    return "Chatterbox " + ("CUDA" if cuda else "processeur")


if __name__ == "__main__":
    import traceback
    LOG = ENGINE / "installation-chatterbox.log"
    try:
        LOG.write_text(f"OK ({main()})\n", encoding="utf-8")
    except BaseException:
        LOG.write_text("ERREUR\n" + traceback.format_exc(), encoding="utf-8")
        raise
