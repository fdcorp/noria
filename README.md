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

<p align="center">
  <img src="docs/img/demo.gif" alt="Démonstration : on maintient le bouton, la roue apparaît, on vise une appli, on relâche et elle se lance" width="640">
</p>

## En trois gestes

<p align="center">
  <img src="docs/img/etapes.png" alt="1. Reste appuyé, 2. Vise une appli, 3. Relâche" width="100%">
</p>

Relâcher au centre de la roue annule. Avec un peu d'habitude, le geste devient un réflexe :
**la roue n'a même pas besoin de s'afficher**, un mouvement rapide dans la bonne direction suffit.

## Pourquoi Noria

- **Aucun clavier, aucun menu à ouvrir.** Ton pouce est déjà sur le bouton.
- **Tes applis, à la bonne place.** Jusqu'à 12 parts, tu décides de leur ordre : le cerveau retient « Firefox en haut,
  Terminal en bas à droite » mieux qu'une liste.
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
- **Régler l'apparence** : taille, opacité, couleur, zone neutre au centre, délai d'affichage.
- **Interrupteur de pause**, démarrage automatique et état en direct (en marche, en pause, problème…).
- Un accès **⚙ aux réglages** peut être ajouté dans la roue elle-même.

### À ton image

<p align="center">
  <img src="docs/img/styles.png" alt="Quatre styles de roue : bleu, orange translucide, vert opaque, violet discret" width="100%">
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
| **Windows, macOS** | ❌ non |

Sous Wayland, Noria te le dit clairement dans ses réglages. À l'écran de connexion, clique sur la roue crantée et choisis
la session « … sur Xorg » pour l'utiliser.

## Ligne de commande

```
noria             démarre Noria si besoin et ouvre les réglages
noria --status    état du démon, bouton, chemins de la config et du journal
noria --stop      arrête le démon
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

**Mes applis ne reçoivent plus mon bouton « suivant ».**
C'est voulu : Noria le garde pour lui. L'option « Un clic bref garde l'action normale » renvoie un clic quand tu relâches
sans avoir bougé, et l'interrupteur de pause rend le bouton aux autres programmes.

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
