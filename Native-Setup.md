# Deck-U Native preview

Use only on trusted private Wi-Fi. Traffic including pairing codes is unencrypted. No port forwarding. The Windows host advertises its computer name every two seconds via UDP 8766. Use Start.bat --no-discovery to disable announcements. Control and video use TCP 8765.

1. Windows PC — Stop the old host. Extract the Windows archive and run Install-Windows.bat. It copies the host to LocalAppData, creates a Deck-U Host desktop shortcut and starts setup. Requires 64-bit Python 3.11–3.14. The virtual Xbox controller uses the retired ViGEmBus driver. Review the driver prompt before installing. Allow private networks only. Keep the host open.
2. SteamOS Desktop Mode — Extract the Deck archive, open its folder in Dolphin, right-click the background and choose Open Terminal Here. Run **bash Install-Native.sh**. It downloads Python dependencies from PyPI into an isolated user folder. Requires Python 3.10+ with venv, curl and a compatible pygame-ce wheel.
3. In Steam choose Games → Add a Non-Steam Game → Deck-U Native. Use this new entry in Gaming Mode. Enable Steam Input, choose Gamepad, then set the right trackpad behavior to As Mouse. Keep the other buttons and sticks mapped as a gamepad. Press A and move both sticks to check the input readout before connecting.
4. Select your PC when it appears, verify its address, then tap the ten characters from the PC console and Connect. If broadcasts are blocked, tap PC address and enter it manually. The app retries the selected address during a Wi-Fi drop. Restarting either app requires pairing again.
5. Check joy.cpl on Windows before starting a game. Trackpad aim converts relative mouse movement to right stick input. Press View and Menu together to release capture. Live view mirrors the selected PC monitor. Minimize depends on the desktop window manager. Use Quit in Gaming Mode.

This SDL preview is separate from the Chrome client. It relies on Steam Input and does not read raw touch sensors. Browser zoom and remappable touch buttons remain browser-only. Physical device testing is pending.
