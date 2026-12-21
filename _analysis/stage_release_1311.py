# -*- coding: utf-8 -*-
"""stage_release_1311.py — assemble v1.3.11 release dir from v1.3.10.

The only runtime data change in v1.3.11 is JPVoice.recvoice.
"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
PREV = os.path.join(ROOT, "发布", "v1.3.10")
DST = os.path.join(ROOT, "发布", "v1.3.11")

if os.path.exists(DST):
    raise SystemExit("target exists: %s" % DST)

shutil.copytree(PREV, DST)
shutil.copyfile(os.path.join(ROOT, "JPVoice.recvoice"),
                os.path.join(DST, "JPVoice.recvoice"))
print("staged", DST)
for name in ("JPVoice.recvoice", "JPVoice.sha256", "VERSION.md", "安装说明.md"):
    p = os.path.join(DST, name)
    print("  %-24s %10d B" % (name, os.path.getsize(p)))
