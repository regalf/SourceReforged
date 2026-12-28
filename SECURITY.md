# Security Policy

## ⚠️ Critical warning: do not expose builds from this codebase

**Never expose a server built from this code to the Internet or to any
untrusted network, and never connect a client built from this code to an
untrusted server.**

This project modernizes a **2007** game engine tree. That codebase predates
roughly two decades of security fixes that were applied upstream after 2007,
and none of those fixes are present here. The network-facing code on both
sides — packet parsing, stringtables, entity/networked-variable handling,
map, model, material, sound and resource-file parsing, voice and download
handling — contains the vulnerability classes that were repeatedly found and
fixed in later Source Engine versions, including memory-corruption bugs that
can lead to **remote code execution (RCE) on both the dedicated server and
the game client**.

Anyone able to reach such a server, or able to get a client to connect to a
malicious server or to load a malicious map/resource/save file, may be able
to compromise the host machine.

Rules for safe use:

- Run builds from this code **locally and offline only**, on machines and
  networks you fully control.
- Prefer a disposable virtual machine or sandbox for any experimentation.
- Do not open untrusted maps, mods, save files, or other game content with a
  client built from this code.
- This project is for preservation, education, and local play. It is not a
  maintained server product and must not be treated as one.

## Supported versions

Only the latest state of the `master` branch of this repository (the newest
patch rounds) receives security-relevant fixes, and only when a fix round is
published. The underlying 2007 code is unmaintained upstream; there is no
support lifecycle, no backports, and no guarantee that any given issue will
be fixed. Older patch states are unsupported.

## Reporting a vulnerability

Please report suspected vulnerabilities **privately first**:

- Prefer GitHub's private vulnerability reporting for this repository
  ("Security" → "Report a vulnerability"), if enabled.
- Otherwise, open a GitHub issue **without exploit details or proof-of-concept
  code**, stating only that you have found a security issue and asking for a
  private contact channel. Do not publish working exploits in public issues.

Please include, when you can do so safely:

- the affected game/module (e.g. `games/tf`, `basic`, `tool/hammer`) and the
  patch state you built from;
- a symptom-level description (e.g. "crash while parsing a crafted
  stringtable on the dedicated server") without weaponizable detail;
- whether a fix `.pdiff` (see [CONTRIBUTING.md](CONTRIBUTING.md)) is already
  available.

Reports are reviewed on a best-effort basis. Because the baseline is a 2007
codebase, many reports will describe vulnerabilities that are already known
in later upstream versions; a report is still useful if it identifies the
affected code path in this tree so a fix round can be written for it.
