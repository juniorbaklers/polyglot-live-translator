"""Verrou local partagé par les deux lanceurs."""
import os
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent


@contextmanager
def single_instance(root=ROOT):
    """Empêche deux moteurs du même dossier de démarrer simultanément grâce à un verrou système libéré à la fermeture."""
    file = open(Path(root) / '.moteur-lock', 'a+b')
    try:
        if os.fstat(file.fileno()).st_size == 0:
            file.write(b'0'); file.flush()
        file.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError('Le moteur est déjà lancé dans ce dossier. Utilisez directement l’extension.') from error
        try:
            yield
        finally:
            file.seek(0)
            if os.name == 'nt':
                msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(file.fileno(), fcntl.LOCK_UN)
    finally:
        file.close()
