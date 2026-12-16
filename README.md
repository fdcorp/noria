<p align="center">
  <img src="docs/img/banniere.png" alt="Noria — une roue d'applications au bout du pouce" width="100%">
</p>

<p align="center">
  <a href="https://github.com/fdcorp/noria/releases/latest"><img src="https://img.shields.io/github/v/release/fdcorp/noria?label=version&color=3385fa" alt="Dernière version"></a>
  <img src="https://img.shields.io/badge/Linux-X11-3385fa" alt="Linux X11">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-3385fa" alt="Licence MIT"></a>
</p>

<p align="center">
  <a href="https://github.com/fdcorp/noria/releases/latest"><img src="https://img.shields.io/badge/T%C3%A9l%C3%A9charger-le%20.deb-3385fa?style=for-the-badge" alt="Télécharger le .deb"></a>
</p>

**Noria** transforme un bouton latéral de ta souris, celui de « page suivante » que presque personne n'utilise,
en lanceur d'applications. Tu restes appuyé, une roue apparaît autour du curseur, tu bouges vers l'appli voulue,
tu relâches : elle se lance.
Et le bouton « précédent » devient un **Alt+Tab en roue** : tes fenêtres ouvertes autour du curseur, un geste pour sauter de l'une à l'autre.

<p align="center">
  <img src="docs/img/demo.gif" alt="Démonstration : on maintient le bouton, la roue apparaît, on vise une appli, on relâche et elle se lance" width="640">
</p>

## En trois gestes

<p align="center">
  <img src="docs/img/etapes.png" alt="1. Reste appuyé, 2. Vise une appli, 3. Relâche" width="100%">
</p>

Relâcher au centre de la roue annule. Avec un peu d'habitude, le geste devient un réflexe :
**la roue n'a même pas besoin de s'afficher**, un mouvement rapide dans la bonne direction suffit.

## Une deuxième roue : tes fenêtres

Le bouton « précédent » ouvre la roue de **toutes tes fenêtres ouvertes**, comme Alt+Tab mais d'un seul coup d'œil.

<p align="center">
  <img src="docs/img/demo-fenetres.gif" alt="Démonstration : la roue des fenêtres, on vise une fenêtre, on relâche et elle passe devant" width="640">
</p>

- **La plus récente en haut** : un petit geste vers le haut te ramène à la fenêtre d'avant, et un autre te rend la suivante. Un aller-retour entre deux fenêtres, sans réfléchir.
- **Le titre de la fenêtre** survolée s'affiche au centre : plusieurs fenêtres de la même appli restent faciles à distinguer.
- **Les fenêtres réduites** sont dans la roue (icône estompée) et se rouvrent ; celles d'un autre bureau font changer de bureau.
- Ne la veux pas ? Décoche « Roue des fenêtres ouvertes » dans les réglages : ton bouton « précédent » retrouve son action normale.

<p align="center">
  <img src="docs/img/deux-roues.png" alt="Deux boutons, deux roues : applis à gauche, fenêtres à droite" width="100%">
</p>

## Pourquoi Noria

- **Aucun clavier, aucun menu à ouvrir.** Ton pouce est déjà sur le bouton.
- **Tes applis, à la bonne place.** Jusqu'à 12 parts, tu décides de leur ordre : le cerveau retient « Firefox en haut,
  Terminal en bas à droite » mieux qu'une liste.
- **Deux boutons, deux usages.** « Suivant » lance, « précédent » navigue entre tes fenêtres.
- **Pas de doublon.** Si l'appli est déjà ouverte, la roue te ramène à sa fenêtre au lieu d'en ouvrir une deuxième
  (ça se désactive dans les réglages si tu préfères une nouvelle fenêtre à chaque fois).
- **Des applis ou n'importe quelle commande.** Une part peut lancer un script, ouvrir un dossier, un site…
- **Se règle en quelques clics.** Une fenêtre de réglages, pas de fichier à éditer à la main.
- **Discret.** Un petit programme Python/GTK qui tourne en arrière-plan, sans service ni compte. Il se met en pause d'un clic
  quand tu as besoin du bouton d'origine (jeux, par exemple).

## Installer

> Noria fonctionne sous **Linux avec une session X11 (Xorg)** : Zorin OS, Ubuntu, Linux Mint, Debian…
> Voir [Compatibilité](#compatibilité) pour Wayland.

### Le plus simple : le paquet `.deb`

1. Télécharge `noria_<version>_all.deb` depuis la page [**Releases**](https://github.com/fdcorp/noria/releases/latest).
2. Double-clique dessus puis « Installer » (ou, dans un terminal : `sudo apt install ./noria_*_all.deb`).
3. Ouvre **Noria** depuis le menu des applications : il démarre et affiche ses réglages.

C'est tout : Noria se lance ensuite tout seul à chaque ouverture de session.
Pour vérifier le téléchargement : `sha256sum -c SHA256SUMS` (fichier joint à chaque release).

### Sans droits administrateur

```bash
git clone https://github.com/fdcorp/noria.git
cd noria
./install.sh
```

Les dépendances (`python3-gi`, `python3-gi-cairo`, `python3-cairo`, `gir1.2-gtk-3.0`) sont déjà présentes sur Zorin OS et Ubuntu.

## Les réglages

Menu des applications → **Noria**. Tout est enregistré automatiquement.

<p align="center">
  <img src="docs/img/reglages.png" alt="Fenêtre de réglages de Noria : liste des applis, aperçu de la roue et options" width="720">
</p>

- **Ajouter, retirer, modifier** des applis (choisies dans la liste de celles installées) ou des commandes personnalisées.
- **Les placer** : glisse une part sur une autre dans l'aperçu pour échanger leurs places, ou utilise les flèches.
- **Régler l'apparence** : taille, opacité, couleur, case « Icônes monochromes », zone neutre au centre, délai d'affichage.
- **Choisir les boutons** : un pour les applis, un pour les fenêtres (jamais le même), ou désactiver la roue des fenêtres.
- **Interrupteur de pause**, démarrage automatique et état en direct (en marche, en pause, problème…).
- Un accès **⚙ aux réglages** peut être ajouté dans la roue elle-même.

### À ton image

<p align="center">
  <img src="docs/img/styles.png" alt="Quatre styles de roue : bleu, orange translucide, vert opaque, violet discret" width="100%">
</p>

Et tes icônes, tu les préfères **en couleurs** ou **en monochrome** ? Coche (ou décoche) « Icônes monochromes »
dans les réglages : ça s'applique aux deux roues, applis et fenêtres.

<p align="center">
  <img src="docs/img/icones.png" alt="La même roue avec des icônes en couleurs, puis en monochrome" width="720">
</p>

### Trouver son bouton sans chercher

Tu ne sais pas quel numéro de bouton a ta souris ? Clique sur **Changer…** puis appuie simplement sur le bouton voulu :
Noria le détecte.

<p align="center">
  <img src="docs/img/bouton.png" alt="Détection du bouton de la souris" width="400">
  &nbsp;&nbsp;
  <img src="docs/img/accueil.png" alt="Écran d'accueil au premier lancement" width="400">
</p>

## Compatibilité

| | |
|---|---|
| **Session X11 (Xorg)** | ✅ pris en charge |
| **Wayland** | ❌ non pris en charge (Wayland interdit à un programme de capter un bouton de souris globalement) |
| **Testé sur** | Zorin OS 18 (Ubuntu 24.04, GNOME, X11) ; tests automatiques sur Ubuntu 24.04 |
| **Autres distributions** | devraient fonctionner si Python 3, GTK 3 et X11 sont présents — retours bienvenus |
| **Roue des fenêtres** | utilise la norme EWMH (GNOME, KDE, XFCE, Cinnamon, MATE…) ; testée sur GNOME |
| **Windows, macOS** | ❌ non |

Sous Wayland, Noria te le dit clairement dans ses réglages. À l'écran de connexion, clique sur la roue crantée et choisis
la session « … sur Xorg » pour l'utiliser.

## Ligne de commande

```
noria             démarre Noria si besoin et ouvre les réglages
noria --status    état du démon, bouton, chemins de la config et du journal
noria --stop      arrête le démon
noria --windows   liste les fenêtres que la roue des fenêtres proposerait
noria --help
```

Configuration : `~/.config/noria/config.json` · Journal : `~/.local/state/noria/noria.log`

## Questions fréquentes

**La roue ne s'affiche pas.**
Ouvre Noria : le bandeau du haut dit pourquoi (pas lancé, en pause, bouton déjà utilisé par un autre programme,
session Wayland…). `noria --status` donne les mêmes informations.

**Quel numéro de bouton ?**
Peu importe : **Changer…** dans les réglages détecte le bouton quand tu appuies dessus.
En général 9 = « suivant » et 8 = « précédent ».

**Mes applis ne reçoivent plus mes boutons « suivant » et « précédent ».**
C'est voulu : Noria les garde pour lui. L'option « Un clic bref garde l'action normale » renvoie un clic quand tu relâches
sans avoir bougé, l'interrupteur de pause rend les boutons aux autres programmes, et décocher « Roue des fenêtres ouvertes »
rend le bouton « précédent » à ses fonctions d'origine (retour arrière dans le navigateur, par exemple).

**Je voudrais une nouvelle fenêtre à chaque fois, pas revenir à l'ancienne.**
Décoche « Appli déjà ouverte : revenir à sa fenêtre » dans les réglages. Ça ne concerne que les applis (pas les commandes
personnalisées, qui se lancent toujours) ; s'il y a plusieurs fenêtres de l'appli, Noria choisit la plus récemment utilisée.

**Une fenêtre manque dans la roue des fenêtres.**
Elle n'apparaît pas si c'est la fenêtre actuelle (on ne te propose pas d'y aller, tu y es déjà), si c'est un tableau de bord,
le bureau ou une bulle, ou si l'appli se cache de la barre des tâches. `noria --windows` montre exactement ce que Noria voit.

**Comment mettre à jour ?**
Installe le nouveau `.deb` (ou relance `./install.sh`) : Noria redémarre tout seul sur la nouvelle version.

**Comment désinstaller ?**
`sudo apt remove noria` pour le paquet, `./install.sh --uninstall` pour l'installation sans droits administrateur.
Ta configuration reste dans `~/.config/noria`, supprime-la si tu veux repartir de zéro.

**J'ai trouvé un bug / une idée.**
Ouvre une [issue](https://github.com/fdcorp/noria/issues) : dis-moi ta distribution, ta souris et ce que dit `noria --status`.

## Pour les curieux

Le nom : une *noria* est une grande roue à godets qui puise l'eau. Ici, ce sont tes applis qui tournent autour de ton curseur.

### Construire et tester

```bash
python3 -m unittest discover -s tests -v    # tests
./packaging/build-deb.sh                    # -> dist/noria_<version>_all.deb
python3 docs/tools/make_images.py           # régénère les visuels de cette page
python3 docs/tools/capture_windows.py       # refait les captures d'écran des fenêtres
```

Les versions sont publiées par GitHub Actions à chaque tag `vX.Y.Z` (voir [docs/PUBLIER.md](docs/PUBLIER.md)).
L'historique est dans [CHANGELOG.md](CHANGELOG.md).

## Licence

[MIT](LICENSE) — fais-en ce que tu veux.
