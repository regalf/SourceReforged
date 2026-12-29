<#
.SYNOPSIS
    Build every VS2026/CMake module of a patched Source 2007 tree, in
    dependency order.

.DESCRIPTION
    Each module is configured and built standalone (per-module
    CMakeLists.txt, Visual Studio 18 2026 generator, Win32, Release).
    Modules link earlier modules by name from src_main/lib/public/Release,
    so the order below matters and the build stops at the first failure.

    Run prepare.py and apply_patches.py first. Use -Clean to wipe every
    build2026 directory and src_main/lib/public/Release/*.lib first,
    proving the tree builds from scratch.

.EXAMPLE
    .\build_all_host.ps1 -Tree C:\path\to\se2007_src -Clean
#>
param(
    [string]$Tree = "",
    [switch]$Clean,
    [switch]$SdkOnly
)

$ErrorActionPreference = Stop

if (-not $Tree) {
    $candidate = Join-Path (Split-Path $PSScriptRoot -Parent) "se2007_src"
    if (Test-Path $candidate) { $Tree = $candidate }
}
if (-not $Tree -or -not (Test-Path (Join-Path $Tree "src_main"))) {
    throw "Usage: .\build_all_host.ps1 -Tree <engine-tree-root-containing-src_main>"
}
$Tree = (Resolve-Path $Tree).Path
$Src = Join-Path $Tree "src_main"

# Dependency order: SDK-free support layer, services, shader chain,
# audio/input plugins, UI controls.
$Modules = @(
    "utils/bzip2",
    "utils/jpeglib",
    "tier0",
    "tier1",
    "mathlib",
    "vstdlib",
    "tier2",
    "bitmap",
    "tier3",
    "filesystem",
    "appframework",
    "p4lib",
    "datacache",
    "dmxloader",
    "particles",
    "choreoobjects",
    "vgui2/vgui_controls",
    "vgui2/matsys_controls",
    "vgui2/vgui_surfacelib",
    "materialsystem/shaderlib",
    "vtf",
    "materialsystem/shaderapiempty",
    "materialsystem/shaderapidx9",
    "materialsystem",
    "materialsystem/stdshaders",
    "studiorender",
    "inputsystem",
    "soundsystem",
    "engine/voice_codecs/minimp3",
    "engine/voice_codecs/speex",
    "engine/steam_fake",
    "launcher_main",
    "engine",
    "vgui2/src",
    "vguimatsurface",
    "gameui",
    "game/client",
    "game/server",
    "game/client_portal",
    "game/server_portal",
    "game/client_tf",
    "game/server_tf",
    "game/client_cstrike",
    "game/server_cstrike",
    "game/client_dod",
    "game/server_dod",
    "game/client_hl1",
    "game/server_hl1",
    "game/client_hl2",
    "game/server_hl2",
    "game/client_hl2mp",
    "game/server_hl2mp",
    "game/client_lostcoast",
    "game/server_lostcoast",
    "dedicated_main",
    "utils/bspzip",
    "utils/vbspinfo",
    "utils/vbsp",
    "datamodel",
    "dmserializers",
    "movieobjects",
    "vgui2/dme_controls",
    "utils/nvtristriplib",
    "utils/studiomdl",
    "utils/bsppack",
    "utils/texturecompile",
    "utils/lzma",
    "utils/texturecompile_launcher",
    "utils/shadercompile",
    "utils/shadercompile_launcher",
    "utils/vvis",
    "utils/vvis_launcher",
    "utils/vrad",
    "utils/vrad_launcher",
    "utils/vtex",
    "utils/captioncompiler",
    "utils/demoinfo",
    "utils/dist2alpha",
    "utils/dmxconvert",
    "utils/finddbgdll",
    "utils/height2normal",
    "utils/height2ssbump",
    "utils/kvc",
    "utils/localization_check",
    "utils/mdlcheck",
    "utils/mksheet",
    "utils/normal2ssbump",
    "utils/pfm2tgas",
    "utils/pfmcomp",
    "utils/psdinfo",
    "utils/simdtest",
    "utils/splitskybox",
    "utils/tgadiff",
    "utils/unusedcontent",
    "utils/vcd_sound_check",
    "utils/vmf_tweak",
    "utils/vmtcheck",
    "utils/vtf2tga",
    "utils/vtfdiff",
    "utils/vtfscrew",
    "utils/xwad",
    "utils/vcdimport",
    "utils/vcdupdate",
    "utils/vice",
    "utils/cubelight",
    "utils/dumpmatsyshelp",
    "utils/newdat",
    "utils/paginate",
    "utils/sptconvert",
    "utils/Texturesynth",
    "launcher",
    "dedicated",
    "scenefilecache",
    "soundemittersystem",
    "serverbrowser",
    "avi",
    "unicode",
    "fgdlib",
    "hammer",
    "hammer_launcher",
    "utils/qc_eyes",
    "sdklauncher",
    "utils/mxtk",
    "utils/voice_tweak",
    "utils/hlfaceposer",
    "utils/hlmv",
    "utils/vconfig",
    "utils/elementviewer",
    "utils/modelbrowser",
    "utils/particle_test",
    "utils/scenemanager",
    "utils/sceneviewer",
    "utils/lua",
    "utils/dmxedit",
    "utils/vkeyedit",
    "utils/motionmapper",
    "utils/vgui_panel_zoo",
    "utils/FileSystemOpenDialog",
    "vgui2/vlocalize",
    "tools/toolutils",
    "tools/actbusy",
    "tools/commedit",
    "tools/foundry",
    "tools/pet",
    "tools/vcdblock",
    "tools/vmt"
)

# Game SDK subset (modern equivalent of the original Game_SDK.sln):
# support layer + engine + launchers + the per-game client/server
# modules. Kept in sync with src_main/CMakeLists.txt.
$SdkModules = @(
    "utils/bzip2",
    "utils/jpeglib",
    "tier0",
    "tier1",
    "mathlib",
    "vstdlib",
    "tier2",
    "bitmap",
    "tier3",
    "filesystem",
    "appframework",
    "p4lib",
    "datacache",
    "dmxloader",
    "particles",
    "choreoobjects",
    "vgui2/vgui_controls",
    "vgui2/matsys_controls",
    "vgui2/vgui_surfacelib",
    "materialsystem/shaderlib",
    "vtf",
    "materialsystem/shaderapiempty",
    "materialsystem/shaderapidx9",
    "materialsystem",
    "materialsystem/stdshaders",
    "studiorender",
    "inputsystem",
    "soundsystem",
    "engine/voice_codecs/minimp3",
    "engine/voice_codecs/speex",
    "engine/steam_fake",
    "launcher_main",
    "engine",
    "vgui2/src",
    "vguimatsurface",
    "gameui",
    "game/client",
    "game/server",
    "dedicated_main",
    "datamodel",
    "dmserializers",
    "movieobjects",
    "vgui2/dme_controls",
    "launcher",
    "dedicated",
    "scenefilecache",
    "soundemittersystem",
    "serverbrowser",
    "avi",
    "unicode",
    "game/client_portal",
    "game/server_portal",
    "game/client_tf",
    "game/server_tf",
    "game/client_cstrike",
    "game/server_cstrike",
    "game/client_dod",
    "game/server_dod",
    "game/client_hl1",
    "game/server_hl1",
    "game/client_hl2",
    "game/server_hl2",
    "game/client_hl2mp",
    "game/server_hl2mp"
)

if ($SdkOnly) {
    $Modules = $SdkModules
    Write-Host "SdkOnly: building Game SDK subset ($($Modules.Count) modules)"
}

if ($Clean) {
    $releaseLibs = Join-Path $Src "lib/public/Release"
    if (Test-Path $releaseLibs) {
        Remove-Item (Join-Path $releaseLibs "*.lib") -Force -ErrorAction SilentlyContinue
        Write-Host "cleaned lib/public/Release/*.lib"
    }
}

foreach ($module in $Modules) {
    $dir = Join-Path $Src $module
    $build = Join-Path $dir "build2026"
    if ($Clean -and (Test-Path $build)) {
        Remove-Item $build -Recurse -Force
    }
    Write-Host "=== $module ==="
    cmake -S $dir -B $build -G "Visual Studio 18 2026" -A Win32 | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "configure failed: $module" }
    cmake --build $build --config Release --parallel 20 | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "build failed: $module" }
}

Write-Host "ALL MODULES BUILT OK ($($Modules.Count) modules)"
