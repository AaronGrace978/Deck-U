# Deck-U
**New [SteamOS native preview and separate installers](Native-Setup.md)** — Use this path for SDL controls and automatic PC discovery. The browser setup below is still available.


Use your Steam Deck OLED as a wireless controller and touch display while a Windows PC runs your Steam game. The SteamOS client is a fullscreen browser app designed for the Deck's 1280×800 screen. Steam Input supplies the controls and Windows sees a virtual Xbox 360 controller.

**Experimental.** Use a trusted private home network. The session code, controller data and display stream travel unencrypted. Keep TCP 8765 off the public internet. The host listens on all IPv4 interfaces. Close private windows on the selected monitor before enabling Live view.

## Steam Deck OLED

1. Switch to Desktop Mode. Install Google Chrome or Chromium through Discover. Extract the project ZIP on the Deck.
2. Open the extracted folder in Dolphin. Right-click the folder background, choose **Open Terminal Here**, and run the following command as the normal Deck user.

   ```bash
   bash Install-Deck.sh
   ```

3. In desktop Steam, choose **Games → Add a Non-Steam Game** and select **Deck-U**. Restart Steam if the new entry hasn't appeared. Return to Gaming Mode.
4. Select Deck-U's controller icon and apply **Gamepad** under Templates. Launch Deck-U and tap **Controls**. Press A, move both sticks, squeeze both triggers and try the D-pad. You can do this before starting the PC host.
5. Choose four touch buttons and tap **Done**. Settings are stored locally when browser storage is available. The default dead zone is 0% because Steam Input can already filter drift. Increase it only if you see unwanted movement.

The installer copies the HTML and icon to `~/.local/share/deck-u` and writes `~/.local/share/applications/deck-u.desktop`. It prefers Chrome if both browsers are present. The shortcut requests read access to that app folder and the udev device database for this launch, and uses a dedicated browser profile. No sudo or Steam configuration edits are needed. To update, close Deck-U and rerun the installer. For a manual test, open Deck-U.html directly in Chrome. Desktop Mode may map the Deck to a keyboard and mouse.

## Windows PC

1. Use 64-bit Python 3.11–3.14. The launcher prefers 3.12. If needed, run `winget install --exact --id Python.Python.3.12 --scope user` in PowerShell and reopen PowerShell. Controller mode requires the retired [ViGEmBus driver](https://github.com/nefarius/ViGEmBus/releases). Review the driver before installing. The vgamepad package may offer an older bundled installer if detection fails. Avoid downgrading a working driver.
2. Extract the ZIP and double-click **Start.bat**. This installs Python packages in a local .venv. Allow network access on private networks only. Keep the console open. To test pairing and screen streaming without installing vgamepad or its driver, run `.\Start.bat --demo` from PowerShell in this folder.
3. On the Deck, enter the PC's LAN IPv4 address and session code. Use **Steam + X** for the keyboard. If several addresses appear, check the active Ethernet or Wi-Fi adapter in `ipconfig`. Allow local network access if prompted.
4. Tap **Connect** before launching your game. On Windows, press Win+R, enter `joy.cpl`, and check the Xbox controller's **Properties**. Close the Deck's input tester first. Check your game's rules for virtual controllers.
5. Launch the game on the PC. Press Ctrl+C in the host console when finished. Restarting the host creates a fresh pairing code.

## While playing

| Feature | How it works |
| --- | --- |
| Controller | Screen capture stays off. The OLED shows your current inputs against black. |
| Live view | Mirrors the first PC monitor at up to about 12 fps. Try borderless windowed mode if capture appears black. Use the PC display for fast gameplay. |
| Second monitor | Put a guide or map on an existing second display. Run `Start.bat --monitor 2` in Command Prompt from the extracted folder. Display numbering follows the capture library and may differ from Windows Settings. |
| Zoom | Tap a detail in Live view to magnify it 3×. Tap again to return. Touching the image changes zoom locally. |
| Controls | While the tester is open, the PC receives neutral input. Release buttons and sticks before closing. |
| Rear buttons | Use Steam Input to bind L4, L5, R4 and R5 to standard gamepad inputs. You can also try mapping gyro to the right stick through Steam Input. |

**Touch only?** Press A with Deck-U in focus. Check that you launched the installed shortcut through Steam and applied the Gamepad template. If the shortcut was added manually, verify the launch options include the Flatpak permissions from the installed desktop file.

**Connection dropped?** Hiding the page disconnects it. The host releases inputs on disconnect or after 600 ms without input. Tap Connect again with the same code while the host is running. It keeps the same virtual controller until the host exits. Only one client can pair at a time.

Deck-U does not create a virtual monitor or automatically extract inventory or map data. It sends standard browser gamepad inputs. Native gyro and trackpad data, rumble, audio and Steam Controller identity are outside this version.

## Development and validation

With Python 3.12 and websockets 16 installed, run `python -m unittest -v` for input mapping, pairing, invalid packets, display selection, timeout and reconnect tests. For the UI test install Pillow, Playwright and Chromium, then run `python smoke.py` from this directory. It uses a simulated gamepad and image, the HTML loaded in memory, and a real loopback WebSocket server. Run `python host.py --demo` with websockets, mss and Pillow for a screen-only host without loading vgamepad.

Physical Steam Deck OLED, SteamOS Flatpak launch, Windows driver and in-game testing are pending.
