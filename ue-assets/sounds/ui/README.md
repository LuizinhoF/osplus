# OSPlus UI SFX Source

Free Practice and the emote loadout use the game's own Wwise events. Their
widgets call `OSPlus_UIFeedback(Cue)`. Only the base mod registers this event.
`mod/OSPlus/scripts/assets.lua` maps cue numbers to game event paths, prepares
them once at Home, and posts resident events on the game thread. Keep that
mapping in sync with the widget authoring sources. Selection changes made by
the UI itself should stay silent. Retry, Core respawn and individual bot
spawn/removal use the Practice session's success path. Bulk loading a setup
should not play a cue for each bot.

To check a new cook in game, compare the native mode button and Free Practice
with UI audio enabled and muted. Sweep across a grid, drag a sequence, swap
two emote slots, cancel a Retry prompt, then confirm one. Listen for duplicate
sounds and check that clicks still work with sound muted.

## Legacy synthesized cues

These WAV files are the source audio for the following cooked Unreal SoundWave assets.

- `/Game/Mods/OSPlus/UI/Sounds/SFX_OSPlus_UI_Hover`
- `/Game/Mods/OSPlus/UI/Sounds/SFX_OSPlus_UI_Click`
- `/Game/Mods/OSPlus/UI/Sounds/SFX_OSPlus_UI_Open`
- `/Game/Mods/OSPlus/UI/Sounds/SFX_OSPlus_UI_Equip`

Older emote widgets used these cues. Keep them available to existing consumers.
Import them into the UE project's
`Content/Mods/OSPlus/UI/Sounds` folder with the same base filenames.

The current tuning aims for bright, quick, low-fatigue arcade-sports menu sounds. `Hover` is
intentionally very short and quiet because it may play repeatedly while the player moves through
tiles.

Regenerate the WAV files with:

```powershell
node ue-assets/sounds/ui/generate_ui_sfx.mjs
```
