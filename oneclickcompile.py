#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""One-click build for the modernized 2007 Source Engine tree.

Interactive terminal flow:
  1. check the environment (CMake, MSVC, Git, Perl, Windows SDK)
  2. pick the source tree, an optional Orange Box content directory,
     the build profile and the number of parallel jobs
  3. fetch external dependencies (prepare.py), clone PrivateDiff and
     apply every published patch round
  4. build the selected profile (full tree / Game SDK only / SDK+tools)
  5. optionally extract game content from owned Orange Box GCFs
     (shared packs + per-game packs) into <tree>/compilati and deploy
     the freshly built binaries next to it
  6. optionally regenerate the version-6 shader blobs (.vcs)

Standard library only — no TUI framework, just ANSI terminal output.
Non-interactive use is supported with flags (--dry-run, --profile,
--src, --tob, --jobs, --skip-extract, --skip-shaders, --yes).
"""

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
import zipfile
from collections import deque

# ---------------------------------------------------------------------------
# Small ANSI TUI (no framework)
# ---------------------------------------------------------------------------

def enable_ansi():
    if os.name == "nt":
        os.system("")  # enables virtual-terminal processing on modern conhost


class C:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"


def cls():
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()


def hr(width=76, ch="─"):
    return ch * width


class TUI:
    def __init__(self):
        self.title = "SourceReforged — One-Click Compile"
        self.tail = deque(maxlen=6)
        self.phase = ""
        self.current = ""
        self.done = 0
        self.total = 0
        self.last_draw = 0.0

    def draw(self, force=False):
        now = time.time()
        if not force and now - self.last_draw < 0.12:
            return
        self.last_draw = now
        out = ["\033[H" + C.BOLD + C.CYAN + "┌" + hr(74, "─") + "┐" + C.RESET]
        title = " " + self.title
        out.append(C.BOLD + C.CYAN + "│" + C.RESET + title.ljust(74)[:74] +
                   C.BOLD + C.CYAN + "│" + C.RESET)
        out.append(C.BOLD + C.CYAN + "└" + hr(74, "─") + "┘" + C.RESET)
        if self.phase:
            out.append("")
            out.append(f"  {C.BOLD}{self.phase}{C.RESET}")
            if self.total > 0:
                pct = min(100.0, 100.0 * self.done / self.total)
                filled = int(pct / 100.0 * 46)
                bar = "█" * filled + "░" * (46 - filled)
                out.append(f"  [{C.CYAN}{bar}{C.RESET}] {pct:5.1f}%  "
                           f"({self.done}/{self.total})  {self.current}")
            elif self.current:
                out.append(f"  {self.current}")
            out.append("  " + hr(70, "·"))
        for line in self.tail:
            out.append("  " + C.DIM + line.rstrip()[:110] + C.RESET)
        out.append("")
        sys.stdout.write("\r\n".join(out) + "\n")
        sys.stdout.flush()

    def set_progress(self, phase, current, done=None, total=None):
        self.phase = phase
        self.current = current
        if done is not None:
            self.done = done
        if total is not None:
            self.total = total
        self.draw()

    def log(self, line):
        self.tail.append(line.rstrip())
        self.draw()

    def section(self, title):
        cls()
        self.phase = title
        self.current = ""
        self.tail.clear()
        self.draw(force=True)
        print(f"  {C.BOLD}{title}{C.RESET}\n")

    def prompt(self, label, default=None, choices=None):
        suffix = ""
        if choices:
            suffix = " [" + "/".join(choices) + "]"
        if default is not None:
            suffix += f" (default: {default})"
        while True:
            try:
                ans = input(f"  {C.CYAN}?{C.RESET} {label}{suffix}: ").strip()
            except EOFError:
                ans = ""
            if not ans:
                return default
            if choices and ans not in choices:
                print(f"  {C.RED}please enter one of: {', '.join(choices)}{C.RESET}")
                continue
            return ans

    def confirm(self, label, default=True):
        d = "Y/n" if default else "y/N"
        ans = self.prompt(label, default=d.upper() if default else "N")
        return ans.lower().startswith("y")


def run_stream(cmd, cwd=None, env=None, on_line=None, log_to_tail=None):
    """Run a command, streaming output lines to callbacks. Returns exit code."""
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace",
                            bufsize=1)
    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.rstrip("\n")
        if log_to_tail is not None:
            log_to_tail(line)
        if on_line is not None:
            on_line(line)
    return proc.wait()


# ---------------------------------------------------------------------------
# Environment checks
# ---------------------------------------------------------------------------

def tool_version(cmd):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        first = (out.stdout or out.stderr).splitlines()
        return first[0].strip() if first else "?"
    except Exception:
        return None


def find_vs_generator():
    """Return (generator_name, msvc_dir) for VS2026 preferred, VS2022 fallback."""
    bases = [
        ("Visual Studio 18 2026", r"C:\Program Files\Microsoft Visual Studio\18"),
        ("Visual Studio 17 2022", r"C:\Program Files\Microsoft Visual Studio\2022"),
    ]
    for gen, base in bases:
        if os.path.isdir(base):
            for edition in ("Community", "Professional", "Enterprise", "BuildTools"):
                tools = os.path.join(base, edition, "VC", "Tools", "MSVC")
                if os.path.isdir(tools):
                    versions = sorted(os.listdir(tools))
                    if versions:
                        return gen, os.path.join(tools, versions[-1])
    return None, None


def check_environment(tui):
    tui.section("Environment check")
    results = {}

    def report(name, ok, detail):
        mark = f"{C.GREEN}✓{C.RESET}" if ok else f"{C.RED}✗{C.RESET}"
        print(f"  {mark} {name:<28} {detail}")
        results[name] = ok

    py = sys.version_info
    report("Python", py >= (3, 9), f"{py.major}.{py.minor}.{py.micro}")

    cmake = shutil.which("cmake")
    report("CMake", cmake is not None,
           tool_version([cmake, "--version"]) if cmake else "not found (required)")

    gen, msvc_dir = find_vs_generator()
    report("Visual Studio (MSVC)", gen is not None,
           f"{gen} @ {msvc_dir}" if gen else "no VS2026/VS2022 found (required)")
    results["generator"] = gen

    sdk_root = r"C:\Program Files (x86)\Windows Kits\10\Include"
    report("Windows SDK", os.path.isdir(sdk_root),
           sdk_root if os.path.isdir(sdk_root) else "not found")

    git = shutil.which("git")
    report("Git (optional)", git is not None,
           tool_version([git, "--version"]) if git else "not found — PrivateDiff will be fetched as zip")

    perl = shutil.which("perl")
    report("Perl (shader step)", perl is not None,
           perl if perl else "not found — shader regeneration will be skipped")

    report("CPU threads", True, str(os.cpu_count()))
    print()
    return results


# ---------------------------------------------------------------------------
# Module lists / profiles
# ---------------------------------------------------------------------------

# Fallback copy of the Game SDK subset (see src_main/CMakeLists.txt, which
# is parsed after patches are applied when available).
SDK_FALLBACK = [
    "utils/bzip2", "utils/jpeglib", "tier0", "tier1", "mathlib", "vstdlib",
    "tier2", "bitmap", "tier3", "filesystem", "appframework", "p4lib",
    "datacache", "dmxloader", "particles", "choreoobjects",
    "vgui2/vgui_controls", "vgui2/matsys_controls", "vgui2/vgui_surfacelib",
    "materialsystem/shaderlib", "vtf", "materialsystem/shaderapiempty",
    "materialsystem/shaderapidx9", "materialsystem", "materialsystem/stdshaders",
    "studiorender", "inputsystem", "soundsystem",
    "engine/voice_codecs/minimp3", "engine/voice_codecs/speex", "engine/steam_fake",
    "launcher_main", "engine", "vgui2/src", "vguimatsurface", "gameui",
    "game/client", "game/server", "dedicated_main",
    "datamodel", "dmserializers", "movieobjects", "vgui2/dme_controls",
    "launcher", "dedicated", "scenefilecache", "soundemittersystem",
    "serverbrowser", "avi", "unicode",
    "game/client_portal", "game/server_portal",
    "game/client_tf", "game/server_tf",
    "game/client_cstrike", "game/server_cstrike",
    "game/client_dod", "game/server_dod",
    "game/client_hl1", "game/server_hl1",
    "game/client_hl2", "game/server_hl2",
    "game/client_hl2mp", "game/server_hl2mp",
]

TOOLS_EXTRA = [
    "fgdlib", "hammer", "hammer_launcher",
    "utils/qc_eyes", "sdklauncher",
    "utils/voice_tweak", "utils/hlfaceposer", "utils/hlmv", "utils/vconfig",
    "utils/elementviewer", "utils/modelbrowser", "utils/particle_test",
    "utils/scenemanager", "utils/sceneviewer", "utils/dmxedit",
    "utils/vkeyedit", "utils/motionmapper", "utils/vgui_panel_zoo",
    "utils/FileSystemOpenDialog", "utils/mxtk", "utils/lua",
    "vgui2/vlocalize", "utils/lzma",
    "tools/toolutils", "tools/actbusy", "tools/commedit", "tools/foundry",
    "tools/pet", "tools/vcdblock", "tools/vmt",
    "utils/bspzip", "utils/vbspinfo", "utils/vbsp", "utils/bsppack",
    "utils/studiomdl", "utils/texturecompile", "utils/texturecompile_launcher",
    "utils/shadercompile", "utils/shadercompile_launcher",
    "utils/vvis", "utils/vvis_launcher", "utils/vrad", "utils/vrad_launcher",
    "utils/vtex",
]


def parse_build_all_modules(script_dir):
    p = os.path.join(script_dir, "build_all_host.ps1")
    t = open(p, encoding="utf-8", errors="replace").read()
    m = re.search(r"\$Modules = @\((.*?)\)\n", t, re.S)
    if not m:
        return []
    seen = set()
    out = []
    for d in re.findall(r'"([^"]+)"', m.group(1)):
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out


def parse_sdk_subset(tree):
    cm = os.path.join(tree, "src_main", "CMakeLists.txt")
    if os.path.isfile(cm):
        t = open(cm, encoding="utf-8", errors="replace").read()
        subs = re.findall(r"add_subdirectory\(([^)]+)\)", t)
        subs = [s.strip() for s in subs if s.strip()]
        if subs:
            return subs
    return list(SDK_FALLBACK)


# ---------------------------------------------------------------------------
# Downloads: PrivateDiff + VPKEdit
# ---------------------------------------------------------------------------

def fetch_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": "SourceReforged-oneclick"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return resp.read()


def ensure_privatediff(tree, tui):
    dest = os.path.join(tree, ".tools", "PrivateDiff")
    if os.path.isfile(os.path.join(dest, "privatediff.py")):
        return dest
    tui.log("Fetching PrivateDiff (github.com/regalf/PrivateDiff) ...")
    git = shutil.which("git")
    if git:
        rc = run_stream([git, "clone", "--depth", "1",
                         "https://github.com/regalf/PrivateDiff", dest],
                        on_line=tui.log)
        if rc == 0 and os.path.isfile(os.path.join(dest, "privatediff.py")):
            return dest
    # zip fallback
    data = fetch_url("https://codeload.github.com/regalf/PrivateDiff/tar.gz/refs/heads/master")
    os.makedirs(dest, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
        for member in tf.getmembers():
            parts = member.name.split("/", 1)
            if len(parts) < 2 or not parts[1]:
                continue
            member.name = parts[1]
            tf.extract(member, dest)
    return dest


def ensure_vpkedit(tree, tui):
    dest_dir = os.path.join(tree, ".tools", "vpkedit")
    existing = os.path.join(dest_dir, "vpkeditcli.exe")
    if os.path.isfile(existing):
        return existing
    tui.log("Fetching VPKEdit (vpkeditcli) for GCF extraction ...")
    req = urllib.request.Request(
        "https://api.github.com/repos/craftablescience/VPKEdit/releases/latest",
        headers={"User-Agent": "SourceReforged-oneclick"})
    rel = json.load(urllib.request.urlopen(req, timeout=60))
    asset = None
    for a in rel.get("assets", []):
        n = a["name"].lower()
        if "win" in n and n.endswith(".zip"):
            asset = a
            break
    if not asset:
        return None
    data = fetch_url(asset["browser_download_url"])
    os.makedirs(dest_dir, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        z.extractall(dest_dir)
    for root, _dirs, files in os.walk(dest_dir):
        for f in files:
            if f.lower() == "vpkeditcli.exe":
                return os.path.join(root, f)
    return None


# ---------------------------------------------------------------------------
# Orange Box extraction
# ---------------------------------------------------------------------------

# (gcf filename, group, [(internal prefix, output dir relative to compilati), ...])
# Output dir "" means the contents land directly in the output root.
# The "shared" group (HL2 base + platform + resources) is always extracted
# when an Orange Box directory is given; per-game packs are extracted only
# when that game is selected.
GCF_MAP = [
    # shared packs
    ("half-life 2 content.gcf", "shared", [("hl2/", "")]),
    ("source 2007 shared materials.gcf", "shared", [("hl2/", "")]),
    ("source 2007 shared models.gcf", "shared", [("hl2/", "")]),
    ("source 2007 shared sounds.gcf", "shared", [("hl2/", "")]),
    ("source engine.gcf", "shared", [("platform/", "")]),
    ("source 2007 binaries.gcf", "shared", [("hl2/resource/", "hl2/resource")]),
    ("episode 1 shared.gcf", "shared", [("episodic/", "")]),
    ("half-life 2 episode one.gcf", "shared", [("episodic/", "")]),
    ("episodic 2007 shared.gcf", "shared", [("episodic/", "")]),
    # Portal
    ("portal content.gcf", "portal", [("portal/", "portal")]),
    ("portal english.gcf", "portal", [("portal/", "portal")]),
    # TF2
    ("team fortress 2 content.gcf", "tf", [("tf/", "tf")]),
    ("team fortress 2 materials.gcf", "tf", [("tf/", "tf")]),
    # Episode Two
    ("episode two content.gcf", "ep2", [("ep2/", "ep2")]),
    ("episode two maps.gcf", "ep2", [("ep2/", "ep2")]),
    ("episode two materials.gcf", "ep2", [("ep2/", "ep2")]),
]

MDLPICKER_EXTRA = {
    "LookAtCamera": (
        '\t\t"LookAtCamera"\n\t\t{\n'
        '\t\t\t"ControlName"\t\t"CheckButton"\n'
        '\t\t\t"fieldName"\t\t"LookAtCamera"\n'
        '\t\t\t"xpos"\t\t"6"\n\t\t\t"ypos"\t\t"94"\n'
        '\t\t\t"wide"\t\t"216"\n\t\t\t"tall"\t\t"24"\n'
        '\t\t\t"autoResize"\t\t"0"\n\t\t\t"pinCorner"\t\t"0"\n'
        '\t\t\t"visible"\t\t"1"\n\t\t\t"enabled"\t\t"1"\n'
        '\t\t\t"tabPosition"\t\t"1"\n'
        '\t\t\t"labelText"\t\t"Look at Camera"\n'
        '\t\t\t"textAlignment"\t\t"west"\n'
        '\t\t\t"dulltext"\t\t"0"\n\t\t\t"brighttext"\t\t"0"\n'
        '\t\t\t"Default"\t\t"0"\n\t\t}\n'
    ),
    "ChooseLightProbe": (
        '\t\t"ChooseLightProbe"\n\t\t{\n'
        '\t\t\t"ControlName"\t\t"Button"\n'
        '\t\t\t"fieldName"\t\t"ChooseLightProbe"\n'
        '\t\t\t"xpos"\t\t"6"\n\t\t\t"ypos"\t\t"116"\n'
        '\t\t\t"wide"\t\t"216"\n\t\t\t"tall"\t\t"24"\n'
        '\t\t\t"autoResize"\t\t"0"\n\t\t\t"pinCorner"\t\t"0"\n'
        '\t\t\t"visible"\t\t"1"\n\t\t\t"enabled"\t\t"1"\n'
        '\t\t\t"tabPosition"\t\t"1"\n'
        '\t\t\t"labelText"\t\t"Choose Light Probe"\n'
        '\t\t\t"textAlignment"\t\t"west"\n'
        '\t\t\t"dulltext"\t\t"0"\n\t\t\t"brighttext"\t\t"0"\n'
        '\t\t\t"Default"\t\t"0"\n\t\t}\n'
    ),
}


def patch_gameinfo(game_dir):
    p = os.path.join(game_dir, "gameinfo.txt")
    if not os.path.isfile(p):
        return
    t = open(p, encoding="utf-8", errors="surrogateescape").read()
    orig = t
    t = t.replace("|all_source_engine_paths|hl2", "hl2")
    if "../platform" not in t:
        t = re.sub(r"(Game\s+hl2)", r"\1\n\t\t\tGame\t\t\t\t|gameinfo_path|../platform", t, count=1)
    if t != orig:
        open(p, "w", encoding="utf-8", errors="surrogateescape", newline="").write(t)


def complete_mdlpicker_res(compilati, game):
    platform_res = os.path.join(compilati, "platform", "Resource")
    dest_res = os.path.join(compilati, game, "resource")
    os.makedirs(dest_res, exist_ok=True)
    for name in os.listdir(platform_res) if os.path.isdir(platform_res) else []:
        if name.lower().startswith("mdlpicker") and name.endswith(".res"):
            dst = os.path.join(dest_res, name)
            if not os.path.exists(dst):
                shutil.copy2(os.path.join(platform_res, name), dst)
    target = os.path.join(dest_res, "mdlpickerrender.res")
    if not os.path.isfile(target):
        return
    t = open(target, encoding="utf-8", errors="surrogateescape").read()
    changed = False
    for token, block in MDLPICKER_EXTRA.items():
        if token not in t:
            i = t.rfind("\t}\n}")
            if i == -1:
                i = t.rfind("\t}\r\n}")
            if i != -1:
                t = t[:i] + block + t[i:]
                changed = True
    if changed:
        open(target, "w", encoding="utf-8", errors="surrogateescape", newline="").write(t)


def extract_orange_box(tui, tob_dir, compilati, vpkedit, games_sel="all"):
    tui.section("Extracting Orange Box content")
    selected = {s.strip().lower() for s in str(games_sel).split(",") if s.strip()}
    if not selected:
        selected = {"all"}

    def included(group):
        return group == "shared" or "all" in selected or group in selected

    jobs = []
    for gcf, group, entries in GCF_MAP:
        if not included(group):
            continue
        gcf_path = os.path.join(tob_dir, gcf)
        if os.path.isfile(gcf_path):
            for prefix, outrel in entries:
                jobs.append((gcf_path, prefix, outrel))
    # TF2 reslists live at the GCF root but belong in tf/reslists
    tf2_content = os.path.join(tob_dir, "team fortress 2 content.gcf")
    if included("tf") and os.path.isfile(tf2_content):
        jobs.append((tf2_content, "reslists/", "__reslists__"))
    if not jobs:
        print(f"  {C.YELLOW}No known GCF packs found in {tob_dir} — nothing to extract.{C.RESET}")
        return False
    tui.set_progress("Extraction", "", 0, len(jobs))
    done = 0
    for gcf_path, prefix, outrel in jobs:
        name = os.path.basename(gcf_path)
        tui.set_progress("Extraction", f"{name} ({prefix})", done, len(jobs))
        if outrel == "__reslists__":
            outdir = compilati
        elif outrel:
            outdir = os.path.join(compilati, outrel)
        else:
            outdir = compilati
        os.makedirs(outdir, exist_ok=True)
        rc = run_stream([vpkedit, "--extract", prefix, "-o", outdir,
                         "--no-progress", gcf_path], log_to_tail=tui.log)
        if rc != 0:
            print(f"  {C.YELLOW}warning: extraction failed for {name} ({prefix}){C.RESET}")
            tui.tail.append(f"warning: {name} ({prefix}) failed")
        done += 1
        tui.draw(force=True)
    tmp_res = os.path.join(compilati, "reslists")
    if os.path.isdir(tmp_res):
        target = os.path.join(compilati, "tf", "reslists")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if os.path.exists(target):
            shutil.rmtree(target)
        shutil.move(tmp_res, target)
    tui.set_progress("Extraction", "done", len(jobs), len(jobs))
    print(f"\n  {C.GREEN}✓ extraction finished ({done}/{len(jobs)} packs){C.RESET}")
    return True


# ---------------------------------------------------------------------------
# Build + deploy
# ---------------------------------------------------------------------------

GAME_BIN_MAP = {
    "game/client": "episodic", "game/server": "episodic",
    "game/client_portal": "portal", "game/server_portal": "portal",
    "game/client_tf": "tf", "game/server_tf": "tf",
    "game/client_cstrike": "cstrike", "game/server_cstrike": "cstrike",
    "game/client_dod": "dod", "game/server_dod": "dod",
    "game/client_hl1": "hl1", "game/server_hl1": "hl1",
    "game/client_hl2": "hl2", "game/server_hl2": "hl2",
    "game/client_hl2mp": "hl2mp", "game/server_hl2mp": "hl2mp",
    "game/client_lostcoast": "lostcoast", "game/server_lostcoast": "lostcoast",
}


def build_modules(tui, tree, modules, generator, jobs):
    src = os.path.join(tree, "src_main")
    tui.set_progress("Building", "", 0, len(modules))
    built = 0
    for idx, mod in enumerate(modules):
        mod_dir = os.path.join(src, mod.replace("/", os.sep))
        build_dir = os.path.join(mod_dir, "build2026")
        tui.set_progress("Building", mod, idx, len(modules))
        tui.tail.append(f"=== {mod} ===")
        rc = run_stream(["cmake", "-S", mod_dir, "-B", build_dir,
                         "-G", generator, "-A", "Win32"], log_to_tail=tui.log)
        if rc != 0:
            print(f"\n  {C.RED}✗ configure failed: {mod}{C.RESET}")
            return False, built
        rc = run_stream(["cmake", "--build", build_dir, "--config", "Release",
                         "--parallel", str(jobs)], log_to_tail=tui.log)
        if rc != 0:
            print(f"\n  {C.RED}✗ build failed: {mod}{C.RESET}")
            return False, built
        built += 1
    tui.set_progress("Building", "done", len(modules), len(modules))
    return True, built


def deploy_binaries(tree, modules, compilati):
    src = os.path.join(tree, "src_main")
    bindir = os.path.join(compilati, "bin")
    os.makedirs(bindir, exist_ok=True)
    count = 0
    for mod in modules:
        out_dir = os.path.join(src, mod.replace("/", os.sep), "build2026", "bin", "Release")
        if not os.path.isdir(out_dir):
            continue
        for f in os.listdir(out_dir):
            if not f.lower().endswith((".dll", ".exe")):
                continue
            full = os.path.join(out_dir, f)
            shutil.copy2(full, os.path.join(bindir, f))
            count += 1
            game = GAME_BIN_MAP.get(mod)
            low = f.lower()
            if game and low in ("client.dll", "server.dll"):
                gdir = os.path.join(compilati, game, "bin")
                os.makedirs(gdir, exist_ok=True)
                shutil.copy2(full, os.path.join(gdir, low))
            elif mod == "launcher_main" and low == "hl2.exe":
                shutil.copy2(full, os.path.join(compilati, "hl2.exe"))
            elif mod == "dedicated_main" and low == "srcds.exe":
                shutil.copy2(full, os.path.join(compilati, "srcds.exe"))
    return count


# ---------------------------------------------------------------------------
# Main flow
# ---------------------------------------------------------------------------

def parse_patch_count(script_dir):
    p = os.path.join(script_dir, "apply_patches.py")
    if not os.path.isfile(p):
        return 0
    t = open(p, encoding="utf-8", errors="replace").read()
    m = re.search(r"PATCHES = \[(.*?)\n\]", t, re.S)
    if not m:
        return 0
    return len(re.findall(r'\(\s*"(?:basic|tool|games|engine)/', m.group(1)))


def main(argv=None):
    enable_ansi()
    ap = argparse.ArgumentParser(description="One-click build for the modernized 2007 Source tree")
    ap.add_argument("--src", help="engine tree root (containing src_main/)")
    ap.add_argument("--tob", help="The Orange Box directory with .gcf packs (optional)")
    ap.add_argument("--games", help="which games to extract from --tob: comma list of hl2,portal,tf,ep2 or 'all' (default: all)")
    ap.add_argument("--out", help="output folder name/path for deployed binaries + content (default: compiled)")
    ap.add_argument("--jobs", type=int, help="parallel build jobs")
    ap.add_argument("--profile", choices=["full", "sdk", "sdk-tools"])
    ap.add_argument("--skip-extract", action="store_true")
    ap.add_argument("--skip-shaders", action="store_true")
    ap.add_argument("--yes", action="store_true", help="accept defaults without prompting")
    ap.add_argument("--dry-run", action="store_true", help="environment check + plan only")
    args = ap.parse_args(argv)

    script_dir = os.path.dirname(os.path.abspath(__file__))
    interactive = not args.yes and not args.dry_run
    tui = TUI()

    cls()
    env = check_environment(tui)
    generator = env.get("generator")
    if not generator:
        print(f"  {C.RED}A supported Visual Studio is required (2026 or 2022). Aborting.{C.RESET}")
        return 1

    # --- choices -----------------------------------------------------------
    if interactive:
        tui.section("Configuration")
        default_src = ""
        for cand in (os.path.join(os.path.dirname(script_dir), "se2007_src"),
                     os.path.join(script_dir, "se2007_src"), os.getcwd()):
            if os.path.isdir(os.path.join(cand, "src_main")):
                default_src = cand
                break
        jobs_s = tui.prompt("Parallel build jobs -- concurrent MSBuild projects "
                            "(per-project cl batches use all cores via /MP)",
                            default=str(args.jobs or os.cpu_count()))
        try:
            jobs = max(1, int(jobs_s))
        except ValueError:
            jobs = os.cpu_count() or 4
        src = args.src or tui.prompt("Source tree root (contains src_main/)",
                                     default=default_src or None)
        tob_default = ""
        for cand in (os.path.join(os.path.dirname(os.path.abspath(src)), "TOB"),):
            if os.path.isdir(cand):
                tob_default = cand
                break
        tob = args.tob
        if not tob and not args.skip_extract:
            # Blank means SKIP (never auto-accept the guessed path on Enter);
            # typing "default" accepts the detected Orange Box directory.
            detected = f" (detected: {tob_default})" if tob_default else ""
            while True:
                try:
                    ans = input(f"  {C.CYAN}?{C.RESET} Orange Box directory with .gcf packs{detected} "
                                f"(blank = skip extraction, 'default' = use detected): ").strip()
                except EOFError:
                    ans = ""
                if not ans:
                    tob = ""
                elif ans == "default":
                    tob = tob_default
                else:
                    tob = ans
                break
        games_sel = args.games or "all"
        if tob and not args.games:
            print(f"  {C.BOLD}Which games to extract?{C.RESET} (shared HL2/platform packs are always included)")
            print("    hl2    Half-Life 2 + Episode One base content")
            print("    portal Portal")
            print("    tf     Team Fortress 2")
            print("    ep2    Episode Two")
            print("    all    everything (default)")
            games_sel = tui.prompt("Games (comma list)", default="all") or "all"
        out_name = args.out or tui.prompt("Output folder name for compiled binaries + content",
                                          default="compiled")
        profile = args.profile
        if not profile:
            print(f"  {C.BOLD}Build profile:{C.RESET}")
            print("    [full]      whole codebase (all modules from build_all_host.ps1)")
            print("    [sdk]       Game SDK only (engine + launchers + per-game client/server)")
            print("    [sdk-tools] Game SDK + Hammer, FacePoser, QC Eyes, SceneManager and other tools")
            profile = tui.prompt("Profile", default="sdk-tools", choices=["full", "sdk", "sdk-tools"])
        do_shaders = False
        if not args.skip_shaders:
            do_shaders = tui.confirm("Regenerate version-6 shader blobs (.vcs) afterwards "
                                     "(slow, needs Perl; retail v2 blobs still work with warnings)", default=False)
    else:
        jobs = args.jobs or os.cpu_count() or 4
        src = args.src or ""
        if not src:
            for cand in (os.path.join(os.path.dirname(script_dir), "se2007_src"),
                         os.path.join(script_dir, "se2007_src"), os.getcwd()):
                if os.path.isdir(os.path.join(cand, "src_main")):
                    src = cand
                    break
        tob = args.tob or ""
        games_sel = args.games or "all"
        out_name = args.out or "compiled"
        profile = args.profile or "sdk-tools"
        do_shaders = not args.skip_shaders and args.yes

    if not src or not os.path.isdir(os.path.join(src, "src_main")):
        print(f"  {C.RED}Source tree not found (need a directory containing src_main/).{C.RESET}")
        return 1
    if tob and not os.path.isdir(tob):
        print(f"  {C.YELLOW}Warning: Orange Box directory not found: {tob} — skipping extraction.{C.RESET}")
        tob = ""

    full_modules = parse_build_all_modules(script_dir)
    sdk_modules = parse_sdk_subset(src)
    if profile == "full":
        modules = full_modules
    elif profile == "sdk":
        modules = sdk_modules
    else:
        wanted = set(sdk_modules) | set(TOOLS_EXTRA)
        modules = [m for m in full_modules if m in wanted]
        for m in sdk_modules:
            if m not in modules:
                modules.append(m)

    compilati = out_name if os.path.isabs(out_name) else os.path.join(src, out_name)

    if args.dry_run:
        print(f"  {C.BOLD}Plan (dry run):{C.RESET}")
        print(f"    source tree : {src}")
        print(f"    generator   : {generator}")
        print(f"    jobs        : {jobs}")
        print(f"    profile     : {profile} ({len(modules)} modules)")
        print(f"    orange box  : {tob or '(skipped)'}")
        if tob:
            print(f"    games       : {games_sel}")
        print(f"    output dir  : {compilati}")
        print(f"    shaders     : {'yes' if do_shaders else 'no'}")
        print(f"    steps       : prepare.py → PrivateDiff → apply patches "
              f"({parse_patch_count(script_dir)} rounds) → build {len(modules)} modules"
              + (" → extract GCFs → deploy" if tob else ""))
        return 0

    # --- prepare + patches ---------------------------------------------------
    tui.section("Preparing codebase")
    prepare_py = os.path.join(script_dir, "prepare.py")
    if os.path.isfile(prepare_py):
        tui.set_progress("Prepare", "prepare.py (external dependencies)", 0, 1)
        rc = run_stream([sys.executable, prepare_py, src], log_to_tail=tui.log)
        if rc != 0:
            print(f"  {C.RED}✗ prepare.py failed{C.RESET}")
            return 1
        tui.set_progress("Prepare", "done", 1, 1)
    else:
        print(f"  {C.YELLOW}prepare.py not found next to this script — skipping.{C.RESET}")

    tui.section("Applying patches")
    privatediff = ensure_privatediff(src, tui)
    apply_py = os.path.join(script_dir, "apply_patches.py")
    total_patches = parse_patch_count(script_dir)
    state = {"done": 0}

    def patch_progress(line):
        if line.startswith("=="):
            state["done"] += 1
            tui.set_progress("Applying patches", line.strip(), state["done"], total_patches)

    if os.path.isfile(os.path.join(src, "src_main", "CMakeLists.txt")):
        print(f"  {C.YELLOW}Tree looks already patched (src_main/CMakeLists.txt present) — "
              f"skipping patch application. Use a pristine tree for a full patch run.{C.RESET}")
    else:
        rc = run_stream([sys.executable, apply_py, "--tree", src, "--tool", privatediff],
                        cwd=script_dir, on_line=patch_progress, log_to_tail=tui.log)
        if rc != 0:
            print(f"\n  {C.RED}✗ patch application failed{C.RESET}")
            return 1
        print(f"  {C.GREEN}✓ all patches applied{C.RESET}")

    # --- build ---------------------------------------------------------------
    tui.section(f"Building profile '{profile}' ({len(modules)} modules, {jobs} jobs)")
    ok, built = build_modules(tui, src, modules, generator, jobs)
    if not ok:
        print(f"\n  {C.RED}Build stopped at module {built + 1}/{len(modules)}.{C.RESET}")
        # Deploy whatever built successfully so the partial tree stays usable.
        os.makedirs(compilati, exist_ok=True)
        n_deploy = deploy_binaries(src, modules[:built], compilati)
        print(f"  {C.YELLOW}Deployed {n_deploy} binaries from the {built} completed modules "
              f"to {compilati} (fix the failing module and re-run to complete).{C.RESET}")
        return 1
    print(f"  {C.GREEN}✓ built {built} modules{C.RESET}")

    # --- extraction + deploy ---------------------------------------------------
    if tob:
        vpkedit = ensure_vpkedit(src, tui)
        if vpkedit:
            extract_orange_box(tui, tob, compilati, vpkedit, games_sel)
            for game in ("hl2", "episodic", "portal", "tf", "ep2"):
                patch_gameinfo(os.path.join(compilati, game))
            for game in ("episodic", "portal", "tf"):
                complete_mdlpicker_res(compilati, game)
            # BoxRocket scheme for the viewer tools (like the manual deployment)
            platform_res = os.path.join(compilati, "platform", "Resource")
            boxrocket = os.path.join(platform_res, "BoxRocket.res")
            if not os.path.isfile(boxrocket):
                try:
                    data = fetch_url("https://raw.githubusercontent.com/Facepunch/garrysmod/master/garrysmod/resource/BoxRocket.res")
                    os.makedirs(platform_res, exist_ok=True)
                    with open(boxrocket, "wb") as f:
                        f.write(data)
                    tui.log("BoxRocket.res fetched into platform/Resource")
                except Exception as e:
                    print(f"  {C.YELLOW}warning: could not fetch BoxRocket.res ({e}){C.RESET}")
            for game in ("episodic", "hl2"):
                dst = os.path.join(compilati, game, "resource", "BoxRocket.res")
                if os.path.isfile(boxrocket) and os.path.isdir(os.path.join(compilati, game, "resource")):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(boxrocket, dst)
        else:
            print(f"  {C.YELLOW}VPKEdit unavailable — skipping extraction.{C.RESET}")

    os.makedirs(compilati, exist_ok=True)
    n_deploy = deploy_binaries(src, modules, compilati)
    print(f"  {C.GREEN}✓ deployed {n_deploy} binaries to {compilati}{C.RESET}")

    # --- shaders (optional) -----------------------------------------------------
    if do_shaders:
        tui.section("Regenerating shader blobs (.vcs v6)")
        stdshaders = os.path.join(src, "src_main", "materialsystem", "stdshaders")
        bat = os.path.join(stdshaders, "buildshaders.bat")
        shadercompile_exe = os.path.join(src, "src_main", "utils", "shadercompile",
                                         "build2026", "bin", "Release", "shadercompile.exe")
        if not shutil.which("perl"):
            print(f"  {C.YELLOW}Perl not found — shader regeneration skipped (needs Strawberry Perl).{C.RESET}")
        elif not os.path.isfile(bat):
            print(f"  {C.YELLOW}buildshaders.bat not found — skipping shader regeneration.{C.RESET}")
        else:
            env = dict(os.environ)
            env["VALVE_NO_AUTO_P4_SHADERS"] = "1"
            env["DXSDK_DIR"] = os.path.join(src, "src_main", "dx9sdk")
            fxc_dir = os.path.join(src, "src_main", "dx9sdk", "Utilities", "bin", "x86")
            env["PATH"] = fxc_dir + os.pathsep + env.get("PATH", "")
            print(f"  {C.YELLOW}This can take a long time (single working set).{C.RESET}")
            rc = run_stream(["cmd", "/c", "buildshaders.bat", "stdshader_dx9_20b"],
                            cwd=stdshaders, env=env, log_to_tail=tui.log)
            if rc == 0:
                fxc_out = os.path.join(stdshaders, "shaders", "fxc")
                for game in ("hl2", "episodic", "portal", "tf", "ep2"):
                    gdir = os.path.join(compilati, game, "shaders")
                    if os.path.isdir(os.path.join(compilati, game)) and os.path.isdir(fxc_out):
                        os.makedirs(gdir, exist_ok=True)
                        for f in os.listdir(fxc_out):
                            if f.endswith(".vcs"):
                                shutil.copy2(os.path.join(fxc_out, f), os.path.join(gdir, f))
                print(f"  {C.GREEN}✓ shader blobs regenerated and published to game shader dirs{C.RESET}")
            else:
                print(f"  {C.YELLOW}Shader regeneration failed (rc={rc}); retail v2 blobs remain usable with warnings.{C.RESET}")

    # --- scenes.image reminder ---------------------------------------------------
    for game in ("hl2", "episodic"):
        img = os.path.join(compilati, game, "scenes", "scenes.image")
        if os.path.isdir(os.path.join(compilati, game)) and not os.path.isfile(img):
            print(f"\n  {C.YELLOW}Note: {game} has no scenes/scenes.image (not shipped in HL2/EP1 packs).{C.RESET}")
            print(f"  Generate it once with FacePoser: bin\\hlfaceposer.exe -game {game}, "
                  f"then File → Rebuild scenes.image (working dir = {os.path.join(compilati, game)}).")

    # --- summary -------------------------------------------------------------------
    tui.section("Done")
    print(f"  Profile built : {profile} ({built} modules)")
    print(f"  Source tree   : {src}")
    print(f"  Binaries      : {compilati}")
    if tob:
        print(f"  Launch        : cd \"{compilati}\" then hl2.exe -game <hl2|episodic|ep2|portal|tf> "
              f"(srcds.exe for dedicated servers)")
    else:
        print(f"  Launch        : deploy game content into {compilati} (or re-run with --tob <path>)")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
