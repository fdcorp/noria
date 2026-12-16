# Historique des versions

Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).
Le titre de chaque version (`## [x.y.z]`) sert de texte à la release GitHub.

## [1.3.0] - 2026-12-16

### Ajouté
- **Plus de doublons** : quand tu choisis une appli déjà ouverte dans la roue, Noria te ramène à sa fenêtre (la plus récemment utilisée s'il y en a plusieurs, même réduite ou sur un autre bureau) au lieu d'en ouvrir une deuxième. Les commandes personnalisées se lancent toujours.
- Réglages : case « Appli déjà ouverte : revenir à sa fenêtre » (cochée par défaut). Décochée, la roue relance l'appli comme avant. Réglage `focus_existing` dans `config.json`.

### À savoir
- Pour les applis qui s'ouvrent volontairement en plusieurs fenêtres (Terminal, Fichiers…), la roue te ramène à la dernière fenêtre utilisée : décoche la case si tu préfères en ouvrir une nouvelle à chaque fois.

## [1.2.1] - 2026-12-16

### Modifié
- Le choix du style des icônes devient une simple case à cocher, **« Icônes monochromes »** (décochée par défaut : icônes en couleurs). Le réglage `icon_style` du fichier de config ne change pas.

## [1.2.0] - 2026-12-16

### Ajouté
- **Style des icônes** : dans les réglages, choisis des icônes **en couleurs** ou **monochromes** (niveaux de gris clairs, lisibles sur le fond sombre de la roue). Le choix s'applique aux deux roues, à l'aperçu et à la liste des applis. Réglage `icon_style` (`"color"` ou `"mono"`) dans `config.json`.

### Modifié
- « En couleurs » montre les vraies couleurs des applis même si ton thème d'icônes est monochrome : Noria va alors chercher la même icône dans un thème coloré installé (Zorin, Adwaita, Yaru, Breeze, Papirus ou hicolor). Pour retrouver des icônes sobres, choisis « Monochrome ».

## [1.1.0] - 2026-12-15

### Ajouté
- **Roue des fenêtres** (comme Alt+Tab) sur un second bouton, « précédent » par défaut : reste appuyé, tes fenêtres ouvertes s'affichent (la plus récemment utilisée en haut, la fenêtre actuelle exclue), relâche sur l'une d'elles pour y aller. Un petit geste vers le haut suffit pour revenir à la fenêtre d'avant.
- Les fenêtres réduites sont proposées (icône estompée) et sorties de la réduction ; une fenêtre d'un autre bureau fait changer de bureau.
- Réglages : case pour activer ou non la roue des fenêtres, choix de son bouton (jamais le même que celui des applis).
- `noria --windows` : liste les fenêtres telles que la roue les voit.
- Le titre de la fenêtre survolée s'affiche au centre de la roue.

### Modifié
- Fenêtre de réglages plus compacte : l'aperçu prend moins de place et la colonne de droite défile sur les petits écrans.

### À savoir
- La roue des fenêtres est activée par défaut et prend le bouton « précédent » (8). Pour garder son action normale (retour arrière), décoche « Roue des fenêtres ouvertes » dans les réglages ; l'option « clic bref garde l'action normale » s'applique aux deux boutons.
- Elle utilise la norme EWMH (GNOME, KDE, XFCE, Cinnamon, MATE…) ; testée sur GNOME (Mutter).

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
