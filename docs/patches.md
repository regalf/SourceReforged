# Patch index

All shareable rounds, grouped by category. Application order is the
`PATCHES` list in `apply_patches.py` (chronological within and across
categories as listed there), not the order on this page.

## basic

Foundation rounds: everything needed to make the 2007 tree build in a
modern environment (legacy build fixes, the VS2022/CMake support layer
module by module, the memoverride rewrite, shader chain, audio/input
plugins, runtime-library correction, portable fake Steam API).

| File | Baseline | Target | SHA-256 | Contents |
| --- | --- | --- | --- | --- |
| `patches/basic/legacy-fix1.pdiff` | `93f9d2c` | `42413ab` | `32f708fb78327d908d0b233ac905eb91e71567d6486f636e5dce452b5446a23d` | Legacy build fixes: x360 stub headers, `soundsystem` mss32.lib removal, `shaderapidx10` dx10sdk lib path |
| `patches/basic/vs2022-support1.pdiff` | `36676fc` | `186264d` | `26b082a8cce4e67488712936cc0b33a39bed7e1899bb1aa3554930711a238714` | VS2022 support layer: per-module CMake for tier0/tier1/mathlib/vstdlib and MSVC 14.44 source fixes; touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-tier2.pdiff` | `11c932b` | `153c740` | `c849bc2e2f75d92b1fd1d8ecff34d779781c7d7dad39c0e947c3cdb801bb522e` | VS2022 CMake for the tier2 static lib (builds clean, no source changes) |
| `patches/basic/vs2022-bitmap.pdiff` | `c290a4a` | `8d0f52c` | `03685341398c1f0c2e3ff2bd65bc398ba1680d8651bdd06ea11976b545cac917` | VS2022 CMake for the bitmap static lib (dx9sdk include omitted; prebuilt ATI/S3TC codecs propagated as PUBLIC link deps) |
| `patches/basic/vs2022-memoverride.pdiff` | `4dacfcc` | `0a4df3d` | `ae8b34879242769cd64260654b3cb50bdcd7c295d8095e285ecef24fd8c314b2` | memoverride rewritten on public CRT APIs for MSVC>=19/Win32 (original kept for older toolchains); reintegrated in vstdlib; touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-filesystem_stdio.pdiff` | `3bfab50` | `6af7963` | `c70e1e49480a696b6efa299f95fccadbc772299c8e84231e2f23570e83dc5702` | VS2022 CMake for filesystem_stdio.dll; VS2005 FILE::_bufsiz hack kept only for _MSC_VER<1900; touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-tier3-datacache.pdiff` | `cb75350` | `b114e73` | `35f6e7c628f32c6791cb6a75c8a7e46f1d229b4e0d7a6df20377e5f4cfaaf00f` | VS2022 CMake for tier3 + appframework + datacache (datacache exports 1/1); touched sources converted to pure ASCII (copyright as `(c)`, one file already UTF-8 normalized); studiohdrstub handle casts via intptr_t (C4302 cleanup) |
| `patches/basic/vs2022-shaders.pdiff` | `2ee36d4` | `99b9fbc` | `50f343f43577d979b1963fce6e33e68f4f8126b9bdc3538412fa76fc6cf12b32` | VS2022 CMake for the shader chain: shaderapiempty, shaderapidx9 (generated rpcsal.h forwarder + bzip2 rebuilt from in-tree sources), shaderlib, vtf, materialsystem, stdshader_dx9 (in-tree generated .inc shaders), studiorender; exports 1/1, 1/1, 2/2; touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-inputsystem.pdiff` | `7223a64` | `fa9c411` | `eeeb027a76e7294d45041ee2c1221215b60d3e93a34f24c452cd0ab413c55315` | VS2022 CMake for inputsystem.dll (modern SDK xinput.h, dynamic XInput loading); touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-soundsystem.pdiff` | `8203753` | `212c66e` | `25e242beb4395fe0b7c136c7d766f6842f8e834734365881d9547d30587f9efe` | VS2022 CMake for soundsystem.dll (software WAV mixer, no Miles — the separate vaudio_miles plugin stays excluded; see engine TODOs for its null guards); touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-vaudio-minimp3.pdiff` | `6ed56f0` | `b579c56` | `aa1182867b3548e4f0139ff9c548498450effa5657a7b3cb9bd74c69d7246a6e` | Direct IVAudio MP3 decoder plugin (vendored minimp3 via prepare.py, excluded from patch) replacing vaudio_miles MP3; verified decoding episodic music at ~620x realtime with Miles-identical position/seek semantics (input byte offset) |
| `patches/basic/vs2022-bzip2.pdiff` | `4bfa459` | `c8862c9` | `5668c0c1b7fc11e8c96f9a65e03ba49d617f7808d4cf73083e28f05349437307` | Standalone bzip2 static lib rebuilt from in-tree sources (lib/public/Release/bzip2.lib) replacing the VC7 prebuilt |
| `patches/basic/vs2022-vaudio-speex.pdiff` | `f234a77` | `6b0339c` | `816e314d0a9d5c8196813f0cc3fb2f03d75376fb0f2bbf1173a5ec2f656f4008` | VS2022 CMake for vaudio_speex.dll voice codec (libspeex rebuilt from vendored in-tree sources); touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-dmxloader.pdiff` | `65ecee1` | `a6f5dec` | `750d677509765ff574864ed7d80b4c721fe33bdc768f6346c9bfb8deac04908c` | VS2022 CMake for dmxloader static lib (archive identical to original: 5 objects); touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-vgui-controls.pdiff` | `f5d8ae3` | `f9bb976` | `faa887572b0d3597ebccf0859acdfca6588b9e50ae41f2873b160a14ee55aceb` | VS2022 CMake for vgui_controls + matsys_controls static libs (archives identical to originals: 74 and 14 objects); touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-runtime-md.pdiff` | `eebb1bd` | `2571001` | `c95f538ef6288ae3fbedd592a482c24881401391a75567615b057ae14b3914bd` | Switch all modules from static CRT to DLL CRT (/MD): runtime expression fix, memoverride plain CRT declarations (`_CRTIMP` empty) and `/FORCE:MULTIPLE` for UCRT import-alias duplicates |
| `patches/basic/vs2022-steam-fake.pdiff` | `2571001` | `2a9d58e` | `be63824b5986ccbb43953ab385534031aedbf001244016efbe63a66e12b7ecb5` | Portable fake Steam API (`steam_api` shared lib from source, config-file identity/avatar/friends) + `STEAM_API_MODE=real\|fake` CMake helper for consumers |
| `patches/basic/vs2022-engine.pdiff` | `faed1e7` | `0a8f7c5` | `fcab7a0d1d600b958a2c235f3cbfc55b67dcd173adc2ac9f7a4576f8d9a8f3ce` | VS2022 CMake for engine.dll (266 files, STEAM_API_MODE=real default, rpcsal forwarder, vaudio null-guards + vaudio_minimp3 load switch, CDKey lib dropped) and standalone jpeglib rebuild; touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-launcher.pdiff` | `8088125` | `9850a39` | `0019813af4ee376d4d697c6cb3d654727362a2f23987bb4c42ae456e2c9dd736` | VS2022 CMake for launcher_main hl2.exe redirector (smoke-tested: our launcher + engine/core DLLs boot episodic ep1_citadel_00 with retail game DLLs) |
| `patches/basic/vs2022-vgui-dll.pdiff` | `8e6d6ed` | `66acdbf` | `c07299334bbfd9177f594771658e37e06b63d57619a41000d06f2a9e7fbe1693` | VS2022 CMake for vgui_surfacelib + vgui2.dll (VGuiMatSurface, exports 1/1); touched sources converted to pure ASCII (copyright as `(c)`) |
| `patches/basic/vs2022-games.pdiff` | `85c0cf4` | `a75651e` | `a08edd7991123f3011df70a43ec459523ce44bcd42f2a66d2b9fcce21f3c0d4c` | VS2022 CMake for client_episodic/server_episodic/GameUI/dedicated_main (srcds)/vguimatsurface + particles/choreoobjects (cbase.h PCH kept, .vcproj `UsePCH=0` files excluded); modern-MSVC fixes (pointer-trick `offsetof` in dt_recv/dt_send/datamap, `abs` casts, `<typeinfo>`, `DECLARE_INTERPOLATION();` removals); runtime fixes (`_heapmin()` marker in memoverride, `_aligned_realloc` → `MemAlloc_ReallocAligned` in memdbgon.h, perfuipanel loop bound — WinDbg/PDB diagnosed); full-stack EP1 boot + dedicated smoke verified; touched sources converted to pure ASCII |

## tool

Per-tool standalone rounds (editor/compiler utilities), one subfolder
per tool under `patches/tool/<tool>/`. These build on the `basic`
foundation and are applied after it, in list order.

| File | Baseline | Target | SHA-256 | Contents |
| --- | --- | --- | --- | --- |
| `patches/tool/bspzip/vs2022-bspzip.pdiff` | `d8da470` | `823f61b` | `95042a85b5b2131100df9ef16b7a779d22303a967f3f93a7b1f5c7f3cb8f66e9` | VS2022 CMake for the bspzip console tool (BSP embedded-file zip listings/packing); smoke-verified `-dir` output identical to retail on `ep1_citadel_00.bsp` (537 entries); touched sources converted to pure ASCII |
| `patches/tool/vbspinfo/vs2022-vbspinfo.pdiff` | `823f61b` | `9c9310d` | `b76dfdb15a8a1bd778eb51a41e76fdf33b4036dfd669be1bef06f28b7558cd5e` | VS2022 CMake for the vbspinfo console tool (BSP object statistics); `__DATE__` literal-spacing fix for MSVC 14.44; smoke-verified statistics output on `ep1_citadel_00.bsp`; touched sources converted to pure ASCII |
| `patches/tool/vbsp/vs2022-vbsp.pdiff` | `9c9310d` | `171f1ee` | `bf31d1bbe707cc93610b71095f1bbe6737cabfb6dbef1bd355d1a1b5bebd2d52` | VS2022 CMake for the vbsp map compiler (50 TUs); ATI/S3TC codec libs linked explicitly (bitmap consumed as `.lib` does not propagate PUBLIC deps) + `/NODEFAULTLIB:LIBC`; smoke banner/usage with `-game episodic`; touched sources converted to pure ASCII |
| `patches/tool/studiomdl/vs2022-studiomdl.pdiff` | `5dccf29` | `7e9db76` | `80a0546c54a9b460692ced6e1bfb137344d28e22451c9d7fc01ee5debbc4f3a0` | VS2022 CMake for studiomdl plus its prebuilt deps rebuilt from in-tree sources (`datamodel` with Parsifal C sources compiled in, `dmserializers`, `movieobjects`, `nvtristrip`) and `Rpcrt4` link; touched sources converted to pure ASCII |
| `patches/tool/bsppack/vs2022-bsppack.pdiff` | `7e9db76` | `4b7fb1e` | `5f050d98da35f79e64d1983c176a4b04fbd4d1e4a1900791ea5af53b956f983d` | VS2022 CMake for the bsppack DLL (BSP embedded-file packing library used by the editor/toolchain); touched sources converted to pure ASCII |
| `patches/tool/texturecompile/vs2022-texturecompile.pdiff` | `4b7fb1e` | `d17328e` | `75d758cd462ecd49c1cb5eeb2aa634b95a3d3960119a5f3ac1189a5a21885f7e` | VS2022 CMake for texturecompile_dll + texturecompile launcher (texture compilation pipeline used by vtex); touched sources converted to pure ASCII |
| `patches/tool/shadercompile/vs2022-shadercompile.pdiff` | `d17328e` | `9637f20` | `63c267d1d7b98ddb1786146572b77d11a9c733995223bc58d43e9ef1301c05a7` | VS2022 CMake for shadercompile_dll + launcher; Windows SDK `rpcsal.h` forwarder generated at configure time (2010 DXSDK header shadows it), `<hash_map>` deprecation silenced, `cfgprocessor` const-cast fix; touched sources converted to pure ASCII |
| `patches/tool/vvis/vs2022-vvis.pdiff` | `9637f20` | `7c5e492` | `22282cbe590ce0ae8f9e13a14a3e94aa03051a9a331aca9865a170b50a0f78e3` | VS2022 CMake for vvis_dll + vvis launcher (VIS compiler, VMPI cluster support as in the original project); touched sources converted to pure ASCII |
| `patches/tool/vrad/vs2022-vrad.pdiff` | `7c5e492` | `5f89191` | `3ef647de1bf31d81b85aa9ba32eaf4a08ec3dfc965341f449046002e9b90a99a` | VS2022 CMake for vrad_dll + vrad launcher (radiosity compiler); ATI/S3TC codec libs linked explicitly + `/NODEFAULTLIB:LIBC`; touched sources converted to pure ASCII |
| `patches/tool/vtex/vs2022-vtex.pdiff` | `5f89191` | `17cb492` | `1200300dad74e717f066c528e0b026222da635efc008fbda4c3841085ba4f47c` | VS2022 CMake for vtex_dll + vtex launcher (combined CMakeLists mirroring the two .vcproj in `utils/vtex`); ATI/S3TC explicit link; touched sources converted to pure ASCII |

## engine (future)

_No patches yet. Modifications to engine behaviour and systems will
land here once the basic foundation is complete and the engine itself
builds (see `docs/decisions.md`).
