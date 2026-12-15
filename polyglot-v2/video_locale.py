"""Polyglot - lire une video de l'ordinateur dans Chrome via http://127.0.0.1
pour que l'extension Polyglot puisse la traduire (elle refuse les adresses file://).
Le serveur n'ecoute que sur cet ordinateur (127.0.0.1)."""
import http.server
import os
import re
import subprocess
import sys
import urllib.parse
import webbrowser

FIRST_PORT = 8765
VIDEO_EXT = ('.mp4', '.webm', '.m4v', '.mov', '.ogg', '.ogv', '.mp3', '.wav', '.m4a', '.mkv')


class Handler(http.server.SimpleHTTPRequestHandler):
    """Serveur de fichiers avec prise en charge du deplacement dans la video (Range)."""

    def end_headers(self):
        self.send_header('Accept-Ranges', 'bytes')
        super().end_headers()

    def send_head(self):
        path = self.translate_path(self.path)
        rng = self.headers.get('Range')
        if not rng or not os.path.isfile(path):
            return super().send_head()
        m = re.match(r'bytes=(\d*)-(\d*)$', rng.strip())
        if not m:
            return super().send_head()
        size = os.path.getsize(path)
        if m.group(1):
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
        else:
            start = max(0, size - int(m.group(2) or 0))
            end = size - 1
        end = min(end, size - 1)
        if start > end:
            self.send_error(416)
            return None
        f = open(path, 'rb')
        f.seek(start)
        self.send_response(206)
        self.send_header('Content-Type', self.guess_type(path))
        self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.send_header('Content-Length', str(end - start + 1))
        self.end_headers()
        self._remaining = end - start + 1
        return f

    def copyfile(self, source, outputfile):
        remaining = getattr(self, '_remaining', None)
        try:
            if remaining is None:
                return super().copyfile(source, outputfile)
            while remaining > 0:
                chunk = source.read(min(256 * 1024, remaining))
                if not chunk:
                    break
                outputfile.write(chunk)
                remaining -= len(chunk)
        except (ConnectionError, BrokenPipeError):
            pass  # Chrome coupe souvent la connexion quand on avance dans la video

    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass


def open_in_chrome(url):
    for base in (os.environ.get('ProgramFiles'), os.environ.get('ProgramFiles(x86)'), os.environ.get('LOCALAPPDATA')):
        if base:
            chrome = os.path.join(base, 'Google', 'Chrome', 'Application', 'chrome.exe')
            if os.path.isfile(chrome):
                subprocess.Popen([chrome, url])
                return
    webbrowser.open(url)


def main():
    target = sys.argv[1].strip('"') if len(sys.argv) > 1 else ''
    filename = ''
    if target and os.path.isfile(target):
        folder, filename = os.path.split(os.path.abspath(target))
    elif target and os.path.isdir(target):
        folder = os.path.abspath(target)
    else:
        folder = os.path.join(os.path.expanduser('~'), 'Videos')
        if not os.path.isdir(folder):
            folder = os.path.expanduser('~')
    os.chdir(folder)

    server = None
    for port in range(FIRST_PORT, FIRST_PORT + 20):
        try:
            server = Server(('127.0.0.1', port), Handler)
            break
        except OSError:
            continue
    if server is None:
        print('Impossible de trouver un port libre.')
        return

    url = f'http://127.0.0.1:{port}/' + (urllib.parse.quote(filename) if filename else '')
    print('POLYGLOT - VIDEO LOCALE')
    print('Dossier partage (uniquement sur cet ordinateur) :', folder)
    print('Adresse :', url)
    if filename and not filename.lower().endswith(VIDEO_EXT):
        print('Attention : ce type de fichier risque de ne pas etre lu par Chrome. Preferez MP4 ou WEBM.')
    print()
    print('1. La video s\'ouvre dans Chrome.')
    print('2. Lancez la lecture, puis cliquez sur Polyglot > Demarrer la traduction.')
    print('Gardez cette fenetre ouverte pendant la video. Fermez-la a la fin.')
    open_in_chrome(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
