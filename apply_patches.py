#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply the SourceReforged .pdiff collection, in order, to a pristine tree.

The patches are cumulative rounds: apply them in the listed order and every
new file a round introduces (including CMakeLists.txt files) is created in
the tree by the patch itself -- there are no separate files to copy.

You need a clone of the PrivateDiff tool repository
(https://github.com/regalf/PrivateDiff); this script only drives its
check/apply API, it does not vendor the tool.

Usage:
    python apply_patches.py --tree <pristine-tree> --tool <PrivateDiff-clone>
    python apply_patches.py --tree <pristine-tree> --tool <...> --check-only
    python apply_patches.py --tree <...> --tool <...> --convert-utf8-after

--convert-utf8-after additionally runs convert_to_utf8.py on the tree
after all patches are applied. The conversion must run last: the
patches hash the exact bytes of the Windows-1252 pristine baseline, so
converting beforehand would break their hunks.

--tool accepts either the PrivateDiff clone directory or the path to
privatediff.py inside it. Each patch is verified (dry run) immediately
before being applied; application stops at the first failure. A patch is
atomic, but earlier patches in the sequence stay applied if a later one
fails -- there is no undo across patches.
"""

import argparse
import hashlib
import importlib.util
import os
import sys

# Ordered cumulative rounds: (path under patches/, sha256 of the .pdiff).
# Paths are grouped by category folder (basic/, engine/, ...); the folder
# is only organization -- the order patches are applied is this list.
PATCHES = [
    ("basic/legacy-fix1.pdiff",
     "32f708fb78327d908d0b233ac905eb91e71567d6486f636e5dce452b5446a23d"),
    ("basic/vs2022-support1.pdiff",
     "26b082a8cce4e67488712936cc0b33a39bed7e1899bb1aa3554930711a238714"),
    ("basic/vs2022-tier2.pdiff",
     "c849bc2e2f75d92b1fd1d8ecff34d779781c7d7dad39c0e947c3cdb801bb522e"),
    ("basic/vs2022-bitmap.pdiff",
     "03685341398c1f0c2e3ff2bd65bc398ba1680d8651bdd06ea11976b545cac917"),
    ("basic/vs2022-memoverride.pdiff",
     "ae8b34879242769cd64260654b3cb50bdcd7c295d8095e285ecef24fd8c314b2"),
    ("basic/vs2022-filesystem_stdio.pdiff",
     "c70e1e49480a696b6efa299f95fccadbc772299c8e84231e2f23570e83dc5702"),
    ("basic/vs2022-tier3-datacache.pdiff",
     "35f6e7c628f32c6791cb6a75c8a7e46f1d229b4e0d7a6df20377e5f4cfaaf00f"),
    ("basic/vs2022-shaders.pdiff",
     "50f343f43577d979b1963fce6e33e68f4f8126b9bdc3538412fa76fc6cf12b32"),
    ("basic/vs2022-inputsystem.pdiff",
     "eeeb027a76e7294d45041ee2c1221215b60d3e93a34f24c452cd0ab413c55315"),
    ("basic/vs2022-soundsystem.pdiff",
     "25e242beb4395fe0b7c136c7d766f6842f8e834734365881d9547d30587f9efe"),
    ("basic/vs2022-vaudio-minimp3.pdiff",
     "aa1182867b3548e4f0139ff9c548498450effa5657a7b3cb9bd74c69d7246a6e"),
    ("basic/vs2022-bzip2.pdiff",
     "5668c0c1b7fc11e8c96f9a65e03ba49d617f7808d4cf73083e28f05349437307"),
    ("basic/vs2022-vaudio-speex.pdiff",
     "816e314d0a9d5c8196813f0cc3fb2f03d75376fb0f2bbf1173a5ec2f656f4008"),
    ("basic/vs2022-dmxloader.pdiff",
     "750d677509765ff574864ed7d80b4c721fe33bdc768f6346c9bfb8deac04908c"),
    ("basic/vs2022-vgui-controls.pdiff",
     "faa887572b0d3597ebccf0859acdfca6588b9e50ae41f2873b160a14ee55aceb"),
    ("basic/vs2022-runtime-md.pdiff",
     "c95f538ef6288ae3fbedd592a482c24881401391a75567615b057ae14b3914bd"),
    ("basic/vs2022-steam-fake.pdiff",
     "be63824b5986ccbb43953ab385534031aedbf001244016efbe63a66e12b7ecb5"),
    ("basic/vs2022-engine.pdiff",
     "fcab7a0d1d600b958a2c235f3cbfc55b67dcd173adc2ac9f7a4576f8d9a8f3ce"),
    ("basic/vs2022-launcher.pdiff",
     "0019813af4ee376d4d697c6cb3d654727362a2f23987bb4c42ae456e2c9dd736"),
    ("basic/vs2022-vgui-dll.pdiff",
     "c07299334bbfd9177f594771658e37e06b63d57619a41000d06f2a9e7fbe1693"),
    ("basic/vs2022-games.pdiff",
     "a08edd7991123f3011df70a43ec459523ce44bcd42f2a66d2b9fcce21f3c0d4c"),
    ("tool/bspzip/vs2022-bspzip.pdiff",
     "95042a85b5b2131100df9ef16b7a779d22303a967f3f93a7b1f5c7f3cb8f66e9"),
    ("tool/vbspinfo/vs2022-vbspinfo.pdiff",
     "b76dfdb15a8a1bd778eb51a41e76fdf33b4036dfd669be1bef06f28b7558cd5e"),
    ("tool/vbsp/vs2022-vbsp.pdiff",
     "bf31d1bbe707cc93610b71095f1bbe6737cabfb6dbef1bd355d1a1b5bebd2d52"),
    ("tool/studiomdl/vs2022-studiomdl.pdiff",
     "80a0546c54a9b460692ced6e1bfb137344d28e22451c9d7fc01ee5debbc4f3a0"),
    ("tool/bsppack/vs2022-bsppack.pdiff",
     "5f050d98da35f79e64d1983c176a4b04fbd4d1e4a1900791ea5af53b956f983d"),
    ("tool/texturecompile/vs2022-texturecompile.pdiff",
     "75d758cd462ecd49c1cb5eeb2aa634b95a3d3960119a5f3ac1189a5a21885f7e"),
    ("tool/shadercompile/vs2022-shadercompile.pdiff",
     "63c267d1d7b98ddb1786146572b77d11a9c733995223bc58d43e9ef1301c05a7"),
    ("tool/vvis/vs2022-vvis.pdiff",
     "22282cbe590ce0ae8f9e13a14a3e94aa03051a9a331aca9865a170b50a0f78e3"),
    ("tool/vrad/vs2022-vrad.pdiff",
     "3ef647de1bf31d81b85aa9ba32eaf4a08ec3dfc965341f449046002e9b90a99a"),
    ("tool/vtex/vs2022-vtex.pdiff",
     "1200300dad74e717f066c528e0b026222da635efc008fbda4c3841085ba4f47c"),
]


def load_privatediff(tool):
    if os.path.isdir(tool):
        tool = os.path.join(tool, "privatediff.py")
    if not os.path.isfile(tool):
        raise SystemExit(f"error: privatediff.py not found at: {tool}")
    spec = importlib.util.spec_from_file_location("privatediff", tool)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Apply SourceReforged .pdiff patches in order to a tree")
    ap.add_argument("--tree", required=True,
                    help="pristine engine tree to patch")
    ap.add_argument("--tool", required=True,
                    help="PrivateDiff clone dir (or path to privatediff.py)")
    ap.add_argument("--check-only", action="store_true",
                    help="verify only, write nothing (each patch is checked "
                         "against the tree as-is; nothing is applied)")
    ap.add_argument("--convert-utf8-after", action="store_true",
                    help="after applying everything, convert the tree's "
                         "remaining Windows-1252 text files to UTF-8 "
                         "(see convert_to_utf8.py); never before")
    args = ap.parse_args(argv)

    if not os.path.isdir(args.tree):
        print(f"error: tree not found: {args.tree}", file=sys.stderr)
        return 1
    pd = load_privatediff(args.tool)
    patches_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "patches")

    for name, expected_sha256 in PATCHES:
        path = os.path.join(patches_dir, name)
        if not os.path.isfile(path):
            print(f"error: patch file missing: {path}", file=sys.stderr)
            return 1
        with open(path, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        if digest != expected_sha256:
            print(f"error: {name}: SHA-256 mismatch "
                  f"(got {digest}, expected {expected_sha256})",
                  file=sys.stderr)
            return 1
        with open(path, "r", encoding="utf-8", errors="surrogateescape") as f:
            text = f.read()
        try:
            print(f"== {name}")
            for line in pd.apply_patch(text, args.tree, dry_run=True):
                print(f"   check: {line}")
            if args.check_only:
                print("   CHECK OK")
                continue
            for line in pd.apply_patch(text, args.tree):
                print(f"   {line}")
            print("   APPLIED OK")
        except pd.PatchError as e:
            print(f"error: {name}: {e}", file=sys.stderr)
            print("hint: the tree must be at the baseline this round was "
                  "generated against, with all previous rounds already "
                  "applied (see the table in README.md).", file=sys.stderr)
            return 1

    print("ALL PATCHES " + ("CHECKED OK" if args.check_only else "APPLIED OK"))

    if args.convert_utf8_after and not args.check_only:
        here = os.path.dirname(os.path.abspath(__file__))
        spec = importlib.util.spec_from_file_location(
            "convert_to_utf8", os.path.join(here, "convert_to_utf8.py"))
        converter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(converter)
        stats = converter.convert_tree(args.tree)
        print(f"UTF-8 conversion: converted {stats['converted']} file(s); "
              f"already UTF-8: {stats['utf8']}; "
              f"pure ASCII: {stats['unchanged']}; "
              f"binary skipped: {stats['binary']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
