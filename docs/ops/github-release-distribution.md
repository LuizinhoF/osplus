# GitHub release distribution

[LuizinhoF/osplus](https://github.com/LuizinhoF/osplus/releases) tags the stable version in [dist/version.json](../../dist/version.json) as `v<version>`. For 0.5.2 and later, publish both files from one build. A local version bump alone does not indicate publication.

| Download after publication | Used by |
| --- | --- |
| [OSPlus-Setup.exe](https://github.com/LuizinhoF/osplus/releases/latest/download/OSPlus-Setup.exe) | Windows wizard with the exact ZIP embedded |
| [OSPlus.zip](https://github.com/LuizinhoF/osplus/releases/latest/download/OSPlus.zip) | Linux, Steam Deck, manual extraction and existing updaters |

Keep the asset names stable. The ZIP includes `version.json` at its root, `OSPlus Setup.exe` and legacy batch entry points using `practice.ps1`. Linux and Steam Deck use `bash install.sh`, Python 3.8+ and Proton. See [player instructions](../../dist/README.txt) for updates, launch options and removal.

## Build and verify

From the repo root, use 64-bit Windows PowerShell 5.1, MSVC x64, the .NET Framework C# compiler and Python 3. Check the working tree, update `dist/version.json` and `CHANGELOG.md`, and prepare UTF-8 Markdown notes.

0.5.2 uses the [reviewed 0.5.0 transport and sidecar](../releases/0.5.0-candidate.md) with two new UI cooks. Pair the emote pak with the Practice bundle containing the matching native audio events. [Practice assembly](../../tools/release/practice_payload.ps1) pins the schema 20 manifest and transport, then takes shipping Lua from the checkout. The public entry point omits the private F6 diagnostic binding. For changed base assets, compile, save and [cook with UE 5.1.0](../engine/setup.md), check fresh output, and package a standalone pak with `ue-assets/package_logicmod.ps1`.

```powershell
$ErrorActionPreference = 'Stop'
$inputs = @{
    PakPath = '.codex-work/emote-native-audio/OSPlus.pak'
    PracticeBundle = '.codex-work/ui-audio-build/bundle'
    TransportPath = '.codex-work/release-050/transport/party_practice_transport.exe'
}
```

Build into a new directory. For an existing candidate, skip this block and set `$candidate` to its path.

```powershell
$candidate = '.codex-work/release-052/rc-' + [guid]::NewGuid().ToString('N').Substring(0,8)
.\build_dist.ps1 @inputs -OutputDirectory $candidate
```

Run the [offline verifier](../../tools/test/verify_release_candidate.ps1) on a trusted local build with its `native/` outputs intact. The paths above are examples from this workstation. Substitute your reviewed inputs.

```powershell
.\tools\test\verify_release_candidate.ps1 @inputs -Directory $candidate
```

It reapplies the pins, runs [the ZIP audit](../../tools/test/public_release_archive.py), checks the standalone EXE against its native output and compares the embedded ZIP by SHA-256. The audit checks sources, binaries, launcher checksum, execute bits, eight PAKs and 64 Practice checksums. Record both printed hashes, inputs, commit and results. Recheck against the final checkout if sources change.

## Installer and runtime checks

Use the matching staged package. Set `$legacy` to the extracted official 0.4.1 `mod/` folder. Omitting `-LegacyMod` skips that fixture. Choose a new `$previews` directory.

```powershell
$package = Join-Path $candidate 'OSPlus'
.\tools\test\windows_practice_release.ps1 -Package $package -LegacyMod $legacy
.\tools\test\windows_setup_backend_test.ps1 -Package $package
.\tools\test\windows_setup_ui_test.ps1 -OutputDirectory $previews -IconPath "$candidate/native/OSPlus.ico"
```

These use synthetic Steam trees or off-screen previews. Separately, `.\tools\test\windows_setup_package_test.ps1 -Directory $candidate` checks temporary extraction, integrity, cleanup and read-only Steam discovery on the host.

Run each launcher test with the project's Python 3.11 Lua 5.4 binding. They use disposable processes and a loopback-only sidecar profile. Stop on any nonzero exit.

```powershell
py -3.11 -B tools/windows-launch/test_launch.py --dll "$candidate/native/OSPlusLaunch.dll"
py -3.11 -B tools/windows-launch/test_sidecar.py $package
```

Run `python3 -B tools/test/public_practice_linux_test.py` on Linux or WSL. It tests the installer source with synthetic files. Report Proton and game coverage separately.

### Upgrade and recovery cases

| Starting state | Expected behavior on install |
| --- | --- |
| Fresh, stock 0.4.1, managed 0.5.0 or 0.5.1, reinstall | Keep settings. Both older managed releases require an empty launcher target. |
| Matching UE4SS and existing `Mods/mods.txt` | Restore missing `dwmapi.dll`, `Mods/BPModLoaderMod/Scripts/main.lua` and `Mods/shared/UEHelpers/UEHelpers.lua`. Preserve existing proxies. If loader script and entry are both absent, insert the loader before OSPlus. Disabled, ambiguous or misordered entries block installation. |
| Fresh runtime or missing mod list | Supply all missing bundled dependencies. |
| Partial legacy base without a marker or with a valid marker through 0.4.1, leftover Practice PAKs, or both | Review all overlaps together. Include unowned files at any of the seven verified Practice PAK paths even when identical. Combine missing loader files, a markerless base and `OSPlusPracticeUI.pak` to exercise the RC6 repair. |
| Managed Practice PAK changed or missing | Review and back up changed files. Recreate missing files. Uninstall still requires matching receipts and contents. |
| Different readable, nonempty game EXE | Warn and continue. Missing EXE, incompatible Steam library or damaged bundled UE4SS block installation. |
| Windows with a different installed UE4SS | Require a choice. Replace only after warning about other mods and saving a verified DLL backup. Allow OSPlus alone on newer or unknown builds with an instability warning. Linux still requires the tested DLL. |

Windows Setup checks the [tested DLL](../engine/ue4ss-version-and-gotchas.md) by SHA-256 first. The installer recognizes the official stable 3.0.1 and experimental 3.0.1-1212 DLLs by hash. Other builds use numeric Windows file versions. An unidentified build or an ambiguous 3.0.1 version gets the unknown-build warning. Keep these fixtures when changing the pin.

Exercise both the flat layout and the [upstream subfolder layout](https://github.com/UE4SS-RE/RE-UE4SS/releases/tag/v4.0.0). Reject mixed installations. For mod-only installs, check existing BPModLoaderMod and UEHelpers, change only OSPlus registrations in the mod list and preserve all shared runtime files. Test Back, a changed DLL or mod list during review, a simultaneous OSPlus recovery, rollback after replacement and uninstall with a different DLL.

Recovery requires approval in Setup or an interactive terminal. Test refusal and stale approval for zero changes. Verify backups under `<game>/OSPlus-backups/<unique>/` before replacement, including affected markers and mod list. Check rollback, backup retention after uninstall, and preservation of `sidecar/config.json`, saves and unrelated mods.

Stop on incomplete receipts, invalid or newer unreceipted markers, unowned launchers, modified managed scripts or active private Practice builds. Restore private builds with their own uninstaller first. Public installers write `Mods/OSPlus/version.json` last for sidecar update checks.

Coordinate live installation and wait for the game and both helpers to exit. Check Home, Practice entry and return, console flashes, single sidecar and shutdown. For chat changes include send, receive and next match. Document unavailable checks.

## Publish the verified pair

Publish only with authorization from a clean `main` checkout containing the tested source. Confirm the commit exists on GitHub. Use `GH_TOKEN` or `GITHUB_TOKEN`, the recorded hashes and reviewed notes.

```powershell
$zip = Join-Path $candidate 'OSPlus.zip'
.\tools\release\publish_github_release.ps1 -SkipBuild -ArchivePath $zip -ArchiveSha256 $reviewedSha256 -SetupSha256 $reviewedSetupSha256 -NotesPath $notes
```

The [publisher](../../tools/release/publish_github_release.ps1) checks the pair before contacting GitHub. Omitting `-SkipBuild` rebuilds from defaults. Omitting the archive override selects `dist/OSPlus.zip`. Inspect remote state before retrying. Reusing a release keeps its notes, deletes same-name assets before replacement and removes any separate `version.json` asset.

Verify the public tag, commit, notes and both assets. Download both files anonymously from the stable links into a separate folder, compare both hashes and check the [update service](https://play-osplus.duckdns.org/updates/latest). Keep evidence in the release record and logs with artifacts.
