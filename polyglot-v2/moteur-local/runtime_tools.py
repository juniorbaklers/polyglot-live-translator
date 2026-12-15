"""Commandes de maintenance utilisateur, sans dépendance Python supplémentaire.

    python runtime_tools.py status|diagnose|start|restart|run

Ne télécharge aucun modèle, ne supprime aucun environnement et ne termine
jamais un processus Python situé dans un autre dossier Polyglot.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
EXPECTED_ENGINE = 'polyglot-local-free-v12'


def select_runtime(root=ROOT):
    """Retourne (python, profil léger), en respectant une installation déplacée.

    Une configuration ne peut pointer que vers les deux environnements du
    dossier sélectionné. Un chemin ancien n'est jamais exécuté ailleurs.
    """
    root = Path(root).resolve()
    choices = [root / '.venv-leger/Scripts/python.exe', root / '.venv/Scripts/python.exe']
    try:
        config = json.loads((root.parent / 'installation.json').read_text(encoding='utf-8'))
        saved = Path(config.get('python', '')).resolve()
        if saved in choices:
            choices.remove(saved); choices.insert(0, saved)
    except (OSError, ValueError, TypeError):
        pass
    for python in choices:
        if python.is_file():
            return python, python.parent.parent.name == '.venv-leger'
    raise RuntimeError('Environnement Python absent. Ouvrez INSTALLER_POLYGLOT.vbs et choisissez ce dossier pour installer ou réparer.')


def _receive(sock, length):
    """Lit exactement length octets ou signale une connexion fermée."""
    value = b''
    while len(value) < length:
        part = sock.recv(length - len(value))
        if not part:
            raise OSError('Connexion locale fermée')
        value += part
    return value


def probe_engine(host='127.0.0.1', port=47833, timeout=2):
    """Sonde WebSocket bornée, sans prendre la session de traduction.

    Le client est écrit en bibliothèque standard pour rester utilisable
    quand l'environnement IA est cassé. Seuls les petits cadres texte du
    diagnostic sont acceptés ; il ne s'agit pas d'un client audio général.
    """
    try:
        with socket.create_connection((host, port), timeout=timeout) as connection:
            connection.settimeout(timeout)
            key = base64.b64encode(secrets.token_bytes(16)).decode()
            request = (f'GET / HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\n'
                       f'Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n'
                       f'Origin: chrome-extension://{"a" * 32}\r\n\r\n')
            connection.sendall(request.encode('ascii'))
            headers = b''
            while not headers.endswith(b'\r\n\r\n'):
                if len(headers) >= 8192:
                    raise ValueError('Réponse HTTP trop longue')
                headers += _receive(connection, 1)
            accept = base64.b64encode(hashlib.sha1((key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
            parsed = dict(line.split(':', 1) for line in headers.decode('ascii').split('\r\n')[1:] if ':' in line)
            parsed = {name.lower(): value.strip() for name, value in parsed.items()}
            if headers.split(b'\r\n')[0] != b'HTTP/1.1 101 Switching Protocols' or parsed.get('sec-websocket-accept') != accept:
                raise ValueError('Le port local répond sans protocole Polyglot compatible')
            payload = b'{"type":"health.request"}'
            mask = secrets.token_bytes(4)
            connection.sendall(bytes([0x81, 0x80 | len(payload)]) + mask + bytes(value ^ mask[index % 4] for index, value in enumerate(payload)))
            first, second = _receive(connection, 2)
            size = second & 0x7f
            if size == 126: size = struct.unpack('!H', _receive(connection, 2))[0]
            elif size == 127: size = struct.unpack('!Q', _receive(connection, 8))[0]
            if first != 0x81 or second & 0x80 or size > 65536:
                raise ValueError('Réponse de diagnostic invalide')
            value = json.loads(_receive(connection, size))
            if not isinstance(value, dict): raise ValueError('Diagnostic invalide')
            # Fermer correctement la sonde pour ne pas polluer le journal
            # serveur avec une erreur de connexion à chaque vérification.
            mask = secrets.token_bytes(4); closing = struct.pack('!H', 1000)
            connection.sendall(bytes([0x88, 0x82]) + mask + bytes(item ^ mask[index % 4] for index, item in enumerate(closing)))
            if value.get('type') == 'error':
                return {'ok': False, 'state': 'upgrade', 'message': 'Un ancien moteur répond. Mettez à jour moteur et extension ensemble, puis redémarrez le moteur.'}
            if value.get('type') != 'health.result' or value.get('engine') != EXPECTED_ENGINE:
                raise ValueError('Un autre service ou une version incompatible occupe le port 47833')
            return {'ok': True, 'state': 'ready', **value}
    except ConnectionRefusedError:
        return {'ok': False, 'state': 'offline', 'message': 'Moteur arrêté ou démarrage échoué. Utilisez DEMARRER_POLYGLOT.vbs puis DIAGNOSTIC_POLYGLOT.vbs.'}
    except (OSError, ValueError, TypeError) as error:
        return {'ok': False, 'state': 'unavailable', 'message': str(error)}


def write_diagnostic(root=ROOT):
    """Écrit un rapport local sans audio, transcription, jeton ni journal brut."""
    root = Path(root).resolve()
    report = {'version': '1.25.0', 'connection': probe_engine(), 'environment': {}, 'models': {}}
    try:
        python, light = select_runtime(root)
        report['environment'] = {'folder': python.parent.parent.name, 'light': light}
        command = "import importlib.util,json,sys;print(json.dumps({'python':sys.version.split()[0],'bits':64 if sys.maxsize>2**32 else 32,'modules':{name:importlib.util.find_spec(name) is not None for name in ['faster_whisper','ctranslate2','argostranslate','websockets','psutil','numpy']}}))"
        result = subprocess.run([str(python), '-c', command], capture_output=True, text=True, timeout=15,
                                creationflags=0x08000000 if sys.platform == 'win32' else 0)
        if result.returncode == 0:
            report['environment'].update(json.loads(result.stdout))
        else:
            report['environment']['error'] = 'Python installé ne démarre pas correctement. Réparez cette installation.'
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as error:
        report['environment']['error'] = str(error)
    snapshots = root / 'models'
    for name in ('tiny', 'base', 'small'):
        report['models'][name] = any((folder / 'model.bin').is_file() and (folder / 'config.json').is_file()
                                    and (folder / 'tokenizer.json').is_file()
                                    for folder in (snapshots / f'models--Systran--faster-whisper-{name}/snapshots').glob('*'))
    destination = root / 'diagnostic-polyglot.json'
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return destination, report


def stop_engine(root=ROOT):
    """Arrête seulement les lanceurs du dossier choisi, via l'outil installé."""
    root = Path(root).resolve()
    installer = root.parent / 'installation'
    if not (installer / 'windows_installer.py').is_file():
        raise RuntimeError('Outil d’arrêt absent. Réinstallez la mise à jour complète dans ce dossier.')
    sys.path.insert(0, str(installer))
    from windows_installer import stop_installed_engine
    return stop_installed_engine(root.parent)


def start_engine(root=ROOT, precision=False, visible=False):
    """Lance le bon Python ; le modèle audio sera chargé à la demande."""
    root = Path(root).resolve()
    python, light = select_runtime(root)
    env = os.environ.copy(); env['PYTHONUTF8'] = '1'
    env['POLYGLOT_TRANSLATION_BACKEND'] = 'light'
    args = [str(root / 'server.py')] if visible else [str(root / 'launcher.py')]
    if visible:
        env['POLYGLOT_MODE'] = 'precision' if precision else 'auto'
        return subprocess.call([str(python), *args], cwd=root, env=env)
    if precision: args.append('--precision')
    if light: args.append('--light')
    pythonw = python.with_name('pythonw.exe')
    process = subprocess.Popen([str(pythonw if pythonw.is_file() else python), *args], cwd=root, env=env,
                               creationflags=0x08000000 if sys.platform == 'win32' else 0)
    for _ in range(20):
        status = probe_engine(timeout=.5)
        if status.get('ok'): return status
        if process.poll() is not None: break
        time.sleep(.5)
    raise RuntimeError('Le moteur n’a pas confirmé son démarrage. Ouvrez DIAGNOSTIC_POLYGLOT.vbs. Le détail technique se trouve dans moteur-local/moteur-auto.log.')


def main():
    """Interface des raccourcis VBS et des lanceurs CMD de secours."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('status', 'diagnose', 'start', 'restart', 'run'))
    parser.add_argument('--precision', action='store_true')
    args = parser.parse_args()
    if args.action == 'status':
        print(json.dumps(probe_engine(), ensure_ascii=False)); return
    if args.action == 'diagnose':
        path, report = write_diagnostic()
        if sys.platform == 'win32':
            import ctypes
            connection = report['connection']
            text = 'Moteur connecté.' if connection.get('ok') else connection.get('message', 'Moteur non disponible.')
            ctypes.windll.user32.MessageBoxW(0, text + '\n\nRapport : ' + str(path), 'Diagnostic Polyglot', 64)
            os.startfile(str(path))
        else: print(path)
        return
    if args.action == 'run':
        raise SystemExit(start_engine(precision=args.precision, visible=True))
    status = probe_engine()
    if args.action == 'start' and status.get('ok'): return
    if args.action == 'restart': stop_engine()
    start_engine(precision=args.precision)


if __name__ == '__main__':
    try: main()
    except Exception as error:
        if sys.platform == 'win32':
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, str(error), 'Polyglot — démarrage impossible', 16)
        else: print(str(error), file=sys.stderr)
        raise SystemExit(1)
