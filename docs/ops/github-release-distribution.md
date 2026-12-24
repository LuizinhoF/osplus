# GitHub release distribution

OSPlus public builds are distributed through GitHub Releases on
`LuizinhoF/osplus`. Google Drive is no longer the release channel.

## Version source

The source of truth for the public package version is:

```text
dist/version.json
```

Release tags use the same version with a `v` prefix:

```text
0.2.1 -> v0.2.1
```

Every GitHub Release must upload this asset:

- `OSPlus.zip`

The archive must contain `version.json` at its root. Both installers copy that
same manifest to `Mods/OSPlus/version.json` only after all required mod files
have been installed successfully. The sidecar reads this marker when comparing
the installed build with the relay's latest stable release.

The update scripts use GitHub's stable latest-release URL:

```text
https://github.com/LuizinhoF/osplus/releases/latest/download/OSPlus.zip
```

That means the asset name must stay `OSPlus.zip` even when the release tag
changes.

## User install and update

Install:

- Windows: extract `OSPlus.zip`, run `install.bat`.
- Linux / Steam Deck: extract `OSPlus.zip`, run `bash install.sh`.

Update:

- Windows: run `update.bat` from an extracted OSPlus package.
- Linux / Steam Deck: run `bash update.sh` from an extracted OSPlus package.

The updater downloads the latest `OSPlus.zip`, extracts it to a temporary
folder, and reruns the installer. The install scripts remain idempotent and are
the only code path that writes into the game folder.

## Preparing a combined build

From 0.5.0 the package includes Free Practice. Close the game and both
helpers before installing. Start with a fresh install or stock 0.4.1.
Restore any private Practice build with its own uninstaller first. Keep
the extracted archive for later removal. Linux and Steam Deck use Python 3.

Build into a new directory to preserve the previous release. Use a
standalone base pak from UE 5.1.0 and the reviewed, extracted schema 20
Practice bundle. Its manifest identifies the cooked assets and shared
OSPlus executable. The shipping Lua entry point omits the private F6
binding. Supply the release transport separately. The 0.5.0 input hashes
and pre-publication checks are in the [candidate record](../releases/0.5.0-candidate.md).

```powershell
.\build_dist.ps1 -PakPath $pak -PracticeBundle $bundle -TransportPath $transport -OutputDirectory $newDirectory
$zip = Join-Path $newDirectory OSPlus.zip
python -B tools/test/public_release_archive.py $zip $bundle $pak $transport
```

Check the exit codes. Record the printed SHA-256 with the archive. Run
the installer fixtures and in-game smoke tests on that same build.
Building and inspecting the ZIP never require closing the game.

## Publishing a verified build

After approval, use a clean `main` checkout containing the tested source,
with `GH_TOKEN` or `GITHUB_TOKEN` set. Use the recorded checksum as
`$reviewedSha256`. The publisher checks the filename, checksum, version,
channel, required Practice files and UTF-8 notes before contacting GitHub.

```powershell
.\tools\release\publish_github_release.ps1 -SkipBuild -ArchivePath $zip -ArchiveSha256 $reviewedSha256 -NotesPath .\docs\releases\0.5.0-patch-notes.md
```

The publisher creates the `v<version>` release and uploads `OSPlus.zip`.
Without an archive override, `-SkipBuild` uses `dist/OSPlus.zip`. Omitting
`-SkipBuild` rebuilds from the default inputs under `.codex-work/packaged`.
An existing release keeps its notes and its same-name asset can be
replaced. Check remote state before retrying. Verify the public tag,
target commit, notes, asset and downloaded hash after publication.
