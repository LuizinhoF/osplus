# OSPlus

OSPlus is a community-maintained mod for Omega Strikers. It adds community
features that install alongside the game and can be updated without replacing
your whole game install.

## Install

Close Omega Strikers and download the [latest release](https://github.com/LuizinhoF/osplus/releases/latest).

- **Windows** — Open `OSPlus-Setup.exe`, check the Steam folder and choose **Install**.
  If you use the ZIP, extract it and open `OSPlus Setup.exe` inside. Earlier releases use `install.bat`.
- **Linux / Steam Deck** — Extract `OSPlus.zip` and run `bash install.sh`.

Linux / Steam Deck users must also set this Omega Strikers Steam Launch Option:

```text
WINEDLLOVERRIDES="dwmapi=n,b" %command%
```

## Free Practice

Choose **Free Practice** at Home, including while queued. In **Find match**,
pick **Goalie**, **Forward** or **Flex** and choose a mode to start a real
search. Open the queue badge to cancel. The original **Practice** mode remains
available. Press **F8** to show the controls. If F8 is taken, check **F9**
or **Esc → Controls → Practice controls**. While the controls are hidden,
clicks pass through to the arena.

For a first drill, open **Set up → Drills → Read the angle**, place an
opponent, press **Start** and pass them the Core. **Retry** repeats the
setup. Use **Save** in the editor to keep a lineup or **Set up → Saved**
to load a setup or preview a shared code.

See [what changed in 0.5.2](docs/releases/0.5.2-patch-notes.md) and the
[Free Practice introduction](docs/releases/0.5.0-patch-notes.md) for the experimental two-player mode.
See [Free Practice controls and sharing](docs/features/party-practice.md) for setup codes and what gets shared.

## In-match chat

Press `Enter` during a match to open chat. The selected recipient appears
beside the input:

- Players can switch between **Team** and **All** with `Tab` or `Shift+Tab`.
- Spectators can switch between **All**, **Team 1**, and **Team 2**.
- Press `Escape`, or click outside the chat, to close it without sending.

The expanded chat also shows which players are currently connected to OSPlus.

## Update

Close the game first.

- **Windows** — Download the latest `OSPlus-Setup.exe` and choose **Update**.
  The older `update.bat` also works from an extracted package.
- **Linux / Steam Deck** — Run `bash update.sh` from the extracted package.

## Uninstall

Use the package for your installed version.

- **Windows** — Open Setup again and choose **Uninstall**. On older versions use `uninstall.bat`.
- **Linux / Steam Deck** — Run `bash uninstall.sh` from the extracted package.

The uninstaller removes OSPlus files and asks before removing shared UE4SS
files, because another mod may also be using them.

## Troubleshooting

If OSPlus does not load:

- Re-run the installer from the latest release.
- On Linux / Steam Deck, confirm the launch option is set exactly as shown
  above.
- Restart Omega Strikers after installing or updating.
