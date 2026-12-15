#!/usr/bin/env bash
# Construit dist/noria_<version>_all.deb  (aucun droit root nécessaire)
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

VERSION="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' noria.py)"
[[ -n "$VERSION" ]] || { echo "Version introuvable dans noria.py" >&2; exit 1; }
PKG="noria_${VERSION}_all"
ROOT="build/$PKG"
rm -rf build "dist/$PKG.deb"
mkdir -p "$ROOT/DEBIAN" dist

# /usr/bin/noria : on fige l'interpréteur système (pas de « env python3 » qui pourrait viser un venv)
install -Dm755 noria.py "$ROOT/usr/bin/noria"
sed -i '1s|.*|#!/usr/bin/python3|' "$ROOT/usr/bin/noria"
install -Dm644 data/noria.desktop          "$ROOT/usr/share/applications/noria.desktop"
install -Dm644 data/noria-autostart.desktop "$ROOT/etc/xdg/autostart/noria.desktop"
install -Dm644 data/noria.svg              "$ROOT/usr/share/icons/hicolor/scalable/apps/noria.svg"
install -Dm644 LICENSE                      "$ROOT/usr/share/doc/noria/copyright"
install -Dm644 README.md                    "$ROOT/usr/share/doc/noria/README.md"

SIZE="$(du -sk "$ROOT/usr" "$ROOT/etc" | awk '{s+=$1} END {print s}')"
cat > "$ROOT/DEBIAN/control" <<CTL
Package: noria
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Installed-Size: $SIZE
Depends: python3 (>= 3.8), python3-gi, python3-gi-cairo, python3-cairo, gir1.2-gtk-3.0, gir1.2-gdkpixbuf-2.0, libx11-6
Recommends: xinput, libnotify-bin, libxtst6
Maintainer: fdcorp <271032986+fdcorp@users.noreply.github.com>
Description: Roue d'applications pour les boutons latéraux de la souris
 Noria transforme un bouton latéral de la souris (« suivant » ou « précédent »)
 en lanceur : on reste appuyé, une roue d'applications apparaît autour du
 curseur, on bouge vers l'appli voulue et on relâche pour la lancer.
 .
 Réglages graphiques (applis, position, taille, couleurs), démarrage automatique
 et détection du bouton. Nécessite une session X11 (Xorg).
CTL

cat > "$ROOT/DEBIAN/conffiles" <<CF
/etc/xdg/autostart/noria.desktop
CF

cat > "$ROOT/DEBIAN/prerm" <<'PRM'
#!/bin/sh
set -e
case "$1" in
  remove|purge)
    # arrête les démons Noria en cours (les réglages restent dans ~/.config/noria)
    pkill -f '^/usr/bin/python3 /usr/bin/noria --daemon' 2>/dev/null || true
    ;;
esac
exit 0
PRM
chmod 755 "$ROOT/DEBIAN/prerm"

find "$ROOT" -type d -exec chmod 755 {} +
dpkg-deb --root-owner-group --build "$ROOT" "dist/$PKG.deb" >/dev/null
echo "Paquet créé : dist/$PKG.deb ($(du -h "dist/$PKG.deb" | cut -f1))"
