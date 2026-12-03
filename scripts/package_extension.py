"""Archive reproductible du moteur et de l'extension compilée, sans modèles ni secrets."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE_FILES = ["runtime_tools.py", "translation_checks.py", "validate_translation.py", "validation_cases.json", "african_translation.py", "install_african_models.py", "INSTALLER_LANGUES_AFRICAINES.cmd", "terminology.py", "ai_experts.py", "neural_voice.py", "install_voice.py", "INSTALLER_VOIX.cmd", "local_translate.py", "verification_legere.py", "requirements-leger.txt", "INSTALLER_LEGER.cmd", "DEMARRER_LEGER.cmd", "DIAGNOSTIC_ESPACE.cmd", "diagnostic_espace.py", "languages.py", "contextual_translation.py", "resources.py", "startup.py", "launcher.py", "auto_start.py", "ACTIVER_DEMARRAGE_AUTO.cmd", "ACTIVER_DEMARRAGE_AUTO_PRECISION.cmd", "DESACTIVER_DEMARRAGE_AUTO.cmd", "engine.py", "server.py", "caption_buffer.py", "preferences.py", "offline_guard.py", "benchmark.py", "requirements.txt", "install_models.py", "install_precision.py", "INSTALLER.cmd", "INSTALLER_PRECISION.cmd", "DEMARRER.cmd", "DEMARRER_PRECISION.cmd", "VOCABULAIRE.txt"]


def package(output, extension_only=False):
    """Assemble uniquement les fichiers livrables et vérifie version/protocole."""
    # Lancer le générateur dans son propre processus pour ne pas partager les arguments CLI.
    import subprocess, sys
    subprocess.run([sys.executable, str(ROOT / "scripts/build_documentation.py")], check=True)
    dist = ROOT / "apps/extension/dist"
    manifest = json.loads((dist / "manifest.json").read_text())
    if manifest['version'] != json.loads((ROOT / "apps/extension/public/manifest.json").read_text())['version']:
        raise ValueError("Recompilez l’extension avant de créer l’archive")
    for filename in ("background.js", "offscreen.js", "content.js", "page.js", "popup.js", "popup.html", "offscreen.html"):
        if not (dist / filename).is_file():
            raise ValueError(f"Fichier compilé manquant : {filename}")
    protocol = "polyglot-local-free-v12"
    if protocol not in (dist / "offscreen.js").read_text() or protocol not in (ROOT / "apps/local-engine/server.py").read_text():
        raise ValueError("Versions moteur/extension incompatibles")
    entries = [(f"extension/{path.relative_to(dist).as_posix()}", path) for path in dist.rglob('*') if path.is_file()]
    if extension_only:
        entries += [("INSTALLATION.txt", ROOT / "docs/MISE_A_JOUR_1_25.txt"), ("LICENSE", ROOT / "LICENSE")]
    else:
        entries += [(f"moteur-local/{name}", ROOT / "apps/local-engine" / name) for name in ENGINE_FILES]
        entries += [("INSTALLATION.txt", ROOT / "docs/MISE_A_JOUR_1_25.txt"), ("INSTALLATION_COMPLETE.txt", ROOT / "docs/INSTALLATION_EXTENSION.txt"), ("DEVOPS.md", ROOT / "docs/DEVOPS.md"), ("LICENSE", ROOT / "LICENSE")]
    if not extension_only:
        entries += [("INSTALLER_POLYGLOT.vbs", ROOT / "scripts/INSTALLER_POLYGLOT.vbs"),
                    ("installation/windows_installer.py", ROOT / "scripts/windows_installer.py"),
                    *[(name, ROOT / "scripts" / name) for name in ("DEMARRER_POLYGLOT.vbs", "REDEMARRER_POLYGLOT.vbs", "DIAGNOSTIC_POLYGLOT.vbs")],
                    *[(f"documentation/{path.name}", path) for path in (ROOT / "artifacts/documentation").glob('*') if path.is_file()]]
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, path in sorted(entries):
            entry = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0)); entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, path.read_bytes())
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(output.suffix + '.sha256').write_text(f"{digest}  {output.name}\n", encoding='utf-8')
    print(f"Archive {manifest['version']} : {output}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--output', type=Path, default=ROOT / 'artifacts/Polyglot_Complet_1_25.zip')
    parser.add_argument("--extension-only", action="store_true")
    args = parser.parse_args()
    package(args.output, args.extension_only)
