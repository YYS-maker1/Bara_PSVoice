# -*- coding: utf-8 -*-
"""stage_release_136.py — 装配 v1.3.6 本地测试发布目录。

相对 v1.3.5：
  · 只更新 JPVoice.recvoice（quiz9 0105 4790 要「何故……」填 PS 557 → 105/3141 = kn060544）；
  · 其余运行文件、JPVoice.dll、语音包、配置与 v1.3.5 相同。
"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
PREV = os.path.join(ROOT, "发布", "v1.3.5")
DST = os.path.join(ROOT, "发布", "v1.3.6")

COPY_PREV = ["JPVoice.dll", "JPShim.dll", "StartJP.exe", "StartJPNoLocale.exe", "JPVoice.ini"]
COPY_ROOT = ["JPVoice.map", "JPVoice.idx", "JPVoice.recs", "JPVoice.recvoice", "JPVoice.chara"]
COPY_CDVAW = ["pz.vpk", "pz.vtb"]

if os.path.exists(DST):
    raise SystemExit("目标已存在，先确认/清理：%s" % DST)

os.makedirs(os.path.join(DST, "cdvaw"), exist_ok=True)
for name in COPY_PREV:
    shutil.copyfile(os.path.join(PREV, name), os.path.join(DST, name))
for name in COPY_ROOT:
    shutil.copyfile(os.path.join(ROOT, name), os.path.join(DST, name))
for name in COPY_CDVAW:
    shutil.copyfile(os.path.join(ROOT, "cdvaw", name), os.path.join(DST, "cdvaw", name))

print("staged:", DST)
for name in COPY_PREV + COPY_ROOT:
    print("  %-22s %10d B" % (name, os.path.getsize(os.path.join(DST, name))))
