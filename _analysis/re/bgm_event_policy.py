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
  event_bgm_entry.tsv
  event_bgm_conflicts.tsv
  event_bgm_events.tsv
  event_bgm_out_of_scope.tsv
  bgm_runtime_override.tsv / bgm_runtime_inject.tsv / bgm_runtime_entry.tsv
  bgm_runtime_linepolicy.tsv / bgm_runtime_chapters.tsv
  BGM事件级策略摘要.md

The runtime uses the last tables with the following switch in JPVoice.ini:
  bgm=1   enable, bgm=0   disable (default in the DLL source).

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


def load_event_first_rec():
    """event tag -> (chapter, old JPVoice.recs rec) of its first captured line."""
    out = {}
    for fn in sorted(glob.glob(os.path.join(AN, "quiz9_all_obs", "scenes",
                                            "g*_s*.tsv"))):
        try:
            f = open(fn, encoding="utf-8", errors="replace")
        except OSError:
            continue
        head = f.readline().strip()
        gm = re.search(r"gid=(\d+)", head)
        im = re.search(r"idx=(\d+)", head)
        if not gm or not im:
            f.close()
            continue
        tag = "g%02d_s%03d" % (int(gm.group(1)), int(im.group(1)))
        for line in f:
            if "\tREC2\t" not in line:
                continue
            m = re.search(r"chap=(\d+) rec=(\d+)", line)
            if m:
                out[tag] = ("%04d" % int(m.group(1)), int(m.group(2)))
                break
        f.close()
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


def build_entry_rows(ctx, firsts, maps, pc_rows, ps_rows):
    """Event-entry BGM state sync.

    A line is the runtime key: (chapter, old rec).  The inherited state is the
    original version's BGM state *before* the event's own cues at that line.
    For a common event the inherited state comes from the PS timeline; for a
    PC-only event it comes from the PC timeline.  If the entry line already
    carries a PC BGM cue and the event is PC-only, no sync is needed (the cue
    itself sets the state before the line is drawn).
    """
    inv = {}
    for ch, md in maps.items():
        m = {}
        for unit, rec in md["unit_rec"].items():
            if rec not in m or unit < m[rec]:
                m[rec] = unit
        inv[ch] = m

    groups = collections.defaultdict(list)
    for tag, (ch, rec) in firsts.items():
        groups[(ch, rec)].append(tag)

    out = []
    for (ch, rec), tags in groups.items():
        entry_unit = inv.get(ch, {}).get(rec)
        labels = ctx.labels(set(tags))
        status = policy_status(labels)
        md = maps.get(ch, {})
        unit_rec = md.get("unit_rec", {})

        def ps_anchor_rec(row):
            no = str(row.get("ps_next_pc_no") or "")
            if not no.isdigit():
                return None
            return unit_rec.get(int(no) - 1)

        # PC inherited state: last PC cue whose next line's old rec is
        # strictly before the event's first line.  Old rec numbers are the
        # recs table's linear story order and are available even when the
        # first rec itself was not bridged to a current unit.
        pc_before = []
        has_pc_at_entry = False
        for r in pc_rows:
            if r["scope"] != "event" or r["chapter"] != ch:
                continue
            nr = str(r.get("pc_next_rec") or "")
            if not nr.isdigit():
                continue
            if int(nr) < rec:
                pc_before.append(r)
            elif int(nr) == rec:
                has_pc_at_entry = True
        pc_before.sort(key=lambda r: int(r["pc_ip"]))
        pc_track = 0
        if pc_before:
            try:
                tr = int(pc_before[-1].get("pc_track") or 0)
            except ValueError:
                tr = 0
            pc_track = 0 if tr < 0 else tr

        # PS inherited state: last PS cue (in PS script order) whose PC anchor
        # line is strictly before the entry line.  Mode 1 is a fade command and
        # is intentionally not allowed to invent a track here.
        ps_before = []
        has_ps_at_entry = False
        for r in ps_rows:
            if r["scope"] != "event" or r["chapter"] != ch:
                continue
            a = ps_anchor_rec(r)
            if a is None:
                continue
            if a < rec:
                ps_before.append(r)
            elif a == rec:
                has_ps_at_entry = True
        ps_before.sort(key=lambda r: int(r["ps_cmd_pos"]))
        ps_track = 0
        mode1_after = False
        for r in ps_before:
            try:
                mode = int(r.get("ps_mode") or -1)
            except ValueError:
                mode = -1
            if mode == 0:
                try:
                    ps_track = int(r.get("ps_track") or 0)
                except ValueError:
                    ps_track = 0
                mode1_after = False
            elif mode == 2:
                ps_track = 0
                mode1_after = False
            elif mode == 1:
                mode1_after = True

        if status == "common":
            action = "SYNC_PS"
        elif status == "pc_only":
            action = "SKIP_PC_ENTRY" if has_pc_at_entry else "SYNC_PC"
        elif status == "mixed":
            action = "CONFLICT"
        else:
            action = "UNRESOLVED"
        desired = ps_track if action == "SYNC_PS" else (
            pc_track if action == "SYNC_PC" else None)
        note = []
        if has_pc_at_entry:
            note.append("pc_cue_at_entry")
        if has_ps_at_entry:
            note.append("ps_cue_at_entry")
        if mode1_after:
            note.append("ps_mode1_before_entry_ignored")
        if entry_unit is None:
            note.append("first_rec_not_in_unit_map")
        out.append(collections.OrderedDict([
            ("chapter", ch), ("entry_rec", rec),
            ("entry_unit", "" if entry_unit is None else entry_unit),
            ("entry_pc_no", "" if entry_unit is None else entry_unit + 1),
            ("event_tags", ",".join(sorted(tags))),
            ("owner_policies", ",".join(sorted(labels))),
            ("status", status), ("action", action),
            ("desired_track", "" if desired is None else desired),
            ("pc_entry_track", pc_track), ("ps_entry_track", ps_track),
            ("has_pc_cue_at_entry", 1 if has_pc_at_entry else 0),
            ("has_ps_cue_at_entry", 1 if has_ps_at_entry else 0),
            ("confidence", "first_rec"),
            ("basis", "exact_rec"),
            ("note", ",".join(note)),
        ]))
    out.sort(key=lambda r: (CH_ORDER.get(r["chapter"], 999),
                            int(r["entry_rec"])))
    return out


def build_line_rows(ctx, led_rec):
    """Per-line event policy used by the DLL to resolve queued PC BGM
    commands at the *next* displayed line.  A line can be in several events
    (branch variants); if their policies disagree, the line is `mixed`."""
    rows = []
    for (ch, rec), tags in led_rec.items():
        if ch not in {"%d" % int(c) for c in CHAPTERS}:
            continue
        try:
            r = int(rec)
        except ValueError:
            continue
        labels = ctx.labels(tags)
        rows.append(collections.OrderedDict([
            ("chapter", int(ch)), ("rec", r),
            ("policy", policy_status(labels)),
            ("tags", ",".join(sorted(tags))),
        ]))
    rows.sort(key=lambda x: (CH_ORDER.get("%04d" % x["chapter"], 999),
                             x["rec"]))
    return rows


def write_runtime_tables(maps, pc_rows, ps_rows, entry_rows, line_rows):
    """Write compact tables consumed by the DLL."""
    # 1) PC script BGM command override: chapter + pc_ip.
    rows = []
    for r in pc_rows:
        if r["scope"] != "event":
            continue
        rows.append(collections.OrderedDict([
            ("chapter", r["chapter"]), ("pc_ip", r["pc_ip"]),
            ("action", r["action"]), ("policy", r["policy"]),
            ("status", r["status"]), ("confidence", r["confidence"]),
            ("note", r["note"]),
        ]))
    rows.sort(key=lambda r: (CH_ORDER.get(r["chapter"], 999), int(r["pc_ip"])))
    write_tsv(os.path.join(AN, "bgm_runtime_override.tsv"), rows)

    # 2) PS cue injection: chapter + the PC line's old rec.  Only rows with a
    #    real PC anchor can be injected.
    rows = []
    for r in ps_rows:
        if r["scope"] != "event":
            continue
        no = str(r.get("ps_next_pc_no") or "")
        if not no.isdigit():
            continue
        ch = r["chapter"]
        unit = int(no) - 1
        rec = maps.get(ch, {}).get("unit_rec", {}).get(unit)
        if rec is None:
            continue
        rows.append(collections.OrderedDict([
            ("chapter", ch), ("rec", rec), ("ps_cmd_pos", r["ps_cmd_pos"]),
            ("mode", r["ps_mode"]), ("track", r["ps_track"]),
            ("action", r["action"]), ("status", r["status"]),
            ("policy", r["policy"]), ("confidence", r["confidence"]),
            ("note", r["note"]),
        ]))
    rows.sort(key=lambda r: (CH_ORDER.get(r["chapter"], 999), int(r["rec"]),
                             int(r["ps_cmd_pos"])))
    write_tsv(os.path.join(AN, "bgm_runtime_inject.tsv"), rows)

    # 3) event entry sync: chapter + first line rec.
    rows = []
    for r in entry_rows:
        rows.append(collections.OrderedDict([
            ("chapter", r["chapter"]), ("rec", r["entry_rec"]),
            ("action", r["action"]), ("desired_track", r["desired_track"]),
            ("has_pc_cue_at_entry", r["has_pc_cue_at_entry"]),
            ("has_ps_cue_at_entry", r["has_ps_cue_at_entry"]),
            ("event_tags", r["event_tags"]), ("policy", r["status"]),
            ("confidence", r["confidence"]), ("note", r["note"]),
        ]))
    write_tsv(os.path.join(AN, "bgm_runtime_entry.tsv"), rows)

    # 4) script end -> chapter, so the DLL can identify a chapter during an
    #    activity-photo replay (where no spt is opened).
    rows = []
    for ch in CHAPTERS:
        p = os.path.join(ROOT, "spt", ch + ".spt")
        if os.path.exists(p):
            rows.append(collections.OrderedDict([
                ("end", os.path.getsize(p) // 4), ("chapter", ch),
            ]))
    write_tsv(os.path.join(AN, "bgm_runtime_chapters.tsv"), rows)

    # 5) per-line event policy: chapter + old rec -> common / pc_only / mixed.
    #    The DLL uses this to decide queued PC BGM commands at the next line.
    lines = []
    for r in line_rows:
        lines.append(collections.OrderedDict([
            ("chapter", r["chapter"]), ("rec", r["rec"]),
            ("policy", r["policy"]), ("tags", r["tags"]),
        ]))
    write_tsv(os.path.join(AN, "bgm_runtime_linepolicy.tsv"), lines)
    return len(rows)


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

    firsts = load_event_first_rec()
    entry_rows = build_entry_rows(ctx, firsts, maps, pc_rows, ps_rows)
    line_rows = build_line_rows(ctx, led_rec)
    write_runtime_tables(maps, pc_rows, ps_rows, entry_rows, line_rows)

    # Get summary count placeholders available to write_summary via module
    # globals; simpler: write the files and a compact summary inline here.
    write_tsv(os.path.join(AN, "event_bgm_policy.tsv"),
              [r for r in all_rows if r["scope"] == "event"])
    write_tsv(os.path.join(AN, "event_bgm_out_of_scope.tsv"),
              [r for r in all_rows if r["scope"] != "event"])
    write_tsv(os.path.join(AN, "event_bgm_conflicts.tsv"), conflicts)
    write_tsv(os.path.join(AN, "event_bgm_events.tsv"), event_rows)
    write_tsv(os.path.join(AN, "event_bgm_entry.tsv"), entry_rows)

    # summary is written with a small closure so it can see ctx/conflicts.
    write_summary_fixed(os.path.join(AN, "BGM事件级策略摘要.md"),
                        event_rows, all_rows, conflicts, ctx, entry_rows,
                        line_rows)
    print("PC event-scoped", len(pc_rows),
          "PS event-scoped", len([r for r in ps_rows if r["scope"] == "event"]),
          "PC out", len(pc_out))
    print("conflicts", len(conflicts), "entry groups", len(entry_rows),
          "first recs", len(firsts))
    print("wrote event_bgm_policy.tsv / event_bgm_conflicts.tsv / "
          "event_bgm_events.tsv / event_bgm_out_of_scope.tsv / "
          "event_bgm_entry.tsv + runtime tables")


def write_summary_fixed(path, event_rows, all_rows, conflicts, ctx, entry_rows,
                        line_rows):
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
    lines.append("## ENTRY_SYNC（事件入口状态同步）\n")
    if entry_rows:
        ec = collections.Counter(r["action"] for r in entry_rows)
        lines.append("- 入口组（按 `(章, 事件第一句的旧条号)` 去重）：%d 组" % len(entry_rows))
        for a in ("SYNC_PS", "SYNC_PC", "SKIP_PC_ENTRY", "CONFLICT", "UNRESOLVED"):
            lines.append("  - %s：%d" % (a, ec.get(a, 0)))
        lines.append("- 入口表的 `desired_track` = 该事件入口前、所选版本原始 BGM 状态；"
                     "common 取 PS，PC-only 取 PC。PC-only 事件若入口行本身有 PC BGM cue，"
                     "标 `SKIP_PC_ENTRY`，让原 PC 命令自己设置，避免覆盖。")
        lines.append("- 入口查询键 = `(章, 事件第一句的旧条号)`，与 cue 表使用同一套旧条号；"
                     "运行时只需 `(章, rec)`，不需要 event ID。")
    else:
        lines.append("- 无入口行。")
    lines.append("")
    lines.append("## 运行期实现（JPVoice.dll，2026-12-24）\n")
    lines.append("- `JPVoice.ini` 的 `bgm=1` 打开事件级 BGM 接管；`bgm=0` 关闭，"
                 "回到原 PC 行为。`bgmdebug=1` 只控制 BGM 日志，仍需 `verbose=1`。\n")
    lines.append("- 钩 `RVA 0x30EE0`（PC 脚本 BGM 高级处理器）并安装脚本 VM 入口钩。"
                 "PC BGM 命令不立即播放，而是进入队列；在**下一句显示台词**的 compose "
                 "时按 `bgm_runtime_linepolicy.tsv` 的逐行事件归属决定：common 丢弃，"
                 "PC-only/无事件放行。这样连静态 SPT 线性抽取未覆盖的分支 BGM 命令也能"
                 "按事件处理。" + "逐行策略表共 %d 行。" % len(line_rows) + "\n")
    lines.append("- PS BGM cue 仍按 `(章, 旧条号)` 在对应台词点注入；"
                 "`event_bgm_entry.tsv` 的 ENTRY_SYNC 在事件第一句同步 PS/PC 目标状态。"
                 "已实测事件入口 `rec=84` 将 BGM 从 track 9 切到 PS 的 track 25，"
                 "并实测 0304 的 `お願い`/0105 主线的 PS cue 注入与 PC BGM 丢弃。\n")
    lines.append("- 运行期表：`bgm_runtime_override.tsv`、`bgm_runtime_inject.tsv`、"
                 "`bgm_runtime_entry.tsv`、`bgm_runtime_linepolicy.tsv`、"
                 "`bgm_runtime_chapters.tsv`。\n")
    lines.append("- 注意：本摘要里的 1001 条 PC cue 是静态 SPT 线性抽取的集合；"
                 "运行期的队列 + 逐行策略还覆盖未抽到的分支 BGM 命令，因此实际"
                 "被抑制/放行的 PC BGM 点数会多于 1001。\n")
    lines.append("## 当前限制\n")
    lines.append("- `mixed` 5 个 PC 点、6 个 PS 点尚需事件路径/flag 消歧；"
                 "`unresolved` 12 个 PC 点、11 个 PS 点没有事件标签或没有 PC anchor。"
                 "运行期这些点默认按 PC（`bgmconflict=0`）；`bgmconflict=1` 可让 "
                 "LINE 层的 mixed 点也丢弃 PC 命令，但不会补 PS，且可能误伤 PC-only "
                 "分支，未启用。\n")
    lines.append("- `op`、`ROSE_backscript`、`syuki` 与 PS-only 额外脚本不在事件表本体内，"
                 "已放入 `event_bgm_out_of_scope.tsv`。\n")
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
