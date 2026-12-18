# -*- coding: utf-8 -*-
"""Hold Ctrl (the engine's fast-forward) until the current 0105 voice record
reaches rec 3084, then release.  No clicks.  Stops early if the engine
stops producing REC2 lines (usually a choice/modal)."""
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
u32 = ctypes.windll.user32
LOG = os.path.join(os.environ.get("TEMP", "."), "JPVoice.log")

pid = ns["find_pid"]()
hwnd, cw, ch = ns["main_window"](pid)
if not hwnd:
    raise SystemExit("no game window")
ns["focus"](hwnd)
time.sleep(0.5)

target = 3084
off = os.path.getsize(LOG)
last = None
last_change = time.time()
t0 = time.time()
rec_re = re.compile(rb"REC2B?\t\d+\tchap=(\d+) rec=(\d+)")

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
    return [(int(m.group(1)), int(m.group(2))) for m in rec_re.finditer(blob)]

print("ctrl skip start rec target=%d logoff=%d" % (target, off), flush=True)
u32.keybd_event(0x11, 0, 0, 0)
try:
    while True:
        new = read_new()
        if new:
            chap, rec = new[-1]
            last = (chap, rec)
            last_change = time.time()
            if rec >= target:
                print("REACHED chap=%d rec=%d elapsed=%.1fs" % (chap, rec, time.time() - t0), flush=True)
                break
        else:
            # 1.2s without any REC2 while Ctrl is down = stopped at a choice
            if time.time() - last_change > 1.2:
                print("STOPPED no new REC2 for 1.2s; last=%s elapsed=%.1fs"
                      % (last, time.time() - t0), flush=True)
                break
        if time.time() - t0 > 300:
            print("timeout last=%s" % (last,), flush=True)
            break
        time.sleep(0.02)
finally:
    u32.keybd_event(0x11, 0, 2, 0)
    print("ctrl released", flush=True)

print("FINAL last=%s" % (last,), flush=True)
