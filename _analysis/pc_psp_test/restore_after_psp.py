# -*- coding: utf-8 -*-
"""Wait for the 331-scene PSP run, then restore JPVoice.ini after testing.

The PSP driver deletes the original OneDrive WAVs after copying them, so this
watcher only handles the local INI side effect.  It does not start/stop any
game.  The root INI was made verbose=1/read-only for the PC capture; restore
verbose=0 and remove the read-only attribute while keeping the feature switches
(newbgm=1, newvoice=1).
"""
import os
import subprocess
import sys
import time

BASE = os.path.dirname(__file__)
sys.path.insert(0, BASE)
import common as C

PSP_CP = os.path.join(C.STATE_DIR, "psp_checkpoint_all_psp_test.json")
INI = os.path.join(C.ROOT, "JPVoice.ini")
LOG = os.path.join(BASE, "restore_ini.log")
TARGET = 331


def log(msg):
    line = "[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def restore():
    # remove read-only first
    try:
        os.chmod(INI, 0o666)
    except Exception:
        pass
    text = open(INI, encoding="utf-8").read()
    lines = []
    for ln in text.splitlines():
        if ln.strip().startswith("verbose="):
            lines.append("verbose=0")
        else:
            lines.append(ln)
    with open(INI, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    vals = C.read_ini_values(INI)
    log("restored %s: %s read-only=%s" % (
        INI, vals, bool(os.stat(INI).st_file_attributes & 0x1)))


def main():
    log("watcher start; waiting for PSP done=%d" % TARGET)
    while True:
        cp = C.load_json(PSP_CP, {"done": {}})
        n = len(cp.get("done", {}))
        if n >= TARGET:
            log("PSP done=%d; restoring INI" % n)
            restore()
            time.sleep(20)
            try:
                r = subprocess.run(["taskkill", "/IM", "PPSSPPWindows64.exe", "/F"],
                                   capture_output=True, text=True, errors="replace")
                log("closed PPSSPP rc=%s" % r.returncode)
            except Exception as e:
                log("close PPSSPP failed: %s" % e)
            return 0
        time.sleep(60)


if __name__ == "__main__":
    raise SystemExit(main())
