# GUIDE -- fabrique documentation/06-REFERENCE-CODE.md a partir du CODE LUI-MEME (24/12/2026).
#  Pourquoi : une reference ecrite a la main vieillit des qu'on modifie le code. Celle-ci se refait en un
#  double-clic (GENERER_REFERENCE.cmd) et dit toujours la verite sur le code present dans le dossier.
#  Ce qui est lu :
#   - chaque fichier Python de moteur-local, video-locale, direct-locale et installation (pas .venv, models,
#     _tests ni __pycache__) : bloc « # GUIDE » du debut, description (docstring) du fichier, puis chaque classe,
#     methode et fonction avec ses parametres, son numero de ligne et sa description (docstring, ou a defaut les
#     lignes de commentaire juste au-dessus) ; les constantes de reglage en MAJUSCULES avec leur commentaire ;
#   - les fichiers JavaScript LISIBLES de l'extension (bloc GUIDE et fonctions nommees). Les fichiers minifies
#     (une seule tres longue ligne : popup.js, background.js...) sont seulement signales.
#  Rien n'est modifie dans le code. Le fichier 06 est entierement remplace a chaque generation.
#  Pour ajouter un dossier : DOSSIERS ci-dessous.
"""Génère la référence du code de GUELAGLOU (documentation/06-REFERENCE-CODE.md)."""
import ast
import re
import sys
import time
from pathlib import Path

DOC = Path(__file__).resolve().parent
ROOT = DOC.parent
DOSSIERS = [("moteur-local", "Moteur local (traduction, reconnaissance, voix, serveur de l'extension)"),
            ("video-locale", "GUELAGLOU Vidéo (lecteur, transcription, doublage, exports)"),
            ("direct-locale", "GUELAGLOU Direct (traduction en direct des réunions)"),
            ("installation", "Installation et installateur des testeurs")]
IGNORES = {".venv", ".venv-afrique", ".venv-leger", "models", "_tests", "__pycache__"}
SORTIE = DOC / "06-REFERENCE-CODE.md"


def lire(path):
    return path.read_text(encoding="utf-8", errors="replace")


def bloc_guide(lines):
    """Lignes de commentaire du tout debut du fichier (le bloc « # GUIDE »)."""
    out = []
    for line in lines:
        if line.startswith("#"):
            out.append(line[1:].rstrip()[1:] if line.startswith("# ") else line.lstrip("#").rstrip())
        elif line.strip() == "" and not out:
            continue
        else:
            break
    return [l for l in out if not l.strip().startswith("!")]


def commentaire_dessus(lines, lineno):
    """Commentaires collés juste au-dessus d'une definition (ligne lineno, comptee a partir de 1)."""
    out, i = [], lineno - 2
    while i >= 0 and lines[i].strip().startswith("@"):
        i -= 1                                       # decorateurs
    while i >= 0 and lines[i].strip().startswith("#"):
        out.insert(0, lines[i].strip().lstrip("#").strip())
        i -= 1
    return " ".join(out)


def resume(text, longueur=320):
    """Premier paragraphe d'une description, sur une ligne, coupe proprement."""
    if not text:
        return ""
    first = text.strip().split("\n\n")[0]
    first = " ".join(part.strip() for part in first.splitlines())
    return first if len(first) <= longueur else first[:longueur].rsplit(" ", 1)[0] + "…"


def signature(node):
    try:
        args = ast.unparse(node.args)
    except Exception:
        args = "…"
    return f"{node.name}({args})"


def constantes(tree, lines):
    """Reglages en MAJUSCULES au niveau du fichier, avec le commentaire de fin de ligne."""
    out = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name.isupper() and len(name) > 2:
                line = lines[node.lineno - 1]
                note = line.split("#", 1)[1].strip() if "#" in line and not line.strip().startswith("#") else ""
                out.append((name, node.lineno, note))
    return out


def fichier_python(path):
    text = lire(path)
    lines = text.splitlines()
    rel = path.relative_to(ROOT).as_posix()
    out = [f"### `{rel}`", ""]
    try:
        tree = ast.parse(text)
    except SyntaxError as error:
        return out + [f"*Fichier illisible par Python : {error}*", ""]
    guide = bloc_guide(lines)
    if guide:
        out += ["```text"] + [g for g in guide] + ["```", ""]
    doc = ast.get_docstring(tree)
    if doc:
        out += [f"*{resume(doc, 500)}*", ""]
    consts = [c for c in constantes(tree, lines) if c[2]]
    if consts:
        out += ["Réglages : " + " ; ".join(f"`{n}` (l. {l}) — {note}" for n, l, note in consts[:25]), ""]
    rows = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            rows.append(("fonction", signature(node), node.lineno,
                         resume(ast.get_docstring(node)) or resume(commentaire_dessus(lines, node.lineno))))
        elif isinstance(node, ast.ClassDef):
            rows.append(("**classe**", f"**{node.name}**", node.lineno,
                         resume(ast.get_docstring(node)) or resume(commentaire_dessus(lines, node.lineno))))
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    rows.append(("méthode", f"{node.name}.{signature(sub)}", sub.lineno,
                                 resume(ast.get_docstring(sub)) or resume(commentaire_dessus(lines, sub.lineno))))
    if rows:
        out += ["| Type | Nom et paramètres | Ligne | Rôle |", "|---|---|---|---|"]
        for kind, name, line, role in rows:
            name = name.replace("|", "\\|")
            role = (role or "—").replace("|", "\\|")
            out.append(f"| {kind} | `{name}` | {line} | {role} |" if not name.startswith("**")
                       else f"| {kind} | {name} | {line} | {role} |")
        out.append("")
    return out


def fichier_js(path):
    text = lire(path)
    lines = text.splitlines()
    rel = path.relative_to(ROOT).as_posix()
    if len(text) > 2000 and len(text) / max(1, len(lines)) > 300:      # lignes tres longues : fichier minifie
        return [f"- `{rel}` — **minifié** ({len(text) // 1024} Ko sur {len(lines)} ligne{'s' if len(lines) > 1 else ''}) : "
                "illisible à la main, ne pas le modifier ; ajouter plutôt un petit fichier lisible à côté.", ""]
    out = [f"### `{rel}`", ""]
    guide = [l.strip().lstrip("/").strip() for l in lines[:40] if l.strip().startswith("//")]
    if guide:
        out += ["```text"] + guide + ["```", ""]
    names = []
    for number, line in enumerate(lines, 1):
        match = re.search(r"(?:function\s+([A-Za-z_$][\w$]*)\s*\(|(?:const|let)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\()", line)
        if match:
            names.append(f"`{match.group(1) or match.group(2)}` (l. {number})")
    if names:
        out += ["Fonctions : " + ", ".join(names), ""]
    return out


def main():
    started = time.time()
    total_fichiers, total_fonctions = 0, 0
    corps = []
    sommaire = []
    for dossier, titre in DOSSIERS:
        base = ROOT / dossier
        if not base.is_dir():
            continue
        fichiers = sorted(p for p in base.rglob("*.py") if not (IGNORES & set(p.relative_to(base).parts)))
        sommaire.append(f"- [{titre}](#{dossier}) — {len(fichiers)} fichiers")
        corps += [f"## {dossier}", "", f"{titre}.", ""]
        for path in fichiers:
            lignes = fichier_python(path)
            total_fichiers += 1
            total_fonctions += sum(1 for l in lignes if l.startswith("| fonction") or l.startswith("| méthode"))
            corps += lignes
    # extension Chrome
    ext = ROOT / "extension"
    if ext.is_dir():
        sommaire.append("- [Extension Chrome](#extension)")
        corps += ["## extension", "", "Extension Chrome GUELAGLOU. Les fichiers HTML (`popup.html`, `ia.html`) sont "
                  "lisibles et se modifient directement.", ""]
        for path in sorted(ext.rglob("*.js")):
            corps += fichier_js(path)
            total_fichiers += 1
    entete = [
        "# Référence du code — GUELAGLOU (fabriquée automatiquement)",
        "",
        f"Générée le {time.strftime('%d/%m/%Y à %H:%M')} par `documentation\\generer_reference.py` "
        "(double-clic sur `documentation\\GENERER_REFERENCE.cmd`). **Ne modifiez pas ce fichier à la main** : "
        "il est entièrement refait à chaque génération. Pour changer une description, changez le commentaire "
        "dans le code, puis régénérez.",
        "",
        f"**{total_fichiers} fichiers, {total_fonctions} fonctions et méthodes.** Pour chaque fichier : son bloc "
        "« GUIDE » (rôle, fonctions, réglages), ses réglages en MAJUSCULES, puis chaque classe et fonction avec "
        "son numéro de ligne (pour la retrouver dans VS Code : Ctrl+G puis le numéro).",
        "",
        "Pour savoir **quel fichier toucher** selon ce que vous voulez faire, ouvrez d'abord "
        "[03-MODIFIER-LE-CODE.md](03-MODIFIER-LE-CODE.md) ; pour **comment les parties s'enchaînent**, "
        "[04-ARCHITECTURE-ET-PROTOCOLE.md](04-ARCHITECTURE-ET-PROTOCOLE.md).",
        "",
        "## Sommaire", ""] + sommaire + [""]
    SORTIE.write_text("\n".join(entete + corps) + "\n", encoding="utf-8")
    print(f"{SORTIE.name} : {total_fichiers} fichiers, {total_fonctions} fonctions ({time.time() - started:.1f} s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
