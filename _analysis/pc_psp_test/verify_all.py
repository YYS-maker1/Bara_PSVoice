# -*- coding: utf-8 -*-
"""Verify that the all-scene PC/PSP run is actually complete.

Checks checkpoints, per-scene artifacts, PSP audio copies, BGM analysis files,
and the generated comparison TSVs.  Read-only; writes verify_all.txt.
"""
import csv
import json
import os
import sys
import time

BASE = os.path.dirname(__file__)
sys.path.insert(0, BASE)
import common as C


def read_tsv(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def main():
    lines = ["verify at %s" % time.strftime("%Y-%m-%d %H:%M:%S")]
    errors = []
    manifest = read_tsv(C.MANIFEST)
    psp_manifest = [r for r in read_tsv(os.path.join(BASE, "psp_manifest.tsv"))
                    if r.get("ps_has") == "1"]
    pc_expected = {"%s:%s" % (r["group_id"], r["scene_idx"]) for r in manifest}
    ps_expected = {"%s:%s" % (r["group_id"], r["scene_idx"]) for r in psp_manifest}
    lines.append("manifest PC=%d PSP-matched=%d" % (len(pc_expected), len(ps_expected)))

    pc_cp = C.load_json(os.path.join(C.STATE_DIR, "pc_checkpoint_all_pc_test.json"),
                        {"done": {}})
    pc_done = set(pc_cp.get("done", {}))
    missing_pc = sorted(pc_expected - pc_done)
    extra_pc = sorted(pc_done - pc_expected)
    lines.append("PC checkpoint done=%d missing=%d extra=%d failed=%s" % (
        len(pc_done), len(missing_pc), len(extra_pc),
        sorted(pc_cp.get("failed", {}))[:10]))
    if missing_pc:
        errors.append("PC missing: %s" % ",".join(missing_pc[:20]))
    if extra_pc:
        errors.append("PC extra: %s" % ",".join(extra_pc[:20]))
    if pc_cp.get("failed"):
        errors.append("PC failed keys: %s" % sorted(pc_cp["failed"])[:20])
    run_dir = os.path.join(C.RUNS_DIR, "all_pc_test")
    no_events = [k for k in sorted(pc_expected)
                 if not os.path.exists(os.path.join(run_dir, k.replace(":", "_") + ".events.tsv"))]
    lines.append("PC missing events.tsv=%d" % len(no_events))
    if no_events:
        errors.append("PC events missing: %s" % ",".join(no_events[:20]))

    ps_cp = C.load_json(os.path.join(C.STATE_DIR, "psp_checkpoint_all_psp_test.json"),
                        {"done": {}})
    ps_done = set(ps_cp.get("done", {}))
    missing_ps = sorted(ps_expected - ps_done)
    extra_ps = sorted(ps_done - ps_expected)
    lines.append("PSP checkpoint done=%d missing=%d extra=%d failed=%s" % (
        len(ps_done), len(missing_ps), len(extra_ps),
        sorted(ps_cp.get("failed", {}))[:10]))
    if missing_ps:
        errors.append("PSP missing: %s" % ",".join(missing_ps[:20]))
    if extra_ps:
        errors.append("PSP extra: %s" % ",".join(extra_ps[:20]))
    if ps_cp.get("failed"):
        errors.append("PSP failed keys: %s" % sorted(ps_cp["failed"])[:20])
    no_audio = []
    no_analysis = []
    adir = os.path.join(C.RUNS_DIR, "all_psp_test", "analysis")
    for k in sorted(ps_expected):
        m = ps_cp.get("done", {}).get(k)
        if not m:
            continue
        audio = m.get("audio_copy") or m.get("audio")
        if not audio or not os.path.exists(audio):
            no_audio.append(k)
        tag = k.replace(":", "_")
        if not (os.path.exists(os.path.join(adir, tag + "_summary.json")) and
                os.path.exists(os.path.join(adir, tag + "_timeline.tsv"))):
            no_analysis.append(k)
    lines.append("PSP missing audio=%d missing analysis=%d" % (len(no_audio), len(no_analysis)))
    if no_audio:
        errors.append("PSP audio missing: %s" % ",".join(no_audio[:20]))
    if no_analysis:
        errors.append("PSP analysis missing: %s" % ",".join(no_analysis[:20]))

    rep = os.path.join(BASE, "reports")
    bgm = read_tsv(os.path.join(rep, "bgm_detail_all_groups.tsv"))
    voice = read_tsv(os.path.join(rep, "voice_summary_all_pc_test.tsv"))
    lines.append("report BGM rows=%d (expected %d), voice rows=%d (expected %d)" % (
        len(bgm), len(ps_expected), len(voice), len(pc_expected)))
    if len(bgm) != len(ps_expected):
        errors.append("BGM detail rows %d != %d" % (len(bgm), len(ps_expected)))
    if len(voice) != len(pc_expected):
        errors.append("voice summary rows %d != %d" % (len(voice), len(pc_expected)))
    if bgm:
        import collections
        c = collections.Counter(r["status"] for r in bgm)
        lines.append("BGM status: " + ", ".join("%s=%d" % kv for kv in sorted(c.items())))
        if c.get("missing_psp") or c.get("missing_pc"):
            errors.append("BGM has missing_psp=%d missing_pc=%d" % (
                c.get("missing_psp", 0), c.get("missing_pc", 0)))
    if voice:
        comp = [r for r in voice if r.get("seq_status") != "no_quiz9"]
        lines.append("voice comparable=%d seq_equal=%d no_quiz9=%d" % (
            len(comp), sum(1 for r in comp if r.get("seq_equal") == "1"),
            sum(1 for r in voice if r.get("seq_status") == "no_quiz9")))
        missing_quiz_col = not voice or "quiz9_rows" not in voice[0]
        if missing_quiz_col:
            errors.append("voice summary lacks quiz9_rows (rerun compare_voice.py)")

    lines.append("RESULT: %s" % ("OK" if not errors else "PROBLEMS"))
    lines.extend("  - " + e for e in errors)
    out = os.path.join(BASE, "verify_all.txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
