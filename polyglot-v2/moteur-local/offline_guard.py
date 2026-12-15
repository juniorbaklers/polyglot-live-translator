# GUIDE -- garde reseau : bloque toute connexion sauf 127.0.0.1 et les services IA actives
# (cloud_ai.allowed_hosts()). C'est ce qui garantit le mode 100 % hors ligne par defaut.
"""Bloque les connexions sortantes autres que localhost dans le moteur en marche."""
import ipaddress
import socket


ALLOWED_HOSTS = set()   # services d'IA en ligne choisis par l'utilisateur (ia_en_ligne.json)
ALLOWED_ADDRESSES = set()


def refresh_allowed():
    """Autorise uniquement les adresses des services en ligne activés par l'utilisateur."""
    ALLOWED_HOSTS.clear()
    try:
        import cloud_ai
        ALLOWED_HOSTS.update(cloud_ai.allowed_hosts())
    except Exception:
        pass


def is_local(host):
    """Vérifie qu’un hôte correspond à localhost ou à une adresse IP de boucle locale."""
    if host == "localhost": return True
    if isinstance(host, str) and (host.lower() in ALLOWED_HOSTS or host in ALLOWED_ADDRESSES): return True
    try: return ipaddress.ip_address(host).is_loopback
    except ValueError: return False


def enable():
    """Installe les garde-fous réseau Python pour refuser les connexions sortantes hors de l’ordinateur."""
    refresh_allowed()
    if getattr(socket.socket.connect, "polyglot_guard", False):
        return
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    original_getaddrinfo = socket.getaddrinfo

    def check(address):
        if isinstance(address, tuple) and not is_local(address[0]):
            raise OSError("Connexion Internet bloquée : ce moteur fonctionne uniquement en local. Relancez INSTALLER.cmd si un modèle manque.")

    def connect(self, address):
        check(address); return original_connect(self, address)

    def connect_ex(self, address):
        check(address); return original_connect_ex(self, address)

    def getaddrinfo(host, *args, **kwargs):
        if host is not None and not is_local(host):
            raise OSError("Accès réseau distant bloqué en mode local gratuit")
        result = original_getaddrinfo(host, *args, **kwargs)
        if isinstance(host, str) and host.lower() in ALLOWED_HOSTS:
            ALLOWED_ADDRESSES.update(item[4][0] for item in result)
        return result

    connect.polyglot_guard = True
    socket.socket.connect = connect
    socket.socket.connect_ex = connect_ex
    socket.getaddrinfo = getaddrinfo
