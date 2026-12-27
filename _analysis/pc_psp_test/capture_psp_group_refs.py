# -*- coding: utf-8 -*-
"""Capture group_list reference screenshots for every PSP group/page.

Run with the bundled Python (Pillow/numpy).  It launches a fresh PPSSPP,
boots to the activity-photo matrix, then for each of the 17 PSP groups:
  enter from the matrix, press L x10 (page 1), capture each page with R,
  return to the matrix.
Reference names: refs/group_list__r{row}c{col}p{page}.png
"""
import argparse
import csv
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import common as C
from psp_screens import REF_DIR
from psp_driver import Driver

PSP_MANIFEST = os.path.join(C.BASE, "psp_manifest.tsv")


def collect_groups():
    groups = {}
    with open(PSP_MANIFEST, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if str(r.get("ps_has", "")).strip() != "1":
                continue
            key = (int(r["psp_matrix_row"]), int(r["psp_matrix_col"]))
            g = groups.setdefault(key, {"name": r["psp_group"],
                                        "pages": int(r["psp_pages"] or 1),
                                        "count": int(r["psp_group_count"] or 0)})
            g["name"] = r["psp_group"]
            # pages should be consistent; take the max to be safe
            g["pages"] = max(g["pages"], int(r["psp_pages"] or 1))
    return groups


def main():
    groups = collect_groups()
    print("PSP groups to capture:", len(groups))
    for k in sorted(groups):
        print(k, groups[k])
    args = argparse.Namespace(run="_refs_calib")
    drv = Driver(args)
    drv.log("refs calibration start")
    if not drv.launch():
        return 1
    time.sleep(1.0)
    if not drv.reach_matrix(boot_mode=True):
        drv.log("!! failed to reach matrix")
        return 1
    drv.matrix_pos = (1, 1)
    os.makedirs(REF_DIR, exist_ok=True)
    map_path = os.path.join(REF_DIR, "group_map.tsv")
    with open(map_path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["row", "col", "psp_group", "pages", "group_count", "ref_prefix"])
        for k in sorted(groups):
            w.writerow([k[0], k[1], groups[k]["name"], groups[k]["pages"],
                        groups[k]["count"], "r%dc%d" % k])
    ok_groups = 0
    for (row, col) in sorted(groups):
        g = groups[(row, col)]
        cr, cc = drv.matrix_pos
        down_n = (row - cr) % 8
        right_n = (col - cc) % 6
        drv.log("group %s (row=%d,col=%d,pages=%d): move down=%d right=%d" %
                (g["name"], row, col, g["pages"], down_n, right_n))
        for _ in range(down_n):
            drv.press("down", 0.10)
        for _ in range(right_n):
            drv.press("right", 0.10)
        drv.press("circle", 2.4)
        # page 1
        for _ in range(10):
            drv.press("L", 0.06)
        time.sleep(0.2)
        for p in range(1, g["pages"] + 1):
            if p > 1:
                drv.press("R", 0.35)
            img = drv.grab()
            name = "group_list__r%dc%dp%d.png" % (row, col, p)
            path = os.path.join(REF_DIR, name)
            img.save(path)
            drv.log("saved %s" % name)
        # back to matrix
        drv.press("cross", 1.6)
        k, sc = drv.kind()
        if k != "matrix":
            drv.log("!! after group %s expected matrix, got %s" % (g["name"], k))
        drv.matrix_pos = (row, col)
        ok_groups += 1
        print("captured", g["name"], "row", row, "col", col, "pages", g["pages"])
    drv.log("refs calibration done: %d groups" % ok_groups)
    print("DONE", ok_groups, "groups")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
