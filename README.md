# SourceReforged

Public patch collection for a long-term modernization of the 2007 Source
Engine (Half-Life 2 / Episode One era) tree.

This repository contains only **`.pdiff` files**: hash-based patches produced
with the PrivateDiff tool. A `.pdiff` never contains removed or context lines
from the original sources — it stores SHA-256 hashes of the pristine segments
plus the newly added lines only. That makes the patches safe to share and
publish here, while the original tree itself stays private.

## ⚠️ Security warning

**Never expose a server built from this 2007 codebase to the Internet or any
untrusted network, and never connect a client built from it to an untrusted
server.** This tree predates years of upstream security fixes; its
network-facing code contains known vulnerability classes that can lead to
remote code execution on both servers and clients. Local, offline,
sandboxed use only — see [SECURITY.md](SECURITY.md).

## Before you start

- **The original sources are not provided here.** This repository does not
  host, distribute, or link to the 2007 Source Engine sources, and we cannot
  supply them or a download link for them. If you want to apply these
  patches you must obtain a matching pristine tree by your own means (you
  will have to search for it online yourself).
- **To apply a `.pdiff` you need the PrivateDiff tool.** Download it from
  https://github.com/regalf/PrivateDiff (public, tool-only repository):
  `privatediff.py` is all you need, standard library only.

## Categories

Patches are grouped in category folders under `patches/`. The folder is
only organization — the order they are applied in is defined by the
`PATCHES` list in `apply_patches.py`, not by the filesystem.

- **`basic/`** — the foundation rounds: everything needed to make the
  2007 tree build in a modern environment (legacy build fixes, the
  VS2022/CMake support layer, `tier2`, `bitmap`, and future modules ported
  the same way). These come first.
- **`engine/`** (future) — modifications to engine behaviour and systems,
  once the modern build foundation is in place.
- Further categories will be added as the project grows, each as its own
  folder under `patches/`.

## Patches

The full patch index, grouped by category, lives in
[docs/patches.md](docs/patches.md). Key design decisions
(fake Steam API, Miles, memoverride, encoding, licensing) are
recorded in [docs/decisions.md](docs/decisions.md).

## Prepare external dependencies (before building)

Third-party single-file libraries that rounds build against are **not**
inside the `.pdiff` files (patches carry only this project's own changes).
Fetch them first with the pinned prepare script (URL + SHA-256 verified,
idempotent):

```sh
python prepare.py <tree-root>
```

This places e.g. `minimp3.h` (lieff/minimp3, pinned commit, CC0) at
`src_main/engine/voice_codecs/minimp3/minimp3.h`. The downloaded files
are git-ignored in the engine tree. Order: **prepare → apply patches →
build** (preparing first is safe here because the downloaded files are
new externals no patch hash depends on).

## Steam API backend: `STEAM_API_MODE=real|fake`

Consumers of the Steam API (the engine from its round onward) select the
backend with one CMake option, via `src_main/cmake/SteamApiMode.cmake`
(`steam_api_apply_backend(<target>)`):

- `real` — link the original Win32-only prebuilt `steam_api.lib`
  (full Steam features when the Steam client is present; Win32/x86 only)
- `fake` — link our portable source-built replacement
  (`steam_api.dll` from `engine/steam_fake`): identity (persona name,
  SteamID, avatar, friends) configured by `steam_fake.ini` next to the
  executable, works on Linux and Win64, no Steam features

Default: `real` on Win32/x86, `fake` everywhere else. A later step may
replace the fake backend with the modern post-2013 Steamworks SDK
behind the same option.

## Applying a patch

You need the PrivateDiff tool (`privatediff.py`) from
https://github.com/regalf/PrivateDiff (public, tool-only repository):

```sh
# Dry check against a pristine tree (no changes are written):
python privatediff.py check <patch.pdiff> <pristine-tree>

# Apply:
python privatediff.py apply <patch.pdiff> <target-tree>
```

The check verifies every stored hash against the pristine tree before
anything is modified, so a patch either applies cleanly to the exact
baseline it was made from, or not at all.

### Quick apply (all patches, in order)

The rounds above are cumulative: `apply_patches.py` in this repository
applies them in order to a pristine tree. Any new file a round introduces
— including `CMakeLists.txt` build files — is part of the `.pdiff` itself,
so applying the patches creates those files in your tree; there is
nothing separate to copy.

```sh
git clone https://github.com/regalf/PrivateDiff
python apply_patches.py --tree <pristine-tree> --tool ./PrivateDiff
# verify only, write nothing:
python apply_patches.py --tree <pristine-tree> --tool ./PrivateDiff --check-only
```

`<pristine-tree>` is the tree root (the directory containing `src_main/`),
starting from the first round's baseline. The script verifies each
`.pdiff` file's SHA-256 against the table above, then checks and applies
it before moving to the next round, stopping at the first failure.

### Game SDK build (subset only)

If you only want to develop games/mods against the engine (without building
the engine's development tools), build just the Game SDK subset — the modern
equivalent of the original `Game_SDK.sln` (support layer + engine +
launchers + per-game client/server):

```sh
cmake -S <tree>/src_main -B build-gamesdk -G "Visual Studio 18 2026" -A Win32
cmake --build build-gamesdk --config Release
```

or with the host script: `build_all_host.ps1 -SdkOnly`.

### Whole-tree UTF-8 conversion (after the patches)

The pristine 2007 tree is Windows-1252 encoded, and the `.pdiff` hashes
cover those exact bytes — so the conversion to UTF-8 must run **after**
all patches are applied, never before (verified: converting first makes
hunks fail to locate). Files touched by a round are already pure ASCII
(copyright written as standard `(c)`), and `convert_to_utf8.py`
transcodes every remaining text file:

```sh
python convert_to_utf8.py <patched-tree>
# or, in one go:
python apply_patches.py --tree <pristine-tree> --tool ./PrivateDiff --convert-utf8-after
```

Binary files (by extension or content) and files that are already
valid UTF-8 are skipped; line endings and all other bytes are preserved.
`--dry-run` reports what would be converted without writing anything.

## Repository layout rules

- The engine tree itself is **not** in this repository and must never be
  committed here.
- Normal unified diffs (`.patch`) must never be committed here either: they
  would expose original removed/context lines. Only hash-based `.pdiff`
  files belong in `patches/`.
- New rounds are added as `patches/<category>/<name>.pdiff` and listed in
  the table above with baseline/target commits and the file SHA-256. The
  application order is the `PATCHES` list in `apply_patches.py`.

## Third-party acknowledgments

This software is based in part on the work of the Independent JPEG Group
(libjpeg, rebuilt from the in-tree sources in `utils/jpeglib`).

Also included, from sources vendored in the original tree or fetched by
`prepare.py`: Speex (Xiph.Org Foundation, BSD-style license — see
`engine/voice_codecs/speex/source/COPYING` in the source tree), bzip2
(Julian Seward), and minimp3 (CC0 public domain dedication in the
header). The ATI texture-compression and S3TC/nvtc codec libraries are
linked as-is from prebuilt binaries shipped in the original tree; they
are not redistributed by this repository.

## Contributing

Contributions are welcome under the rules in
[CONTRIBUTING.md](CONTRIBUTING.md): apply all patches first, one issue per
problem, one pull request per problem solved, and always share the fix as a
hash-based `.pdiff` (validated and merged by a maintainer). Participation is
governed by the [Code of Conduct](CODE_OF_CONDUCT.md). For suspected
vulnerabilities, follow [SECURITY.md](SECURITY.md) and report privately —
do not publish exploit details.

## License

The `.pdiff` files in `patches/` and the scripts in this repository are
licensed under the GNU General Public License version 3 or later
(GPL-3.0-or-later; see `LICENSE`). This covers only the material authored
for this project — the lines the patches add — and does not extend to the
original 2007 sources the patches are applied to, which remain under
their respective owners' licenses (see the disclaimer below). The
PrivateDiff tool used to apply the patches is a separate project under
the MIT license.

## Disclaimer

- This repository contains **no code belonging to Valve Corporation** (or
  to any other rights holder). The `.pdiff` files contain only SHA-256
  hashes and lines added by this project; no original Valve source text,
  removed lines, or context snippets are reproduced anywhere here.
- This project is **not affiliated with, endorsed by, or sponsored by
  Valve Corporation**, and has no connection with Valve Corporation.
- All trademarks and copyrights — including those of Valve Corporation and
  of the *Half-Life* and *Source* names — belong to their respective
  owners and are respected. Mention of those names is purely descriptive
  of the baseline the patches were made against.
- If you are a rights holder and believe that anything in this repository
  infringes your rights, please open an issue; it will be reviewed and
  addressed promptly.
