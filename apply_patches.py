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

# Ordered cumulative rounds: (path under patches/, sha256 of the .pdiff
# with line endings normalized to LF — the form stored in the git blobs).
# CRLF working copies (Windows clones) are accepted via the LF-normalized
# fallback in the verification loop below.
# Paths are grouped by category folder (basic/, engine/, ...); the folder
# is only organization -- the order patches are applied is this list.
PATCHES = [
    ("basic/legacy-fix1.pdiff",
     "a925a93b6fe1fe1465bce550ee80197fd66470f664cf4ebe6c74864d5aabc1af"),
    ("basic/vs2022-support1.pdiff",
     "4239fa27db8bf9892b9d9d8a7bbd0c6d536d23946e0f1b970777bb4f0cff1749"),
    ("basic/vs2022-tier2.pdiff",
     "7e28c340c483143ce94dd0342c8c97b4935735c2c7daebdc9bba9a6edd54ba9f"),
    ("basic/vs2022-bitmap.pdiff",
     "900cf4ef0e0fbb0faf64cd5d74112eb7cc533873f8ecace2af85a991853b6745"),
    ("basic/vs2022-memoverride.pdiff",
     "01fbccfc631f80e07618ca0c7349f6ad3448ba28faffb982bd090c2bd7225732"),
    ("basic/vs2022-filesystem_stdio.pdiff",
     "371daa4109b29fdcea81fc7d350fb9bc1a056506572e613726dc73bfed5d7754"),
    ("basic/vs2022-tier3-datacache.pdiff",
     "84cc25f32867d89ff5d819f0d7ac1701882eede8bd5239504d43dddb7d91ef87"),
    ("basic/vs2022-shaders.pdiff",
     "3bb02ff3dc23b9745dfa8b6abb04623dad9b6cd9d013ea83648dde2209a04672"),
    ("basic/vs2022-inputsystem.pdiff",
     "50d5b40b74f721772ef1ba4c4f7a624282f7b33b3ac59f0ca368300302ba11fe"),
    ("basic/vs2022-soundsystem.pdiff",
     "59b472c6836a32fb90397515074913321bf3740ef0c2c4c0716e7d29abfb2dc6"),
    ("basic/vs2022-vaudio-minimp3.pdiff",
     "1bb8195ffad875b87b897cacbc83c15e5d725d70c374391a61373a317d508b74"),
    ("basic/vs2022-bzip2.pdiff",
     "4ab9b16fdebc83ce00eb5e977485575f6f95a4f13c2846f1672290ec885aa2ed"),
    ("basic/vs2022-vaudio-speex.pdiff",
     "b149df6e9caa365934cff756c206b8fcac6ed53bcf07161bad5e6c97f8bbedb3"),
    ("basic/vs2022-dmxloader.pdiff",
     "f684f4f07740e36333de24f79c9e1c1ed4ab4c6df31bebe6098098a1e3e2a0c4"),
    ("basic/vs2022-vgui-controls.pdiff",
     "ec040a3d9732a3d9d16787e4cd83655c726995fba5cbf4f3624af2ed1dad7963"),
    ("basic/vs2022-runtime-md.pdiff",
     "9ef5101bcb75c4ea59429f95b2524990e055a071d56c676b8a39e9eeb8bca832"),
    ("basic/vs2022-steam-fake.pdiff",
     "8c3b42a187a6a3556339b21e2b42e41fce8eb94cbd68618f5838bbd7db8b211a"),
    ("basic/vs2022-engine.pdiff",
     "09e0f94ec23fa269be81e1f897a259fe38a0d730f4afe5cd17d855bb6a45e3db"),
    ("basic/vs2022-launcher.pdiff",
     "4afe60fef56f4392d3f8fa73f79cd2a4368d0c2b3df875e245e6c7fba4408429"),
    ("basic/vs2022-vgui-dll.pdiff",
     "6dd88dad430286276acd23f1ba64f0226cde7658b54ea3234fc183639c0f9335"),
    ("basic/vs2022-games.pdiff",
     "11ae6c768845b58927d580a8ba33c5d63a0f978a2d48d692ef604849eb9f1266"),
    ("tool/bspzip/vs2022-bspzip.pdiff",
     "4e2dffa2e6f84b4a3c6236ecad763f11edcdee8fc346e1df9c4585c070b9c4a4"),
    ("tool/vbspinfo/vs2022-vbspinfo.pdiff",
     "2fd51fa637ace3615c87902b36bb1525492c18a103b0bdee2573e0904e41c3e9"),
    ("tool/vbsp/vs2022-vbsp.pdiff",
     "ffd0216b90a0ca5b4684ea14b11c23fcca9f8429a3bb7dccee1aff5fa9a5d7de"),
    ("tool/studiomdl/vs2022-studiomdl.pdiff",
     "8c947e8316e50455290a5d92fbc4516946c4db49e71e4df7535c8c047c3b4f09"),
    ("tool/bsppack/vs2022-bsppack.pdiff",
     "a2237d69aad2bb1d7e1780e65eb7031f73f1a8ad2853ca540d408e90ee481dd1"),
    ("tool/texturecompile/vs2022-texturecompile.pdiff",
     "8dff8b431d2f4baae31dc6f4ec3d1f4a4ce16cdbd5f101b28e77576ae360c574"),
    ("tool/shadercompile/vs2022-shadercompile.pdiff",
     "0fe40b6a571743f3f368890674e9580219bb3e4d26bf762465408e5a7bb75332"),
    ("tool/vvis/vs2022-vvis.pdiff",
     "fa64459e23848c4fe08822bfe09705a0d8b97b0a2acece6968da2a905869e7ab"),
    ("tool/vrad/vs2022-vrad.pdiff",
     "00e191601bbf9d14d3dd9d42cc65bf49526aa6a71afa771df216c59918a8f701"),
    ("tool/vtex/vs2022-vtex.pdiff",
     "8949458fd2295745932c7d937ab4b6d655875bce874e8d4ae0f1d309fdf488f5"),
    ("tool/captioncompiler/vs2022-captioncompiler.pdiff",
     "42e20571a0c54b9f10a1fa32a3283a5572171002f53b5cfea0d282eb59514044"),
    ("tool/demoinfo/vs2022-demoinfo.pdiff",
     "d2b82a1cf4c5d05c1076335aa13ddea7d14afa3da594d41d2fe0162b970fd43b"),
    ("tool/dist2alpha/vs2022-dist2alpha.pdiff",
     "2bf1cecb81a2ef46d1a338e3685abce9876a53b1d29161a2f542536945c7095d"),
    ("tool/dmxconvert/vs2022-dmxconvert.pdiff",
     "3c8958fea302daf055b6dc25b9e02a05d9e512c054a53816686b503802346152"),
    ("tool/finddbgdll/vs2022-finddbgdll.pdiff",
     "f8e573ef4f118509db3f5237de31378e010ab0d3b932b32cfa1703106d838e39"),
    ("tool/height2normal/vs2022-height2normal.pdiff",
     "dac302d08b201a794fd01bfb98154e7c8ef370624c5e1f8f4f44748392124ef6"),
    ("tool/height2ssbump/vs2022-height2ssbump.pdiff",
     "361e21798bab3c91c9afeb95946e55035fade3bf00b6d9a13378fbc18490381e"),
    ("tool/kvc/vs2022-kvc.pdiff",
     "699c74583c3060bdeeae6c094cdf969c65ba36be034bdfe9556d1b0c2c3445ac"),
    ("tool/localization_check/vs2022-localization_check.pdiff",
     "c99f46cee6cf0f27c749dd77a8270fd143a1799da4a845f3fe3c6f64d829ca07"),
    ("tool/mdlcheck/vs2022-mdlcheck.pdiff",
     "c66500417cfb53d75987e4fd0139c3fa71a907ee89c1d162bf30ac4d1f2b8ba8"),
    ("tool/mksheet/vs2022-mksheet.pdiff",
     "c38bf25042a90094aa2da7fa75c29144c5bfa8d4ec52d2a8c421db937432343f"),
    ("tool/normal2ssbump/vs2022-normal2ssbump.pdiff",
     "f8c5fd3649bd98b57ee9f527a57bb58ea368565a7c6ec87a0a580ddf16f48e37"),
    ("tool/pfm2tgas/vs2022-pfm2tgas.pdiff",
     "6d9d422f42508b7253272598f13e731e2853e69505f2fdafd3ca4b753297d0ac"),
    ("tool/pfmcomp/vs2022-pfmcomp.pdiff",
     "43b492f76ac66c70773b1b4c3c77a6ddb5b5239740c95e6952eabd093f8b529e"),
    ("tool/psdinfo/vs2022-psdinfo.pdiff",
     "fc89bc075f4be6195a5998f830de6c7cbee117c568f209e9b9e318508e14e6a7"),
    ("tool/simdtest/vs2022-simdtest.pdiff",
     "a799a69f98968a4bfa7aff7d8e0f543b4ab98fe06459cffae2b96690af771599"),
    ("tool/splitskybox/vs2022-splitskybox.pdiff",
     "4428e33bcd09854aa741f4a7a896e4dd61a5dc25a1d186d5f95eb95545775037"),
    ("tool/tgadiff/vs2022-tgadiff.pdiff",
     "7ef4064946ddaad7aa068035ffbd428e735126b64e065cf844e5513ba837a868"),
    ("tool/unusedcontent/vs2022-unusedcontent.pdiff",
     "5fcf2a68ac0bc6178bc75c7bf7d72c36e0455f8c8c41d7f5b65520548d248009"),
    ("tool/vcd_sound_check/vs2022-vcd_sound_check.pdiff",
     "d63b201ee9a4a78716f614bd021b309f558570cfeaad71e9b8484e2b9e990001"),
    ("tool/vmf_tweak/vs2022-vmf_tweak.pdiff",
     "b15b8882b574508488669c258b72cb4c02be6d40db8089e3ecaa275adf175ec3"),
    ("tool/vmtcheck/vs2022-vmtcheck.pdiff",
     "9bba94d749209fb39a425ffe6c36cbddadf68fc1c2fc49dc9358515c40bc7ee4"),
    ("tool/vtf2tga/vs2022-vtf2tga.pdiff",
     "b79b1109cd94b686d5b57901be15a1b27e805de1e9b3c62331778e17a744830c"),
    ("tool/vtfdiff/vs2022-vtfdiff.pdiff",
     "d79009d48b47188f677b5c0c2ffeffc8c1f4dd16a0e79b23e64bc1fff913f757"),
    ("tool/vtfscrew/vs2022-vtfscrew.pdiff",
     "98ae3da37e344396d7412475777f715101ef1bd3e4e8a9d23f4870f4966892c1"),
    ("tool/xwad/vs2022-xwad.pdiff",
     "8f79308d50c2272f31e0d89629ca5f294eec9c1f79a9b3c1c1f17558159adc6f"),
    ("tool/vcdimport/vs2022-vcdimport.pdiff",
     "8df6aac3eb7023a6b3dcb27fe7ee6c867ba31b285dba10461e15ccad542568af"),
    ("tool/vcdupdate/vs2022-vcdupdate.pdiff",
     "cee06f896cf3fcdadcef00a735f5b9d9d74bf04d2b95667c1820f8d4fc7f7a05"),
    ("tool/vice/vs2022-vice.pdiff",
     "ddbbfe69d2b5de1106a6c724572742e004f57920306acb1a4d83bb598746ab0e"),
    ("tool/cubelight/vs2022-cubelight.pdiff",
     "1ba9be90417be66299de65a3035189625e2e617cc329fa86272a164726b874b0"),
    ("tool/dumpmatsyshelp/vs2022-dumpmatsyshelp.pdiff",
     "889dc93816317dbf25f9385100d903a07d6275e9854eacda385dcdafaeed6270"),
    ("tool/newdat/vs2022-newdat.pdiff",
     "77d4a6133c0930c6423bb6157e29ac8b496c6aaf39d9b08482b4267f985b5ae9"),
    ("tool/paginate/vs2022-paginate.pdiff",
     "58d118bb131f26e8ff11f584beceac4ed09e1dd3a99b1f471eb3e6c2b13cdb08"),
    ("tool/sptconvert/vs2022-sptconvert.pdiff",
     "a3e41e717edadc41ecfeb8cb45ff2ad3a5e238f649e1c6a3bd7ce60eb041bd36"),
    ("tool/Texturesynth/vs2022-Texturesynth.pdiff",
     "1f1a8339d48c01e1350cf7f9fe03ab7f73879f26eb67839f02bc4d06472c52a6"),
    ("tool/hammer/vs2022-hammer.pdiff",
     "71f1b2ac034bb8fd61b2eb8447c4b431f93aeef5a56efaa00098954d7d598872"),
    ("basic/vs2022-libs.pdiff",
     "ed771c58d6dc1d0b1f02c5626b7f79a0de3010c85ce12c3a93cd132f3fc4310d"),
    ("tool/qc_eyes/vs2022-qc_eyes.pdiff",
     "a67fd91ee9a7b5e9ef865e2bd46356eba5aed2a1a1d03261154ee450b2e68c66"),
    ("tool/sdklauncher/vs2022-sdklauncher.pdiff",
     "5831ad043ff2e366aab9a58069fd2e797686af0019f83ee243a6f094176da530"),
    ("tool/shadercompile/vs2022-shadercompile-stl-fix.pdiff",
     "49b89592b56a5d317aedfa00b8cdf7601befa89eb25c31b57320911b72ed4a77"),
    ("basic/vs2026-mxtk.pdiff",
     "76ac453124a8defec351d5c58af8490e2c38f60a06de44ef0b9f36254a049a3a"),
    ("basic/vs2026-p4lib.pdiff",
     "40cd161d3877d2ac4d355d456e9417a7102938da96aeb01e7e74cfca1201c2a3"),
    ("basic/vs2026-dme_controls.pdiff",
     "87908317f656f875baaed46504696022d6bd697d91fa8b66b85f62a8b6af9387"),
    ("tool/voice_tweak/vs2026-voice_tweak.pdiff",
     "dc922f62423e683ec77d8b852f18e7c195f4d22a8a7f656c18d4ae37b8405fa2"),
    ("tool/hlfaceposer/vs2026-hlfaceposer.pdiff",
     "64e8182b8493116170306a15e5e5d1f44baf9491add5ecffa9493671ef742b97"),
    ("tool/hlmv/vs2026-hlmv.pdiff",
     "9c022a04dbfd6eff7c45875e1d2d1319ed6877927c6926f77a81499641ddd04b"),
    ("tool/vconfig/vs2026-vconfig.pdiff",
     "103f1d622ff4f2d619e39d90a6c3bed20ea81face15fd078c09982c1a2743d60"),
    ("tool/elementviewer/vs2026-elementviewer.pdiff",
     "894e6dab2ad7983ba174ce9d72cf9b45c45c24b5a407cf991706ab55777882bb"),
    ("tool/modelbrowser/vs2026-modelbrowser.pdiff",
     "1153cc29d4018816cf791992852a284708a6048a2b11a49e0139d4ad300e4160"),
    ("tool/particle_test/vs2026-particle_test.pdiff",
     "93444c4c40cce5f060743310576bc68c26a18c83a2ec518cc53c985a5b9c65be"),
    ("tool/scenemanager/vs2026-scenemanager.pdiff",
     "a42a84ca66772454ebbcd8321f275a2d7fa3700b641e0c620f2d1989cb74c1ba"),
    ("tool/sceneviewer/vs2026-sceneviewer.pdiff",
     "61726a44dd3721f0981d2e093767eb92dee5d5316f9bc2879cd9faea9a6923ca"),
    ("tool/dmxedit/vs2026-dmxedit.pdiff",
     "6aa0126e2885e20a37805d6b961ebbf05d4bb11b9e75b67283106eea7b345ebb"),
    ("tool/vkeyedit/vs2026-vkeyedit.pdiff",
     "89b4ff84ac4785307a339a90f573e1274061bb5dd0d3c1b754b85846c90d50c7"),
    ("tool/motionmapper/vs2026-motionmapper.pdiff",
     "3e75138b9784045c25e3207bb77b1e5adbf09af30d0821846bc0ca8ef1762bab"),
    ("tool/vgui_panel_zoo/vs2026-vgui_panel_zoo.pdiff",
     "8c9a2c08c90e30924bff98c8400c98def34437dffa1691e8af5287b042f732ab"),
    ("tool/FileSystemOpenDialog/vs2026-FileSystemOpenDialog.pdiff",
     "0714b2fbc4e00b65a7763382241d9dfa984ef8204a56c524e772f1edd6e00ed6"),
    ("tool/actbusy/vs2026-actbusy.pdiff",
     "e683113e73aa85c3726a70736a298f0dc604c8adaaf8df904f644edebb33e9f2"),
    ("tool/commedit/vs2026-commedit.pdiff",
     "1d0eb886ab3724b590eb81c27cb18da46667239e932827af75c8307e6d4ad9ad"),
    ("tool/foundry/vs2026-foundry.pdiff",
     "ddd909f1acb7fd780b211492534debc6334294342e984542560a87aa1be942c2"),
    ("tool/pet/vs2026-pet.pdiff",
     "dc744e65f3d2a6c7e7408327417182e5116fa5a5dabd864ca2894e4225c6df58"),
    ("tool/vcdblock/vs2026-vcdblock.pdiff",
     "11ad48f59bf4cc0721b2e9f4f41d748d7d58932d48e3a3b3e0a388ae9d7e4c59"),
    ("tool/vmt/vs2026-vmt.pdiff",
     "744a04e71de670a949841af7a1ebf7a60d52dfb29ee7e3ae2e56a7e13a35df7b"),
    ("basic/vs2026-games-fixes.pdiff",
     "29f50c19d6c95584d1ca2d70047490b47e3b225bee647d5e7994f44c23bed7d0"),
    ("games/portal/vs2026-portal.pdiff",
     "ee66aa12d4b455d5da80a1bf022ca73ebb00969709d11bf90a8c5bbbf91b76e1"),
    ("games/tf/vs2026-tf.pdiff",
     "acc0e966c888b3a80adc9d3fbe9cbf941d5a385a301203422bfc89c677a2d780"),
    ("games/cstrike/vs2026-cstrike.pdiff",
     "10524f7c41ac2ff074666b316fb2c25afb3e4b0958f911aae18e3325ed794af6"),
    ("games/dod/vs2026-dod.pdiff",
     "a01f957d46e3ef017bee85c3c2f2bd42d8df9c0ee94289c72071f32dfaa67f36"),
    ("games/hl1/vs2026-hl1.pdiff",
     "ba9ee641715e1aa5decdcbc627c6f3d69007207865762408a8d5797f1c325f32"),
    ("games/hl2/vs2026-hl2.pdiff",
     "54f4dff6007884dd99b1b5052d1d8a18c39eb6ba1e8cabf5acb11ae78934a64b"),
    ("games/hl2mp/vs2026-hl2mp.pdiff",
     "260616b14ff37f41ed68a6b98e512e58fc017325cf7fd3b2eae036346e83c490"),
    ("games/lostcoast/vs2026-lostcoast.pdiff",
     "a1b947167a4c97dbc2ae113cd94cd0d149ff482b12e0027eba4563ecc9e0b25d"),
    ("basic/vs2026-packedentity-free-fix.pdiff",
     "918cc193df3ef6086ebe8368456c7911e1e1ed08f0fc911751fdaf00a736d29c"),
    ("basic/vs2026-lzma.pdiff",
     "02aee07179e6ecb73db50958454fb64191fe1e993b53a876ca4b17ac8a2881fb"),
    ("basic/vs2026-lua.pdiff",
     "b2030eb0e5b567fdbd6f9289e41e15ba85d518db29efd67584ef07b90c533b1e"),
    ("tool/dmxedit/vs2026-dmxedit-lua.pdiff",
     "f8bbb4307d788489b2fe3bb3f9d18a4b71cd88283c472df2f05680e8acd45e45"),
    ("basic/vs2026-toolutils.pdiff",
     "935b76f7d18cb1beb2b1e3ef5a9dd464ce4205713a1ed748281675845c257d93"),
    ("tool/vlocalize/vs2026-vlocalize.pdiff",
     "dee94ee2ba0f5725945d5172041b21bc8b03789833721bb8d92030f6ecc0bd47"),
    ("basic/vs2026-gamesdk.pdiff",
     "480b30f5a31d48f10494003b299e1b2efd6a5205d376e3b4136ff283344e95d2"),
    ("basic/vs2026-mp-parallel.pdiff",
     "20b829e5d22cb8954e9e1bcac4013960047de54349a05b713957f2b7d3d3bd51"),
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
