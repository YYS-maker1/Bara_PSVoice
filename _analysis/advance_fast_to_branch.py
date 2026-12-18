# -*- coding: utf-8 -*-
"""Fast normal-click advance from the current saved line to rec 3084 (the
line just before the 0105 情報入手 branch), or stop when a screen stops
producing REC2 lines (a choice / modal).  Leaves the game on that line.

This is only to obtain a *normal-play save* near the 0105 shared-literal
line so that the line can be tested after a clean reload.
"""
import ctypes
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DRIVER = r"D:\Cyc Rose\Bara_re\_analysis\quiz9_all_obs\observe_driver.py"
src = open(DRIVER, encoding="utf-8").read()
src = src[: src.rfind("\nmain()")]
ns = {"__name__": "obsmod"}
exec(compile(src, DRIVER, "exec"), ns)

LOG = os.path.join(os.environ.get("TEMP", "."), "JPVoice.log")
u32 = ctypes.windll.user32

pid = ns["find_pid"]()
hwnd, cw, ch = ns["main_window"](pid)
if not hwnd:
    raise SystemExit("no game window")
ns["focus"](hwnd)
time.sleep(0.5)

# Put the pointer on the story advance point once; the window does not move.
ox, oy = ns["client_origin"](hwnd)
u32.SetCursorPos(ox + 180, oy + 470)
time.sleep(0.2)

start_off = os.path.getsize(LOG)
off = start_off
rec_re = re.compile(rb"REC2B?\t\d+\tchap=(\d+) rec=(\d+)")
last = None
no_new = 0
clicks = 0
t0 = time.time()
target = 3084

def read_new():
    global off
    size = os.path.getsize(LOG)
    if size < off:
        off = 0
    if size == off:
        return []
    with open(LOG, "rb") as f:
        f.seek(off)
        blob = f.read()
    off = size
    out = []
    for m in rec_re.finditer(blob):
        out.append((int(m.group(1)), int(m.group(2))))
    return out

print("start size=%d target rec=%d" % (start_off, target), flush=True)
while True:
    u32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.10)
    u32.mouse_event(0x0004, 0, 0, 0, 0)
    clicks += 1
    # Give the engine time to compose and log this line.
    new = []
    deadline = time.time() + 0.30
    while time.time() < deadline:
        new.extend(read_new())
        if new:
            break
        time.sleep(0.02)
    if not new:
        no_new += 1
        if no_new >= 3:
            print("STALLED after click %d; last=%s; elapsed=%.1fs"
                  % (clicks, last, time.time() - t0), flush=True)
            break
        continue
    no_new = 0
    # use the last REC2 seen in this batch
    chap, rec = new[-1]
    last = (chap, rec)
    if clicks % 20 == 0 or rec >= 3070:
        print("click=%d rec=%d/%d elapsed=%.1fs" % (clicks, chap, rec, time.time() - t0), flush=True)
    if chap == 105 and rec >= target:
        print("REACHED rec=%d after %d clicks, %.1fs" % (rec, clicks, time.time() - t0), flush=True)
        break
    if clicks > 6000:
        print("click limit; last=%s" % (last,), flush=True)
        break

print("FINAL last=%s off=%d" % (last, off), flush=True)
