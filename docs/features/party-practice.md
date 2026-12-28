# Free Practice

Free Practice is a place to warm up while waiting for a match and a lab for
testing striker interactions, defending shots and practicing Strike duels.
Open **Free Practice** from Home or **Select Mode** and start playing. An
eligible search can continue in the background. **Find match** lets players
queue from the field. A native match assignment always takes priority.

**Multiplayer is experimental.**

## The experience we want

- **A quick warm-up takes no preparation.** Leave the whole arena available
  for aiming. Keep common actions, Friends and queue status within reach.
- **Give each attempt a purpose.** Let players vary one angle, ability or
  timing, see what the bot actually did and repeat without reopening menus.
  A blocked action should identify the bot, step and reason.
- **Protect the player's work.** Keep accepted placements and sequences
  through cancellation. Ask before discarding edits or replacing a lineup.
  A long setup should be as easy to revisit as a single return drill.
- **Protect the feel of play.** Use native movement, contact, abilities and
  presentation. Prepare assets in bounded batches, refresh UI when state
  changes and keep idle bots out of background world scans. Judge success
  by whether the player can answer a gameplay question and get into a match.

## Practice interaction contract

During play, OSPlus hides its buttons and lets mouse clicks pass through
the whole Practice overlay. A brief hint shows the key for **Practice
controls**. Queue status stays readable even when the native banner is
absent. Neither the hint nor the status accepts clicks.

Press **F8** to show the controls and press it again to hide them.
On a new or upgraded profile, an existing binding takes priority and
Practice tries **F9** if F8 is taken. Rebind or clear **Practice controls**
under **Esc → Controls**. If neither default is free or the player clears
the binding, the hint points to that setting. Other shortcuts still work
while the buttons are hidden.

| Player goal | Where to go |
|---|---|
| Warm up while queued | Use **Free Practice** on Home when search disables the mode picker. The native Practice card, role and Play controls keep their original behavior. |
| Change a build | Open **My striker** from the portrait for character, level, team and awakenings. |
| Change the arena | Open **Set up → Arena** for the map, Overtime and Core launch. Use **Bots**, **Drills** and **Saved** to prepare a lineup. Maps and awakenings show the current rotation first. |
| Repeat common actions | Use the field controls for cooldowns, energy and Core respawn. Bind menu and trial shortcuts in **Esc → Controls**. **Start setup** inherits the old bot-rule binding. |
| Find a match | Choose **Goalie**, **Flex** or **Forward** in **Find match** before picking a mode. While searching, open the queue badge to stop or change the search. The panel closes once matchmaking confirms the change. |
| Check who is around | **Friends** opens the native list without changing the pause. |

While play continues, using a quick action or closing a panel hides the
buttons again. They stay available during a setup pause. You can move and
use keyboard abilities in **My striker** and **Find match**.
Click **Search** to type. Press **Enter** or click another control to resume
keyboard play. **Esc** still backs out of the panel. **Set up** and bot editing
keep their existing keyboard controls.

The [public entry point](../../mod/OSPlus/practice_main.lua) loads the
[session controller](../../mod/OmegaStrikersExplorer/scripts/party_practice.lua).
See [Home and queue handling](../../mod/OmegaStrikersExplorer/scripts/party_practice_queue.lua)
and [shortcut ownership](../../mod/OSPlus/scripts/practice_hotkeys.lua).
The old F7 entry shortcut and private F6 trace are absent from the public flow.

When the queue service and the native menu disagree, **Checking queue…**
keeps controls locked until they agree. A late confirmation clears the timeout
for the same request without starting another search. If a mode switch stops
the previous search and cannot start its replacement, the panel says so.

### Who controls a shared session

Use matching releases and form a party at Home. The leader enters and guests
follow automatically. Start validation with two players. The host controls
pause, Start, Retry, bots, map, Core, Overtime and other participants' levels.
Each player sets their own preferred role. Only the party leader starts,
changes or cancels a search. Guests can inspect the setup, change their
own permitted settings and use personal resource controls. Native initialization can temporarily
block changes during a shared pause. Buttons and shortcuts apply the same
[ownership checks](../../mod/OmegaStrikersExplorer/scripts/local_practice_controls.lua).

### Build a drill

**Set up** pauses the current scene. Closing the panel leaves it paused.
Character or map changes and native bot creation, replacement or removal may
briefly release the pause during preparation. **Add bot** lets the host choose
team, striker and floor position for up to six bots. **Edit bot** groups level,
team, awakenings and behavior. To remove a bot, select it in **Bots** and click
the **X** on its card. **Undo removal** appears above the lineup, even if
you removed the last bot. It brings back the most recently removed bot with
its position and edits from the moment you removed it. Undo up to six
removals in reverse order before committing a new checkpoint, finishing
a Retry, replacing the lineup or changing arenas.

Placing a bot, waypoint, aim point or Core
folds the editor and shows the proposed change on the field. Esc cancels the
draft. Finish placement before starting or retrying. Changing maps clears
the checkpoint and keeps bot positions where space permits. Use **Move**
to adjust a fallback spawn.

**Drills** offers editable starting points. Choose an opponent and confirm its
position to apply the selected [drill](../../mod/OSPlus/scripts/practice_bot_ui.lua).
Closing the editor after placement lets the bot finish loading. Start and
Retry wait for the bot's instructions. A failed setup reports the problem
without reopening the editor.

- **Strike rally** tries a return toward the host each time the Core enters Strike range.
- **Read the angle** varies the return after 125 ms if the Core remains in range.
- **Dodge a Primary** waits for the host's first committed Strike, then attempts
  one Primary aimed at the host after 500 ms. Change the delay under **When**.

**Reactive Strike** holds position and tries one return per fresh entry.
Adjust aim and reaction time from 0 to 1,000 ms. Switching modes keeps the
bot's **Sequence**. Sequences combine actions, waits and walks. **When**
sets the trigger for the whole sequence. Start it
immediately, after a delay, on a host ability, on Core entry or just before
a predicted exit. Entry needs a fresh crossing. Deflections can change the
predicted exit. Choose the triggering ability's range separately from step aim.
**Aim · Core** tells the bot where to aim. Select the Strike step to see
when it runs. To strike after a specific delay, insert a wait before it.

**Wait for arrival** is checked by default on a Move. For a crossing shot,
add **Move → Wait 300 ms → Strike** and uncheck **Wait for arrival** on the Move.
The timer starts as the bot begins walking. Two Moves always run in order.
Collision, range, targeting, cast recovery and
cooldowns still apply. The [sequence controller](../../mod/OmegaStrikersExplorer/scripts/party_practice_bot_rules.lua)
rechecks blocked follow-ups after 40, 80 and then at most every 120 ms
of game time for up to five seconds. It never repeats an accepted command.
A blocked route, rejected command, lost target or timeout can stop a sequence.

### Start and Retry

- **Core** sets a floor position, direction and speed from 0 to 3,000 units
  per second. Zero holds the Core still. Aiming from rest sets 1,000. Without
  a marked direction a moving launch aims toward the opposing goal.
- **Start** captures a new session checkpoint from the field, launch and bot
  instructions. On arenas with independent goal barriers, Start closes the
  gates and restores every barrier before play resumes, even if the previous
  shot was still opening a goal. A bot drill prepares a missing Core. The
  checkpoint replaces the previous one on successful resume and initial dispatch.
  If capture fails, the prior checkpoint survives and free play can resume
  with bots disarmed.
- **Retry** restores supported participants, Core motion, bot instructions,
  goal barriers and hazard phases. The host clears bot cooldowns and refills
  charges before rearming. Both modes hold the field while the host restores
  the setup and checks the terrain, participants and Core on separate frames.
  **Retry · Play** verifies the prepared instructions and resumes the Core
  and bots together. **Retry · Pause** keeps bots disarmed while the host
  edits the restored setup. Start rechecks participant readiness before play.
  A failed restore stops playback.
- **Discard & Retry** asks before replacing edited behavior, placement, level,
  Overtime or launch settings. The prompt previews up to two affected bots
  or settings. For a timing change, it shows the current value followed by
  the value Retry will restore. Cancel keeps those edits. A further edit or
  a different Retry mode requires fresh confirmation. Routine movement and
  earned levels need no confirmation. If you removed bots from the last
  run, the preview names the bots that Retry will bring back. Confirm to
  recreate them with their original instructions and starting positions.
  **Start** instead keeps the current lineup. Neither action changes the saved
  library. Other roster changes, teams, strikers, awakenings and map changes
  still require a new Start.

### Saved setups

In **Arena** or **Bots**, choose **Save** (**Salvar**) in the header
to go straight to the current lineup and name field. Enter a name or leave it
blank for an automatic name. Confirm **Save** to create a new entry. Back
returns to the editor you came from. To replace an existing entry, open it in
**Saved** and choose **Update**.

The host's Save button lights up when at least one bot is ready, all lineup
changes have finished and the bots or Core launch differ from the last saved
or loaded setup. Playing a drill, earning levels, changing Retry mode and
editing human players leave that comparison alone. Canceling the preview or
a failed write keeps the edits available to save.

**Set up → Saved** keeps named lineups across sessions. The six most
recent changes appear on the first page. Search by name, creator, map or
striker and browse by wheel, page buttons or Page Up/Down. Back preserves
the query and page. The original three save files remain readable.

The library builds its search index in `PracticeLibrary.tsv` from the portable
files. It searches in memory, loads art for the visible page and reads the
selected file on opening details. Writes check the previous contents and
keep recovery files.

- **Save** records the bots and Core launch in v3. A successful write also tries to
  capture a session checkpoint. The file survives a refused checkpoint.
  Portable files omit live participant and timer state. Older v1 and v2
  lineups keep the current launch. See the [file format and library](../../mod/OSPlus/scripts/practice_presets.lua).
- **Preview** shows the arena and lineup. Expand a bot for position, awakenings,
  trigger and its first six steps. Longer sequences remain intact.
- **Switch map** (**Trocar mapa**) replaces Load for a known setup on another
  arena. The host confirms before losing a Retry point or custom launch, or
  moving a lineup. Once the new arena is ready, the same preview reopens
  while paused. A shared code needs only one lookup. A changed local file
  returns the player to the library. New input or match assignment takes
  priority. Switching maps alone never applies the previewed lineup.
- **Load** requires the matching map and confirmation before replacing bots or
  a checkpoint. The [loader](../../mod/OSPlus/scripts/practice_preset_ui.lua)
  checks the roster and each bot's cast state, then reuses compatible bots.
  Humans are never removed.
  Closing during a load stops subsequent steps. Native changes already
  underway can finish. Loading leaves the field paused.
- **Share** sends a saved snapshot after confirmation. Anyone with the code
  can read it, including player and bot names. Deleting a local copy leaves
  the server copy available. Paste a code into search to preview it.
  **Save copy** adds a credited local entry. Renaming keeps the credit.
  Replacing the lineup from the field clears it. Sharing, saving a copy, renaming and
  deleting leave the current checkpoint alone. See the [relay contract](../architecture/relay.md#shared-practice-setups).

## Limits and remaining checks

**Known gameplay limits.** Bots support single presses. Hold-and-release
abilities and automatic routing around obstacles remain unsupported. Forms,
buffs and persistent creations fall outside the reset contract. Barriers
linked to arena hazards still require support for the linked hazard.
[Hazard handling](../../mod/OmegaStrikersExplorer/scripts/party_practice_scenario_hazards.lua)
keeps native cycles running on Gates of Obscura, Oni Village, all five Clarion
variants, About Face and Map Flipped. See the [published issues](../releases/0.5.0-patch-notes.md#english).

For live input checks, aim and click through each former button position,
the hint and the queue timer. Repeat after using a quick action, closing
Friends and starting a setup. Verify that a rebound key opens the controls,
that native chat and settings keep focus and that both players can reach
their permitted controls during a shared pause.

For queue continuity, start a search at Home and enter Free Practice, then
repeat with a search started on the field. Check the role, timer and Stop
control after changing maps and after leaving for Home. Confirm cancellation
in each location and verify that a match found during travel takes priority.
UI projection is generation-driven. Checkpoint validation runs at the explicit
operation boundary; bot playback must not introduce background world scans.

For Retry, compare the same setup and camera over several attempts. In
`practice.log`, each automatic `PERF retry` line separates time in Lua calls
(`work_ms`), the longest pass (`max_pass_ms`) and the full pause including
time between passes (`elapsed_ms`). Compare `slowest_step` and `step_ms`
with `final_pass_ms`, which includes the opening manual bot sequence
dispatch (`manual_ms`). During play, `PERF bot_event` records dispatches
taking at least 50 ms, at most once per second. The travel or exit summary aggregates
work per attempt. Compare with frame times on the host and guest. The host
can check the striker mesh and animation instance, but cannot observe when
the guest's GPU finishes rendering. The host stops a stalled reset after
ten seconds and releases its pause without starting the bots.

## Compatibility

For installation and test coverage see the [0.5.0 release record](../releases/0.5.0-candidate.md).
