=====================================
 OSPlus - Omega Strikers Mod Platform
=====================================

OSPlus adds Free Practice, in-match chat and emote controls to Omega Strikers.
Close the game and wait for OSPlus to exit before installing or updating.
If you previously installed a private Practice add-on, use the add-on's
uninstaller first. Keep your saved setups and other local data.

After an Omega Strikers update, the installer may warn that the new build
hasn't been tested yet. Installation continues automatically. If it stops
on steam_api64.dll, check for an OSPlus update. Free Practice needs a
compatible Steam library supplied by the game.

FREE PRACTICE
-------------

  1. Select Free Practice at Home. You can enter while in queue.
  2. Use your portrait for your striker and Set up to edit the field.
  3. Try Drills or add a bot. Start remembers the setup. Retry repeats it.
  4. Set up > Saved setups lets you save or load a lineup. Sharing needs the
     OSPlus service. Confirm Share to send a snapshot. Anyone with the
     code can see it, including your player name and the bot names.
     Local deletion does not take down an online snapshot.
  5. Paste a code into search to preview it. Save copy keeps it offline.
     To load the lineup, switch to the map shown in the preview first.
  6. For experimental two-player sessions, use the same version and form
     a party before the leader opens Free Practice. The guest joins
     automatically. Find match starts a real matchmaking search.
  7. Bots support single-press abilities. Some map hazards continue
     through Retry. Check the message above the field when setting up.

INSTALL - WINDOWS
-----------------

  1. Open OSPlus-Setup.exe from the release page. If you downloaded
     OSPlus.zip instead, extract it and open OSPlus Setup.exe inside.
  2. Check the detected Omega Strikers folder. If needed, browse to
     the OmegaStrikers folder in your Steam library.
  3. Choose Install or Update. Keep Setup for later removal.

If your game already uses a different UE4SS.dll, Setup waits for you to
choose. Go Back to leave everything unchanged.

  - Replace UE4SS saves the original DLL under OSPlus-backups in the game
    folder and installs the tested version. Other mods may crash or stop
    working. Keep the backup in case you need to restore the original.
  - Install OSPlus only keeps a newer or unidentified UE4SS build. OSPlus
    may be unstable or crash the game. This option registers OSPlus in
    Mods\mods.txt and needs your existing BPModLoaderMod and UEHelpers.
    It is unavailable for a known older build.

If Setup finds older OSPlus files or conflicting Free Practice packages,
it may ask you to review them together.
Choose "Back up & install" to keep a copy in the game's OSPlus-backups
folder and continue. Choose Back to leave the files unchanged.
You don't need to install 0.4.1 first. On Linux or Steam Deck, confirm
the backup in the terminal. This is separate from private Practice
builds, which still need their own uninstaller.


INSTALL - LINUX / STEAM DECK
----------------------------

  Requires Python 3.8 or newer.

  1. Extract this zip somewhere
  2. Open a terminal in the extracted folder
  3. Run:

       bash install.sh

The Linux installer auto-detects normal Steam and Flatpak Steam library
locations, then installs the same UE4SS + OSPlus files into the Proton
game folder. If auto-detection fails, it asks for the OmegaStrikers path.

After installing, set this Steam Launch Option for Omega Strikers:

  WINEDLLOVERRIDES="dwmapi=n,b" %command%

This tells Proton to load OSPlus's local dwmapi.dll proxy so UE4SS starts,
instead of using Wine's builtin dwmapi implementation.

Omega Strikers runs as a Windows game under Proton, so OSPlus currently
launches the Windows sidecar inside that same compatibility layer. This
keeps the file-IPC path shared with the Lua mod. A native Linux sidecar is
a separate future packaging step, not required for this installer path.


USAGE
-----

  1. Launch Omega Strikers normally (from Steam)
  2. Join a match
  3. Press ENTER to open the chat box
  4. Press TAB or SHIFT+TAB to change who will receive the message
  5. Type your message and press ENTER to send
  6. Press ESCAPE, or click outside chat, to close without sending

Players can choose Team or All. Spectators can choose All, Team 1, or Team 2.
The expanded chat shows which players are currently connected to OSPlus.

Chat only appears during matches. The sidecar (relay client) starts
automatically with the game and shuts down when you close the game.


CONFIG
------

OSPlus ships pointing at the public OSPlus relay:

  wss://play-osplus.duckdns.org

You don't need to change anything to chat with other OSPlus users.

If you want to run your own relay (closed group, LAN, dev), edit:

  <game>\Binaries\Win64\Mods\OSPlus\sidecar\config.json

  {
    "relay_url": "wss://your-server.example.com",
    "update_url": "https://your-server.example.com/updates/latest"
  }

If update_url is omitted, OSPlus derives it from relay_url automatically.
Use wss:// (TLS) for anything reachable over the internet. ws:// is
fine for localhost / LAN testing only.


TROUBLESHOOTING
---------------

Other mods stopped working after replacing UE4SS?
  - Close the game. Uninstall OSPlus with both cleanup boxes unchecked.
    Find the backup folder shown by Setup. Copy the original UE4SS.dll
    back to the same relative path in your game folder. Leave mods.txt
    and settings alone so you keep later changes.

Setup reports a damaged installer?
  - Download OSPlus-Setup.exe again from the OSPlus release page.

Chat not appearing?
  - Close the game and use Reinstall in Setup or run bash install.sh.
  - On Linux/Steam Deck, confirm the launch option is set:
      WINEDLLOVERRIDES="dwmapi=n,b" %command%
  - Check that OSPlus is listed in:
      <game>\Binaries\Win64\Mods\mods.txt   with " : 1" at the end
  - Restart the game

Game won't launch / crashes on startup?
  - Check whether your security software blocked a file. Verify that
    you downloaded OSPlus.zip from the official release page.
  - Make sure Visual C++ Redistributable 2015-2022 (x64) is installed:
      https://aka.ms/vs/17/release/vc_redist.x64.exe

Messages not sending?
  - Check that config.json has the correct relay server address
  - Make sure the relay server is reachable
  - Check your firewall isn't blocking OSPlus.exe
  - On Linux/Steam Deck, check the Proton prefix logs under:
      <steam-library>/steamapps/compatdata/<appid>/pfx/drive_c/users/steamuser/AppData/Local/OSPlus


UNINSTALL
---------

Windows:

  Open Setup again and choose Uninstall. Leave both boxes unchecked
  to keep shared UE4SS files and local data.

Linux / Steam Deck:

  From the extracted folder, run:

    bash uninstall.sh

Close Omega Strikers and let both helpers exit first. Run the uninstaller
from the version you installed. It removes OSPlus and Free Practice
together. Keep UE4SS if another mod uses it. Keep local data to preserve
your saved setups, shortcuts and account token.


UPDATE
------

OSPlus releases now live on GitHub:

  https://github.com/LuizinhoF/osplus/releases/latest

When the game detects a newer stable release, it plays one quiet cue and shows
a compact notice in the Home Hub. The notice is informational only: it never
blocks play, downloads files, closes the game, or installs the update for you.

Windows:

  Download the latest OSPlus-Setup.exe and choose Update.

Linux / Steam Deck:

  From the extracted folder, run:

    bash update.sh

The update scripts (update.sh and the older Windows update.bat) download
OSPlus.zip from GitHub Releases and run the installer. Close the game
before updating. Keep a copy of the new package for removal.


CREDITS
-------

OSPlus ships UE4SS v3.0.1 (https://github.com/UE4SS-RE/RE-UE4SS)
under its MIT license. See UE4SS-LICENSE.txt (deployed alongside UE4SS.dll).
