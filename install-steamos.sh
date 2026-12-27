#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
app="$HOME/.local/share/deck-u-native"
apps="$HOME/.local/share/applications"
mkdir -p "$app" "$apps"
install -m 755 Deck-U "$app/Deck-U"
install -m 644 deck-u.svg "$app/"
cat > "$apps/deck-u-native.desktop" <<END
[Desktop Entry]
Type=Application
Name=Deck-U Native
Exec="$app/Deck-U"
Icon=$app/deck-u.svg
Terminal=false
Categories=Game;
END
chmod +x "$apps/deck-u-native.desktop"
if [[ ${1:-} != --install-only ]]; then
    exec "$app/Deck-U"
fi
