# -*- coding: utf-8 -*-
"""stage_release_135.py — 装配 v1.3.5 本地测试发布目录。

相对 v1.3.4：
  · JPVoice.dll 换成当前源码构建（CmpRecentText 去重修复 + 记录号兜底播放）；
  · JPShim/StartJP/StartJPNoLocale/JPVoice.ini 继续沿用 v1.3.4 的稳定发布文件；
  · map/idx/recs/recvoice/chara 与语音包来自当前工作目录。
"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
PREV = os.path.join(ROOT, "发布", "v1.3.4")
DST = os.path.join(ROOT, "发布", "v1.3.5")
BUILD = os.path.join(ROOT, "_jp", "out")

COPY_PREV = ["JPShim.dll", "StartJP.exe", "StartJPNoLocale.exe", "JPVoice.ini"]
COPY_ROOT = ["JPVoice.map", "JPVoice.idx", "JPVoice.recs", "JPVoice.recvoice", "JPVoice.chara"]
COPY_CDVAW = ["pz.vpk", "pz.vtb"]

if os.path.exists(DST):
    raise SystemExit("目标已存在，先确认/清理：%s" % DST)

os.makedirs(os.path.join(DST, "cdvaw"), exist_ok=True)
shutil.copyfile(os.path.join(BUILD, "JPVoice.dll"), os.path.join(DST, "JPVoice.dll"))
for name in COPY_PREV:
    shutil.copyfile(os.path.join(PREV, name), os.path.join(DST, name))
for name in COPY_ROOT:
    shutil.copyfile(os.path.join(ROOT, name), os.path.join(DST, name))
for name in COPY_CDVAW:
    shutil.copyfile(os.path.join(ROOT, "cdvaw", name), os.path.join(DST, "cdvaw", name))

print("staged:", DST)
for name in ["JPVoice.dll"] + COPY_PREV:
    print("  %-22s %10d B" % (name, os.path.getsize(os.path.join(DST, name))))
