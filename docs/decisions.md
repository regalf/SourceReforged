# Decision log

Selected design decisions behind the patches in this repository, newest
first in spirit but numbered in the order they were taken. This is a
living document: when a decision changes, the entry gets a "Superseded"
note instead of being rewritten.

## D1. Fake Steam API instead of the vendored Win32 steam_api (temporary workaround)

**Context.** The 2007 tree links `steam_api.lib`: a Win32/x86-only import
library for the proprietary `steam_api.dll`. There is no x64 build and no
usable Linux build in the tree (the referenced Linux `steam_api_i486.so`
is not even present), and the library cannot be recompiled — its sources
are Valve's, not in the tree. That blocks any Linux or 64-bit build.

**Decision.** Implement our own portable fake Steam API
(`engine/steam_fake`, round `vs2022-steam-fake`): the same `S_API`
surface the engine links against, built from source, with a
configurable local identity from `steam_fake.ini` (persona name,
SteamID64, avatar image, friend list), callback dispatch for the events
offline play needs (logon, persona state, stats), and no-op
gameserver/master-updater objects. Consumers select the backend with
the CMake option **`STEAM_API_MODE=real|fake`**
(`src_main/cmake/SteamApiMode.cmake`).

**Status: temporary workaround, not the final fix.** The fake backend
exists so Linux and Win64 builds are unblocked now. The final step is
adapting to the real post-2013 Steamworks SDK (which ships 64-bit
`steam_api64.dll` / `libsteam_api.so`) behind the same
`STEAM_API_MODE` option, once the engine round is in and we can measure
what actually breaks. Until then, `real` remains the default on
Win32/x86 and `fake` is the default elsewhere.

## D2. Miles excluded; OpenMiles evaluated and rejected; direct decoders instead

**Context.** Miles in this tree is only the `vaudio_miles` plugin: MP3
streaming plus a voice codec, both through the Miles ASI/RIB provider
system in `mss32.dll` (whose headers/import lib are absent from the
tree). The `soundsystem.dll` mixer never used Miles.

**Decision.** Exclude `vaudio_miles` from the basic build. An isolated
OpenMiles spike (branch `test/openmiles`, never merged) showed it is
export-ABI compatible but crashes with the retail plugin in both
configurations: its RIB/ASI entry naming and attribute semantics
(spaced names, string attributes, positional fallback table) do not
match the retail plugin's underscore names + `HATTRIB` tokens.
Adapting `milesbase` to OpenMiles would cost as much as writing the
decoders directly. So: MP3 is implemented directly behind `IVAudio`
(8 virtuals) with a pinned minimp3 build, voice uses the in-tree
Speex sources rebuilt like bzip2, and the engine round adds the two
null-guards so a missing audio plugin degrades instead of crashing.

**Status:** in force. OpenMiles may be revisited only for the
legacy-authentic track (running unmodified retail binaries).

## D3. memoverride rewritten on public CRT APIs (not excluded forever)

**Context.** `memoverride.cpp` reimplements VS2005 CRT internals
(`_*_base`, `*_dbg`, `__p__crt*`) that no longer exist in the modern
UCRT. It was first excluded from `vstdlib` (with a TODO) to unblock
builds, but almost every DLL includes it.

**Decision.** Add a modern (MSVC ≥ 19, Win32) implementation routed
only through public CRT entry points into tier0's `IMemAlloc`, keeping
the original implementation verbatim in the `#else` branch for older
toolchains. `_recalloc`/`_msize` stay with libucrt (duplicate-symbol
errors otherwise); the `_aligned_offset_*` stubs keep their original
NULL behaviour.

## D4. DLL CRT (/MD) everywhere, with memoverride linkage fixes

**Context.** Early per-module CMakeLists accidentally selected the
static CRT (`MultiThreaded`), unlike the originals. Switching to
`MultiThreadedDLL` exposed two latent issues: memoverride's
malloc-family definitions being coerced into exports by dllimport
declarations (C4273), and UCRT import-library alias thunks duplicating
`_malloc`/`_free`.

**Decision.** Correct runtime expression in all CMakeLists
(`MultiThreaded$<$<CONFIG:Debug>:Debug>DLL`), make memoverride's TU
compile against plain CRT declarations (`_CRTIMP` predefined empty),
and `/FORCE:MULTIPLE` only on memoverride-consuming modules. Published
as the `vs2022-runtime-md` fixup round so already-applied trees convert
in place. Full clean rebuild (26 modules) passes under `/MD`.

## D5. Encoding: touched files become ASCII; whole-tree UTF-8 only after patches

**Context.** Legacy sources are Windows-1252. Pdiff hashes cover exact
baseline bytes, so transcoding before applying patches breaks hunk
location (verified).

**Decision.** Convert each legacy file to pure ASCII in the round that
first touches it (in practice almost always the single copyright-sign
byte, written as standard `(c)`). Whole-tree UTF-8 conversion is the
optional last step (`convert_to_utf8.py`, after patches), never the
first.

## D6. External dependencies via prepare.py; in-tree sources rebuilt

**Context.** Some rounds build against third-party code: minimp3
(single header, not in tree) and vendored-but-prebuilt libs (bzip2 VC7,
libspeex).

**Decision.** Patches carry only this project's own changes. External
single-file deps are fetched by `prepare.py` (pinned commit + SHA-256,
idempotent) into the tree before building. Code whose sources are
already vendored in the tree (bzip2, libspeex) is recompiled from those
sources instead of linking the ancient prebuilt binaries.

## D7. DXSDK header shadowing worked around in CMake, not by editing SDK headers

**Context.** The 2010 DXSDK `rpcsal.h` in `dx9sdk/include` shadows the
modern SDK's and lacks the `__RPC__*xcount*` macros current headers
use (1,428 errors in shaderapidx9).

**Decision.** Generate a one-line forwarder `rpcsal.h` to the modern
SDK header at configure time, first on the include path. Applied
identically to every dx9sdk-include consumer.

## D8. Patches organized by category; repo-meta files excluded

**Context.** A flat `patches/` folder does not scale past the
foundation rounds, and our own repo files (`.gitignore`, `PLAN.md`)
made rounds fail on pristine external trees (verified against the
public `uvbs/source-2007` copy, whose files are byte-identical to our
baseline).

**Decision.** Patches live in category folders (`basic/` now,
`engine/` later); application order is the `PATCHES` list in
`apply_patches.py`. Public pdiff generation excludes repo-meta files
and vendored downloads, so the full sequence applies prepare → patches
→ build on any pristine tree.

## D9. Licensing: patches GPL-3.0-or-later, tool MIT, base sources untouched

**Context.** Pdiffs contain only this project's added lines (hashes
for removed segments, never original text), so they can be licensed
and published on their own.

**Decision.** Everything authored for this project in the public repo
(patches' added lines, scripts) is GPL-3.0-or-later. The PrivateDiff
tool remains MIT. The 2007 base sources remain under their owners'
licenses and are never redistributed here (see README disclaimer).

## D10. Per-module standalone CMake builds (VS2022, C++14, /MD, `tchar=char`)

**Context.** MSBuild/VS2022 cannot consume the VS2005 `.vcproj` files,
and the original mangling proves the code was built without `_UNICODE`
(e.g. `DevMsg` is `const char*`), despite the project files claiming a
Unicode charset.

**Decision.** One hand-written `CMakeLists.txt` per module translating
the `.vcproj` Release settings (defines, includes, runtime, PCH where
the project actually uses it), C++14 (VS2022's default C++17 removes
constructs this code uses, e.g. `std::auto_ptr`), no `_UNICODE`, DLL
CRT. Modules link earlier modules by name from `lib/public/Release`;
`build_all_host.ps1` rebuilds everything from scratch in dependency
order. A single superbuild can replace this later without changing
module boundaries.

## D11. libjpeg: keep rebuilt IJG jpeg6b for now; libjpeg-turbo evaluated for later

**Context.** The tree vendors IJG libjpeg 6b sources
(`utils/jpeglib`, headers in `public/jpeglib`, `JPEG_LIB_VERSION 62`).
We already rebuild them from source like bzip2 (the prebuilt VC-era
`.lib` references the removed `__iob_func`). The maintained successor
is libjpeg-turbo (3.2.2 verified: official source tarball SHA-256
`6d47c2b5…` matches the release digest).

**Verification (header diff, 2026-12-26).** Turbo's `jpeglib.h` is an
additive superset of the in-tree v62 header: zero removed declarations,
`jpeg_decompress_struct` grows 78→84 fields and `jpeg_compress_struct`
57→67 with none removed, `jpeg_error_mgr` unchanged. Engine JPEG use
is a tiny surface (create compress/decompress, scanline I/O, stdio
dest/source, error manager; screenshot path), with no
`JPEG_LIB_VERSION` checks in engine code. No engine code changes are
expected — headers and library must simply switch together.

**Decision.** Deferred, not now. JPEG in this engine is a cold path
(screenshots and occasional texture loads), so turbo's SIMD speed buys
almost nothing today, while swapping means a new pinned download via
`prepare.py` (like minimp3), turbo's own CMake/NASM considerations, and
re-verification — churn right after the first successful engine build.
The real arguments for turbo are security fixes vs jpeg6b CVEs and
active maintenance. Revisit as an isolated spike after the engine runs
end-to-end: build turbo (SIMD off first), compile the JPEG consumers
against its headers, roundtrip-test encode/decode vs jpeg6b output,
then decide. Until then the rebuilt in-tree jpeg6b stays.

## D12. Bink is vendored-binary only: keep on Win32, replace or stub elsewhere

**Context.** The tree contains the Bink SDK header
(`common/bink/bink.h`), the Win32 import library
(`lib/common/binkw32.lib`) and the runtime `binkw32.dll` — but no
decoder sources (the implementation lives inside RAD's binary). The
engine uses Bink only for startup/intro movies
(`engine/sys_mainwind.cpp`).

**Decision.** Keep linking the prebuilt import library on Win32 (it
links cleanly today). There is no source to rebuild for Linux/x64, so
when those ports arrive the options are an FFmpeg-based playback path
(FFmpeg decodes Bink) or stubbing intro playback (engine already
tolerates a failed `BinkOpen`). Revisit at the Linux/x64 round; no
action needed for the Win32 basic build.

## D13. Bink playback replaced by FFmpeg/libavcodec (supersedes D12's open choice)

**Context.** D12 left the Linux/x64 Bink question open (vendored
binary only, no decoder sources). Options considered: stubbing intro
playback, transcoding the `.bik` assets to VP9/AV1 (WebM), writing a
custom Bink decoder, or decoding with FFmpeg/libavcodec, whose native
Bink demuxer/decoder (video + audio) has been mature for years.

**Decision.** Use FFmpeg/libavcodec's Bink support for movie playback
when the Linux/x64 client arrives, keeping the original `.bik` assets
unchanged (no transcoding: VP9/AV1 solve an encoding/streaming problem
we do not have, add a generation of quality loss and heavier decoders,
and still need FFmpeg or equivalent to decode). Integration shape:
pinned FFmpeg shared libraries fetched by `prepare.py` (like other
externals), dynamically linked (LGPL-friendly), behind our own thin
player wrapper so libav* API churn stays contained, with a stub
fallback that skips intros when FFmpeg is unavailable. Win32 keeps the
vendored `binkw32.dll` for parity until the switch. Medium effort,
maximum fidelity.

**Status:** decided; implementation deferred to the Linux/x64 client
round (a dedicated server never plays movies, so nothing blocks on
this before then).

## D14. Havok replacement via forked VPhysics-Jolt on latest Jolt (future phase)

**Context.** The modern track needs a Havok replacement (the Win32
`basic` build keeps the retail `vphysics.dll` as oracle). Options
considered: write a Bullet backend from scratch (the original
assumption), or adapt
[VPhysics-Jolt](https://github.com/misyltoad/VPhysics-Jolt) ("Volt":
MIT glue over [Jolt Physics](https://github.com/jrouwe/JoltPhysics/),
itself MIT), which already implements most of the IVPhysics surface
for Source 2013. Its two known gaps are breakable constraints and
raycast vehicles (README feature table). Its pinned Jolt submodule
(`bbdece36`, 2025-03-08) predates Jolt 5.0; upstream Jolt is at
v5.7.x, so porting to their old Jolt first and upgrading later would
be wasted work.

**Decision.** When the whole tree builds with modern compilers, fork
VPhysics-Jolt and vendor the *latest* Jolt (pinned via `prepare.py`)
directly: port the glue once, against both the 2007
`public/vphysics` interfaces and current Jolt APIs, as an isolated
`/std:c++20` target whose Jolt headers never leak into the 2007 public
headers. Spike first (build + EP1 boot with the two features still
stubbed), then close the gaps clean-room: a breakable-constraint
manager over Jolt constraints, and raycast-vehicle tuning against the
2007 vehicle controller — behavior modeled from the public
interfaces, the game-side vehicle/breakable code in this tree, and
observed retail behavior. Proprietary reference material, if consulted
at all, stays outside every repository: no Havok code is copied into
the tree or into `.pdiff` files; what ships is our own adapter code.
Generic improvements may be offered upstream as PRs.

**Status:** decided; implementation deferred until the tree-wide
modern-compiler build (GUI/tools waves) is complete.

## D15. Box3D kept as a modular second physics backend option

**Context.** D14 selects Jolt (via forked VPhysics-Jolt) because the
adapter glue already exists. An alternative open physics engine is
[Box3D](https://github.com/erincatto/Box3D) by Erin Catto (MIT,
C library) — the engine Facepunch adopted in s&box in July 2025,
replacing Valve's closed Rubikon (s&box itself open-sourced its layer
in 2026 over proprietary Source 2 binaries). Box3D is not Valve-gated
in any way; it simply has no Source VPhysics adapter today.

**Decision.** Keep Box3D as the documented second option behind the
same configure-time backend switch as D14 (e.g.
`VPHYSICS_BACKEND=jolt|box3d`), so the backend stays modular: the
2007 `public/vphysics` adapter interface is the seam, and swapping
the engine underneath is a CMake option, not a tree-wide change.
Jolt remains the primary path (Volt glue exists); Box3D would need a
fresh adapter written clean-room against the same parity criteria
(breakable constraints, raycast vehicles, EP1 behavior vs retail).

**Status:** decided as a future option; no work scheduled unless the
Jolt spike (D14) hits a blocker or a Box3D adapter effort is chosen
deliberately.
