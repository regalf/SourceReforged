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
| `patches/basic/vs2022-support1.pdiff` | `36676fc` | `186264d` | `92f25ad79a11d0ebf5d4464206b7b19361d16303ed6dad7c06b774f199f56b3e` | VS2022 support layer: per-module CMake for tier0/tier1/mathlib/vstdlib and MSVC 14.44 source fixes |
| `patches/basic/vs2022-tier2.pdiff` | `11c932b` | `153c740` | `c849bc2e2f75d92b1fd1d8ecff34d779781c7d7dad39c0e947c3cdb801bb522e` | VS2022 CMake for the tier2 static lib (builds clean, no source changes) |
| `patches/basic/vs2022-bitmap.pdiff` | `c290a4a` | `8d0f52c` | `03685341398c1f0c2e3ff2bd65bc398ba1680d8651bdd06ea11976b545cac917` | VS2022 CMake for the bitmap static lib (dx9sdk include omitted; prebuilt ATI/S3TC codecs propagated as PUBLIC link deps) |
| `patches/basic/vs2022-memoverride.pdiff` | `4dacfcc` | `0a4df3d` | `36952210cb8c14eee41de5690783ba7c1ba978d8cb1afce2f532bf16513fe0bd` | memoverride rewritten on public CRT APIs for MSVC>=19/Win32 (original kept for older toolchains); reintegrated in vstdlib |
| `patches/basic/vs2022-filesystem_stdio.pdiff` | `3bfab50` | `6af7963` | `f25669ec220a1ca7f04c1ecdbc50d3a8a939f637c66627815c27f64ddfd457a1` | VS2022 CMake for filesystem_stdio.dll; VS2005 FILE::_bufsiz hack kept only for _MSC_VER<1900 |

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

## Repository layout rules

- The engine tree itself is **not** in this repository and must never be
  committed here.
- Normal unified diffs (`.patch`) must never be committed here either: they
  would expose original removed/context lines. Only hash-based `.pdiff`
  files belong in `patches/`.
- New rounds are added as `patches/<category>/<name>.pdiff` and listed in
  the table above with baseline/target commits and the file SHA-256. The
  application order is the `PATCHES` list in `apply_patches.py`.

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
