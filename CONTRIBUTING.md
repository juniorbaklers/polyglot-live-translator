# Modifier Polyglot

Le parcours actif est le moteur Python `apps/local-engine` et l’extension `apps/extension`. L’ancien bureau Tauri est conservé et documenté, mais n’est pas le moteur de l’extension courante.

Avant de coder, lire [la carte du code](docs/manuel/03-MODIFIER-LE-CODE.md) et [le protocole](docs/manuel/04-ARCHITECTURE-ET-PROTOCOLE.md).

1. Créer une branche dédiée et conserver les données personnelles hors Git.
2. Modifier les sources, les préférences validées et les tests du comportement concerné.
3. Ajouter des commentaires expliquant le contrat et les erreurs utiles ; ne pas répéter l’implémentation.
4. Exécuter le typecheck, les tests Python/extension et la compilation.
5. Régénérer le manuel avec `python scripts/build_documentation.py`, puis vérifier `--check`.
6. Créer l’archive complète et tester réellement Windows/Chrome/Edge avant diffusion publique.
7. Décrire la limitation si un test natif ou linguistique n’a pas été effectué.

Ne jamais committer `.venv*`, modèles, journaux, rapports utilisateurs, clés, bases personnelles ou jetons. Ne pas modifier `dist` directement : le reconstruire avec Vite. Les fichiers compilés déjà suivis dans Git doivent correspondre au code livré.
