# -*- coding: utf-8 -*-
"""Print checkpoint progress for a PC run and its PSP run."""
import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import common as C
from collections import Counter


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pc-run", default="all_pc_test")
    ap.add_argument("--psp-run", default="all_psp_test")
    args = ap.parse_args()
    pc = C.load_json(os.path.join(C.STATE_DIR, "pc_checkpoint_%s.json" % args.pc_run), {})
    ps = C.load_json(os.path.join(C.STATE_DIR, "psp_checkpoint_%s.json" % args.psp_run), {})
    total = Counter()
    pstotal = Counter()
    for r in csv.DictReader(open(os.path.join(C.BASE, "manifest.tsv"), encoding="utf-8"), delimiter="\t"):
        total[int(r["group_id"])] += 1
    for r in csv.DictReader(open(os.path.join(C.BASE, "psp_manifest.tsv"), encoding="utf-8"), delimiter="\t"):
        if str(r.get("ps_has", "")).strip() == "1":
            pstotal[int(r["group_id"])] += 1
    pcdone = Counter()
    pspdone = Counter()
    for k in pc.get("done", {}):
        pcdone[int(k.split(":")[0])] += 1
    for k in ps.get("done", {}):
        pspdone[int(k.split(":")[0])] += 1
    print("== PC run %s: %d/%d ==" % (args.pc_run, sum(pcdone.values()), sum(total.values())))
    for g in sorted(total):
        print("  group %2d: %3d/%3d  (PS-matched %2d, PSP done %2d)" %
              (g, pcdone[g], total[g], pstotal[g], pspdone[g]))
    print("PC failed:", pc.get("failed", {}))
    print("== PSP run %s: %d/%d ==" % (args.psp_run, sum(pspdone.values()), sum(pstotal.values())))
    print("PSP failed:", ps.get("failed", {}))
    # last session status
    for name, cp in (("PC", pc), ("PSP", ps)):
        ss = cp.get("sessions", [])
        if ss:
            print(name, "last session:", {k: ss[-1].get(k) for k in
                                          ("session", "started", "finished", "seconds")})


if __name__ == "__main__":
    main()
