# Journal des versions

## Non publié — performances du temps réel

- extension : chaque segment est désormais un fichier WebM complet, coupé sur
  les pauses de la voix (2 à 8 s) ; les segments silencieux ne sont plus envoyés ;
- serveur local : réception, traitement IA et réponses en parallèle, avec une
  file bornée qui ignore les segments en trop au lieu d'accumuler du retard ;
- capture Windows : audio converti en mono 16 kHz (environ 12 fois plus léger),
  découpage sur les pauses, filtre de silence et tampon limité à 30 s ;
- appels IA : octets audio transmis sans aller-retour Base64, bon nom de fichier
  (`.wav`, `.webm`…), délais maximaux, une nouvelle tentative sur 429/5xx,
  texte précédent transmis comme contexte, clé API gardée en mémoire ;
- les traductions en direct de l'application Windows sont enregistrées dans
  l'historique SQLite.

## 1.0.0

- version académique complète ;
- centre de démonstration couvrant toutes les exigences ;
- assistant de première configuration ;
- import de médias, voix, QR, comptes et administration simulés ;
- documentation finale pour le jury.

## 0.9.0

- stockage SQLite, exports et outils de révision ;
- coffre de secrets Windows ;
- mode démonstration ;
- installateurs et workflows GitHub ;
- documentation finale du MVP.

## 0.5.0

- transcription, traduction, glossaires et sous-titres flottants.

## 0.3.0

- capture d'onglet Chrome/Edge et WebSocket local.

## 0.2.0

- microphone, WASAPI Loopback et jauge audio.

## 0.1.0

- architecture initiale Windows et extension.
