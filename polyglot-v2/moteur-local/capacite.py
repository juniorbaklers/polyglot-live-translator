# GUIDE -- capacite de l'ordinateur : GUELAGLOU s'adapte tout seul aux petits ordinateurs.
#  - mesurer()  : memoire vive (totale / libre), coeurs, carte NVIDIA utilisable (CUDA) ; resultat garde en memoire.
#  - niveau     : « puissant » (carte NVIDIA + 12 Go), « modeste » (moins de 6 Go ou moins de 4 coeurs), sinon « moyen ».
# Ce que GUELAGLOU en fait :
#  - modeste  : reconnaissance « Rapide » proposee au premier lancement, export « Standard » conseille,
#               Meta MMS compresse en int8 (environ 1,3 Go de memoire au lieu de 4 Go) ;
#  - sans carte NVIDIA : tout marche sur le processeur (plus lentement) ; l'export choisit l'encodeur du processeur.
# Mesure legere : n'importe pas torch (lent a charger).
"""Mesure de la capacite de l'ordinateur pour adapter les reglages de GUELAGLOU."""
import os

GIB = 1024 ** 3
_CACHE = None


def cuda():
    """Vrai si une carte NVIDIA est utilisable (pilote CUDA present)."""
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False


def mesurer(refresh=False):
    global _CACHE
    if _CACHE is not None and not refresh:
        return _CACHE
    total = libre = None
    try:
        import psutil
        memory = psutil.virtual_memory()
        total, libre = memory.total, memory.available
        coeurs = psutil.cpu_count(logical=False) or os.cpu_count() or 1
    except Exception:
        coeurs = os.cpu_count() or 1
    gpu = cuda()
    if gpu and (total or 0) >= 12 * GIB:
        niveau = "puissant"
    elif (total is not None and total < 6 * GIB) or coeurs < 4:
        niveau = "modeste"
    else:
        niveau = "moyen"
    _CACHE = {"niveau": niveau, "ram_totale": total, "ram_libre": libre, "coeurs": coeurs, "nvidia": gpu}
    return _CACHE


def ram_libre():
    try:
        import psutil
        return psutil.virtual_memory().available
    except Exception:
        return None


def description():
    c = mesurer()
    ram = f"{c['ram_totale'] / GIB:.0f} Go de mémoire" if c["ram_totale"] else "mémoire inconnue"
    carte = "carte NVIDIA" if c["nvidia"] else "sans carte NVIDIA"
    return f"Ordinateur {c['niveau']} : {ram}, {c['coeurs']} cœurs, {carte}."
