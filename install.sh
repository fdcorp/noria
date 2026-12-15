#!/usr/bin/env bash
# Installe (ou désinstalle avec --uninstall) Noria pour l'utilisateur courant, sans droits root.
# Si tu préfères un vrai paquet : voir le fichier .deb (README.md).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HOME/.local/bin/noria"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS="$DATA/applications"
ICONS="$DATA/icons/hicolor/scalable/apps"
AUTO="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"

stop_daemon() {
  # arrête le démon (nouveau ou ancien nom) sans toucher aux fenêtres de réglages ni à ce script
  ps -eo pid,args | awk '$2 ~ /python3?$/ && $3 ~ /\/(noria|radial-launcher)(\.py)?$/ && ($4 == "--daemon" || $4 == "") {print $1}' \
    | xargs -r kill 2>/dev/null || true
}

refresh_caches() {
  command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t -f "$DATA/icons/hicolor" 2>/dev/null || true
  command -v update-desktop-database >/dev/null && update-desktop-database -q "$APPS" 2>/dev/null || true
}

remove_legacy() {  # ancien nom du programme : « radial-launcher »
  rm -f "$HOME/.local/bin/radial-launcher" "$APPS/radial-launcher-settings.desktop" "$AUTO/radial-launcher.desktop"
}

if [[ "${1:-}" == "--uninstall" ]]; then
  stop_daemon
  remove_legacy
  rm -f "$BIN" "$APPS/noria.desktop" "$APPS/noria-settings.desktop" "$ICONS/noria.svg" "$AUTO/noria.desktop"
  refresh_caches
  echo "Noria est désinstallé. (Ta config reste dans ~/.config/noria — supprime-la si tu veux.)"
  exit 0
fi

command -v python3 >/dev/null || { echo "python3 est requis." >&2; exit 1; }
python3 -c 'import gi; gi.require_version("Gtk","3.0"); import cairo' 2>/dev/null || {
  echo "Il manque des paquets. Installe-les avec :" >&2
  echo "  sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0" >&2
  exit 1
}

mkdir -p "$(dirname "$BIN")" "$APPS" "$ICONS" "$AUTO"
stop_daemon
remove_legacy
rm -f "$APPS/noria-settings.desktop"
install -m 755 "$HERE/noria.py" "$BIN"
install -m 644 "$HERE/data/noria.svg" "$ICONS/noria.svg"
sed "s|^Exec=noria\$|Exec=$BIN|" "$HERE/data/noria.desktop" > "$APPS/noria.desktop"
chmod 644 "$APPS/noria.desktop"
# démarrage automatique (sauf si l'utilisateur l'a désactivé dans les réglages)
if [[ ! -e "$AUTO/noria.desktop" ]] || ! grep -qi '^Hidden=true' "$AUTO/noria.desktop"; then
  sed "s|^Exec=noria --daemon\$|Exec=$BIN --daemon|" "$HERE/data/noria-autostart.desktop" > "$AUTO/noria.desktop"
fi
refresh_caches

if [[ "${NO_START:-0}" != "1" ]]; then
  sleep 0.3
  setsid -f "$BIN" --daemon >/dev/null 2>&1 < /dev/null
  echo "Noria est actif : reste appuyé sur le bouton « suivant » de ta souris."
fi
echo "Réglages : cherche « Noria » dans le menu des applications (ou : noria)."
echo "Il démarrera automatiquement à chaque ouverture de session."
