# -*- coding: utf-8 -*-
"""Compare all 16 groups for a chosen PC/PSP run and merge BGM detail.

This is the BGM-only counterpart of run_all_compare.py.  It leaves the
baseline report files alone unless --out is pointed at them.
"""
import argparse
import csv
import os
import shutil
import subprocess
import sys

BASE = os.path.dirname(__file__)
REP = os.path.join(BASE, "reports")
PY = sys.executable


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pc-run", default="bgmfix_pc_test")
    ap.add_argument("--psp-run", default="all_psp_test")
    ap.add_argument("--out", default=os.path.join(REP, "bgm_detail_bgmfix_pc_test.tsv"))
    args = ap.parse_args()

    all_rows = []
    for g in range(1, 17):
        r = subprocess.run([PY, os.path.join(BASE, "compare_bgm.py"),
                            "--pc-run", args.pc_run,
                            "--psp-run", args.psp_run,
                            "--group", str(g)], cwd=BASE,
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if r.returncode != 0:
            print("compare_bgm group", g, "rc", r.returncode, r.stderr[:500])
            continue
        detail = os.path.join(REP, "bgm_detail_%s.tsv" % args.pc_run)
        summary = os.path.join(REP, "bgm_summary_%s.tsv" % args.pc_run)
        if os.path.exists(detail):
            with open(detail, encoding="utf-8") as f:
                rows = list(csv.DictReader(f, delimiter="\t"))
            all_rows.extend(rows)
            shutil.copyfile(detail, os.path.join(REP, "bgm_detail_%s_g%d.tsv" % (args.pc_run, g)))
        if os.path.exists(summary):
            shutil.copyfile(summary, os.path.join(REP, "bgm_summary_%s_g%d.tsv" % (args.pc_run, g)))
        print("compared group", g, "rows", len(rows), "rc", r.returncode)
    if all_rows:
        fields = list(all_rows[0].keys())
        with open(args.out, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, delimiter="\t")
            w.writeheader()
            w.writerows(all_rows)
        print("wrote", args.out, len(all_rows), "rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
