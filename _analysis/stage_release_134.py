# -*- coding: utf-8 -*-
"""stage_release_134.py — 装配 v1.3.4 本地测试发布目录。

二进制沿用 v1.3.3 的正式发布构建（不用 quiz9 采集期的观察版）：
  JPVoice.dll / JPShim.dll / StartJP.exe / StartJPNoLocale.exe / JPVoice.ini
文本表 / 角色表来自当前工作目录；语音包来自当前工作目录。
"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
PREV = os.path.join(ROOT, "发布", "v1.3.3")
DST = os.path.join(ROOT, "发布", "v1.3.4")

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
for rel in (
    COPY_PREV + COPY_ROOT +
    [os.path.join("cdvaw", n) for n in COPY_CDVAW]
):
    p = os.path.join(DST, rel)
    print("  %-22s %10d B" % (rel, os.path.getsize(p)))
