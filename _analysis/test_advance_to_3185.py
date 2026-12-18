# -*- coding: utf-8 -*-
"""Advance the current activity-photo scene from rec 3145 to just after rec 3186.
Stop at rec 3186 so the rec 3185 screen has already been composed/rendered.
Only reads the appended part of %TEMP%\\JPVoice.log.
"""
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

path = r"D:\Cyc Rose\Bara_re\_analysis\quiz9_all_obs\observe_driver.py"
src = open(path, encoding="utf-8").read()
src = src[:src.rfind("\nmain()")]
ns = {"__name__": "obsmod"}
exec(compile(src, path, "exec"), ns)

LOG = os.path.join(os.environ.get("TEMP", "."), "JPVoice.log")
pid = ns["find_pid"]()
hwnd, cw, ch = ns["main_window"](pid)
print("pid=%s hwnd=%s client=%dx%d log=%s" % (pid, hex(hwnd), cw, ch, LOG))
start = os.path.getsize(LOG)
print("start_offset=%d" % start)

n = 0
for n in range(1, 201):
    ns["click"](hwnd, 180, 500, 100)
    time.sleep(0.65)
    with open(LOG, "rb") as f:
        f.seek(start)
        data = f.read().decode("utf-8", "replace")
    if "chap=105 rec=3186" in data:
        print("reached rec=3186 after %d clicks" % n)
        break
    if "chap=105 rec=3185" in data:
        print("  rec=3185 appeared after click %d" % n)
else:
    print("WARNING: did not reach rec=3186 after %d clicks" % n)

time.sleep(0.8)
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    r"D:\Cyc Rose\Bara_re\_analysis", "_target_test_old.log")
with open(LOG, "rb") as f:
    f.seek(start)
    data = f.read()
with open(out, "wb") as f:
    f.write(data)
print("saved appended log %d bytes -> %s" % (len(data), out))

s = data.decode("utf-8", "replace")
for line in s.splitlines():
    if any(k in line for k in ("\tREC2\t", "\tAV-PLAY\t", "\tNATGUARD-REC\t")):
        if "chap=105 rec=318" in line or "\tAV-PLAY\t" in line or "NATGUARD-REC" in line:
            print(line)
