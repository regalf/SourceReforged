#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Convert a patched tree's text files from Windows-1252 to UTF-8.

Run this AFTER apply_patches.py, not before: the .pdiff rounds hash the
exact bytes of the pristine Windows-1252 baseline, so converting first
would change those bytes (e.g. the copyright line) and the patches
would no longer locate their hunks. After the patches are applied, the
files a round touched are already pure ASCII ((c) instead of the
copyright sign) and are left untouched by this script; every other text
file is transcoded to UTF-8.

Detection, per file:
- binary files are skipped (known binary extensions, or a NUL byte in
  the first 8 KiB);
- files whose bytes are already valid UTF-8 are skipped;
- everything else is decoded as Windows-1252 (bytes undefined in
  cp1252 fall back to the corresponding Latin-1 code points) and
  written back as UTF-8, preserving all other bytes including line
  endings.

Usage:
    python convert_to_utf8.py <tree-root> [--dry-run]

The tree root is the directory containing src_main/. The .git,
build2022 and __pycache__ directories are skipped.
"""

import argparse
import os
import sys

SKIP_DIRS = {".git", "build2022", "__pycache__"}
BINARY_EXTS = {
    ".lib", ".exe", ".dll", ".pdb", ".obj", ".o", ".a", ".so", ".dylib",
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tga", ".dds", ".ico",
    ".wav", ".mp3", ".ogg", ".bik", ".dat", ".bin", ".pak", ".bsp",
    ".vmf", ".ttf", ".woff", ".woff2", ".zip", ".gz", ".bz2", ".7z",
    ".class", ".jar",
}


def decode_cp1252(data):
    try:
        return data.decode("cp1252")
    except UnicodeDecodeError:
        # Bytes undefined in cp1252 (81/8D/8F/90/9D): map them -- and
        # only them -- through Latin-1 so decoding never fails.
        out = []
        for b in data:
            if b < 128 or b >= 0xA0:
                out.append(chr(b))
            else:
                try:
                    out.append(bytes([b]).decode("cp1252"))
                except UnicodeDecodeError:
                    out.append(chr(b))
        return "".join(out)


def convert_file(path, dry_run=False):
    """Return 'converted', 'utf8' (already), 'binary' or 'unchanged'."""
    if os.path.splitext(path)[1].lower() in BINARY_EXTS:
        return "binary"
    with open(path, "rb") as f:
        data = f.read()
    if b"\x00" in data[:8192]:
        return "binary"
    if all(b < 128 for b in data):
        return "unchanged"
    try:
        data.decode("utf-8")
        return "utf8"
    except UnicodeDecodeError:
        pass
    if not dry_run:
        with open(path, "wb") as f:
            f.write(decode_cp1252(data).encode("utf-8"))
    return "converted"


def convert_tree(root, dry_run=False):
    stats = {"converted": 0, "utf8": 0, "binary": 0, "unchanged": 0}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            result = convert_file(os.path.join(dirpath, fn), dry_run)
            stats[result] += 1
    return stats


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Convert a patched tree's text files to UTF-8")
    ap.add_argument("tree", help="tree root (directory containing src_main/)")
    ap.add_argument("--dry-run", action="store_true",
                    help="report what would be converted, write nothing")
    args = ap.parse_args(argv)
    if not os.path.isdir(args.tree):
        print(f"error: tree not found: {args.tree}", file=sys.stderr)
        return 1
    stats = convert_tree(args.tree, args.dry_run)
    verb = "would convert" if args.dry_run else "converted"
    print(f"{verb}: {stats['converted']} file(s) to UTF-8; "
          f"already UTF-8: {stats['utf8']}; "
          f"pure ASCII: {stats['unchanged']}; "
          f"binary skipped: {stats['binary']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
