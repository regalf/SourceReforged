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
    ("tool/captioncompiler/vs2022-captioncompiler.pdiff",
     "0019b9f45cbe5cd969c9a1def4a239fae2344d6cee3a02723a96b16e18bfb4f6"),
    ("tool/demoinfo/vs2022-demoinfo.pdiff",
     "842edb0fb4080479805fbda93da1b5b5743b56345492a2e59fc5e20e5c9a210c"),
    ("tool/dist2alpha/vs2022-dist2alpha.pdiff",
     "9f7a954a6c53918e8ef77fb06859d9f7e17103432823edfa36f467bb3d684648"),
    ("tool/dmxconvert/vs2022-dmxconvert.pdiff",
     "be8d18aaf5f671c33db4f1f60f3f973ef9e97f87406ee4d8419c9ee82791abb4"),
    ("tool/finddbgdll/vs2022-finddbgdll.pdiff",
     "33c8a3cf82da1103f8b24b6cad0222f9aaa7eb0f9cc0b54e62ceb2af4fc1ef42"),
    ("tool/height2normal/vs2022-height2normal.pdiff",
     "1f7cd637e051353f47c1a9fe858fb182436bf9d2b653c5accae9a910b26cb248"),
    ("tool/height2ssbump/vs2022-height2ssbump.pdiff",
     "8cb9c41af6f425af7cb2c86808d2709ade576af3b3a966a94f142109e0cd99d2"),
    ("tool/kvc/vs2022-kvc.pdiff",
     "bc331d6a42592d9477d6265d8f57670253bd0bb7d7a91bac6ed4a04a4b8b067e"),
    ("tool/localization_check/vs2022-localization_check.pdiff",
     "ba3961e8e32af4df1645b4c63950eac0cf4863d2222f50dd512da76d24bef952"),
    ("tool/mdlcheck/vs2022-mdlcheck.pdiff",
     "6bdb32a83eb256ff2f07405fd24a788634fa774e356a38eb2cb33bf3eab12bbc"),
    ("tool/mksheet/vs2022-mksheet.pdiff",
     "c44eba4656171190c9243421d8e80de33b62dea0924ee7967b3257b778ed8a67"),
    ("tool/normal2ssbump/vs2022-normal2ssbump.pdiff",
     "13c03de1f3ea04b10e43649d42db70e0f9a3f5f9be2fc4022948abea390266ec"),
    ("tool/pfm2tgas/vs2022-pfm2tgas.pdiff",
     "0ebc49cf1cf70a536a85c4c6dc76234129cb51512fba89ef482959b7841e6144"),
    ("tool/pfmcomp/vs2022-pfmcomp.pdiff",
     "757ca3547ee6cb4bcc980d14334e52e2a4f26b48ebc0e374566fb0e85f89bee1"),
    ("tool/psdinfo/vs2022-psdinfo.pdiff",
     "b9843ef052cd9434671bb9d91a2c35548137bcc6e60ca58ee2a826e92aea0fb5"),
    ("tool/simdtest/vs2022-simdtest.pdiff",
     "6465d8c97ca09f414528f4cffc6cf3571920cc15c2a03383ed71c4ddd977482d"),
    ("tool/splitskybox/vs2022-splitskybox.pdiff",
     "666c1d35a7d55f0687f553444e38f05d5eb5239cbabdcbc6d4bd833b379562d8"),
    ("tool/tgadiff/vs2022-tgadiff.pdiff",
     "1cafb584934db8fae0b65792b817f893f547701b441fd66f138bfdd9d30d425a"),
    ("tool/unusedcontent/vs2022-unusedcontent.pdiff",
     "e23d8ba91c3d18f2df5bd9aff5a2c6a0e7f23b68155042fd8d1a70d06996d27b"),
    ("tool/vcd_sound_check/vs2022-vcd_sound_check.pdiff",
     "6ea2af3b6e24ad2fcd076663b74d4ee5b67b4ef9f233cca5611b4791d93b1a20"),
    ("tool/vmf_tweak/vs2022-vmf_tweak.pdiff",
     "adfb8a0029e8a9ad6a1422977313dab86de90aecf1f713c65e65bd240c5a61af"),
    ("tool/vmtcheck/vs2022-vmtcheck.pdiff",
     "4ba2d346815274bfed8798ba9e65269a0b090ae6d24981fcccf409e3f67d86c6"),
    ("tool/vtf2tga/vs2022-vtf2tga.pdiff",
     "150f409eccca023867b39b4f5ce5859e571314f28be632992043df593d6805a3"),
    ("tool/vtfdiff/vs2022-vtfdiff.pdiff",
     "09dcb77b1b7341f953555c0153cf407cc32fcb2f8e5559495665606c3bbf60ee"),
    ("tool/vtfscrew/vs2022-vtfscrew.pdiff",
     "16be59fd06442e7d5ff59e743bb643cb6fd86cb25a985c0f0213262a5e247d12"),
    ("tool/xwad/vs2022-xwad.pdiff",
     "a66f9539768ba1f49197140bc074273adb9a9fdad5dbe51b5404200a69431011"),
    ("tool/vcdimport/vs2022-vcdimport.pdiff",
     "fb9b3dfe1fd43f426ee005d0fdfa8763002bdedee5461951b94a74864a32e778"),
    ("tool/vcdupdate/vs2022-vcdupdate.pdiff",
     "8498407e28350863eeb93915817a702ed3dc0a2608961c84bbe9c43a7f7e7400"),
    ("tool/vice/vs2022-vice.pdiff",
     "6a6eb34260609e47086148ae35668b763ed93f16dfbec1e93483b1fe9e3a2905"),
    ("tool/cubelight/vs2022-cubelight.pdiff",
     "10a2a1a2868bcb52532fe6216f64ed4b3d1a5e509896b65ba05d978df73812b0"),
    ("tool/dumpmatsyshelp/vs2022-dumpmatsyshelp.pdiff",
     "c7c818a57cd49a6a06beb96888fc51ffade2951993a69fe600b94600c3b446ec"),
    ("tool/newdat/vs2022-newdat.pdiff",
     "e4ffc7641c2224c85caced12521c5a912669ff644116783b33b71934fd7abea7"),
    ("tool/paginate/vs2022-paginate.pdiff",
     "e2127da7fb230b06591cbed29842030257c586b38edabf6f8bcadbffea9d7471"),
    ("tool/sptconvert/vs2022-sptconvert.pdiff",
     "03a491734102e5a80e1dc08907724eb70f21978720393f8b73e53684afb01ef7"),
    ("tool/Texturesynth/vs2022-Texturesynth.pdiff",
     "61c443a32173d0061b6df92e5f34ef0745dffc9e64ee320dec6b2f50730032fc"),
    ("tool/hammer/vs2022-hammer.pdiff",
     "c04603523489939f85499cd4eea447f887b5ed394eebfae4401f32234dc4586a"),
    ("basic/vs2022-libs.pdiff",
     "497e851a206a3aade16ab399cf8750d5b6afd1c342d6417973a02ae4a94e629c"),
    ("tool/qc_eyes/vs2022-qc_eyes.pdiff",
     "d14af16ae73d9abd584268b8f7ef7dc818b35f788e194a28bd2ca6900d9d558f"),
    ("tool/sdklauncher/vs2022-sdklauncher.pdiff",
     "fdb6f289e68f70a5c9fe3d955406a830806931e5f1d95a6b97e24a66567a64e8"),
    ("tool/shadercompile/vs2022-shadercompile-stl-fix.pdiff",
     "76089ea5c5fa0cee9ef8411c290de1fc1b17987baca557813252c5e4cb5e5224"),
    ("basic/vs2026-mxtk.pdiff",
     "f1d45097e116bec0fedcbe45ed24c25187ba41bda0a8ed9b874461c5a382eda8"),
    ("basic/vs2026-p4lib.pdiff",
     "a528b9b41c13fc3af4edaf34e36b43c2672614077445d031ebb033e625d9dfd9"),
    ("basic/vs2026-dme_controls.pdiff",
     "54b3ab85d081866e79f7d6cec29164426c0c77a1ea146629757742cdc14dbc4d"),
    ("tool/voice_tweak/vs2026-voice_tweak.pdiff",
     "c8e7388290b7d4ff2a16c8f50129ec2137158547ee0fe0482f8ecd35e1c4adaa"),
    ("tool/hlfaceposer/vs2026-hlfaceposer.pdiff",
     "3fa6710524ad1807206969770db8bb39d81b786d862cfa304a3b980dc7c66d9d"),
    ("tool/hlmv/vs2026-hlmv.pdiff",
     "07bd60b5016009cea44cdc7d8311255f59b4729d6f4f89f6c9bd7152b1a86e26"),
    ("tool/vconfig/vs2026-vconfig.pdiff",
     "4c3891999537253bf8e9a9d7373cb2c52b5791797586145ffe437ee44a91bf3a"),
    ("tool/elementviewer/vs2026-elementviewer.pdiff",
     "8868999ddd79982f079fa866d291477a2bce7bb67df3c812ee3bf53f218a5241"),
    ("tool/modelbrowser/vs2026-modelbrowser.pdiff",
     "d08232f82ef58164b22a6039462a7f91b1fcfa50c01411791abda1d00e30dd12"),
    ("tool/particle_test/vs2026-particle_test.pdiff",
     "f09c9b580631504c4c9698ff253cc9f8ce367acda2c5cb9752d15093afab13e0"),
    ("tool/scenemanager/vs2026-scenemanager.pdiff",
     "cd210a6be397ff9131fb693ebe03a828bd3c4a59701488458dc102cefef8737f"),
    ("tool/sceneviewer/vs2026-sceneviewer.pdiff",
     "deefb3d260cc654b317f3dadf53eb317a8902e05062e146fc22dbbd6935e351c"),
    ("tool/dmxedit/vs2026-dmxedit.pdiff",
     "e8b10e984202b20eaf8c2c2dcf2b26dd5a639cd34910aeadd3930916810343ef"),
    ("tool/vkeyedit/vs2026-vkeyedit.pdiff",
     "ad6bda1f6ce685a6b1da49e75615eb32c41b1c83ed698ba017faf69d887a4499"),
    ("tool/motionmapper/vs2026-motionmapper.pdiff",
     "01c0468dc295c0e72f0678801e320f9a8a5b75a02eea7b47aed85eac3d0a19be"),
    ("tool/vgui_panel_zoo/vs2026-vgui_panel_zoo.pdiff",
     "76a2b0ebef1f4f108011536a7e9de40463749acfb671842f7f2dd1aa2be70141"),
    ("tool/FileSystemOpenDialog/vs2026-FileSystemOpenDialog.pdiff",
     "f7ca3faa6bb1fbe568280a3f4d4ba1955dd7b2e6cff8855b2bb83afe2d5a2e24"),
    ("tool/actbusy/vs2026-actbusy.pdiff",
     "4b2504759aee2ccd2f04f652440d56437f1c120fc6ced317ad97c0b7966a26ef"),
    ("tool/commedit/vs2026-commedit.pdiff",
     "59e0a9a63a9f7c7674409af7c0de2c51b971284e71aeb0ee0dfce740093f1bd0"),
    ("tool/foundry/vs2026-foundry.pdiff",
     "1c1e3649c026ffd3028493c7f4faa11598df4fd08ccda9404200b04b43989c93"),
    ("tool/pet/vs2026-pet.pdiff",
     "614effb4759cc8f6e9eaf5568869efc095d89e7bf2f3dc8329d3e6828a6e08b5"),
    ("tool/vcdblock/vs2026-vcdblock.pdiff",
     "b380c3a51af8eec148472115d3bbad30eae227a0f55c8610373a38788046547e"),
    ("tool/vmt/vs2026-vmt.pdiff",
     "9d4c873c4cfe25aab629279850c86da2e3d74210e761f9d11199734ce2189f71"),
    ("basic/vs2026-games-fixes.pdiff",
     "0ba9a686ac1915e06dfff4ced45418a95870dbd28d5d7584f16b8e0fc30738c7"),
    ("games/portal/vs2026-portal.pdiff",
     "0efd6c60e8bb5e905a69d363fc30afc42b5ef6390ccbf99c275f09b08c59a232"),
    ("games/tf/vs2026-tf.pdiff",
     "ba72d52a669dee2a4ec9347eeb3a70b0cd7560fe7075abd46c92c243191fdda4"),
    ("games/cstrike/vs2026-cstrike.pdiff",
     "eaf4c672aeeff227426c8e919ca4ceef700127a95b4c06d538fcff8a3ccc34e1"),
    ("games/dod/vs2026-dod.pdiff",
     "7be4cdc13b1a124a76f7b426ecd8d4c52605779fd0ecbe20e19f921f980e1539"),
    ("games/hl1/vs2026-hl1.pdiff",
     "239fa01c31da9c2f689d3528e7824843e031165712ffa0463120b81dd1937a32"),
    ("games/hl2/vs2026-hl2.pdiff",
     "e903b8be578713bf41bd8b5cd2e90d306580127d529251017845cf563eb9ac52"),
    ("games/hl2mp/vs2026-hl2mp.pdiff",
     "3b5ebe643e85a4f8910f012f62bbb45ae4a7a42b58a51665d828de9753fbbfcd"),
    ("games/lostcoast/vs2026-lostcoast.pdiff",
     "f96bd48b88882287ab6d8800368e63340b5a1695b98e9108b22baab322af003b"),
    ("basic/vs2026-packedentity-free-fix.pdiff",
     "89d4ba47981c9b20526f12fd8de598632735aaa52dda64e69f734d24788379fe"),
    ("basic/vs2026-lzma.pdiff",
     "6d88bf07df480ea436a5ea0fe2ba55f634f0d68dfed89e6132eeb747ee2494fa"),
    ("basic/vs2026-lua.pdiff",
     "45389c3e783329736e9818f843e91c114d2b80f820dccc81e12e47aedfc3906e"),
    ("tool/dmxedit/vs2026-dmxedit-lua.pdiff",
     "88d3e795792c2086c7fb87a8d6b752fc43bb07786f820a2b72f9abb88265de5c"),
    ("basic/vs2026-toolutils.pdiff",
     "7a0eabf0eabbf8e0d687c2872512fc90e6b30db7941b93e2a474d71d291a8e42"),
    ("tool/vlocalize/vs2026-vlocalize.pdiff",
     "2ed87910797b2261b83e74d470e23184cdd62e219b56ad762bffe76ac8a8fc9b"),
    ("basic/vs2026-gamesdk.pdiff",
     "2dc3cb7dd5d0d252590bbadc5a1af3e9cc0c2f4f70a8c6d7c7ea78c9ede51e91"),
    ("basic/vs2026-mp-parallel.pdiff",
     "f82f26351d110df6ea9fa174265bdcd5da44a21632eef971b87f004be209726e"),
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
            data = f.read()
        digest = hashlib.sha256(data).hexdigest()
        if digest != expected_sha256:
            # Tolerate LF-normalized copies (e.g. from a GitHub ZIP download
            # taken before .gitattributes marked *.pdiff binary): the pinned
            # hashes were recorded on CRLF files; the LF form hashes the same
            # once line endings are normalized back for comparison.
            lf_digest = hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()
            crlf_digest = hashlib.sha256(
                data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")).hexdigest()
            if lf_digest == expected_sha256 or crlf_digest == expected_sha256:
                digest = expected_sha256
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
