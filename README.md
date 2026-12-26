# SourceReforged

Public patch collection for a long-term modernization of the 2007 Source
Engine (Half-Life 2 / Episode One era) tree.

This repository contains only **`.pdiff` files**: hash-based patches produced
with the PrivateDiff tool. A `.pdiff` never contains removed or context lines
from the original sources — it stores SHA-256 hashes of the pristine segments
plus the newly added lines only. That makes the patches safe to share and
publish here, while the original tree itself stays private.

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

| File | Baseline | Target | SHA-256 | Contents |
| --- | --- | --- | --- | --- |
| `patches/basic/legacy-fix1.pdiff` | `93f9d2c` | `42413ab` | `32f708fb78327d908d0b233ac905eb91e71567d6486f636e5dce452b5446a23d` | Legacy build fixes: x360 stub headers, `soundsystem` mss32.lib removal, `shaderapidx10` dx10sdk lib path |
| `patches/basic/vs2022-support1.pdiff` | `36676fc` | `186264d` | `26b082a8cce4e67488712936cc0b33a39bed7e1899bb1aa3554930711a238714` | VS2022 support layer: per-module CMake for tier0/tier1/mathlib/vstdlib and MSVC 14.44 source fixes; touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-tier2.pdiff` | `11c932b` | `153c740` | `c849bc2e2f75d92b1fd1d8ecff34d779781c7d7dad39c0e947c3cdb801bb522e` | VS2022 CMake for the tier2 static lib (builds clean, no source changes) |
| `patches/basic/vs2022-bitmap.pdiff` | `c290a4a` | `8d0f52c` | `03685341398c1f0c2e3ff2bd65bc398ba1680d8651bdd06ea11976b545cac917` | VS2022 CMake for the bitmap static lib (dx9sdk include omitted; prebuilt ATI/S3TC codecs propagated as PUBLIC link deps) |
| `patches/basic/vs2022-memoverride.pdiff` | `4dacfcc` | `0a4df3d` | `ae8b34879242769cd64260654b3cb50bdcd7c295d8095e285ecef24fd8c314b2` | memoverride rewritten on public CRT APIs for MSVC>=19/Win32 (original kept for older toolchains); reintegrated in vstdlib; touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-filesystem_stdio.pdiff` | `3bfab50` | `6af7963` | `c70e1e49480a696b6efa299f95fccadbc772299c8e84231e2f23570e83dc5702` | VS2022 CMake for filesystem_stdio.dll; VS2005 FILE::_bufsiz hack kept only for _MSC_VER<1900; touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-tier3-datacache.pdiff` | `cb75350` | `b114e73` | `35f6e7c628f32c6791cb6a75c8a7e46f1d229b4e0d7a6df20377e5f4cfaaf00f` | VS2022 CMake for tier3 + appframework + datacache (datacache exports 1/1); touched sources converted to pure ASCII (copyright as `(c)`, one file already UTF-8 normalized); studiohdrstub handle casts via intptr_t (C4302 cleanup) |
| `patches/basic/vs2022-shaders.pdiff` | `2ee36d4` | `99b9fbc` | `50f343f43577d979b1963fce6e33e68f4f8126b9bdc3538412fa76fc6cf12b32` | VS2022 CMake for the shader chain: shaderapiempty, shaderapidx9 (generated rpcsal.h forwarder + bzip2 rebuilt from in-tree sources), shaderlib, vtf, materialsystem, stdshader_dx9 (in-tree generated .inc shaders), studiorender; exports 1/1, 1/1, 2/2; touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-inputsystem.pdiff` | `7223a64` | `fa9c411` | `eeeb027a76e7294d45041ee2c1221215b60d3e93a34f24c452cd0ab413c55315` | VS2022 CMake for inputsystem.dll (modern SDK xinput.h, dynamic XInput loading); touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-soundsystem.pdiff` | `8203753` | `212c66e` | `25e242beb4395fe0b7c136c7d766f6842f8e834734365881d9547d30587f9efe` | VS2022 CMake for soundsystem.dll (software WAV mixer, no Miles — the separate vaudio_miles plugin stays excluded; see engine TODOs for its null guards); touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-vaudio-minimp3.pdiff` | `6ed56f0` | `b579c56` | `aa1182867b3548e4f0139ff9c548498450effa5657a7b3cb9bd74c69d7246a6e` | Direct IVAudio MP3 decoder plugin (vendored minimp3 via prepare.py, excluded from patch) replacing vaudio_miles MP3; verified decoding episodic music at ~620x realtime with Miles-identical position/seek semantics (input byte offset) |
| `patches/basic/vs2022-bzip2.pdiff` | `4bfa459` | `c8862c9` | `5668c0c1b7fc11e8c96f9a65e03ba49d617f7808d4cf73083e28f05349437307` | Standalone bzip2 static lib rebuilt from in-tree sources (lib/public/Release/bzip2.lib) replacing the VC7 prebuilt |
| `patches/basic/vs2022-vaudio-speex.pdiff` | `f234a77` | `6b0339c` | `816e314d0a9d5c8196813f0cc3fb2f03d75376fb0f2bbf1173a5ec2f656f4008` | VS2022 CMake for vaudio_speex.dll voice codec (libspeex rebuilt from vendored in-tree sources); touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-dmxloader.pdiff` | `65ecee1` | `a6f5dec` | `750d677509765ff574864ed7d80b4c721fe33bdc768f6346c9bfb8deac04908c` | VS2022 CMake for dmxloader static lib (archive identical to original: 5 objects); touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-vgui-controls.pdiff` | `f5d8ae3` | `f9bb976` | `faa887572b0d3597ebccf0859acdfca6588b9e50ae41f2873b160a14ee55aceb` | VS2022 CMake for vgui_controls + matsys_controls static libs (archives identical to originals: 74 and 14 objects); touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-runtime-md.pdiff` | `eebb1bd` | `2571001` | `c95f538ef6288ae3fbedd592a482c24881401391a75567615b057ae14b3914bd` | Switch all modules from static CRT to DLL CRT (/MD): runtime expression fix, memoverride plain CRT declarations (`_CRTIMP` empty) and `/FORCE:MULTIPLE` for UCRT import-alias duplicates |
| `patches/basic/vs2022-steam-fake.pdiff` | `2571001` | `2a9d58e` | `be63824b5986ccbb43953ab385534031aedbf001244016efbe63a66e12b7ecb5` | Portable fake Steam API (`steam_api` shared lib from source, config-file identity/avatar/friends) + `STEAM_API_MODE=real\|fake` CMake helper for consumers |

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
