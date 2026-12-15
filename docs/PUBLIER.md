# Publier Noria sur GitHub

Tout est prêt : le dépôt contient le code, les tests, le workflow qui construit le `.deb`
(`.github/workflows/build.yml`) et l'historique des versions (`CHANGELOG.md`).
Quand tu poses un tag `v1.0.0`, GitHub lance les tests, construit le paquet et crée la release
avec le `.deb`, sa somme de contrôle et les notes tirées du `CHANGELOG.md`.

## Avant de publier (2 minutes)

- [ ] `packaging/build-deb.sh` : remplace la ligne `Maintainer:` (`noria@example.invalid`) par un vrai contact.
- [ ] `LICENSE` : « Noria contributors » peut devenir ton nom ou pseudo. MIT est un choix par défaut, change-le si tu préfères.
- [ ] **E-mail des commits** : un dépôt public affiche l'adresse utilisée pour les commits.
      Utilise l'adresse « noreply » de GitHub (GitHub → Settings → Emails → *Keep my email addresses private*,
      elle ressemble à `12345+pseudo@users.noreply.github.com`).

## Chemin A — avec Git (le plus propre)

```bash
sudo apt install git gh
gh auth login                       # connexion à ton compte GitHub (navigateur)

cd le-dossier-de-noria
git init -b main
git config user.name  "Ton pseudo"
git config user.email "12345+pseudo@users.noreply.github.com"
git add .
git commit -m "Noria 1.0.0"

gh repo create noria --public --source=. --push
git tag v1.0.0
git push origin v1.0.0              # déclenche la construction et la release
```

Suis la construction dans l'onglet **Actions** ; au bout de ~2 minutes, la release apparaît dans **Releases**
avec `noria_1.0.0_all.deb` et `SHA256SUMS`.

## Chemin B — sans Git, uniquement sur le site

1. Sur github.com : **New repository** → nom `noria`, *Public* → **Create**.
2. **uploading an existing file** : glisse tout le contenu du dossier de Noria
   (le dossier caché `.github` compris : Ctrl+H dans le gestionnaire de fichiers pour l'afficher).
   Ne mets pas `dist/` ni `build/`. → **Commit changes**.
3. **Releases → Draft a new release** → *Choose a tag* : écris `v1.0.0` et **Create new tag on publish**
   → titre « Noria 1.0.0 » → **Publish release**.
4. Le workflow se lance tout seul sur ce tag et joint le `.deb` à la release. Si l'onglet **Actions** montre
   une erreur, tu peux aussi glisser à la main `dist/noria_1.0.0_all.deb` et `dist/SHA256SUMS` dans la release.

## Publier la version suivante

1. Change `VERSION` dans `noria.py` et ajoute une entrée `## [x.y.z] - date` en haut de `CHANGELOG.md`
   (le workflow refuse un tag dont la version ne correspond pas).
2. Commit, puis `git tag vx.y.z && git push origin vx.y.z`.
3. Les utilisateurs qui installent le nouveau `.deb` sont mis à jour : Noria redémarre tout seul sur la nouvelle version.
