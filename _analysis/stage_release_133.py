# -*- coding: utf-8 -*-
"""stage_release_133.py — 装配 v1.3.3 发布目录（自播直解 Ogg 版）。"""
import hashlib, io, os, shutil, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
PREV = os.path.join(ROOT, "发布", "v1.3.2")
DST = os.path.join(ROOT, "发布", "v1.3.3")
BUILD = os.path.join(ROOT, "_jp", "out")
COPY_BUILD = ["JPVoice.dll", "JPShim.dll", "StartJP.exe", "StartJPNoLocale.exe"]
COPY_ROOT = ["JPVoice.map", "JPVoice.idx", "JPVoice.recs", "JPVoice.recvoice", "JPVoice.chara"]
LINK = [os.path.join("cdvaw", "pz.vpk"), os.path.join("cdvaw", "pz.vtb")]

os.makedirs(os.path.join(DST, "cdvaw"), exist_ok=True)
for f in COPY_BUILD:
    shutil.copyfile(os.path.join(BUILD, f), os.path.join(DST, f))
for f in COPY_ROOT:
    shutil.copyfile(os.path.join(ROOT, f), os.path.join(DST, f))
for f in LINK:
    d = os.path.join(DST, f)
    if os.path.exists(d):
        os.remove(d)
    os.link(os.path.join(PREV, f), d)

ini = io.open(os.path.join(PREV, "JPVoice.ini"), encoding="utf-8").read()
reps = [
    ("; 必须 1：走引擎自己的语音通道（音量、后台记录才正常）\nnative=1",
     "; 0 = 自播（waveOut，默认；v1.3.3 直接解 cdvaw\\pz.vpk 的 48k Ogg，不经 IMA 重打包）\n"
     "; 1 = 旧版引擎原生通道（需要引擎解码 pz.vpk，可能有截尾/尾音；仅兼容用）\nnative=0"),
    ("; 独立语音包（发布包不用，留空）\npak=\n",
     "; 独立语音包（发布包不用，留空）\npak=\n\n"
     "; 1 = 直接解 cdvaw\\pz.vpk 的 48k Ogg 自己播（v1.3.3 默认；不经过 IMA 重打包）\n"
     "; 0 = 回退到 IMA 自播包（本版不带 voices48.pak）\noggplay=1\n"),
    ("mixdump=0\npzdump=0\n", "mixdump=0\npzdump=0\noggfix=0\n"),
    ("blid=1\n", "blid=1\n\n; 1 = 履历里点 ♪（pz*）由我们自己播，不交给引擎\npvself=1\n"),
]
for a, b in reps:
    assert a in ini, a
    ini = ini.replace(a, b, 1)
with io.open(os.path.join(DST, "JPVoice.ini"), "w", encoding="utf-8", newline="\r\n") as f:
    f.write(ini)
print("staged", DST, "files", len(os.listdir(DST)))
