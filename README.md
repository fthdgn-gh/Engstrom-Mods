# Engstrom Mods

The catalog of mods for [Engstrom](https://github.com/fthdgn-gh/Engstrom):
what its **MODS → GET MODS** screen lists, installs, updates and removes.
Anyone can add their mod to it.

This repository holds no mods, only where to get them: each mod is a file in
[`mods/`](mods) naming the zip a release of it put online (on its own
repository's releases, say), its size and its SHA-256. Engstrom reads
[`catalog.toml`](catalog.toml), built from those files, and downloads a zip
only when it is exactly the one named here.

## Adding your mod

1. Make your mod (Engstrom's
   [docs/port/modding.md](https://github.com/fthdgn-gh/Engstrom/blob/main/docs/port/modding.md)):
   a folder with its `mod.toml`. Zip it: the zip holds that folder (or its
   files at the top). Upload the zip somewhere that serves it over `https`
   at an address that never changes: a release asset with the version in
   its address, never a `latest` one.
2. Add `mods/<id>.toml`, where `<id>` is your mod's `id` in its `mod.toml`:

   ```toml
   id          = "my-mod"            # as in its mod.toml; the file's name
   name        = "My Mod"
   version     = "1.0.0"
   engstrom    = "0.2.1"             # the oldest Engstrom it runs on
   author      = "You"
   description = "What it changes, in a line."
   folder      = "my-mod"            # its folder in the player's mods/
   url         = "https://github.com/you/my-mod/releases/download/v1.0.0/my-mod-1.0.0.zip"
   size        = 123456              # the zip's size in bytes
   sha256      = "..."               # the zip's SHA-256
   ```

   `python tools/build_catalog.py --entry <zip> <mod.toml> <url>` prints
   this file for a zip (size and SHA-256 filled in).
3. Run `python tools/build_catalog.py` (writes `catalog.toml`) and
   `python tools/build_catalog.py --verify mods/<id>.toml` (downloads your
   zip and checks it), then open a pull request with both files.

An update is the same file with the new version, address, size and
SHA-256: players with the mod see UPDATE.

### What is accepted

- Your own work, or work you may share, under a licence that lets players
  use it; say which in your mod (a `LICENSE` file in it).
- **No files of the game.** Nothing from Juiced's disc or install, changed
  or not: a mod that needs one changes it from the player's own copy, as
  Engstrom does.
- Nothing that runs outside Engstrom's mod system, collects anything, or
  reaches the network.
- One mod per file; ids and folders not taken by another mod here.

The checks (`.github/workflows/check.yml`) run on every pull request; a
maintainer reviews the rest. A mod can be taken out at any time.

## In Engstrom

Engstrom reads `https://raw.githubusercontent.com/fthdgn-gh/Engstrom-Mods/main/catalog.toml`
(its `config/catalogs.toml`). A player can add other catalogs in a
`catalogs.toml` in their user folder; this one stays the shared one.

## Licence

The catalog's files are under the [GNU GPL, version 3 or later](LICENSE),
as Engstrom is. Each mod is under its own licence.
