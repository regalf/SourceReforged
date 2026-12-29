#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Download pinned external dependencies into a pristine/patched tree.

The .pdiff rounds contain only this project's own changes, so third-party
single-file libraries they build against are deliberately NOT part of
the patches. This script fetches them instead: every dependency is
pinned by URL (commit) and SHA-256, and is verified after download
before being written into place. It is idempotent: a file that already
matches its pinned hash is skipped.

Run this BEFORE applying the patches (the downloaded files are new
externals that no patch hash depends on), or any time before building:

    python prepare.py <tree-root>

<tree-root> is the directory containing src_main/. To see what would be
fetched without downloading anything, add --dry-run.
"""

import argparse
import hashlib
import io
import os
import sys
import tarfile
import urllib.request

# Each entry: destination relative to the tree root, pinned source URL,
# and the SHA-256 the downloaded bytes must match.
DEPENDENCIES = [
    {
        "name": "minimp3.h",
        "url": "https://raw.githubusercontent.com/lieff/minimp3/"
               "43ca0d8b20ff6a03c69de11f355364fc290c0cb7/minimp3.h",
        # lieff/minimp3 @ 43ca0d8b20ff6a03c69de11f355364fc290c0cb7 (CC0)
        "sha256": "fd0653dd2fc64a508013bf1069259a1d83dd225ebbebc2971295f1249603bd4e",
        "dest": "src_main/engine/voice_codecs/minimp3/minimp3.h",
    },
    {
        # Open-source Lua 5.1.1 (lua/lua on GitHub, MIT). Replaces the
        # prebuilt lib/common/lua.lib (2007-era objects referencing plain
        # pre-UCRT CRT symbols) for dmxedit. Headers match the in-tree
        # 5.1.1 headers in src_main/common (lua.h/luaconf.h/lualib.h).
        "name": "Lua 5.1.1",
        "url": "https://codeload.github.com/lua/lua/tar.gz/refs/tags/v5.1.1",
        "sha256": "df4fedfa18332e21784b8ef197be49296a90ac17d6187cdb8fb3588c28e227ef",
        "dest": "src_main/thirdparty/lua-5.1.1",
        "archive": "tar.gz",
        "sentinel": "lapi.c",
    },
]


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def fetch_archive(dep, tree, dry_run=False):
    dest = os.path.join(tree, dep["dest"])
    sentinel = os.path.join(dest, dep.get("sentinel", ""))
    if os.path.isfile(sentinel):
        print(f"ok (already present): {dep['dest']}")
        return True
    print(f"fetch: {dep['dest']}")
    print(f"  from {dep['url']}")
    if dry_run:
        return True
    req = urllib.request.Request(dep["url"],
                                 headers={"User-Agent": "SourceReforged-prepare"})
    with urllib.request.urlopen(req) as resp:  # noqa: S310 (pinned URL above)
        data = resp.read()
    digest = sha256_hex(data)
    if digest != dep["sha256"]:
        print(f"error: {dep['name']}: SHA-256 mismatch "
              f"(got {digest}, expected {dep['sha256']})", file=sys.stderr)
        return False
    os.makedirs(dest, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
        for member in tf.getmembers():
            parts = member.name.split("/", 1)
            if len(parts) < 2 or not parts[1]:
                continue
            member.name = parts[1]
            tf.extract(member, dest)
    print(f"  installed ({len(data)} bytes, sha256 verified)")
    return True


def fetch_one(dep, tree, dry_run=False):
    if dep.get("archive"):
        return fetch_archive(dep, tree, dry_run)
    dest = os.path.join(tree, dep["dest"])
    if os.path.isfile(dest):
        with open(dest, "rb") as f:
            if sha256_hex(f.read()) == dep["sha256"]:
                print(f"ok (already present): {dep['dest']}")
                return True
        print(f"replace (hash mismatch): {dep['dest']}")
    else:
        print(f"fetch: {dep['dest']}")
    print(f"  from {dep['url']}")
    if dry_run:
        return True
    req = urllib.request.Request(dep["url"],
                                 headers={"User-Agent": "SourceReforged-prepare"})
    with urllib.request.urlopen(req) as resp:  # noqa: S310 (pinned URL above)
        data = resp.read()
    digest = sha256_hex(data)
    if digest != dep["sha256"]:
        print(f"error: {dep['name']}: SHA-256 mismatch "
              f"(got {digest}, expected {dep['sha256']})", file=sys.stderr)
        return False
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dest)
    print(f"  installed ({len(data)} bytes, sha256 verified)")
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Download pinned external dependencies into a tree")
    ap.add_argument("tree", help="tree root (directory containing src_main/)")
    ap.add_argument("--dry-run", action="store_true",
                    help="report what would be fetched, download nothing")
    args = ap.parse_args(argv)
    if not os.path.isdir(args.tree):
        print(f"error: tree not found: {args.tree}", file=sys.stderr)
        return 1
    for dep in DEPENDENCIES:
        if not fetch_one(dep, args.tree, args.dry_run):
            return 1
    print("PREPARE OK" if not args.dry_run else "PREPARE CHECK OK (dry run)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
