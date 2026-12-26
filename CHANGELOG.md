# Changelog

## 0.5.3 - 2026-12-26

- Save a formation directly from Set up or Edit bot. Restore goal barriers
  and spread reset work across frames for smoother retries.
- Keep keyboard controls active in live Practice panels and fix a loading
  issue with modded skins.
- Add a match chat preference and a choice of New or Vanilla emote views.
- Let Windows Setup detect existing UE4SS versions and offer to keep
  eligible installations.

[Brazilian Portuguese and English patch notes](docs/releases/0.5.3-patch-notes.md)

## 0.5.2 - 2026-12-25

- Choose Goalie, Forward or Flex when starting a search from Free Practice.
- Fix entering Free Practice while queued and keep the queue timer and
  cancel action available across map changes and the return to Home.
- Reduce stutters when retrying setups.
- Use the game's UI sounds in Practice, shortcut settings and the emote screen.
- Add a standalone Windows installer with upgrade, repair and uninstall
  support. Start the background helpers without flashing console windows.
- Keep the ZIP for Linux, Steam Deck and existing updaters.

[Brazilian Portuguese and English patch notes](docs/releases/0.5.2-patch-notes.md)

## 0.5.1 - 2026-12-24

- Let Windows and Linux players install OSPlus after a game update changes
  the Omega Strikers executable. The installer warns about untested builds
  and continues automatically.
- Report missing game files and incompatible Steam libraries separately.
  Gameplay and Free Practice are unchanged.

[English and Brazilian Portuguese patch notes](docs/releases/0.5.1-patch-notes.md)

## 0.5.0 - 2026-12-24

- Add Free Practice from Home and mode selection, with matchmaking from
  the arena, solo play and experimental two-player sessions.
- Configure up to six bots, reactive returns, timed movement and skills,
  Core launches, maps, levels, awakenings and Overtime.
- Use Start and Retry to repeat a drill. Customize shortcuts in Controls.
- Save lineups offline and exchange snapshots by code. Sharing requires
  the matching OSPlus server update.
- Reduce background work for chat and language checks during regular matches,
  including when chat is closed.
- Prepare striker effects and Practice menu options ahead of time for
  smoother play.
- Keep Enter in native direct messages and show equipped emotes while
  the rest of the collection loads.

[English and Brazilian Portuguese patch notes](docs/releases/0.5.0-patch-notes.md) · [Candidate checks](docs/releases/0.5.0-candidate.md)

## 0.4.1 - 2026-09-05

- Add a small, non-blocking update notice above the Home Hub's queue selector,
  with a gentle sound/animation and a link to the matching GitHub release.
- Check for updates at startup, after a match, and when entering queue;
  keep the notice within the Home Hub and beneath native transitions.
- Support English and Brazilian Portuguese, fit longer translated text, and
  use an inline hover hint to avoid stranded floating tooltips.
- Hide opponent names from chat presence until gameplay is detected, retaining
  the full list through goals and between-set selections afterward.
- Reject stale player lists across room/team changes and reconnects; keep
  unknown-team players and spectators restricted until gameplay is confirmed.
- Record the installed release version so update checks compare the right build.
- Older clients remain teammate-only (spectators: self-only) until upgraded.
- Automated chat privacy checks pass; in-game phase validation remains pending
  with the maintainer, who explicitly deferred it for this release.

Full English and pt-BR notes: [v0.4.1](docs/releases/0.4.1-patch-notes.md).

## 0.3.0 - 2026-07-24

- Redesign the in-match chat as a compact passive feed with a focused,
  vertically resizable history.
- Add an always-visible recipient selector while typing: players can choose
  Team or All, while spectators can choose All, Team 1, or Team 2.
- Keep connected-player presence visible in the focused chat.
- Close chat with Escape or an outside click, and suppress it while the native
  settings menu is open.
- Add a short notification sound for messages received from another player.
- Fix team audience routing, spectator permissions, and spectator friendly
  names.

## 0.2.1 - 2026-06-18

- Move public distribution to GitHub Releases.
- Add `dist/version.json` as repo-side release metadata.
- Add Windows and Linux update scripts that download the latest GitHub Release.
- Fix the distribution zip for Linux path separators and executable metadata.

## 0.2.0 - 2026-06-18

- Ship emote loadout UI replacement.
- Ship runtime emote metadata and localization data.
- Ship Windows/Linux install and uninstall scripts.
