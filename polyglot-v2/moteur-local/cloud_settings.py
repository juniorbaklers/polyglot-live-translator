# GUIDE -- reponses aux messages 'cloud.*' de la page extension/ia.html (lire, enregistrer, tester).
# server.py n'accepte ces messages que si l'origine est l'extension Polyglot.
"""Reglages de l'IA en ligne demandes par la page « IA en ligne » de l'extension Chrome.

Les cles ne sont jamais renvoyees a l'extension : seulement « cle enregistree ...abcd ».
"""
import asyncio
import json
import sys
from urllib.parse import urlparse

import cloud_ai

SECTIONS = ("translation", "speech")


def _presets(table):
    return {key: {"label": value["label"], "url": value["url"], "model": value["model"], "keys": value["keys"]}
            for key, value in table.items()}


def public_config():
    config = cloud_ai.load_config()
    result = {}
    for section in SECTIONS:
        part = dict(config[section])
        key = part.pop("key", "")
        part["hasKey"] = bool(key)
        part["keyHint"] = ("…" + key[-4:]) if key else ""
        result[section] = part
    return {"config": result, "providers": _presets(cloud_ai.PROVIDERS),
            "speechProviders": _presets(cloud_ai.SPEECH_PROVIDERS), "active": cloud_ai.describe(config)}


def _part(section, incoming):
    """Valide une section recue ; une cle vide conserve la cle deja enregistree."""
    if section not in SECTIONS or not isinstance(incoming, dict):
        raise ValueError("Réglage inconnu.")
    table = cloud_ai.PROVIDERS if section == "translation" else cloud_ai.SPEECH_PROVIDERS
    provider = str(incoming.get("provider") or "")
    if provider not in table:
        raise ValueError("Service inconnu.")
    url = str(incoming.get("url") or table[provider]["url"]).strip().rstrip("/")
    if provider != "custom":
        url = table[provider]["url"]
    parsed = urlparse(url)
    local = parsed.hostname in ("localhost", "127.0.0.1")
    if not parsed.hostname or (parsed.scheme != "https" and not local):
        raise ValueError("L'adresse du service doit commencer par https://")
    stored = cloud_ai.load_config()[section]
    key = str(incoming.get("key") or "").strip()
    if not key and stored.get("provider") == provider:
        key = stored.get("key", "")
    return {"enabled": bool(incoming.get("enabled")), "provider": provider, "url": url,
            "model": str(incoming.get("model") or "").strip()[:200], "key": key[:500]}


def _allow(url):
    guard = sys.modules.get("offline_guard")
    host = urlparse(url).hostname
    if guard is not None and host:
        guard.ALLOWED_HOSTS.add(host.lower())


def apply(engine):
    """Applique les reglages sans redemarrer : nouvelle traduction au prochain Demarrer."""
    guard = sys.modules.get("offline_guard")
    if guard is not None:
        guard.refresh_allowed()
    if engine is not None:
        engine.cloud_speech = None
        engine.cloud_speech_failed = False


async def handle(message, engine=None):
    kind = message.get("type")
    try:
        if kind == "cloud.get":
            return public_config()
        if kind == "cloud.save":
            incoming = message.get("config") or {}
            config = json.loads(json.dumps(cloud_ai.load_config()))
            for section in SECTIONS:
                part = _part(section, incoming.get(section) or {})
                if part["enabled"] and not (part["key"] and part["model"]):
                    name = "la traduction" if section == "translation" else "la reconnaissance vocale"
                    raise ValueError(f"Pour activer {name} en ligne, il faut une clé API et un modèle.")
                config[section] = part
            cloud_ai.save_config(config)
            apply(engine)
            return {**public_config(), "message": "Réglages enregistrés. Ils s'appliquent au prochain « Démarrer la traduction »."}
        section = message.get("section")
        part = _part(section, message.get("part") or {})
        if not part["key"]:
            raise ValueError("Collez d'abord la clé API.")
        _allow(part["url"])
        if kind == "cloud.models":
            names = await asyncio.to_thread(cloud_ai.list_models, part, "openai" if section == "speech" else None)
            if section == "speech":
                names = [n for n in names if "whisper" in n.lower() or "transcribe" in n.lower()] or names
                pick = cloud_ai.pick_speech_model(names)
            else:
                pick = cloud_ai.pick_text_model(names)
            return {"models": names, "pick": pick}
        if kind == "cloud.test":
            if not part["model"]:
                raise ValueError("Choisissez un modèle : cliquez « Lister les modèles ».")
            if section == "speech":
                seconds = await asyncio.to_thread(cloud_ai.test_speech, part)
                return {"message": f"Reconnaissance en ligne opérationnelle (réponse en {seconds:.1f} s)."}
            value, seconds = await asyncio.to_thread(cloud_ai.test_translation, part)
            return {"message": f"Fonctionne ({seconds:.1f} s) : « {value} »"}
        raise ValueError("Demande inconnue.")
    except Exception as error:
        return {"error": str(error) or error.__class__.__name__}
