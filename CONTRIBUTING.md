# Contributing

Thanks for your interest in modernizing the 2007 Source Engine tree. This
repository contains only hash-based `.pdiff` patches (see the
[README](README.md)); contributions follow the same rule: **share the
`.pdiff`, not a normal diff**. Please also read the
[Code of Conduct](CODE_OF_CONDUCT.md) — by participating you agree to abide
by it.

## Step 0 — Get a working baseline first

1. Obtain a pristine 2007 tree by your own means (this repository does not
   provide the sources; see the README).
2. Clone the PrivateDiff tool repository:
   https://github.com/regalf/PrivateDiff
3. Apply **all** published patches, in order, and prepare external
   dependencies:

```sh
python prepare.py <tree-root>
python apply_patches.py --tree <tree-root> --tool ./PrivateDiff
```

4. Confirm the baseline builds (e.g. `build_all_host.ps1` from a clean state)
   before changing anything. Every contribution is made against this fully
   patched tree.

> **Security reminder:** do not expose servers/clients built from this 2007
> codebase to untrusted networks. See [SECURITY.md](SECURITY.md).

## Step 1 — One issue per problem

Open **one GitHub issue per problem**. Do not bundle unrelated problems into
a single issue. Please include:

- affected game/module (e.g. Portal settings UI, TF2 listen-server spawn,
  `basic` build layer, a specific tool);
- what you expected vs. what happens, with steps to reproduce;
- your environment (OS, compiler/generator, patch state);
- relevant log excerpts (sanitized — no personal data, no exploit detail;
  see SECURITY.md for vulnerability reports).

Search existing issues first to avoid duplicates.

## Step 2 — One pull request per problem solved

Open **one pull request per problem fixed**, linked to its issue. A PR
contains the fix as a **`.pdiff` file generated with PrivateDiff**
(`tools/make_patches.py` in the PrivateDiff repository produces both the
shareable `.pdiff` and a local-only normal diff from the baseline tree
before your change and the modified tree after it — only the `.pdiff` is
shared here).

Place the `.pdiff` in the matching category folder under `patches/`:

- `basic/` — foundation/build fixes needed to compile in a modern
  environment;
- `tool/<tool>/` — a fix for a specific tool (e.g. `tool/hammer/`);
- `games/<game>/` — a fix specific to one game (e.g. `games/tf/`,
  `games/portal/`);
- `engine/` — engine behaviour changes (discuss in the issue first).

Name it descriptively, e.g. `vs2026-tf-listen-spawn-crash.pdiff`. The PR
description must state:

- the problem (link the issue);
- the **starting commit hash of this SourceReforged repository** — the commit
  whose patch chain (`apply_patches.py` state) you applied to prepare the
  base tree your `.pdiff` was generated against. This lets a maintainer
  reproduce your exact starting point and test the patch exactly as you
  created it, even if `master` has moved on since;
- the engine-tree base commit your `.pdiff` was diffed against;
- how you verified the fix (build + smoke test). Normal unified diffs (`.patch` files) and engine-tree commits are
never accepted — they would expose original source text (see the README
layout rules).

Conventions for the code you touch:

- All comments and documentation in **English**.
- Convert any legacy file you touch to pure ASCII in the same change
  (copyright sign `©` → `(c)`); whole-tree UTF-8 conversion happens only
  after all patches, never before.
- Keep the change minimal and focused on the one problem; no drive-by
  refactors.

## Step 3 — Validation and merge

A maintainer validates every PR before merging:

1. SourceReforged is checked out at the starting commit stated in the PR
   and its full patch chain is applied to a pristine tree, reproducing the
   contributor's exact starting point;
2. the `.pdiff` SHA-256 is recorded and the patch is checked/applied against
   that baseline state;
3. the patched tree is rebuilt (and smoke-tested where relevant);
4. on merge, the patch is appended to the `PATCHES` list in
   `apply_patches.py` and to the index in `docs/patches.md`, so it becomes
   part of the cumulative chain every user applies with
   `apply_patches.py`.

If validation fails (wrong baseline, hash mismatch, build break), the PR is
sent back with details — regenerate the `.pdiff` against the current tip of
`master` and update the PR. Because the chain is cumulative, patches must
apply cleanly in sequence; when in doubt, test by applying all rounds from
scratch on a pristine tree.
