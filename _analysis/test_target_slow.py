# -*- coding: utf-8 -*-
"""Replay the target activity-photo scene at a slow pace and stop ON rec 3185.
The current screen must be the group-3 scene list (page 4) with the target visible.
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
print("pid=%s hwnd=%s client=%dx%d" % (pid, hex(hwnd), cw, ch))

# group 3 scene list is already on page 4; enter target scene.
ns["click"](hwnd, 483, 419, 420)
time.sleep(3.0)
start = os.path.getsize(LOG)
print("entered, log offset=%d" % start)

found = False
for n in range(1, 81):
    ns["click"](hwnd, 180, 500, 100)
    time.sleep(1.25)
    with open(LOG, "rb") as f:
        f.seek(start)
        data = f.read()
    if b"chap=105 rec=3185" in data:
        print("rec=3185 reached after %d clicks" % n)
        found = True
        break
if not found:
    print("did not reach rec=3185 after 80 clicks")

print("holding current screen for 5s ...")
time.sleep(5.0)
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    r"D:\Cyc Rose\Bara_re\_analysis", "_target_test_slow.log")
with open(LOG, "rb") as f:
    f.seek(start)
    data = f.read()
open(out, "wb").write(data)
print("saved %d bytes -> %s" % (len(data), out))
