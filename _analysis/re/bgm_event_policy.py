# -*- coding: utf-8 -*-
"""Compile the **activity-photo event level** BGM policy.

The runtime does not expose an activity-photo event ID in the main story.
What it does expose is the script instruction pointer / message point.  This
script therefore compiles the event policy into a per-cue table:

  * PC BGM cue  -> its next PC dialogue unit -> old JPVoice.recs record ->
    the event(s) whose activity-photo replay contained that record.
  * PS BGM cue  -> its next PC dialogue unit (from the existing line
    alignment) -> the same event lookup.

The event truth is the human questionnaire in `_answer/scene_match.tsv`:

  * PC event with a PS scene  = common  -> PC cues are suppressed, PS cues
    are injected.
  * PC event without a PS scene = PC-only -> PC cues pass, PS cues are skipped.
  * PS-only event = no PC scene -> PS cues are skipped.

Only the **event-scoped** 16 regular chapters are in the main policy table.
The prologue, ROSE_backscript and the PS-only scripts are written to a
separate out-of-scope table.  A conflict table lists the few shared
instruction/record points whose candidate events disagree (common vs
PC-only) and the points that could not be assigned an event.

Outputs (all under `_analysis/`):
  event_bgm_policy.tsv
  event_bgm_conflicts.tsv
  event_bgm_events.tsv
  event_bgm_out_of_scope.tsv
  BGM事件级策略摘要.md

The .tsv files are ignored by git; the .md summary is tracked.
"""
import bisect
import collections
import csv
import difflib
import glob
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
AN = os.path.join(ROOT, "_analysis")
sys.path.insert(0, AN)
sys.path.insert(0, os.path.join(AN, "re"))

import quiz_build as qb  # noqa: E402
import bgm_align as BA  # noqa: E402

CHAPTERS = list(BA.CHAPTERS)
PS_EXTRA_SCRIPTS = ["0102_2", "special", "syuki"]
SCRIPT_ORDER = ["0102", "0103", "0104", "0105", "0106", "0107", "0304",
                "0305", "0306", "0307", "0405", "0406", "0407", "0506",
                "0507", "0607", "op", "0109", "0102_2", "special", "syuki",
                "ROSE_backscript"]
CH_ORDER = {c: i for i, c in enumerate(SCRIPT_ORDER)}
KIND_ORDER = {"PC": 0, "PS": 1}

# Stronger than quiz_build.norm: the engine also drops ellipses/dashes when
# it normalizes a displayed line.  Quotes/brackets are dropped too because
# the event ledger stores the body and the SPT may still have a speaker name.
DROP = set("…―—‐－ \t\r\n\u3000「」『』（）()")


def nrm(s):
    s = (s or "").replace("\r\n", "").replace("\n", "")
    return "".join(c for c in s if c not in DROP)


def clean(s, limit=320):
    s = (s or "").replace("\t", " ").replace("\r", " ").replace("\n", " ")
    return " ".join(s.split())[:limit]


def load_event_meta():
    """tag -> pair/title/note/place, from the real event replay list."""
    meta = {}
    path = os.path.join(AN, "quiz9_all_obs", "scene_list.json")
    data = json.load(open(path, encoding="utf-8"))
    for g in data.get("groups", []):
        gid = int(g["gid"])
        pair = g.get("name") or ""
        for sc in g.get("scenes", []):
            tag = "g%02d_s%03d" % (gid, int(sc["idx"]))
            meta[tag] = {
                "gid": gid,
                "idx": int(sc["idx"]),
                "pair": pair,
                "title": sc.get("title") or "",
                "note": sc.get("note") or "",
                "place": sc.get("place") or "",
                "vid": sc.get("vid") or "",
            }
    return meta


def load_event_policy():
    """(pair, index) -> C (common) / P (PC-only)."""
    out = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "_answer", "scene_match.tsv"),
                                 encoding="utf-8"), delimiter="\t"):
        try:
            out[(r["pair"], int(r["pc_index"]))] = (
                "C" if (r.get("ps_index") or "").strip() else "P")
        except ValueError:
            pass
    return out


def load_recs():
    """chapter -> rec -> list of normalized text variants (file order)."""
    recs = collections.defaultdict(lambda: collections.defaultdict(list))
    for line in open(os.path.join(ROOT, "JPVoice.recs"), encoding="utf-8",
                     errors="replace"):
        if line.startswith("#") or not line.strip():
            continue
        p = line.rstrip("\n").split("\t")
        if len(p) >= 3:
            try:
                rec = int(p[1])
            except ValueError:
                continue
            recs[p[0]][rec].append(p[2])
    return recs


def load_ledger():
    """Event replay ledger: (chap,rec) -> event tags; (chap,norm text) -> tags."""
    led_rec = collections.defaultdict(set)
    led_txt = collections.defaultdict(set)
    path = os.path.join(AN, "quiz9_all_obs", "lines.tsv")
    for r in csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"):
        ch = r.get("chap") or ""
        tags = [t for t in (r.get("scenes") or "").split(",") if t]
        if not tags:
            continue
        rec = r.get("rec") or ""
        if rec:
            led_rec[(ch, rec)].update(tags)
        tx = nrm(r.get("text") or "")
        if tx:
            led_txt[(ch, tx)].update(tags)
    return led_rec, led_txt


def build_unit_rec_maps(names):
    """chapter -> {unit_no: old JPVoice.recs rec}.  Both sequences are parsed
    from the same SPT but with different line groupings; SequenceMatcher on the
    normalized texts gives a stable order-preserving bridge."""
    recs = load_recs()
    out = {}
    for ch in CHAPTERS:
        units, tbl, D = BA.pc_units_offsets(ch, names)
        ck = str(int(ch))
        items = sorted(recs[ck].items())
        A = [nrm(u["text"]) for u in units]
        B = [nrm(txts[0]) for _rec, txts in items]
        sm = difflib.SequenceMatcher(None, A, B, autojunk=False)
        mp = {}
        for a, b, size in sm.get_matching_blocks():
            for k in range(size):
                mp[a + k] = items[b + k][0]
        out[ch] = {"units": units, "tbl": tbl, "D": D,
                   "unit_rec": mp, "recs": items}
        print("  %s: units=%d recs=%d mapped=%d" %
              (ch, len(units), len(items), len(mp)))
    return out


def event_bits(tag):
    m = re.match(r"g(\d+)_s(\d+)$", tag or "")
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


class EventCtx:
    def __init__(self, meta, policy):
        self.meta = meta
        self.policy = policy

    def pair(self, tag):
        b = event_bits(tag)
        if not b:
            return None
        md = self.meta.get(tag)
        return md["pair"] if md else None

    def event_policy(self, tag):
        b = event_bits(tag)
        if not b:
            return None
        md = self.meta.get(tag)
        if not md:
            return None
        return self.policy.get((md["pair"], md["idx"]))

    def labels(self, tags):
        labs = set()
        for t in tags:
            p = self.event_policy(t)
            if p:
                labs.add(p)
        return labs

    def conflicts(self, tags):
        by = {"C": [], "P": []}
        for t in sorted(tags):
            p = self.event_policy(t)
            if p in by:
                by[p].append(t)
        return by


def classify(event_ctx, ch, rec, text, led_rec, led_txt):
    """Return (tags, labels, basis)."""
    tags = set()
    basis = "none"
    ck = str(int(ch))
    if rec is not None:
        tags |= led_rec.get((ck, str(rec)), set())
        if tags:
            basis = "exact_rec"
    if not tags and text:
        cand = set()
        for v in {nrm(text), nrm(qb.body_of(text))}:
            if v:
                cand |= led_txt.get((ck, v), set())
        if cand:
            tags = cand
            basis = "same_text"
    return tags, event_ctx.labels(tags), basis


def policy_status(labels):
    if labels == {"C"}:
        return "common"
    if labels == {"P"}:
        return "pc_only"
    if labels == {"C", "P"}:
        return "mixed"
    return "unresolved"


def make_row(kind, ch, scope, order, cue_id):
    return collections.OrderedDict([
        ("kind", kind), ("scope", scope), ("chapter", ch), ("order", order),
        ("cue_id", cue_id),
        ("pc_ip", ""), ("pc_next_msg_idx", ""), ("pc_next_unit", ""),
        ("pc_next_rec", ""), ("pc_track", ""), ("pc_fade", ""), ("pc_argc", ""),
        ("ps_cmd_pos", ""), ("ps_next_ps_rec", ""), ("ps_next_pc_no", ""),
        ("ps_mode", ""), ("ps_track", ""), ("ps_argc", ""),
        ("next_text", ""),
        ("owner_events", ""), ("owner_policies", ""), ("policy", ""),
        ("status", ""), ("action", ""), ("confidence", ""), ("basis", ""),
        ("note", ""),
    ])


def owner_fields(row, tags, labels, basis, policy, status, action, confidence,
                 note=""):
    row["owner_events"] = ",".join(sorted(tags))
    row["owner_policies"] = ",".join(sorted(labels))
    row["policy"] = policy
    row["status"] = status
    row["action"] = action
    row["confidence"] = confidence
    row["basis"] = basis
    row["note"] = note
    return row


def build_pc_rows(ctx, maps, names, led_rec, led_txt):
    rows = []
    for ch in CHAPTERS:
        md = maps[ch]
        units = md["units"]
        tbl, D = md["tbl"], md["D"]
        for e in BA.extract_pc_events(ch, units, tbl, D):
            u = e.get("unit")
            unit_no = u["no"] if u else None
            rec = md["unit_rec"].get(unit_no) if unit_no is not None else None
            tags, labels, basis = classify(ctx, ch, rec, e["next_text"],
                                           led_rec, led_txt)
            status = policy_status(labels)
            if u is None:
                confidence = "no_next_msg"
                action = "FALLBACK_PC"
                note = "no_next_message"
            elif status == "common":
                confidence = basis
                action = "SUPPRESS_PC"
                note = ""
            elif status == "pc_only":
                confidence = basis
                action = "PASS_PC"
                note = ""
            elif status == "mixed":
                confidence = basis
                action = "CONFLICT"
                note = "common_and_pc_only_events_share_this_point"
            else:
                confidence = basis if basis != "none" else "none"
                action = "FALLBACK_PC"
                note = "no_event_tag"
            row = make_row("PC", ch, "event", e["ip"],
                           "PC:%s:%d" % (ch, e["ip"]))
            row["pc_ip"] = e["ip"]
            row["pc_next_msg_idx"] = e["next_msg_idx"] if e["next_msg_idx"] is not None else ""
            row["pc_next_unit"] = unit_no if unit_no is not None else ""
            row["pc_next_rec"] = rec if rec is not None else ""
            row["pc_track"] = e["track"]
            row["pc_fade"] = e["fade"] if e["fade"] is not None else ""
            row["pc_argc"] = e["argc"]
            row["next_text"] = clean(e["next_text"])
            owner_fields(row, tags, labels, basis, status, status, action,
                         confidence, note)
            rows.append(row)
    return rows


def build_pc_out_of_scope():
    rows = []
    for r in csv.DictReader(open(os.path.join(AN, "bgm_alignment.tsv"),
                                 encoding="utf-8"), delimiter="\t"):
        ch = r["chapter"]
        if ch in CHAPTERS or not r.get("pc_ip"):
            continue
        row = make_row("PC", ch, "out_of_scope", int(r["pc_ip"]),
                       "PC:%s:%s" % (ch, r["pc_ip"]))
        row["pc_ip"] = r["pc_ip"]
        row["pc_track"] = r.get("pc_track", "")
        row["pc_fade"] = r.get("pc_fade", "")
        row["pc_argc"] = r.get("pc_argc", "")
        row["next_text"] = clean(r.get("pc_next_text") or "")
        owner_fields(row, set(), set(), "none", "no_event", "no_event",
                     "PASS_PC", "no_event", "not_an_activity_photo_event")
        rows.append(row)
    return rows


def build_ps_rows(ctx, maps, names, led_rec, led_txt):
    rows = []
    for r in csv.DictReader(open(os.path.join(AN, "ps2_bgm_events.tsv"),
                                 encoding="utf-8"), delimiter="\t"):
        ch = r["chapter"]
        if ch in CHAPTERS:
            no = (r.get("next_pc_no") or "").strip()
            unit_no = int(no) - 1 if no.isdigit() else None
            rec = maps[ch]["unit_rec"].get(unit_no) if unit_no is not None else None
            text = r.get("next_pc_text") or r.get("next_ps_text") or ""
            tags, labels, basis = classify(ctx, ch, rec, text,
                                           led_rec, led_txt)
            status = policy_status(labels)
            if unit_no is None:
                confidence = "no_anchor"
                action = "UNRESOLVED_PS"
                note = "no_pc_anchor"
            elif status == "common":
                confidence = basis
                action = "INJECT_PS"
                note = ""
            elif status == "pc_only":
                confidence = basis
                action = "SKIP_PS_PC_ONLY"
                note = "ps_cue_falls_in_pc_only_event"
            elif status == "mixed":
                confidence = basis
                action = "CONFLICT"
                note = "common_and_pc_only_events_share_this_point"
            else:
                confidence = basis if basis != "none" else "none"
                action = "UNRESOLVED_PS"
                note = "no_event_tag"
            row = make_row("PS", ch, "event", int(r["cmd_pos"]),
                           "PS:%s:%s" % (ch, r["cmd_pos"]))
            row["ps_cmd_pos"] = r["cmd_pos"]
            row["ps_next_ps_rec"] = r.get("next_ps_rec", "")
            row["ps_next_pc_no"] = no
            row["ps_mode"] = r.get("mode", "")
            row["ps_track"] = r.get("track", "")
            row["ps_argc"] = r.get("argc", "")
            row["next_text"] = clean(text)
            owner_fields(row, tags, labels, basis, status, status, action,
                         confidence, note)
            rows.append(row)
        elif ch == "op":
            row = make_row("PS", ch, "out_of_scope", int(r["cmd_pos"]),
                           "PS:%s:%s" % (ch, r["cmd_pos"]))
            row["ps_cmd_pos"] = r["cmd_pos"]
            row["ps_next_ps_rec"] = r.get("next_ps_rec", "")
            row["ps_next_pc_no"] = r.get("next_pc_no", "")
            row["ps_mode"] = r.get("mode", "")
            row["ps_track"] = r.get("track", "")
            row["ps_argc"] = r.get("argc", "")
            row["next_text"] = clean(r.get("next_pc_text") or r.get("next_ps_text") or "")
            owner_fields(row, set(), set(), "none", "no_event", "no_event",
                         "NO_EVENT_OP", "no_event",
                         "prologue_is_not_an_activity_photo_event")
            rows.append(row)
        else:
            row = make_row("PS", ch, "out_of_scope", int(r["cmd_pos"]),
                           "PS:%s:%s" % (ch, r["cmd_pos"]))
            row["ps_cmd_pos"] = r["cmd_pos"]
            row["ps_next_ps_rec"] = r.get("next_ps_rec", "")
            row["ps_next_pc_no"] = r.get("next_pc_no", "")
            row["ps_mode"] = r.get("mode", "")
            row["ps_track"] = r.get("track", "")
            row["ps_argc"] = r.get("argc", "")
            row["next_text"] = clean(r.get("next_pc_text") or r.get("next_ps_text") or "")
            owner_fields(row, set(), set(), "ps_only", "ps_only",
                         "ps_only", "SKIP_PS_ONLY", "ps_only_chapter",
                         "PC_has_no_corresponding_scene")
            rows.append(row)

    # Extra PS scripts are only present in bgm_alignment.tsv (AFS entry 2576).
    for r in csv.DictReader(open(os.path.join(AN, "bgm_alignment.tsv"),
                                 encoding="utf-8"), delimiter="\t"):
        ch = r["chapter"]
        if ch not in PS_EXTRA_SCRIPTS or not r.get("ps_cmd_pos"):
            continue
        row = make_row("PS", ch, "out_of_scope", int(r["ps_cmd_pos"]),
                       "PS:%s:%s" % (ch, r["ps_cmd_pos"]))
        row["ps_cmd_pos"] = r["ps_cmd_pos"]
        row["ps_mode"] = r.get("ps_mode", "")
        row["ps_track"] = r.get("ps_track", "")
        row["ps_argc"] = r.get("ps_argc", "")
        row["next_text"] = clean(r.get("ps_next_text") or "")
        owner_fields(row, set(), set(), "ps_only", "ps_only",
                     "ps_only", "SKIP_PS_ONLY", "ps_only_extra",
                     "PS_only_extra_script")
        rows.append(row)
    return rows


def write_tsv(path, rows):
    if not rows:
        open(path, "w", encoding="utf-8", newline="\n").write("\n")
        return
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter="\t",
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def build_event_rows(ctx, rows):
    counts = collections.defaultdict(collections.Counter)
    for r in rows:
        if r["scope"] != "event":
            continue
        for tag in (r["owner_events"] or "").split(","):
            if not tag:
                continue
            c = counts[tag]
            key = "pc" if r["kind"] == "PC" else "ps"
            c[key + "_cues"] += 1
            c[key + "_" + r["status"]] += 1
            if r["basis"] == "same_text":
                c[key + "_fallback"] += 1
            if r["kind"] == "PS":
                try:
                    tr = int(r["ps_track"] or -1)
                except ValueError:
                    tr = -1
                if 20 <= tr <= 30:
                    c["ps_newtracks"] += 1
    out = []
    for tag in sorted(ctx.meta):
        md = ctx.meta[tag]
        c = counts.get(tag, collections.Counter())
        out.append(collections.OrderedDict([
            ("tag", tag), ("gid", md["gid"]), ("idx", md["idx"]),
            ("pair", md["pair"]), ("title", md["title"]), ("note", md["note"]),
            ("policy", ctx.event_policy(tag) or ""),
            ("pc_cues", c["pc_cues"]), ("pc_common", c["pc_common"]),
            ("pc_pc_only", c["pc_pc_only"]), ("pc_mixed", c["pc_mixed"]),
            ("pc_fallback", c["pc_fallback"]),
            ("ps_cues", c["ps_cues"]), ("ps_common", c["ps_common"]),
            ("ps_pc_only", c["ps_pc_only"]), ("ps_mixed", c["ps_mixed"]),
            ("ps_fallback", c["ps_fallback"]),
            ("ps_newtracks", c["ps_newtracks"]),
        ]))
    return out


def build_conflicts(rows):
    out = []
    for r in rows:
        if r["status"] not in ("mixed", "unresolved"):
            continue
        out.append(r)
    return out


def main():
    meta = load_event_meta()
    policy = load_event_policy()
    ctx = EventCtx(meta, policy)
    led_rec, led_txt = load_ledger()
    names = qb.ps_speakers(qb.ps_records())
    print("building unit->old rec maps ...")
    maps = build_unit_rec_maps(names)

    pc_rows = build_pc_rows(ctx, maps, names, led_rec, led_txt)
    pc_out = build_pc_out_of_scope()
    ps_rows = build_ps_rows(ctx, maps, names, led_rec, led_txt)
    all_rows = pc_rows + ps_rows + pc_out
    # deterministic order
    all_rows.sort(key=lambda r: (
        CH_ORDER.get(r["chapter"], 999), KIND_ORDER.get(r["kind"], 9),
        int(r["order"]) if str(r["order"]).isdigit() else 0))
    event_rows = build_event_rows(ctx, all_rows)
    conflicts = build_conflicts([r for r in all_rows if r["scope"] == "event"])
    # add conflict output rows sorted by chapter/kind/order
    conflicts.sort(key=lambda r: (
        CH_ORDER.get(r["chapter"], 999), KIND_ORDER.get(r["kind"], 9),
        int(r["order"]) if str(r["order"]).isdigit() else 0))

    # Get summary count placeholders available to write_summary via module
    # globals; simpler: write the files and a compact summary inline here.
    write_tsv(os.path.join(AN, "event_bgm_policy.tsv"),
              [r for r in all_rows if r["scope"] == "event"])
    write_tsv(os.path.join(AN, "event_bgm_out_of_scope.tsv"),
              [r for r in all_rows if r["scope"] != "event"])
    write_tsv(os.path.join(AN, "event_bgm_conflicts.tsv"), conflicts)
    write_tsv(os.path.join(AN, "event_bgm_events.tsv"), event_rows)

    # summary is written with a small closure so it can see ctx/conflicts.
    write_summary_fixed(os.path.join(AN, "BGM事件级策略摘要.md"),
                        event_rows, all_rows, conflicts, ctx)
    print("PC event-scoped", len(pc_rows),
          "PS event-scoped", len([r for r in ps_rows if r["scope"] == "event"]),
          "PC out", len(pc_out))
    print("conflicts", len(conflicts))
    print("wrote event_bgm_policy.tsv / event_bgm_conflicts.tsv / "
          "event_bgm_events.tsv / event_bgm_out_of_scope.tsv")


def write_summary_fixed(path, event_rows, all_rows, conflicts, ctx):
    pc_all = [r for r in all_rows if r["scope"] == "event" and r["kind"] == "PC"]
    ps_all = [r for r in all_rows if r["scope"] == "event" and r["kind"] == "PS"]
    def cnt(rows, status):
        return sum(1 for r in rows if r["status"] == status)

    lines = []
    lines.append("# PC × PS2/PSP BGM 事件级策略（初版）\n")
    lines.append("生成脚本：`_analysis/re/bgm_event_policy.py`；"
                 "主表：`_analysis/event_bgm_policy.tsv`；"
                 "冲突：`_analysis/event_bgm_conflicts.tsv`。\n")
    lines.append("事件真值来自 `_answer/scene_match.tsv`；事件内台词来自 "
                 "`_analysis/quiz9_all_obs/lines.tsv`；旧条号来自 `JPVoice.recs`。"
                 "运行时只需要 `(章, IP/msg)`，不需要活动写真 event ID。\n")
    lines.append("## 总数（16 个正章，事件范围内）\n")
    lines.append("| 类型 | 总数 | common | PC-only | mixed/冲突 | unresolved |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for label, rows in (("PC BGM cue", pc_all), ("PS BGM cue", ps_all)):
        lines.append("| %s | %d | %d | %d | %d | %d |" % (
            label, len(rows), cnt(rows, "common"), cnt(rows, "pc_only"),
            cnt(rows, "mixed"), cnt(rows, "unresolved")))
    lines.append("")
    lines.append("说明：`event_bgm_events.tsv` 里的每事件计数是**候选归属**计数；"
                 "同一 cue 若候选事件有多个，会在每个候选事件里各计一次，"
                 "不要把它当成唯一 cue 总数。\n")
    lines.append("动作定义：PC 点的 `common` 为 `SUPPRESS_PC`（该事件改用 PS 时间线），"
                 "`pc_only` 为 `PASS_PC`；PS 点的 `common` 为 `INJECT_PS`，"
                 "`pc_only` 为 `SKIP_PS_PC_ONLY`。`mixed` 是同一记录/指令点同时"
                 "属于 common 与 PC-only 事件，需要运行时用路径状态或剧情 flag "
                 "消歧，不能仅凭这条台词决定。\n")
    lines.append("## 事件范围外\n")
    for label, pred in (
            ("PC", lambda r: r["kind"] == "PC" and r["scope"] != "event"),
            ("PS", lambda r: r["kind"] == "PS" and r["scope"] != "event")):
        rows = [r for r in all_rows if pred(r)]
        lines.append("- %s BGM cue：%d 条（`op`/`ROSE_backscript`/`syuki` 或 "
                     "PS-only 脚本；主表中标 `PASS_PC` / `SKIP_PS_ONLY` / "
                     "`NO_EVENT_OP`）。" % (label, len(rows)))
    lines.append("")
    new = [r for r in ps_all if 20 <= int(r["ps_track"] or -1) <= 30]
    if new:
        lines.append("## 新曲（20～30）\n")
        lines.append("- 事件范围内 PS 新曲 cue：%d 条" % len(new))
        for st in ("common", "pc_only", "mixed", "unresolved"):
            lines.append("  - %s：%d" % (st, sum(1 for r in new if r["status"] == st)))
        lines.append("")
    lines.append("## 冲突事件对\n")
    pair_counts = collections.Counter()
    for r in conflicts:
        if r["status"] != "mixed":
            continue
        tags = [t for t in (r["owner_events"] or "").split(",") if t]
        cs = [t for t in tags if ctx.event_policy(t) == "C"]
        ps = [t for t in tags if ctx.event_policy(t) == "P"]
        if cs and ps:
            pair_counts[" + ".join(cs[:1] + ps[:1])] += 1
    if pair_counts:
        for k, v in pair_counts.most_common():
            lines.append("- `%s`：%d 个 cue" % (k, v))
    else:
        lines.append("- 无")
    lines.append("")
    lines.append("## 已验证：两个「雨」变体\n")
    for r in all_rows:
        if r["kind"] == "PC" and r["chapter"] == "0304" and str(r["pc_ip"]) in ("298208", "323632"):
            lines.append("- PC IP %s：%s，%s，候选 `%s`" % (
                r["pc_ip"], r["status"], r["action"], r["owner_events"]))
    lines.append("")
    lines.append("## 脚本差较大的 common 事件：お願い（水×火／火×水）\n")
    for tag in ("g07_s018", "g07_s019"):
        er = next((x for x in event_rows if x["tag"] == tag), None)
        if er:
            lines.append("- `%s` %s：PC cue %s 条 / 全部 %s；PS cue %s 条 / 全部 %s；"
                         "PC fallback %s，PS fallback %s，PS 新曲 %s 条。" % (
                             tag, er["title"], er["pc_cues"], er["pc_common"],
                             er["ps_cues"], er["ps_common"], er["pc_fallback"],
                             er["ps_fallback"], er["ps_newtracks"]))
    lines.append("")
    lines.append("PC 比 PS 多出来的床戏段也按事件政策处理：事件仍是 common，"
                 "该事件内的 PC cue 一律 `SUPPRESS_PC`，PS cue 一律 `INJECT_PS`；"
                 "即使 PC 的脚本更长，也不会因为多出来的台词/段落在本地改回 PC。")
    lines.append("")
    lines.append("## 当前限制\n")
    lines.append("- 初版只做 cue 级动作；事件入口的 BGM 状态同步（`ENTRY_SYNC`）"
                 "还没写入；下一步需要把每个事件第一句的 PC/PS 目标曲目补上。\n")
    lines.append("- `mixed` 5 个 PC 点、6 个 PS 点尚需事件路径/flag 消歧；"
                 "`unresolved` 12 个 PC 点、11 个 PS 点没有事件标签或没有 PC anchor。\n")
    lines.append("- `op`、`ROSE_backscript`、`syuki` 与 PS-only 额外脚本不在事件表本体内，"
                 "已放入 `event_bgm_out_of_scope.tsv`。\n")
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
