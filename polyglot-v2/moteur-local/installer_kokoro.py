# GUIDE -- installe les voix Kokoro-82M (doublage, 8 langues : en fr es it pt hi ja zh).
#  - Paquet Python kokoro-onnx (MIT) + onnxruntime (MIT) + espeak-ng (GPL-3.0, lecture des mots).
#  - Modele kokoro-v1.0.onnx (Apache-2.0, ~310 Mo) et voices-v1.0.bin dans models/kokoro.
# Usage : INSTALLER_KOKORO.cmd (Internet une seule fois).
"""Installation de Kokoro-82M pour le doublage."""
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "models" / "kokoro"
BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = ["kokoro-v1.0.onnx", "voices-v1.0.bin"]


def main():
    subprocess.run([sys.executable, "-m", "pip", "install", "kokoro-onnx"], check=True)
    ROOT.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        target = ROOT / name
        if target.is_file() and target.stat().st_size > 1_000_000:
            print(name, "deja present")
            continue
        partial = target.with_suffix(target.suffix + ".part")
        print("Telechargement", name, flush=True)
        urllib.request.urlretrieve(BASE + name, partial)
        partial.replace(target)
    print("Kokoro installe dans", ROOT)


if __name__ == "__main__":
    main()
