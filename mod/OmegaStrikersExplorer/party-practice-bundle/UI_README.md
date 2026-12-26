# OSPlus Free Practice

For solo play or two players using the **same complete experimental
build**. This update uses Practice control protocol 2; an older build cannot
join its control session. Invite through the normal game party. No connection
setup is needed.

This is a private schema-20 candidate. It also updates the OSPlus emote
picker. Equipped slots appear first. Owned tiles and filters populate over
several frames. The installer backs up the shared scripts and refuses to
overwrite unrecognized versions. Keep your extracted installer for rollback.
Compare **buildId** in
`bundle-manifest.json` on both PCs: the host and guest must install the same
complete package. Paired acceptance is pending the friend test.

## Install on both PCs

This package extends OSPlus 0.4.1. Install the complete
[OSPlus 0.4.1 release](https://github.com/LuizinhoF/osplus/releases/tag/v0.4.1)
first if needed; the Practice installer does not upgrade the base mod.

1. Close Omega Strikers. Extract the **whole ZIP** into a normal folder.
2. On **Windows**, run `install.bat` there and confirm **Installed**.
   On **Linux with Proton**, follow the steps below. Keep the extracted
   folder for verification and rollback.
3. Launch through Steam. For two players, form a party and wait at Home on both PCs.
4. Solo players and party leaders can click **Free Practice** (**Treino livre**)
   above the mode selector on Home or beside the **Select Mode** heading.
   Either opens the range directly. Guests join automatically. The original **Practice** card
   still opens the game's own mode through Play.

Wait for the loading cover to clear. It prepares the catalog and selected striker.

### Linux with Steam Proton

The game and helper run inside the same Windows prefix. The new Linux
installer has been tested against temporary game directories. A real
Proton session still needs verification.

Keep the base OSPlus launch option `WINEDLLOVERRIDES="dwmapi=n,b" %command%`.
Use Python 3.8 or newer on a filesystem that supports hard links. Enable
OSPlus and BPModLoaderMod, disable Explorer and uninstall any previous
private Practice build with its own installer first. Close the game and
helper. Run these commands from the extracted folder, replacing the example
path with the game directory from Steam's **Browse local files**.

```sh
game="$HOME/.local/share/Steam/steamapps/common/OmegaStrikers"
python3 install-linux.py check --game "$game"
python3 install-linux.py install --game "$game"
python3 install-linux.py verify --game "$game"
```

Keep this exact package. To restore the original files after closing the
game and helper, run `python3 install-linux.py uninstall --game "$game"`
from the same directory with the same game path.

## Controls and catalog checks

Select your **portrait** to open **My striker**. Change your level or switch
teams above either tab. Use **Strikers** for character changes and
**Awakenings** to search by name or effect. Select **Equipped** to see just
the active ones. Picking a bot’s striker keeps the bot as the target until you
leave that picker or select your own portrait.

1. **Set up** pauses the host’s field. Select the map thumbnail to switch maps.
   Use **Field** for the map and Overtime. **Core** sets up a launch. **Library** opens
   the built-in drills and your saved setups. **Lineup** lets you move a
   participant, edit their level or choose **Edit bot**.
   Reset cooldowns and fill energy directly from the HUD. The host can
   also change other players' and bots' levels, choose a bot's character,
   respawn the Core, and toggle Overtime. Overtime boosts Core knockback
   on hits for both teams, including bots. The configured launch speed
   stays the same. Guests can change only their own player settings.
2. **Awakenings:** browse beyond the former two-item test list. Current native
   rotation entries appear first when the game supplies that information;
   remaining packaged awakenings are separate. Apply and remove several with
   different effects. Check actual ability behavior, then change character and
   repeat. A displayed icon alone does not prove the effect is working.
3. **Maps:** the six current arenas appear first, based on the official stats
   site's snapshot verified **September 26, 2026**: Ahten City, Atlas's Lab,
   Ai.Mi's App, Night Market, Inky's Splash Zone, and Gates of Obscura. Other
   packaged arenas and variants follow. This build carries a dated snapshot;
   it does not refresh map rotation automatically. Start with Music Stage →
   Oni Village → Ahten, then test the other
   variants individually. A packaged map is not yet evidence of complete
   Practice compatibility; stop at the first missing goal, obstacle or spawn.
4. **Shortcuts:** open the native Esc menu → Controls and find the Practice
   section. Bind a key or chord for Strikers, Awakenings, Maps, Set up,
   Edit bots or Drills. These start unbound. **Start setup** inherits the old
   Run bot rule binding. It starts the paused field and arms all configured
   bots. **Retry setup** restores your checkpoint. Both work on the field
   and inside Setup or Bots, outside text and combo inputs. **Stop all bots**
   stops their rules. Reset Cooldowns, Fill Energy, Respawn Core and
   Switch Team remain available. Switch Team defaults to Ctrl+F10. Bindings persist locally. Only the host
   controls shared objects, maps and drills. Check the shortcuts with
   menus closed, while entering chat, and after a map change. F6 stays reserved
   for diagnostics. F7 is available for an in-range binding.
5. **Existing settings:** check Max Energy and No Cooldowns, then turn both off.
   Repeated resets should not repeat full-energy or ultimate-ready chimes.
   Close Options with Esc and check normal single-click Strikes.

The old Ctrl+F11 awakening cycle is not part of this interface. Use the picker.
**Back** beside **X** returns one screen. For example, leave a bot’s
striker picker without selecting a replacement to return to the same bot.
**Move panel** switches the panel between the left and right edges.
**X** closes the whole panel. Changes you already made stay applied.

Esc cancels a placement first, then backs out one screen per press.
On the first screen Esc closes the editor. On the paused field,
Esc opens the game’s menu. You can use Controls or leave Practice without
starting a drill. Native Practice changes stay locked during setup.
When sending a direct message in a match, Enter belongs to the game's
conversation. Close it to use Enter for OSPlus chat again.

Check English and PT-BR labels, scrolling, selected values and Esc navigation.

## Bot actions

Open **Set up → Drills** or use your Drills shortcut. Choose a rival,
mark their starting position, then press **Start**.

- **Strike rally**. Pass the Core to the bot. It tries to send each new
  pass back to you as soon as Strike is available.
- **Read the angle**. Defend both sides of the goal. The bot waits 125 ms,
  then varies its return angle when it can still reach the Core. For either
  return drill, place your rival across a clear lane. To try the original one-shot return, switch to **Sequence**.
- **Dodge a Primary**. The bot aims at the host and tries one Primary
  500 ms after the host’s Strike. Adjust the delay under **When**.

Timing is subject to the game clock, range, cooldowns and native cast rules.
You can edit the bot before starting.

### Start, serve and retry

In **Set up → Core**, choose **Set position** and click a clear spot. Choose
**Set direction** and click where you want the Core to travel. Press Esc to
cancel a placement. Aiming a stationary Core sets its speed to 1000. Use
**−** or **+** for 100-unit steps, or enter 0–3000 units per second.
Zero holds the Core still. Without a marked direction a moving launch aims
for the opposing goal. **Reset** returns to a stationary map spawn.

**Start** saves the field and bot instructions for this attempt, then plays.
It supplies a missing Core for a bot drill. Free play without bots or a
launch can stay empty. If an effect prevents capture, free play resumes
without firing the drill. Wait for the field to clear and start again.

**Retry** returns to the last successful Start or Save. If you edited bot rules,
positions, levels, Overtime or the Core launch, choose **Discard & Retry** to
restore the previous setup. **Cancel** keeps your edits. Press **Start** to
play the edited version and make it the new starting point. Normal play never
requires confirmation. After changing participants, teams, strikers, awakenings
or the map, use **Start** to establish a compatible starting point.

**Retry · Play** briefly pauses the field while the host resets it. The Core
and bots resume automatically once the readiness checks pass. Switch to
**Retry · Pause** in Setup or Bots to wait for **Start**. The same choice applies to
buttons and shortcuts. Saving a lineup in **Saved setups** also updates
Retry for this session. If the field cannot be captured, the file still saves
and you can use **Start** once the field is clear. Export never changes Retry.

Retry clears bot cooldowns and refills their ability charges before they
act. Normal cooldowns still apply during each attempt. A dimmed Retry
needs a valid checkpoint. If health or bot skills are still recovering,
wait a moment and retry. The last checkpoint stays available after a clean reset
interruption. On Atlas's Lab and other arenas with independent goal barriers,
**Start** and **Retry** bring the barriers back and close both goals. You can
start the next drill while a goal is still opening.

On Gates of Obscura, Oni Village, all five Clarion variants, About Face
and Map Flipped, Retry keeps the map hazards live. Supported scenes still
require safe timing, including no active casts. Changing
maps clears the checkpoint and retains bot positions if space permits. If a
wall blocks a position, use **Move** to adjust the fallback spawn.
Guests can inspect the setup. The host controls the bots and trial. Both players must install the same complete candidate.

1. Open **Set up**, choose the bot's team, then **Add Bot**. Select a
   character and click a clear floor position. Esc cancels before spawning.
   You can place up to six bots. **Move** changes an existing bot’s position.
   Choose **Edit bot**. **Remove bot** is beside the selected bot's heading.
   Use **Reposition** to move it or expand its name for team and level.
   Click a step to edit it. Click the same step again to see just the sequence.
   Drag a step by its header. The empty space marks its old position and
   the line marks where it will land. Drop outside the list to cancel.
   You can also use **Up**, **Down** or the position field. **Undo**
   reverses the last change.
2. Choose **Action**: Strike, Primary, Secondary or Special. Choose **Aim**:
   the host's player, the Core, or a marked floor point. Add action, wait and movement steps. Native cooldowns and ability targeting still apply. This version
   performs a single press and refuses actions that require holding and releasing.
   If the game rejects a scripted cast, the host can see which bot, step and
   ability were blocked during the drill. Open **Edit bot** to adjust the step.
   For consecutive uses of the same ability, add a **Wait** long enough for
   its cooldown. A missed reactive Strike keeps the return drill armed.
3. Choose **When**: Start, after a delay, when the host uses a selected
   ability, **Core enters range**, or **Core about to leave**. Set reaction time
   in milliseconds. Entry rules wait for a fresh entry after arming; enabling
   them while the Core is already inside does not cast immediately. A delayed
   reaction can miss if the Core has already left.
4. For **Core about to leave**, set **Advance** in milliseconds. The bot aims
   toward the Core and predicts exit from its current motion. Redirects can
   change that prediction. The range uses the selected action's native aiming
   area and the Core's center. Unsupported targeting shapes show a clear
   limitation. Cooldowns and native ability acceptance still apply.
5. Choose **Reposition**, then click a valid spot on the arena floor. Choose
   **Mark Aim Point** to aim at a specific place. These modes consume the mouse
   click so it does not also Strike. Esc drops the draft and returns to editing.
6. Choose **Start**. The panel closes so you can act. Use
   **Retry setup** to repeat it without reopening the editor. A follow-up can wait up to five seconds for
   a prior cast to finish. A native rejection stops the sequence at that step.
7. **Stop all bots** cancels future rule actions. It does not rewind the scene or erase
   an ability that already fired. An unavailable target or an ability still on
   cooldown can prevent a cast; inspect the rule's status before trying again.

### Bot awakenings

While setting up, choose **Edit bot** and select **Awakenings**
beside **Reposition**. The name above the catalog identifies the bot.
Each bot opens on **All**. Use **Equipped** to check its build.
**Back** returns to the same bot and restores your own awakening filter. Your portrait still opens your own build. After a loadout
change, Start uses the current lineup for the next Retry point.

### Walking during a sequence

Select a Move step. **Next on arrival** waits for the bot to reach the
destination. Click it to switch to **Next while moving**. For a crossing
shot, pick a long walk, append **Wait** set to 300 ms, then **Strike**.
The wait starts when the walk begins. The bot tries to Strike 300 ms
later, even if it is still moving. A second Move waits for the first
walk to finish. Cast recovery, terrain and native movement still apply.

### Reactive Strike

Choose **Reactive Strike** to practice returns from a fixed position.
Changing modes keeps the sequence for later. Enter a reaction time from
0 to 1000 ms or adjust it in 25 ms steps. A late reaction can miss.

* **Return to me** aims at the host when the bot strikes.
* **Mix angles** varies the return to either side.
* **Read my movement** aims against the host’s lateral movement.

Press **Start**. Send the Core into reach from outside. The bot gets
one attempt for each fresh entry and stays ready for the next pass.
A Core already in reach must leave and come back. The Core appears when you start a bot drill. Try setting nearby bots to different delays.

Start with a bot Strike aimed toward you, then a simple projectile. Test a
delayed action and a reaction to your primary. Repeat each several times; check
that normal Strikes, UI input and character switching remain usable. In a shared
session, check that the guest sees the bot move and perform the same action,
while their own Sequence controls stay disabled. Finally change maps and exit
Practice: pending actions must not continue in the old arena or a normal match.

Retry restores the scene and sequences captured together at Start or Save. Hold/release
actions are guarded as unsupported. Abilities with alternate forms or multiple
recasts need individual compatibility checks; a reflected cast function alone
does not establish their behavior.

## Save a bot lineup or share it

Open **Set up → Saved setups** as the host. The newest changes appear
first. Search by setup name, creator, map or striker. Use the mouse wheel over the
results, the page buttons or Page Up and Page Down to browse. Open a row
to inspect its lineup. **Back** returns to the same search and page.

- **+ New setup** previews the bots on the field. Enter a name or leave
  it blank for an automatic name, then select **Save**. Existing saves
  from the three previous slots appear automatically.
- Select a bot in a saved setup to see its position, awakenings, trigger
  and first six steps. Longer sequences are saved in full.
- **Rename** changes only the name. **Update** replaces the saved lineup
  with the current one after confirmation. **Delete** removes the save
  from the library after confirmation and keeps a local recovery file.
- New v3 files include Core speed and any starting or aim points you set.
  Loading v1 or v2 keeps your current Core launch. Reused bots also
  keep their awakenings when loading v1.

Choose **Load** to apply a setup. If you already have bots, a Retry point
or a Core launch that would be replaced, choose **Replace lineup** or
**Cancel**. Confirming clears the previous Retry point. Bots with matching
strikers and teams are reused. The game removes extra bots and adds missing
ones in turn, leaving human players in place. If loading stops midway,
review the changes already applied before trying again.

### Sharing

Open a saved setup and choose **Share**. Review the setup and bot names
before confirming. **Copy code** puts the short code on your clipboard.
If clipboard access is unavailable, select the code and copy it manually.

Anyone with the code can see that version of the setup, including the bot
names and your player name. The server keeps that snapshot even if you
edit or delete your local save. Share an edited version to get a new code.

Paste a code into **Search setups** to preview it. Choose **Save copy**
to keep an independent copy in the same list, or **Load** to use it once.
Loading requires the map shown in the preview. Choose **Start** when ready.
Previewing and saving a copy leave your field and Retry point alone.

Your library works offline. Codes need a compatible OSPlus server, and
sharing requires your connected OSPlus profile. The snapshot excludes live
players, match state and hazard timing. There is no public listing.

## Map, multiplayer and cleanup checks

1. Give players and bots different characters, levels and awakenings; enable
   Overtime and spawn a Core. Change maps from the host. Confirm selections,
   levels, Overtime, bots and Core state after loading on both screens. Avoid
   attacks and new requests while the map loads.
2. Have the guest change their own level and use energy/cooldown controls.
   Confirm they cannot change another player, a bot, the arena or Overtime.
3. Check teams, nameplates, health bars, emotes, Strikes, abilities and sounds
   from both screens. Include X's ultimate → character change, Nao recasts,
   Rune's activation portal and Mako's secondary circle as regressions.
4. Use native Reset All and Quit Match, then select **Free Practice** again. Repeat a few
   controls and shortcuts. Old input helpers and pending requests must not
   affect the next session or ordinary matches.

## Searching from Practice

**Find match** uses real matchmaking. Only the host manages the search.
While searching, use **Free Practice** above the mode selector. The game disables
the mode picker during a search. A match assignment takes priority over Practice.
Stay available to play if the game finds a match. Test starting, stopping and
switching an available mode. When a match is found, follow the native flow;
Practice controls must stop issuing requests. A canceled handoff may return
players Home, where the **Free Practice** button should return.

## Report or restore

Stop at the first failure. Report the exact control/map/character and what each
player saw. Press **F6** on both PCs while it is present. On Linux, find
`practice.log` in the Practice folder above. On Windows, run
`collect-logs.bat` from the extracted folder. It creates a local ZIP containing
bounded Practice diagnostics and build identity; chat and game logs are
excluded. Nothing uploads automatically.

On Windows, close the game and run `uninstall.bat` to restore the previous shared files and
remove unchanged files owned by this test. Later player edits are preserved
and reported.

This private candidate still needs live acceptance.
Every newly listed arena, all awakening behaviors, and host/guest presentation
still require in-game checks. Late joining, host migration and three-player
coverage remain outside this test.
