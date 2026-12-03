"""Lanceur Windows sans console, avec journal rotatif et verrou d'instance."""
import asyncio
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class LogStream:
    encoding = "utf-8"
    def isatty(self): return False
    def __init__(self, logger): self.logger = logger
    def write(self, text):
        size = len(text)
        text = text.strip()
        for line in text.splitlines():
            if line and not line.startswith('Code d’association :'):
                self.logger.info(line)
        return size
    def flush(self): pass


def show_startup_error(detail):
    """Présente un échec du lancement caché sur Windows, sans bloquer les tests."""
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, detail + '\n\nOuvrez DIAGNOSTIC_POLYGLOT.vbs. Consultez moteur-auto.log pour le détail.',
                                       'Polyglot — démarrage impossible', 16)


def run():
    """Configure le journal rotatif du lancement en arrière-plan et exécute le serveur local."""
    os.chdir(ROOT)
    os.environ['POLYGLOT_MODE'] = 'precision' if '--precision' in sys.argv else 'auto'
    if '--light' in sys.argv:
        os.environ['POLYGLOT_TRANSLATION_BACKEND'] = 'light'
    logger = logging.getLogger('polyglot-launcher'); logger.setLevel(logging.INFO); logger.propagate = False
    handler = RotatingFileHandler(ROOT / 'moteur-auto.log', maxBytes=1_000_000, backupCount=1, encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(message)s')); logger.addHandler(handler)
    previous_stdout, previous_stderr = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = LogStream(logger)
    try:
        from server import main
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    except RuntimeError as error:
        logger.error(str(error))
        if 'déjà lancé' not in str(error): show_startup_error(str(error))
    except Exception:
        logger.exception('Démarrage automatique impossible')
        show_startup_error('Le moteur local n’a pas pu démarrer. Une bibliothèque ou un modèle peut manquer.')
    finally:
        sys.stdout, sys.stderr = previous_stdout, previous_stderr
        logger.removeHandler(handler)
        handler.close()


if __name__ == '__main__': run()
