# Deck-U · Windows + Steam Deck OLED

An experimental Wi-Fi gamepad and companion display. Your PC runs the Steam game. The Deck sends standard controller input to a virtual Xbox 360 pad. No Steam account credentials required.

## Windows PC

1. Install 64-bit Python 3.12 with the Python launcher. Install [ViGEmBus](https://github.com/nefarius/ViGEmBus/releases) from its official releases if you accept using a retired virtual controller driver. The vgamepad package can prompt for an older bundled installer if detection fails. Avoid downgrading an existing driver.
2. Extract the ZIP and double-click Start.bat. It installs Python dependencies in .venv. Allow network access on private networks only. Keep this console open. Use the Wi-Fi or Ethernet IPv4 address from ipconfig if several appear.
3. Pair before starting the game. Check Windows with Win+R → joy.cpl → Xbox controller → Properties. Test sticks, D-pad, triggers and buttons. Then launch the game in Steam. Check the game's rules for virtual controller support.

## Steam Deck OLED

1. In Desktop Mode install Google Chrome from Discover. Copy Deck-U.html to Downloads and open it locally in Chrome. Use the same trusted home network as the PC.
2. Enter the PC IPv4 address and session code. Allow local network access if prompted. Press A. If Touch only remains, try holding the Deck's Menu button for about a second to switch desktop controls to gamepad mode, or use Gaming Mode below.
3. For Gaming Mode, grant Chrome access to the controller in Konsole with the following command. This gives Chrome read access to udev device information.

        flatpak override --user --filesystem=/run/udev:ro com.google.Chrome

   Add Chrome as a non-Steam game, rename its shortcut Deck-U and append the following to its existing launch options after a space. Keep the original Flatpak arguments. Select the Gamepad layout in Steam Input.

        --app=file:///home/deck/Downloads/Deck-U.html --start-fullscreen

4. Controller stops screen capture. Live view shows monitor 1 at up to about 12 fps. Tap a point to enlarge it 3× and tap again to return. Use borderless windowed mode if capture appears black. View, Menu, X and A are touch buttons. Use the PC screen for fast gameplay. Closing or hiding the client disconnects it. Stop the PC host with Ctrl+C.

## Limits and privacy

One Deck per session. TCP 8765 listens on all IPv4 interfaces. Traffic including the session code and entire first display is unencrypted. Use only on a trusted private LAN, never forward the port, and restart the host to rotate the code. Close sensitive windows before streaming.

Standard browser gamepad mappings only. Assign back buttons to standard inputs via Steam Input. No independent gyro, trackpad mouse, rumble, audio, game telemetry or native Steam Controller identity. Browser and SteamOS shortcuts may intercept buttons. Hardware validation is pending.

## Development

Run python host.py --demo for a display test without a virtual controller. On Linux with Chromium at /usr/bin/chromium, install websockets 16, Pillow and Playwright and run python smoke.py from this directory. It loads the HTML in memory and uses a synthetic frame with the real local WebSocket server.
