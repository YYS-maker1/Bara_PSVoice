# -*- coding: utf-8 -*-
"""Compare captured PC scene voice playback against quiz9 expected voices.

Primary truth = AV-PLAY (patch's actual playback).  REC2's vid is only a lookup
hint.  Joining is by (group_id, scene_idx, rec) using quiz9_expected_voice.tsv,
which itself joins scene_lines.tsv (actual chapter + pc_no) to the final
quiz9 answers.
"""
import argparse
import collections
import csv
import difflib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import common as C


def read_events(path):
    """Return (patch_by_rec, native_by_rec, seen_recs, actual_av_sequence)."""
    patch = collections.defaultdict(list)
    native = collections.defaultdict(list)
    recs = set()
    actual_seq = []
    cur = None
    with open(path, encoding="utf-8", errors="replace") as f:
        header = f.readline()
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) < 2:
                continue
            t, kind = p[0], p[1]
            payload = p[2] if len(p) > 2 else ""
            if kind in ("REC2", "REC2B"):
                m = re.search(r"chap=(\d+) rec=(\d+)", payload)
                if m:
                    cur = int(m.group(2))
                    recs.add(cur)
            elif kind in ("AV-PLAY", "AV-DRY") and cur is not None:
                v = payload.strip()
                if v and v != "-":
                    patch[cur].append(v)
                    if kind == "AV-PLAY":
                        actual_seq.append(v)
            elif kind in ("PC", "PV") and cur is not None:
                v = payload.strip()
                if v and v != "-":
                    native[cur].append(v)
    return patch, native, recs, actual_seq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--group", type=int, default=0)
    ap.add_argument("--tag", default="", help="optional suffix for output files")
    args = ap.parse_args()
    run_dir = os.path.join(C.RUNS_DIR, args.run)
    cp_path = os.path.join(C.STATE_DIR, "pc_checkpoint_%s.json" % args.run)
    cp = C.load_json(cp_path, {"done": {}})
    expected = collections.defaultdict(list)
    for r in csv.DictReader(open(C.VOICE_TABLE, encoding="utf-8"), delimiter="\t"):
        expected[(int(r["group_id"]), int(r["scene_idx"]))].append(r)
    out_dir = os.path.join(C.BASE, "reports")
    os.makedirs(out_dir, exist_ok=True)
    detail_path = os.path.join(out_dir, "voice_detail_%s%s.tsv" % (args.run, args.tag))
    summary_path = os.path.join(out_dir, "voice_summary_%s%s.tsv" % (args.run, args.tag))
    detail = []
    summary = []
    for key, meta in sorted(cp.get("done", {}).items()):
        gid_s, idx_s = key.split(":")
        gid, idx = int(gid_s), int(idx_s)
        if args.group and gid != args.group:
            continue
        events = os.path.join(run_dir, key.replace(":", "_") + ".events.tsv")
        if not os.path.exists(events):
            continue
        patch, native, seen_recs, actual_seq = read_events(events)
        exps = expected.get((gid, idx), [])
        exp_seq = [r["expected_ps_vid"].strip() for r in exps
                   if r["expected_ps_vid"].strip()]
        sm = difflib.SequenceMatcher(None, exp_seq, actual_seq, autojunk=False)
        ops = []
        seq_missing = seq_extra = seq_replace_exp = 0
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                continue
            ops.append("%s E[%d:%d]=%s A[%d:%d]=%s" % (
                tag, i1, i2, ",".join(exp_seq[i1:i2]),
                j1, j2, ",".join(actual_seq[j1:j2])))
            if tag == "delete":
                seq_missing += i2 - i1
            elif tag == "insert":
                seq_extra += j2 - j1
            elif tag == "replace":
                seq_replace_exp += i2 - i1
                seq_extra += max(0, (j2 - j1) - (i2 - i1))
                seq_missing += max(0, (i2 - i1) - (j2 - j1))
        seq_equal = (exp_seq == actual_seq)
        if not exps:
            # quiz9 has no row at all for this scene (e.g. PC-only extras or a
            # chapter line range absent from the answer table).  Do not count
            # an empty-vs-empty comparison as a verified match.
            seq_status = "no_quiz9"
            seq_equal = False
        elif seq_equal:
            seq_status = "ok"
        elif not exp_seq and actual_seq:
            seq_status = "extra_only"
        elif exp_seq and not actual_seq:
            seq_status = "missing_all"
        else:
            seq_status = "diff"
        exp_by_rec = {}
        for r in exps:
            rec = r["rec"].strip()
            if rec.isdigit():
                exp_by_rec[int(rec)] = r
        counts = collections.Counter()
        for r in exps:
            rec = r["rec"].strip()
            rec_i = int(rec) if rec.isdigit() else None
            expv = r["expected_ps_vid"].strip()
            av = patch.get(rec_i, []) if rec_i is not None else []
            nv = native.get(rec_i, []) if rec_i is not None else []
            if expv:
                if rec_i is None:
                    status = "no_rec"
                elif expv in av:
                    status = "ok"
                elif expv in nv:
                    status = "ok_native"
                else:
                    status = "mismatch"
                    other = [k for k, vals in patch.items() if expv in vals]
                    if other:
                        status += "_found_at_" + ",".join(str(x) for x in other)
            else:
                status = "unexpected_patch" if av else "blank_no_patch"
            counts[status] += 1
            counts["expected_voiced" if expv else "expected_blank"] += 1
            detail.append({
                "group_id": gid, "group_name": meta.get("group_name", ""),
                "scene_idx": idx, "scene_title": meta.get("title", ""),
                "chapter": r["chapter"], "pc_no": r["pc_no"], "rec": rec,
                "expected_ps_vid": expv, "expected_score": r["expected_score"],
                "actual_patch": ",".join(av), "actual_native": ",".join(nv),
                "status": status, "line_text": r["line_text"],
            })
        # Patch voices on REC2 records that have no quiz9 expected row (or a blank one)
        extra = []
        for rec, vals in sorted(patch.items()):
            er = exp_by_rec.get(rec)
            if not vals:
                continue
            if er is None or not er["expected_ps_vid"].strip():
                extra.append((rec, vals, er is not None))
                counts["extra_patch_rec"] += 1
        summary.append({
            "group_id": gid, "group_name": meta.get("group_name", ""),
            "scene_idx": idx, "scene_title": meta.get("title", ""),
            "quiz9_rows": len(exps),
            "lines_seen_rec2": len(seen_recs),
            "expected_voiced": counts["expected_voiced"],
            "ok": counts["ok"] if "ok" in counts else 0,
            "ok_native": counts["ok_native"] if "ok_native" in counts else 0,
            "mismatch": sum(v for k, v in counts.items() if k.startswith("mismatch")),
            "no_rec": counts["no_rec"],
            "expected_blank": counts["expected_blank"],
            "unexpected_patch": counts["unexpected_patch"],
            "extra_patch_rec": counts["extra_patch_rec"],
            "patch_voice_recs": len(patch),
            "exp_seq_n": len(exp_seq), "act_seq_n": len(actual_seq),
            "seq_equal": int(seq_equal), "seq_ratio": round(sm.ratio(), 4),
            "seq_status": seq_status,
            "seq_missing": seq_missing, "seq_extra": seq_extra,
            "seq_replace_exp": seq_replace_exp,
            "seq_ops": " || ".join(ops),
        })
        print("scene %d:%d %s expected_voiced=%d ok=%d mismatch=%d no_rec=%d extra=%d seq=%s(%d/%d)" %
              (gid, idx, meta.get("title", ""), summary[-1]["expected_voiced"],
               summary[-1]["ok"] + summary[-1]["ok_native"], summary[-1]["mismatch"],
               summary[-1]["no_rec"], summary[-1]["extra_patch_rec"],
               seq_status, len(actual_seq), len(exp_seq)))
        for rec, vals, has_blank in extra:
            detail.append({
                "group_id": gid, "group_name": meta.get("group_name", ""),
                "scene_idx": idx, "scene_title": meta.get("title", ""),
                "chapter": "", "pc_no": "", "rec": rec,
                "expected_ps_vid": "", "expected_score": "",
                "actual_patch": ",".join(vals), "actual_native": ",".join(native.get(rec, [])),
                "status": "extra_patch_blank" if has_blank else "extra_patch_no_quiz9",
                "line_text": "",
            })
    fields = ["group_id","group_name","scene_idx","scene_title","chapter","pc_no","rec",
              "expected_ps_vid","expected_score","actual_patch","actual_native","status","line_text"]
    with open(detail_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter="\t", lineterminator="\n")
        w.writeheader(); w.writerows(detail)
    sfields = ["group_id","group_name","scene_idx","scene_title","quiz9_rows","lines_seen_rec2",
               "expected_voiced","ok","ok_native","mismatch","no_rec","expected_blank",
               "unexpected_patch","extra_patch_rec","patch_voice_recs",
               "exp_seq_n","act_seq_n","seq_equal","seq_ratio","seq_status",
               "seq_missing","seq_extra","seq_replace_exp","seq_ops"]
    with open(summary_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=sfields, delimiter="\t", lineterminator="\n")
        w.writeheader(); w.writerows(summary)
    print("wrote", detail_path, summary_path)
    if summary:
        print("TOTAL expected_voiced=%d ok=%d mismatch=%d no_rec=%d extra_patch_rec=%d "
              "seq_equal_scenes=%d/%d" % (
            sum(s["expected_voiced"] for s in summary),
            sum(s["ok"] + s["ok_native"] for s in summary),
            sum(s["mismatch"] for s in summary),
            sum(s["no_rec"] for s in summary),
            sum(s["extra_patch_rec"] for s in summary),
            sum(s["seq_equal"] for s in summary), len(summary),
        ))


if __name__ == "__main__":
    main()
