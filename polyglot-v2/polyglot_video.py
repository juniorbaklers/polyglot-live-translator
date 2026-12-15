"""Ancien point d'entree : ouvre la nouvelle version de Polyglot Video (dossier video-locale)."""
import runpy
import sys
from pathlib import Path

target = Path(__file__).resolve().parent / "video-locale" / "polyglot_video.py"
sys.argv[0] = str(target)
runpy.run_path(str(target), run_name="__main__")
