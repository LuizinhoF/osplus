# Private Party Practice bundle tooling

This is the separately authorized, reversible friend-test harness. It
does not build or release production OSPlus. The player protocol is authored in
`mod/OmegaStrikersExplorer/party-practice-bundle/README.md` for legacy builds or
`UI_README.md` in that directory for UI builds, and copied into the archive as
`README.md`. No tool in this folder installs a plugin into the editor, cooks content,
launches a game, or establishes a network connection.

## Assemble

`build.ps1 -TransportExe <reviewed-exe> -PakPath <reviewed-pak>` validates inputs
without creating an archive. Add `-TransportSha256 <reviewed-hash>` to require a
specific native candidate. Once the Lua, native executable, player protocol and
validated cook/import review are ready, add `-Create -OutputDirectory <new-path>`.
The output directory and sibling `.zip` must both be absent. Neither is deleted
or reused. Source files are resolved and hashed when the command runs.

The current extended presentation candidate uses `-NetworkControls
-HostPresentation -QueueControls -PresentationEvents` with explicit UI and
presentation paks. Schema 7 adds the two actor-audio modules and the terrain
presentation module to schema 6: 29 owned payloads in total. These are event
adapters; the switch does not assert complete visual/audio acceptance. Earlier
schema inventories remain unchanged. Upgrade, failure rollback and uninstall
include all three new files in the same receipt transaction. The collector
accepts schema 7 and retains per-route F6 evidence.

`-AbilitySlots` adds the observed Nao recast-transition module as schema 8,
with 30 owned payloads. It requires `-PresentationEvents`; older inventories
remain unchanged. The same transaction covers upgrade, rollback and removal.

`-CreationEffects` requires `-AbilitySlots` and selects schema 9, adding the
creation-effects module for 31 owned payloads.

`-AssetWarmup -AssetWarmupPakPath <OSPlusDebugPracticeAssets.pak>` requires
`-CreationEffects` and selects schema 10: 34 owned payloads, including the warmup
module, generated asset catalog, and explicitly supplied helper pak. The builder
checks the catalog's declared shipping-executable hash; the installer checks the
actual game executable against that same manifest pin before writing any files.
Earlier schemas keep their existing inventories and compatibility behavior.
Upgrade, rollback, collision checks and uninstall cover all three additions;
uninstall remains available after a game update. This validates packaging and
compatibility only, not first-cast performance in game.

`-LocalizationOverride` requires `-AssetWarmup` and selects schema 11, with
35 payloads. Supply `-LocalizationBaselinePath` and its exact uppercase
`-LocalizationBaselineSha256` from the preserved original production file.
Only the additional shared `OSPlus/Scripts/localization.lua` target is admitted;
chat retains its existing ownership. Both shared files keep separate original
backups and are restored only while their installed candidate bytes are unchanged.
Earlier schemas and unrelated production scripts/data remain outside this addition.

`-CompletionControls` requires `-LocalizationOverride` and selects schema 12:
40 owned payloads. It adds the Practice controls, complete content catalog and
generated data, setup UI adapter, and shortcut adapter; the six pak paths stay
unchanged. The generated catalog must match the pinned shipping executable.
An expanded catalog cannot be packaged or installed under an earlier schema.
Archived bundles retain their original inventories and reversible ownership.

`-BotRules -BotRulesPakPath <OSPlusDebugPracticeBotRules.pak>` requires the
complete `-ArenaPresentation` payload and selects schema 15. It adds four owned
payloads to schema 14: `party_practice_bot_rules.lua`,
`party_practice_bot_runtime.lua`, `practice_bot_ui.lua`, and the explicitly
supplied `OSPlusDebugPracticeBotRules.pak`. The UI pak must contain the matching
Rules page, floor-placement input surface and six-action shortcut assets.
The current UI player protocol is `UI_README.md`; legacy C1 builds retain their
original protocol.

Bot configuration and execution belong to the host in solo and shared
Practice. Guest UI remains read-only; resulting native bot movement and
abilities use normal game replication. The new Run / Arm and Stop bindings
start unbound, and existing four-action shortcut files retain their original
bindings. Actor timers are scoped to the active rule and canceled on retirement;
the UI adapter reuses the existing pump and publishes only changed snapshots.
Schema validation establishes payload integrity and reversible ownership,
not native casting compatibility, floor-placement correctness, input behavior
or two-player acceptance. Those require the separate gameplay checks in the
player protocol.

Without `-UiPakPath`, schema 1 retains the existing six-file payload:

- `Mods/OSPlusPartyPractice/Scripts/main.lua`
- `Mods/OSPlusPartyPractice/Scripts/party_practice.lua`
- `Mods/OSPlusPartyPractice/launch_hidden.vbs`
- `Mods/OSPlusPartyPractice/native/party_practice_transport.exe`
- `Mods/OSPlusPartyPractice/native/steam_appid.txt`
- `Content/Paks/LogicMods/OSPlusDebugPartyPracticeBridge.pak`

The separately cooked `-UiPakPath <OSPlusPracticeUI.pak>` selects schema 2 and
adds exactly four tracked files:

- `Mods/OSPlusPartyPractice/Scripts/practice_ui.lua`
- `Mods/OSPlusPartyPractice/Scripts/practice_catalog.lua`
- `Content/Paks/LogicMods/OSPlusPracticeUI.pak`
- `Mods/OSPlus/Scripts/chat.lua`, a scoped input guard in the existing chat

UI builds source the same `main.lua` destination from
`party-practice-bundle/ui_main.lua`; legacy builds still use the original
`party-practice-bundle/main.lua`. The UI adapter and catalog sources are
`mod/OSPlus/scripts/practice_ui.lua` and `practice_catalog.lua`; the builder
copies them into the isolated test mod. UI builds require `-ChatBaselineSha256 <hash>` and
`-ChatBaselinePath <preserved-original-chat.lua>`. The preserved file must hash
to that reviewed uppercase SHA-256. Only its hash is included in the shared
file's manifest record; the original file is not shipped. Each installation
must supply those exact original bytes locally before the shared guard can be
installed. A different OSPlus chat version or local edit is refused.

The transport must be a native Windows x64 executable, not a renamed DLL.
The builder copies no adjacent dependencies. Steam and authoring DLLs, existing
unlisted Practice modules/paks, other production OSPlus files, credentials and
local runtime data are excluded by the fixed file allowlist. The archive also contains its manifest,
four installer support files and the player protocol. The checksummed payload
is reread from the resulting zip; this is integrity checking, not a signature
or proof of game compatibility.

## Install and restore

Schema 20 adds the setup sharing Lua module and a private OSPlus.exe
provided via -SidecarPath. The installer verifies the production helper
baseline, backs it up and restores it on removal. Close the game and
wait for the OSPlus helper to exit before installing or uninstalling.
The relay service must support setup codes for online sharing.

Schema 19 and later include `install-linux.py` for Steam Proton. It takes an explicit
`--game` directory and supports `check`, `install`, `verify` and `uninstall`.
It expects the enabled base mod and uses a separate Linux restore receipt.
Restore an older private installation with its own package before updating.
Run `python3 -B install_linux_fixtures.py` on Linux for the isolated tests.

On Windows, extract the entire ZIP and open `install.bat` or `uninstall.bat`.
The BAT entrypoints reject missing sibling files before starting PowerShell,
with extraction instructions. The PowerShell entrypoint
requests Windows installation access and records the result beside the bundle.
Steam registry and `libraryfolders.vdf` lookup find one installation using
normalized, case-insensitive path deduplication; optional
`-GamePath` is for developer use. No IP, port, VPN or network configuration is
requested. Installation/restoration requires the game and experimental
transport closed, the reviewed UE4SS DLL, and the existing OSPlus installation.

The installer supports the existing flat or `Win64/ue4ss` layout, rejecting
ambiguous layouts. Shared UE4SS files, the production OSPlus pak and local
IPC/user data remain outside its payload. Unowned target-mod/pak collisions are
rejected; updates require the prior owned payload and receipt to verify.
The approved production source-file exceptions are the schema 2 chat guard and
schema 11 localization override. Each is tracked separately in the same receipt
and transaction as the add-on.

Existing schema 1 receipts can upgrade to schema 2 without adopting the
already modified `mods.txt` or disabled Explorer state as their original
baseline. The upgrade captures matching original chat bytes in
`.restore/baseline-chat.bin` once; later UI upgrades retain that original and
must declare the same baseline hash. Installing a smaller schema 1 bundle over
an active schema 2 receipt is refused: restore the UI test first.

The exact prior `mods.txt` bytes and optional Explorer `enabled.txt` bytes are
backed up before mutation. The test disables only the canonical Explorer entry,
temporarily removes that marker if present, and adds its own entry. UE4SS's
pinned loader processes `enabled.txt` after `mods.txt`, so changing the line to
zero alone is insufficient. Ambiguous/multiple-colon or differently cased
Explorer entries are rejected instead of rewritten.

Every file operation has a persisted before-image and hash-checked rollback.
An exception restores completed writes only if their post-images are unchanged.
A wholly rolled-back first attempt receives a verified restored receipt, so a
later user retry can recognize its own audit folder. This is not an automatic
retry. An interrupted process/power loss or concurrently modified partial write
can require inspection of the retained transaction evidence.

Uninstall removes only unchanged owned add-on files and restores each unchanged
shared source file from its own verified original byte backup. It restores the complete
original mod list only when the original installed post-image still matches;
otherwise it restores/removes only unchanged managed lines and preserves other
mods' edits, including changes made before a later test update. Edited payload,
enable markers or managed lines are preserved and reported. Byte backups,
receipts and audit files remain under the test mod's `.restore` directory. No
recursive deletion is used.

Pinned loader source:
[UE4SSProgram.cpp, commit 265115c0](https://raw.githubusercontent.com/UE4SS-RE/RE-UE4SS/265115c0/UE4SS/src/UE4SSProgram.cpp),
`start_mods`, lines 1290–1390. This source supports the loader ordering and
first/last-colon parsing rules, not any native Party Practice gameplay claim.

## File-operation tests

Run `test.ps1`. It creates a fresh isolated fixture directory, copies the bundled
UE4SS DLL only to exercise its real hash check, and never executes that DLL,
the fake game files or any payload. The live-process preflight is mocked only
inside this synthetic test process; the distributed installer retains it.
Fixtures and results are retained for inspection.

The current suite covers schemas 1 through 12, cumulative payload upgrades,
exact original shared-file restoration, baseline/collision refusal,
smaller-payload downgrade refusal, edited shared-file preservation and corrupt
backup refusal. It also covers exact BOM/line/marker restoration, repeat
install/restore, reinstall, unrelated edits before and after an update, strict
Explorer parsing, and injected rollback of first installs, upgrades and
uninstall, including failure after each new controls-module write. These file tests do not validate UAC, actual
Steam discovery on a friend's machine, an archive made from final candidates,
the cooked bridge, native transport or multiplayer gameplay.

Builder checks use an isolated source snapshot and synthetic
PE headers and pak inputs, checking their source hashes, separate entrypoints,
player protocols, baseline hashes, strict inventories and private ZIP contents.
Historical builder checks use a pre-expansion catalog fixture; the current
catalog is restored in that snapshot for the schema-12 dependency checks.
