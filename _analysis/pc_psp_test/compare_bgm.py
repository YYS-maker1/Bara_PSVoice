# -*- coding: utf-8 -*-
"""Compare PC actual BGM state sequences with PSP audio-derived track sequences."""
import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import common as C
from pc_bgm_parse import parse_raw, parse_orig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pc-run", default="0102_pc_test")
    ap.add_argument("--psp-run", default="0102_psp_test")
    ap.add_argument("--group", type=int, default=6)
    ap.add_argument("--min-run-n", type=int, default=2)
    args = ap.parse_args()

    pc_cp = C.load_json(os.path.join(C.STATE_DIR, "pc_checkpoint_%s.json" % args.pc_run),
                        {"done": {}})
    psp_cp = C.load_json(os.path.join(C.STATE_DIR, "psp_checkpoint_%s.json" % args.psp_run),
                         {"done": {}})
    psp_an = os.path.join(C.RUNS_DIR, args.psp_run, "analysis")
    report_dir = os.path.join(C.BASE, "reports")
    os.makedirs(report_dir, exist_ok=True)

    targets = []
    with open(os.path.join(C.BASE, "psp_manifest.tsv"), encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if int(r["group_id"]) == args.group and str(r.get("ps_has", "")).strip() == "1":
                targets.append(r)

    detail = []
    counts = {"ok": 0, "entry_mismatch": 0, "seq_mismatch": 0, "missing_pc": 0,
              "missing_psp": 0, "unknown_psp": 0}
    for t in targets:
        key = "%s:%s" % (t["group_id"], t["scene_idx"])
        pcmeta = pc_cp.get("done", {}).get(key)
        pc_seq = []
        pc_orig = []
        pc_note = ""
        if pcmeta and os.path.exists(pcmeta.get("raw_log", "")):
            try:
                pc_seq = parse_raw(pcmeta["raw_log"])
                pc_orig = parse_orig(pcmeta["raw_log"])
            except Exception as e:
                pc_note = "pc_parse_error:%s" % e
        else:
            counts["missing_pc"] += 1
            pc_note = "no PC raw log"
        pc_entry = pc_seq[0]["state"] if pc_seq else None
        pc_play = []
        for e in pc_seq:
            if e["state"] > 0 and (not pc_play or pc_play[-1] != e["state"]):
                pc_play.append(e["state"])
        pc_full = [(e["rec"], e["state"]) for e in pc_seq]

        psmeta = psp_cp.get("done", {}).get(key)
        runs = []
        if psmeta:
            tag = key.replace(":", "_")
            sump = os.path.join(psp_an, "%s_summary.json" % tag)
            if os.path.exists(sump):
                rr = json.load(open(sump, encoding="utf-8")).get("runs", [])
                runs = [r for r in rr if r.get("n", 0) >= args.min_run_n]
        else:
            counts["missing_psp"] += 1
        psp_play = []
        for r in runs:
            if not psp_play or psp_play[-1] != r["track"]:
                psp_play.append(int(r["track"]))
        psp_entry = runs[0]["track"] if runs else None
        pc_orig_play = []
        for e in pc_orig:
            if e["state"] > 0 and (not pc_orig_play or pc_orig_play[-1] != e["state"]):
                pc_orig_play.append(e["state"])
        orig_seq_ok = (pc_orig_play == psp_play) if psmeta is not None else None

        entry_ok = None
        if pc_entry is None or psmeta is None:
            entry_ok = None
        elif pc_entry == 0:
            entry_ok = (psp_entry is None)
        else:
            entry_ok = (psp_entry == pc_entry)
        seq_ok = (pc_play == psp_play) if (pc_entry is not None and psmeta is not None) else None

        if psmeta is None:
            status = "missing_psp"
        elif pc_entry is None:
            status = "missing_pc"
        elif psp_entry is None:
            # We currently cannot certify BGM silence from the chroma runs alone.
            status = "unknown_psp"
            counts["unknown_psp"] += 1
        elif entry_ok is False:
            status = "entry_mismatch"
            counts["entry_mismatch"] += 1
        elif seq_ok is False:
            status = "seq_mismatch"
            counts["seq_mismatch"] += 1
        else:
            status = "ok"
            counts["ok"] += 1
        detail.append({
            "group": t["group_id"], "scene": t["scene_idx"], "title": t["title_full"],
            "psp_group": t["psp_group"], "psp_scene": t["psp_scene_idx"],
            "pc_entry": pc_entry, "psp_entry": psp_entry,
            "pc_play_seq": ",".join(str(x) for x in pc_play),
            "psp_play_seq": ",".join(str(x) for x in psp_play),
            "pc_full": ";".join("%s:%s" % (r, s) for r, s in pc_full),
            "pc_orig_full": ";".join("%s:%s" % (e["rec"], e["state"]) for e in pc_orig),
            "pc_orig_play_seq": ",".join(str(x) for x in pc_orig_play),
            "orig_seq_ok": orig_seq_ok,
            "psp_runs": ";".join("%s@%s-%s" % (r["track"], r["first_t_rel"],
                                              r["last_t_rel"]) for r in runs),
            "entry_ok": entry_ok, "seq_ok": seq_ok, "status": status, "note": pc_note,
        })
    dp = os.path.join(report_dir, "bgm_detail_%s.tsv" % args.pc_run)
    with open(dp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(detail[0].keys()), delimiter="\t")
        w.writeheader()
        w.writerows(detail)
    sp = os.path.join(report_dir, "bgm_summary_%s.tsv" % args.pc_run)
    with open(sp, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["metric", "value"])
        for k, v in counts.items():
            w.writerow([k, v])
    for d in detail:
        print(d["scene"], d["title"], "PC", d["pc_full"], "PSP", d["psp_runs"],
              "=>", d["status"])
    print("summary", counts)
    print("wrote", dp, sp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
