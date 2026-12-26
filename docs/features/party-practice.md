# Free Practice

## Entry and controls

The arena opens in free play. Solo players and party leaders enter directly
through **Free Practice** above the mode selector on Home, or beside the **Select Mode**
heading. The Home button stays available during an eligible search because
the game disables its mode picker. Guests join the leader automatically.
The normal Practice card, role, Play action and queue selection are unchanged.
Choose **Goalie**, **Forward** or **Flex** in **Find match** before choosing
a mode. During a search, open the queue badge to change or cancel the
search. The panel closes when matchmaking confirms the change. The timer
and cancel action remain available across map changes and on return to Home.
Native assignment takes priority over entry, setup, queue changes and Retry.

**My striker** groups character, level, team and awakenings. **Set up**
groups the field, library and lineup. Native Esc settings retain programmable
shortcuts. The host can open **Drills** directly or from Set up, choose an
opponent and mark their position. Only a confirmed placement applies a
recipe to the new bot. Review the arrangement and press **Start**.

While play continues, you can move and use keyboard abilities in **My striker**
and **Find match**, and after clicking the cooldown, energy or Core controls.
Click **Search** to type. Press **Enter** or click another control to resume
keyboard play. **Esc** still backs out of the panel. **Set up** and bot editing
keep their existing keyboard controls.

- **Strike rally** attempts a return to the host on each fresh entry into
  Strike range. The bot observes the normal cooldown.
- **Read the angle** varies returns after 125 ms when still in range.
  Both return drills use Reactive Strike. Switch to Sequence for their
  original single returns.
- **Dodge a Primary** waits for the host's first committed Strike. After
  500 ms it aims at the host and attempts a single-press Primary once.
  Change the delay under When.
  The game clock, ability rules and range still apply.

**Saved setups** lists named local lineups six at a time by most recent
change. Browse by wheel, buttons or Page Up/Down. Search ranks names
ahead of creator, map or striker matches. Back keeps the current query and page.
The host can preview, rename, update, delete or share a snapshot. A new
save can use a generated name. Existing Practice1–3 files stay in place.

`PracticeLibrary.tsv` is a derived summary of the portable files. The
controller filters in memory and resolves art only for the visible page.
Opening details reads the selected file. Mutations check the previous
contents and keep recovery files. A full share code in the search field
opens a validated preview. Load uses it in memory. Save copy creates a
normal local entry with searchable creator metadata. A rename preserves
the credit. Replacing the lineup with the field clears it. Sharing asks
for confirmation before sending the stored snapshot. Anyone holding the
code can read it. See [the relay contract](../architecture/relay.md#shared-practice-setups).
v3 stores the Core launch.
Older v1 and v2 files preserve the current launch. The host confirms
replacement before a load can displace existing bots or a checkpoint.
The loader checks the file, roster and every bot's cast state before
acting, reuses compatible bots and waits for each native removal or spawn.
Humans never enter the removal list. Closing the page during a load stops
further steps and warns the host. Native changes already started can still
take effect. New setup previews the bots on the field. Saved or shared lineups
show the arena, team, level, striker and behavior. Expand a bot for its
position, awakenings, trigger and up to six steps. Longer sequences remain
intact. Loading leaves the field paused. Saving the live lineup also attempts a
session checkpoint after the file write succeeds. The portable file contains
no live participant or timer state. A capture refusal leaves the file intact.
Cancel, failed writes, rename, delete, saving a copy and sharing
leave the Retry point alone.

- **Set up** takes ownership of a native pause on the current scene. It does not
  restore or replace the checkpoint. Closing a panel does not resume the drill.
  Host edits remain available; character/map/bot initialization can briefly release
  the owned pause, then reacquire it when preparation finishes. Bot asset loading
  completes while paused; native spawn/replacement/removal can still require a
  brief release of the owned pause.
- **Placement** folds the inspector and names what the next arena click will
  change. A floor marker and relevant route preview show the proposed result.
  Cancel preserves the accepted arrangement and returns to the selected step;
  confirming changes that destination only. Start and Retry are unavailable
  until placement finishes. Gameplay hides placement helpers and editing routes.
- **Start** captures a new session checkpoint even with an unchanged lineup.
  The paused field, launch and detached bot recipes belong to the same attempt.
  Commit after successful resume and initial dispatch. A failed capture releases
  the pause into free play with the drill disarmed and the prior checkpoint intact.
  On arenas with independent goal barriers, Start closes both goals and restores
  every barrier before play resumes, even if a goal is still opening.
  Manual sequences begin after the pause is released.
  Triggered sequences wait for their condition. A drill with bots prepares
  a missing Core before arming. Setup offers floor position, aim and a speed
  of 0–3000 units per second. Aiming from rest sets 1000. With speed and no
  explicit aim, the host targets the opposing goal or its spawn direction.
- **Retry** restores supported participant, Core, goal-barrier and saved hazard
  state and the recipes captured at Start. **Retry · Play** holds the field
  while the host restores the setup across frames. Bot instructions are
  prepared while paused. The Core and bots resume together after the host
  verifies the instructions and the field is ready on separate frames.
  Changed recipes, marked positions, level edits, Overtime or a changed launch
  require **Discard & Retry**. Cancel leaves edits intact. A different edit
  or replay mode invalidates consent. Movement, execution progress and natural
  level gains do not count. Incompatible participants, teams, characters,
  awakenings or terrain require a fresh Start. **Retry · Pause**
  holds the scene for Start. Before rearming, the host clears bot cooldown
  effects, refills charges and reads both back. Human strikers retain the
  native Practice reset. A failed restoration never starts bot playback.
  **Start setup** inherits the stored run_bot_rule chord. Buttons and hotkeys
  share authority checks. Only the host sees the trial controls. On the field
  they sit below the phase indicator, in Setup and Bots they share a footer.
- **Sequences** contain native action commands, walking waypoints and explicit waits. An accepted
  command advances the sequence; a wait is elapsed time after the preceding
  accepted command. If a later motion or ability is blocked by the previous
  cast, its timer rechecks after 40, 80 and then at most every 120 ms of
  game time for up to five seconds. The accepted action is never replayed.
  A rejected command, lost target or timeout stops with a visible step
  number and reason. No recovery work runs for idle bots. Core-range triggers use a separately selected
  ability footprint; each step keeps its own aim. Walking advances on actual
  arrival, stops on obstruction or timeout, and uses normal collision rather than
  teleporting or planning a route around obstacles. Held/released ability channels
  are not presented as supported actions.
- **Ownership** stays with the host for pause, checkpoints, bots, arena settings
  and other participants' levels. Guests can inspect queue status and
  change permitted self settings; native initialization restrictions still apply
  during an owned shared pause. Friends inspection does not change pause state.

In **Set up** or **Edit bot**, the host can select **Save** next to **Retry · Play**
to name a new setup. The button lights up when at least one bot is ready,
lineup changes have finished and the bots or Core launch differ from the
last saved or loaded setup. Gameplay, human player edits and the Retry mode
do not count as changes. To replace an existing setup, open it in **Saved
setups** and select **Update**.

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
