# -*- coding: utf-8 -*-
"""Run all-group voice/BGM comparisons and merge BGM details."""
import csv
import json
import os
import shutil
import subprocess
import sys

BASE = os.path.dirname(__file__)
REP = os.path.join(BASE, "reports")
PY = sys.executable


def main():
    pc_cp = os.path.join(BASE, "state", "pc_checkpoint_all_pc_test.json")
    psp_cp = os.path.join(BASE, "state", "psp_checkpoint_all_psp_test.json")
    pc = json.load(open(pc_cp, encoding="utf-8"))
    ps = json.load(open(psp_cp, encoding="utf-8"))
    print("PC done", len(pc.get("done", {})), "PSP done", len(ps.get("done", {})))
    # voice: all groups
    subprocess.run([PY, os.path.join(BASE, "compare_voice.py"),
                    "--run", "all_pc_test"], cwd=BASE)
    # BGM: per group
    all_rows = []
    for g in range(1, 17):
        r = subprocess.run([PY, os.path.join(BASE, "compare_bgm.py"),
                            "--pc-run", "all_pc_test",
                            "--psp-run", "all_psp_test",
                            "--group", str(g)], cwd=BASE,
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if r.returncode != 0:
            print("compare_bgm group", g, "rc", r.returncode, r.stderr[:500])
            continue
        detail = os.path.join(REP, "bgm_detail_all_pc_test.tsv")
        summary = os.path.join(REP, "bgm_summary_all_pc_test.tsv")
        if os.path.exists(detail):
            with open(detail, encoding="utf-8") as f:
                rows = list(csv.DictReader(f, delimiter="\t"))
            all_rows.extend(rows)
            shutil.copyfile(detail, os.path.join(REP, "bgm_detail_all_pc_test_g%d.tsv" % g))
        if os.path.exists(summary):
            shutil.copyfile(summary, os.path.join(REP, "bgm_summary_all_pc_test_g%d.tsv" % g))
        print("compared group", g, "rc", r.returncode)
    if all_rows:
        fields = list(all_rows[0].keys())
        outp = os.path.join(REP, "bgm_detail_all_groups.tsv")
        with open(outp, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, delimiter="\t")
            w.writeheader()
            w.writerows(all_rows)
        print("wrote", outp, len(all_rows), "rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
