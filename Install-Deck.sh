#!/usr/bin/env bash
# Run as the Deck user in SteamOS Desktop Mode.
set -euo pipefail
cd -- "$(dirname -- "$0")"

if ! command -v flatpak >/dev/null; then
    echo 'Run this installer on your Steam Deck in Desktop Mode.' >&2
    exit 1
fi
if flatpak info com.google.Chrome >/dev/null 2>&1; then
    browser=com.google.Chrome
elif flatpak info org.chromium.Chromium >/dev/null 2>&1; then
    browser=org.chromium.Chromium
else
    echo 'Install Google Chrome or Chromium from Discover, then run this again.' >&2
    exit 1
fi

# Keep the Exec line compatible with Steam's desktop shortcut importer.
if [[ ! $HOME =~ ^/[a-zA-Z0-9_./-]+$ ]]; then
    echo 'Unsupported home path. Use the manual setup in README.md.' >&2
    exit 1
fi
app="$HOME/.local/share/deck-u"
apps="$HOME/.local/share/applications"
mkdir -p "$app" "$apps"
install -m 644 Deck-U.html deck-u.svg "$app/"
cat > "$apps/deck-u.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Deck-U
Comment=Wireless controller and touch display for a Windows PC
Categories=Game;
Terminal=false
Icon=$app/deck-u.svg
Exec=/usr/bin/flatpak run --filesystem=/run/udev:ro --filesystem=$app:ro $browser --user-data-dir=$HOME/.var/app/$browser/config/deck-u --app=file://$app/Deck-U.html --start-fullscreen --no-first-run --no-default-browser-check
DESKTOP
chmod 755 "$apps/deck-u.desktop"
echo 'Installed Deck-U. In Steam choose Games > Add a Non-Steam Game, select Deck-U, then use the Gamepad layout.'
