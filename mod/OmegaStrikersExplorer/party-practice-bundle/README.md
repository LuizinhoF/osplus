# OSPlus Practice C1 — private Windows test

This file is the legacy C1 player protocol. Current UI builds have a different
`README.md` covering Setup → bot Rules and programmable Run / Arm and Stop
shortcuts. Their protocol is maintained as `UI_README.md` in the repository.

This experiment adds one-player entry to the shared Practice host, plus team,
camera and two-awakening test controls. The preceding r5 build passed two-player
joining, shared play, character switching, exit/reentry and early cancellation.
These new configuration controls still need gameplay validation. They are
enabled only when you are alone in Practice.

## Install

Close Omega Strikers. Right-click the ZIP and choose **Extract All** or
**Extract to**. Open the extracted folder and double-click `install.bat` there.
Running it inside WinRAR can extract only that file and omit its companions.
Wait for **Installed** before opening the game. If installation fails, keep
`last-install-result.txt` from that extracted folder for diagnosis.

The installer finds Steam and preserves the previous test configuration.
Keep the extracted folder for removal. No VPN, router changes, port forwarding,
IP addresses or separately launched connection app are needed.

## Test alone

Keep matchmaking idle and stay alone in your native party for this test.

1. From Home, press **F7 once** and wait for Practice. Check movement and Strikes.
   Press **F6** to record the baseline.
2. Press **Ctrl+F10** to switch teams. Check that your spawn and goal are on the
   left of your view, and that movement/aiming still match your inputs. Repeat
   the switch and press **F6**. Check that the camera keeps normal Practice zoom.
3. Press **Ctrl+F11** to cycle through **Built Different**, **Rapid Fire**,
   **both**, then your original awakening list. Pause between presses to check
   character size and the primary ability's cooldown. Watch the native icons if
   visible. **Ctrl+Shift+F11** restores the original list directly. Press **F6**
   after changes. Test a second cycle for effects accumulating unexpectedly.
4. With a preset active, switch character through Practice settings, try
   **Reset All**, and switch teams again. Check which effects persist and record
   the state with **F6**. Press **F9** if you want to spawn a Core.
5. Press **F8** to return Home, then **F7** to reenter. Check the starting team,
   camera and awakening baseline. Finally try F7 then F8 about one second later
   from Home, followed by one more entry.

These are temporary test hotkeys. The finished selector and its navigation
are not part of this build. Report what changed and any missing behavior; an
on-screen icon alone does not prove that an awakening changed gameplay.
If a configuration change reports an error, return Home and reenter before
trying another change. Do not reconnect another player to this configuration
test. Reconnect after team switching and remote configuration are unverified.

## Scope

This uses the same hosted Practice route whether one or more players enter.
Automatic two-player joining remains present, but the new team/awakening
controls deliberately reject multi-player sessions until a separate test.
The full catalog selector, map switching, playing during queue and complete
integration of the original solo presentation/orb/cosmetic helpers remain
unfinished. The original solo files and successful r5 archive are preserved.

## Remove and restore

Close Omega Strikers and double-click `uninstall.bat` from this folder.
The installer restores prior test enablement and removes only its own unchanged
files. Later edits are kept and reported as conflicts rather than overwritten.

Diagnostics remain on your computer under `%LOCALAPPDATA%\OSPlus\PartyPractice`.
Do not include that folder when sharing the installer. To open it, press
**Windows + R**, paste that path and press Enter. It is separate from the game
installation; the installed add-on is `Mods\OSPlusPartyPractice`, beside OSPlus.
