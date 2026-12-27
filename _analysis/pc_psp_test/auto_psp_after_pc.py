# -*- coding: utf-8 -*-
"""Wait for the full PC run to finish, then start the full PSP run.

This is an optional convenience orchestrator.  It only reads checkpoints and
launches processes; it does not inject any input itself.  The PSP driver still
honours the global PAUSE file.  Logs to auto_psp_after_pc.log.
"""
import json
import os
import subprocess
import sys
import time

BASE = os.path.dirname(__file__)
LOG = os.path.join(BASE, "auto_psp_after_pc.log")
PC_CP = os.path.join(BASE, "state", "pc_checkpoint_all_pc_test.json")
PSP_CP = os.path.join(BASE, "state", "psp_checkpoint_all_psp_test.json")
PY = sys.executable
PSP_DRIVER = os.path.join(BASE, "psp_driver.py")
GROUPS = "1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16"
PC_TOTAL = 482
PSP_TOTAL = 331


def log(msg):
    line = "[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_pc():
    try:
        with open(PC_CP, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def main():
    while True:
        cp = load_pc()
        n = len(cp.get("done", {}))
        if n >= PC_TOTAL:
            log("PC full run complete (%d/%d); closing Bara_re and starting PSP all" %
                (n, PC_TOTAL))
            break
        # Print nothing every minute; just poll.  If the PC runner is gone and
        # the checkpoint is stuck, this helper simply keeps waiting for a manual
        # fix/restart (it will not start PSP on partial data).
        time.sleep(30)
    time.sleep(3)
    try:
        subprocess.run(["taskkill", "/IM", "Bara_re.exe", "/F"],
                       capture_output=True, text=True)
    except Exception as e:
        log("taskkill Bara_re failed: %s" % e)
    time.sleep(3)
    cmd = [PY, PSP_DRIVER, "--run", "all_psp_test", "--groups", GROUPS]
    psp_ok = False
    for attempt in range(1, 21):
        try:
            log("starting PSP all (attempt %d): %s" % (attempt, " ".join(cmd)))
            r = subprocess.run(cmd, cwd=BASE)
            log("PSP all run exited rc=%s (attempt %d)" % (r.returncode, attempt))
        except Exception as e:
            log("PSP all run failed to launch (attempt %d): %s" % (attempt, e))
            r = None
        try:
            with open(PSP_CP, encoding="utf-8") as f:
                pcp = json.load(f)
        except Exception:
            pcp = {}
        n_done = len(pcp.get("done", {}))
        failed = pcp.get("failed", {})
        log("PSP checkpoint done=%d/%d failed=%s" % (n_done, PSP_TOTAL, list(failed)[:10]))
        if n_done >= PSP_TOTAL:
            psp_ok = True
            break
        # A deterministic failure (e.g. wrong screen reference) will keep
        # failing; cap the automatic retries and leave the checkpoint/failed
        # keys for a human to inspect rather than spinning forever.
        time.sleep(20)
    if psp_ok:
        log("PSP full run complete (%d/%d); running analysis/comparison/report" % (n_done, PSP_TOTAL))
        log("running PSP BGM analysis for all scenes")
        a = subprocess.run([PY, os.path.join(BASE, "psp_bgm_analyze.py"),
                            "--run", "all_psp_test", "--force"], cwd=BASE)
        log("psp_bgm_analyze rc=%s" % a.returncode)
        log("running all-group voice/BGM comparisons")
        c = subprocess.run([PY, os.path.join(BASE, "run_all_compare.py")], cwd=BASE)
        log("run_all_compare rc=%s" % c.returncode)
        log("generating all-scenes Markdown report")
        m = subprocess.run([PY, os.path.join(BASE, "make_report_all.py")], cwd=BASE)
        log("make_report_all rc=%s" % m.returncode)
        log("verifying all-scene completeness")
        v = subprocess.run([PY, os.path.join(BASE, "verify_all.py")], cwd=BASE)
        log("verify_all rc=%s" % v.returncode)
    else:
        log("PSP all run incomplete after retries; not running analysis/comparison")


if __name__ == "__main__":
    main()
