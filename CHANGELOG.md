# Historique des versions

Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).
Le titre de chaque version (`## [x.y.z]`) sert de texte à la release GitHub.

## [1.0.0] - 2026-12-15

Première version publique.

### Ajouté
- Roue d'applications sur un bouton latéral de la souris : rester appuyé, viser, relâcher.
- Réglages graphiques : applis (ajout, retrait, modification, commandes personnalisées), aperçu où l'on glisse les parts pour les placer, taille, opacité, couleur, zone neutre, délai d'affichage.
- Détection automatique du bouton de la souris (« Changer… »).
- Interrupteur de pause, démarrage automatique à l'ouverture de session, option « clic bref = action normale du bouton ».
- Écran d'accueil au premier lancement, état du démon visible dans les réglages, `noria --status`, `noria --stop`.
- Paquet `.deb` (dépendances, icône, entrée de menu, démarrage automatique) et installateur sans droits root.
- Redémarrage automatique du démon après une mise à jour.

### À savoir
- Nécessite une session X11 (Xorg) ; Wayland n'est pas pris en charge.
