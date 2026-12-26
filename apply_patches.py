#!/usr/bin/env python3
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
     "92f25ad79a11d0ebf5d4464206b7b19361d16303ed6dad7c06b774f199f56b3e"),
    ("basic/vs2022-tier2.pdiff",
     "c849bc2e2f75d92b1fd1d8ecff34d779781c7d7dad39c0e947c3cdb801bb522e"),
    ("basic/vs2022-bitmap.pdiff",
     "03685341398c1f0c2e3ff2bd65bc398ba1680d8651bdd06ea11976b545cac917"),
    ("basic/vs2022-memoverride.pdiff",
     "36952210cb8c14eee41de5690783ba7c1ba978d8cb1afce2f532bf16513fe0bd"),
    ("basic/vs2022-filesystem_stdio.pdiff",
     "f25669ec220a1ca7f04c1ecdbc50d3a8a939f637c66627815c27f64ddfd457a1"),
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
