"""Construit la référence du code et un manuel HTML autonome, sans dépendance.

Usage : python scripts/build_documentation.py [--check]
La référence Python utilise ast, sans importer ni exécuter les modules IA.
Les symboles TypeScript/Rust sont indexés lexicalement ; les callbacks anonymes
sont expliqués par le rôle du module et les chapitres de fonctionnement.
"""
import argparse
import ast
import html
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
MANUAL = ROOT / 'docs/manuel'
ROLES = {
    'engine.py': 'Reconnaissance audio, construction des phrases et traduction contextualisée. Voir aussi les préférences et les routes de langues.',
    'server.py': 'Serveur WebSocket local, diagnostic, association et traitement ordonné des commandes. Les erreurs sont renvoyées au client.',
    'runtime_tools.py': 'Maintenance utilisateur indépendante des bibliothèques IA : environnement, sonde, démarrage et rapport local.',
    'launcher.py': 'Exécution cachée sous Windows avec journal rotatif et remontée visible des échecs.',
    'startup.py': 'Verrou système partagé par les lanceurs du même dossier moteur.',
    'auto_start.py': 'Raccourcis Windows et démarrage automatique du compte utilisateur.',
    'resources.py': 'CPU/RAM disponibles, profils Whisper et repli après un échec mémoire.',
    'languages.py': 'Codes de langues, paires de modèles et textes de contrôle. Constantes uniquement.',
    'preferences.py': 'Domaines techniques, normalisation et validation des options reçues.',
    'terminology.py': 'Glossaire versionné : validation, appariement et traduction avec termes imposés.',
    'contextual_translation.py': 'Utilisation bornée des passages précédents par le traducteur classique.',
    'translation_checks.py': 'Comparaison heuristique des nombres et négations. Ne vérifie pas le sens complet.',
    'local_translate.py': 'Contrat Argos exécuté directement par CTranslate2, sans charger Stanza/spaCy/PyTorch.',
    'caption_buffer.py': 'Accumulation de sous-titres accessibles, révisions et frontières de phrase.',
    'ai_experts.py': 'Appels bornés à Ollama local et validation du résultat avant repli classique.',
    'african_translation.py': 'Routes NLLB/baoulé, pivot français et contrôle de mémoire.',
    'neural_voice.py': 'Synthèse Piper locale avec les voix installées.',
    'offline_guard.py': 'Blocage des connexions Python hors boucle locale pendant l’utilisation.',
    'install_models.py': 'Téléchargement initial des modèles Whisper/Argos et contrôle des routes installées.',
    'install_precision.py': 'Installation facultative du modèle Whisper small.',
    'install_voice.py': 'Installation facultative de Piper et d’une voix sélectionnée.',
    'install_african_models.py': 'Téléchargement/conversion facultatifs des modèles africains avec contrôles RAM/disque.',
    'verification_legere.py': 'Comparaison locale de l’adaptateur léger avec des traductions de référence.',
    'diagnostic_espace.py': 'Mesure des tailles de dossiers, sans suppression automatique.',
    'validate_translation.py': 'Contrôles texte contre un moteur réellement lancé et rapport à relire.',
    'benchmark.py': 'Mesure de transcription contre une référence humaine sur un vrai extrait audio.',
    'windows_installer.py': 'Interface Tkinter d’installation et maintenance du moteur du dossier choisi.',
    'package_extension.py': 'Archive reproductible du moteur, de l’extension, des raccourcis et du manuel.',
    'build_documentation.py': 'Génération de cette référence et du manuel HTML hors ligne.',
    'background.ts': 'Coordination des messages, onglets, réglages, diagnostic et sessions exclusives.',
    'popup.ts': 'Actions du panneau utilisateur, persistance et éditeur de glossaire.',
    'offscreen.ts': 'Capture du son de l’onglet, fichiers WebM, WebSocket, arrêt et lecture WAV.',
    'connection.ts': 'Sonde locale sans capture ni association exclusive.',
    'page_client.ts': 'Socket de traduction de page, requêtes successives, propriété par onglet et délais.',
    'page.ts': 'Parcours et traduction des nœuds textuels, exclusion des champs/code et restauration de l’original.',
    'content.ts': 'Fenêtre de sous-titres, historique, corrections, document, étude, exports et observation des pistes.',
    'output.ts': 'Choix texte/voix, file vocale et livraison des mises à jour.',
    'study.ts': 'Résumé et quiz extractifs, calculés uniquement à partir du texte fourni.',
    'builtin_terms.ts': 'Termes IA intégrés pour les langues classiques ; données uniquement.',
}


def python_symbols(path):
    """Extrait les fonctions, méthodes et signatures par AST, sans imports IA."""
    source = path.read_text(encoding='utf-8-sig')
    tree = ast.parse(source)
    symbols = []
    def visit(node, scope=''):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = scope + child.name
                signature = ('async ' if isinstance(child, ast.AsyncFunctionDef) else '') + child.name + '(' + ast.unparse(child.args) + ')'
                symbols.append((child.lineno, name, signature, ast.get_docstring(child) or 'Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.'))
                visit(child, name + '.')
            elif isinstance(child, ast.ClassDef):
                visit(child, scope + child.name + '.')
            else:
                visit(child, scope)
    visit(tree)
    return symbols


def lexical_symbols(path):
    """Indexe les fonctions nommées TS/TSX/Rust et leur commentaire voisin."""
    lines = path.read_text(encoding='utf-8-sig').splitlines()
    pattern = re.compile(r'^\s*(?:(?:pub(?:\([^)]*\))?|export|default|async|unsafe|const)\s+)*(?:function\s+|fn\s+)(\w+)\s*[<(]')
    symbols = []
    for index, line in enumerate(lines):
        match = pattern.search(line)
        if not match: continue
        comments = []
        for previous in reversed(lines[max(0, index-10):index]):
            stripped = previous.strip()
            if stripped.startswith(('//', '/*', '*')):
                comments.insert(0, re.sub(r'^[/!*\s]+|[*/\s]+$', '', stripped))
            else: break
        signature = line.strip()
        if len(signature) > 220: signature = signature[:217] + '…'
        symbols.append((index+1, match[1], signature, ' '.join(comments) or 'Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.'))
    return symbols


def build_reference():
    """Documente chaque module actif et inventorie séparément l’héritage Tauri."""
    roots = [ROOT/'apps/local-engine', ROOT/'apps/extension/src', ROOT/'scripts', ROOT/'apps/desktop/src', ROOT/'apps/desktop/src-tauri/src', ROOT/'packages/shared/src']
    paths = sorted({p for folder in roots for p in folder.rglob('*') if p.suffix in {'.py','.ts','.tsx','.rs'} and 'tests' not in p.parts and '__pycache__' not in p.parts})
    out = ['# Référence du code — version 1.25', '', 'Référence régénérée depuis les sources par `python scripts/build_documentation.py`. Les signatures Python sont extraites par AST ; TS/Rust sont indexés lexicalement. Les fonctions nommées sont listées ; les gestionnaires anonymes suivent le rôle de leur module. Les numéros servent à retrouver la source dans un éditeur et peuvent changer après modification.', '']
    for path in paths:
        relative = path.relative_to(ROOT).as_posix()
        legacy = '/desktop/' in relative or relative.startswith('packages/shared/')
        role = ('Code historique Tauri, distinct du moteur Python actuel. ' if legacy else '') + ROLES.get(path.name, 'Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.' if legacy else 'Utilitaire de développement du dépôt.')
        out += ['## '+relative, '', role, '']
        symbols = python_symbols(path) if path.suffix == '.py' else lexical_symbols(path)
        if not symbols: out += ['Données, types, composant ou initialisation au niveau du module ; pas de fonction nommée indexée.', '']
        for line,name,signature,description in symbols:
            out += ['### '+name, '', f'Source : `{relative}`, ligne {line}.', '', '```'+('python' if path.suffix=='.py' else 'rust' if path.suffix=='.rs' else 'typescript'), signature, '```', '', description, '']
    return '\n'.join(out)


def inline(text):
    """Échappe le texte et rend les liens internes du manuel sans HTML brut."""
    text = html.escape(text)
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)
    text = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', text)
    def link(match):
        label, target = match.groups()
        if re.fullmatch(r'[\w.-]+\.md', target): return '<a href="#'+target[:-3]+'">'+label+'</a>'
        return label+' ('+target+')'
    return re.sub(r'\[([^]]+)\]\(([^)]+)\)', link, text)


def render_markdown(text):
    """Rend le sous-ensemble utilisé dans le manuel avec la bibliothèque standard."""
    out=[]; lines=text.splitlines(); index=0
    while index<len(lines):
        line=lines[index]
        if line.startswith('```'):
            code=[];index+=1
            while index<len(lines) and not lines[index].startswith('```'):
                code.append(lines[index]);index+=1
            out.append('<pre><code>'+html.escape('\n'.join(code))+'</code></pre>');index+=1;continue
        if line.startswith('|'):
            rows=[]
            while index<len(lines) and lines[index].startswith('|'):
                row=lines[index].strip('|').split('|')
                if not all(re.fullmatch(r'\s*:?-+:?\s*',cell) for cell in row): rows.append(row)
                index+=1
            out.append('<div class="table"><table>')
            for rownum,row in enumerate(rows):
                tag='th' if rownum==0 else 'td'
                out.append('<tr>'+''.join('<'+tag+'>'+inline(cell.strip())+'</'+tag+'>' for cell in row)+'</tr>')
            out.append('</table></div>');continue
        match=re.match(r'^(#{1,6}) (.*)',line)
        if match:
            level=min(6,len(match[1])+1);out.append(f'<h{level}>'+inline(match[2])+f'</h{level}>')
        elif line.strip(): out.append('<p>'+inline(line)+'</p>')
        index+=1
    return '\n'.join(out)


def main():
    """Vérifie la référence ou écrit référence, Markdown et HTML autonome."""
    parser=argparse.ArgumentParser();parser.add_argument('--check',action='store_true');args=parser.parse_args()
    reference=build_reference(); destination=MANUAL/'06-REFERENCE-CODE.md'
    if args.check:
        if not destination.is_file() or destination.read_text(encoding='utf-8')!=reference:
            raise SystemExit('Référence périmée : lancez python scripts/build_documentation.py')
        print('Référence du code à jour.');return
    destination.write_text(reference,encoding='utf-8')
    output=ROOT/'artifacts/documentation';output.mkdir(parents=True,exist_ok=True)
    chapters=sorted(MANUAL.glob('*.md'))
    nav=''.join('<a href="#'+p.stem+'">'+html.escape(p.read_text(encoding='utf-8').splitlines()[0].lstrip('# '))+'</a>' for p in chapters)
    content=''.join('<section id="'+p.stem+'">'+render_markdown(p.read_text(encoding='utf-8'))+'</section>' for p in chapters)
    document='''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Manuel Polyglot 1.25</title><style>body{font:16px/1.65 system-ui,sans-serif;margin:0;color:#17253b;background:#f4f7fc}header{background:#152238;color:white;padding:28px}nav{display:flex;flex-wrap:wrap;gap:10px;padding:20px;background:white}nav a{color:#254c9e;padding:8px;border:1px solid #ced8ee;border-radius:7px}main{max-width:1100px;margin:auto;padding:24px}section{background:white;padding:28px;border-radius:14px;margin-bottom:24px}h2,h3{line-height:1.3}code{background:#edf2fa;padding:2px 5px;border-radius:4px}pre{overflow:auto;background:#152238;color:#e4edff;padding:18px;border-radius:9px}pre code{background:transparent}table{border-collapse:collapse;width:100%;font-size:14px}th,td{border:1px solid #d3ddec;padding:10px;text-align:left;vertical-align:top}th{background:#edf2fa}.table{overflow:auto}@media print{nav{display:none}section{break-before:page}body{background:white}main{padding:0}}</style><header><h1>Polyglot Live — Manuel 1.25</h1><p>Installer, comprendre, dépanner et modifier votre outil.</p></header><nav>'''+nav+'</nav><main>'+content+'</main></html>'
    (output/'OUVRIR_LE_MANUEL.html').write_text(document,encoding='utf-8')
    for chapter in chapters: (output/chapter.name).write_bytes(chapter.read_bytes())
    print(f'Manuel construit : {len(chapters)} chapitres, {len(reference.splitlines())} lignes de référence.')

if __name__=='__main__': main()
