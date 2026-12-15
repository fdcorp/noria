# Noria

**Une roue d'applications au bout du pouce.**
Reste appuyé sur le bouton latéral de ta souris (celui de « page suivante »), bouge vers l'appli voulue,
relâche : elle se lance. Relâcher au centre annule.

Pour Linux sous **X11** (Zorin OS, Ubuntu, Debian, Linux Mint…).

## Installer

### Le plus simple : le paquet `.deb`

1. Télécharge le dernier `noria_<version>_all.deb` depuis la page [Releases](../../releases/latest).
2. Double-clique dessus, puis « Installer » (ou : `sudo apt install ./noria_*_all.deb`).
3. Ouvre **Noria** depuis le menu des applications : il se lance et affiche ses réglages.

Noria démarre ensuite tout seul à chaque ouverture de session.

### Sans droits administrateur

```bash
./install.sh
```

Pour vérifier le téléchargement : `sha256sum -c SHA256SUMS` (fichier joint à chaque release).

Pour retirer : `./install.sh --uninstall` (ou `sudo apt remove noria` pour le paquet).

## Utiliser

| Geste | Effet |
|---|---|
| Rester appuyé sur le bouton « suivant » | la roue s'affiche autour du curseur |
| Bouger vers une part, relâcher | l'appli se lance |
| Relâcher au centre | annule |
| Geste rapide (sans attendre la roue) | fonctionne aussi, avec l'habitude |

Dans les **réglages** (menu des applications → Noria) :

- ajouter / retirer / modifier des applis (ou des commandes personnalisées) ;
- choisir leur place : glisse une part sur une autre dans l'aperçu ;
- taille, opacité, couleur, zone neutre au centre, délai d'affichage ;
- **Changer…** le bouton : appuie simplement sur celui que tu veux, Noria le détecte ;
- interrupteur **Noria** pour le mettre en pause (le bouton retrouve son action normale) ;
- démarrage automatique à l'ouverture de session.

Tout est enregistré automatiquement. Un accès aux réglages peut aussi être ajouté dans la roue elle-même (⚙).

## Ligne de commande

```
noria             démarre Noria si besoin et ouvre les réglages
noria --status    état du démon, bouton, chemin de la config et du journal
noria --stop      arrête le démon
noria --help
```

Config : `~/.config/noria/config.json` — Journal : `~/.local/state/noria/noria.log`

## Questions fréquentes

**La roue ne s'affiche pas.**
Ouvre Noria : le bandeau du haut dit pourquoi (pas lancé, en pause, bouton déjà utilisé par un autre programme,
session Wayland…). `noria --status` donne les mêmes infos.

**« Noria a besoin d'une session X11 ».**
Noria capte le bouton de la souris au niveau du serveur X : il ne marche pas sous Wayland.
À l'écran de connexion, clique sur la roue crantée et choisis la session « … sur Xorg ».

**Quel numéro de bouton ?**
Peu importe : dans les réglages, « Changer… » détecte le bouton quand tu appuies dessus.
En général 9 = « suivant », 8 = « précédent ».

**Les applis ne reçoivent plus mon bouton « suivant ».**
C'est voulu : Noria le garde pour lui. L'option « Un clic bref garde l'action normale » renvoie un clic
quand tu relâches sans avoir bougé. Mets Noria en pause pour retrouver le bouton d'origine (jeux, par exemple).

**Mise à jour.**
Installe le nouveau `.deb` (ou relance `./install.sh`) : Noria redémarre tout seul sur la nouvelle version.

## Construire le paquet

```bash
./packaging/build-deb.sh        # -> dist/noria_<version>_all.deb
python3 -m unittest discover -s tests -v
```

Dépendances : `python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0` (déjà présents sur Zorin OS et Ubuntu).
Optionnel : `xinput` (détection du bouton), `libnotify-bin` (notifications), `libxtst6` (clic bref).

## Licence

MIT — voir `LICENSE`.
