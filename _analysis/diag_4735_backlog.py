# -*- coding: utf-8 -*-
"""Advance the current activity-photo scene to rec 3091 (PC 4736),
then open the backlog and save the verbose log for inspection.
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
start = os.path.getsize(LOG)
print("start=%d" % start)

found = False
for n in range(1, 21):
    ns["click"](hwnd, 180, 500, 100)
    time.sleep(1.1)
    with open(LOG, "rb") as f:
        f.seek(start)
        data = f.read()
    if b"chap=105 rec=3091" in data:
        print("reached rec=3091 after %d clicks" % n)
        found = True
        break
if not found:
    print("did not reach rec=3091")
time.sleep(1.0)
ns["click"](hwnd, 400, 300, 200, right=True)
print("opened backlog via right click")
time.sleep(8.0)

with open(LOG, "rb") as f:
    f.seek(start)
    data = f.read()
out = r"D:\Cyc Rose\Bara_re\_analysis\_diag_4735_backlog.log"
open(out, "wb").write(data)
print("saved", out, len(data))

s = data.decode("utf-8", "replace")
for line in s.splitlines():
    if any(k in line for k in ("\tREC2\t", "\tAV-PLAY\t", "\tNATGUARD-REC\t",
                                "\tBLID", "\tBL-W", "\tBLID-MISS", "\tRECBURST",
                                "\tBURST", "\tBL-OUT", "\tBL-MAP", "\tBL-SLOT")):
        print(line)
