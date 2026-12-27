#!/bin/bash
set -eu
cd "$(dirname "$0")"
app="$HOME/.local/share/deck-u-native"
apps="$HOME/.local/share/applications"
mkdir -p "$app" "$apps"
python3 -m venv --without-pip "$app/env"
tmp=$(mktemp -d)
wheel="$tmp/pip.whl"
url=$(python3 -c 'import urllib.request,json;print(next(i["url"] for i in json.load(urllib.request.urlopen("https://pypi.org/pypi/pip/25.3/json"))["urls"] if i["filename"].endswith(".whl")))')
curl -fsSL "$url" -o "$wheel"
echo "9655943313a94722b7774661c21049070f6bbb0a1516bf02f7c8d5d9201514cd  $wheel" | sha256sum -c -
PYTHONPATH="$wheel" "$app/env/bin/python" -m pip install --only-binary=:all: pygame-ce==2.5.6 websockets==16.0
install -m644 native.py pairing.py deck-u.svg "$app/"
cat > "$apps/deck-u-native.desktop" <<END
[Desktop Entry]
Type=Application
Name=Deck-U Native
Exec="$app/env/bin/python" "$app/native.py"
Icon=$app/deck-u.svg
Terminal=false
Categories=Game;
END
chmod +x "$apps/deck-u-native.desktop"
echo "Add Deck-U Native in Steam as a non-Steam game."
