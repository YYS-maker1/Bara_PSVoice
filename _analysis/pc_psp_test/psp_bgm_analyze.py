# -*- coding: utf-8 -*-
"""Analyze captured PSP wavs into BGM timelines and track runs.

Reads state/psp_checkpoint_<run>.json, uses each scene's audio + enter_offset.
Writes per-scene *_timeline.tsv / *_summary.json under runs/<run>/analysis/
and an aggregate psp_bgm_sequences.tsv.
"""
import argparse
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import common as C
from bgm_lib import Templates, analyze, runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="0102_psp_test")
    ap.add_argument("--step", type=float, default=1.0)
    ap.add_argument("--threshold", type=float, default=0.55)
    ap.add_argument("--margin", type=float, default=0.04)
    ap.add_argument("--min-run", type=int, default=2)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    cp = C.load_json(os.path.join(C.STATE_DIR, "psp_checkpoint_%s.json" % args.run),
                     {"done": {}})
    done = cp.get("done", {})
    if not done:
        print("no done scenes in checkpoint")
        return 1
    out_dir = os.path.join(C.RUNS_DIR, args.run, "analysis")
    os.makedirs(out_dir, exist_ok=True)
    agg = []
    for key, meta in sorted(done.items(), key=lambda kv: (int(kv[0].split(":")[0]),
                                                          int(kv[0].split(":")[1]))):
        audio = meta.get("audio_copy") or meta.get("audio")
        if not audio or not os.path.exists(audio):
            print("MISSING audio", key, audio)
            continue
        tag = key.replace(":", "_")
        sump = os.path.join(out_dir, "%s_summary.json" % tag)
        tlp = os.path.join(out_dir, "%s_timeline.tsv" % tag)
        if os.path.exists(sump) and not args.force:
            summary = json.load(open(sump, encoding="utf-8"))
        else:
            t0 = time.time()
            off = float(meta.get("enter_offset") or 0.0)
            tl = analyze(audio, off, step=args.step,
                         threshold=args.threshold, margin=args.margin)
            rr = runs(tl, min_len=args.min_run)
            with open(tlp, "w", encoding="utf-8", newline="") as f:
                f.write("t_rel\ttrack\tscore\tmargin\tconfident\ttop5\n")
                for r in tl:
                    f.write("%.2f\t%s\t%.4f\t%.4f\t%d\t%s\n" % (
                        r["t"] - off, r["track"], r["score"], r["margin"],
                        1 if r["confident"] else 0,
                        " ".join("%d:%.3f" % (i, s) for s, i in r["top"])))
            for r in rr:
                r["first_t_rel"] = round(r["first_t"] - off, 2)
                r["last_t_rel"] = round(r["last_t"] - off, 2)
                r["track"] = int(r["track"])
                r["n"] = int(r["n"])
            summary = {"key": key, "audio": audio, "enter_offset": off,
                       "timeline_file": tlp, "runs": rr,
                       "elapsed_s": round(time.time() - t0, 2)}
            with open(sump, "w", encoding="utf-8") as f:
                json.dump(summary, f, ensure_ascii=False, indent=1)
            print("analyzed", key, "runs", [(r["track"], r["first_t_rel"],
                                            r["last_t_rel"], r["n"]) for r in rr],
                  "in %.1fs" % (time.time() - t0))
        seq = []
        for r in summary.get("runs", []):
            if r["n"] >= 1 and (not seq or seq[-1] != r["track"]):
                seq.append(r["track"])
        agg.append([key, meta.get("title", ""), audio, meta.get("enter_offset"),
                    ",".join(str(x) for x in seq), len(summary.get("runs", []))])
    agg_path = os.path.join(out_dir, "psp_bgm_sequences.tsv")
    with open(agg_path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["key", "title", "audio", "enter_offset", "track_sequence", "runs"])
        w.writerows(agg)
    print("wrote", agg_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
