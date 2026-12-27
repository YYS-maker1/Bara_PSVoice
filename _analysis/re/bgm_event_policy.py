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


def ps_bgm_play_track(mode, track):
    """PS2/PSP BGM command argument 2 is the CGame BGM *field index* (0-based).

    The PC BGM handler and the audio track numbering are 1-based.  For a play
    command (mode=0) the actual track is therefore arg2+1.  Stops (mode=2) use
    track 0 and keep it as-is.
    """
    try:
        m = int(mode)
        t = int(track)
    except (TypeError, ValueError):
        return str(track)
    if m == 0:
        return str(t + 1)
    return str(t)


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


def load_event_sequences():
    """event tag -> (chapter '0304', [old recs in event playback order])."""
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
        chap = None
        recs = []
        for line in f:
            if "\tREC2\t" not in line:
                continue
            m = re.search(r"chap=(\d+) rec=(\d+)", line)
            if not m:
                continue
            chap = "%04d" % int(m.group(1))
            rec = int(m.group(2))
            if not recs or recs[-1] != rec:
                recs.append(rec)
        f.close()
        if chap and recs:
            out[tag] = (chap, recs)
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


ENTRY_RUNTIME_OVERRIDE = os.path.join(AN, "event_bgm_entry_runtime.tsv")
PSP_ENTRY_OVERRIDE = os.path.join(AN, "psp_bgm_entry_sync.tsv")
PSP_INJECT_OVERRIDE = os.path.join(AN, "psp_bgm_inject_sync.tsv")
PSP_PROLOGUE_SYNC = os.path.join(AN, "psp_bgm_prologue_sync.tsv")
PSP_PROLOGUE_PC_SUPPRESS = os.path.join(AN, "psp_bgm_prologue_pc_suppress.tsv")
PSP_PC_REMAP = os.path.join(AN, "psp_bgm_pc_remap.tsv")
PSP_ENTRY_CUE_REMAP = os.path.join(AN, "psp_bgm_entry_cue_remap.tsv")
LINE_POLICY_OVERRIDE = os.path.join(AN, "bgm_linepolicy_overrides.tsv")


def apply_entry_runtime_overrides(rows):
    """Overlay PS-side BGM states observed at runtime on event entry rows.

    The PS BGM command scan only sees commands inside the event script.  An
    activity-photo event inherits the gallery's current BGM until its own first
    BGM command; a script command that is never reached must not be mistaken for
    that inherited state.  A few such states have been measured on the real
    PSP runtime and are recorded in event_bgm_entry_runtime.tsv.  They win over
    the script-derived value.
    """
    if not os.path.exists(ENTRY_RUNTIME_OVERRIDE):
        return rows
    ov = {}
    with open(ENTRY_RUNTIME_OVERRIDE, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            try:
                ch = str(int(r["chapter"]))
                rec = int(r["entry_rec"])
                track = int(r["desired_track"])
            except (KeyError, TypeError, ValueError):
                continue
            ov[(ch, rec)] = (track, (r.get("note") or "").strip())
    for row in rows:
        hit = ov.get((str(int(row["chapter"])), int(row["entry_rec"])))
        if hit is None:
            continue
        track, why = hit
        row["desired_track"] = track
        row["ps_entry_track"] = track
        row["confidence"] = "runtime_observed"
        notes = [n for n in str(row.get("note") or "").split(",") if n]
        notes.append("psp_runtime_entry")
        if why:
            notes.append("psp_runtime_entry_note")
        row["note"] = ",".join(dict.fromkeys(notes))
    return rows


def apply_psp_entry_overrides(rows):
    """Overlay entry BGM tracks measured from the real PSP soundtrack.

    The script-derived entry state can disagree with what the PSP actually
    plays at an activity-photo scene start (shared event rows, branch choices,
    and gallery BGM carried across scenes).  psp_bgm_entry_sync.tsv is derived
    from the completed PC/PSP audio comparison and is the authority for the
    matched scenes.  A row whose scenes have different PSP entries drops the
    entry sync and leaves the original PC cues in place.
    """
    if not os.path.exists(PSP_ENTRY_OVERRIDE):
        return rows
    ov = {}
    with open(PSP_ENTRY_OVERRIDE, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            try:
                ch = str(int(r["chapter"]))
                rec = int(r["entry_rec"])
            except (KeyError, TypeError, ValueError):
                continue
            action = (r.get("action") or "").strip()
            desired = (r.get("desired_track") or "").strip()
            ov[(ch, rec)] = (action, desired, (r.get("note") or "").strip())
    for row in rows:
        hit = ov.get((str(int(row["chapter"])), int(row["entry_rec"])))
        if hit is None:
            continue
        action, desired, why = hit
        if action:
            row["action"] = action
        if desired:
            row["desired_track"] = desired
            row["ps_entry_track"] = desired
        elif action == "SKIP_PC_ENTRY":
            row["desired_track"] = ""
            row["ps_entry_track"] = ""
        row["confidence"] = "psp_audio_measured"
        notes = [n for n in str(row.get("note") or "").split(",") if n]
        notes.append("psp_audio_entry")
        if why:
            notes.extend([n for n in why.split(";") if n])
        row["note"] = ",".join(dict.fromkeys(notes))
    return rows


def apply_psp_inject_overrides(rows):
    """Overlay a PS cue injection when the PSP audio proves its track differs."""
    if not os.path.exists(PSP_INJECT_OVERRIDE):
        return rows
    ov = {}
    with open(PSP_INJECT_OVERRIDE, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            try:
                key = (str(int(r["chapter"])), int(r["rec"]),
                       int(r["ps_cmd_pos"]))
                track = int(r["track"])
            except (KeyError, TypeError, ValueError):
                continue
            ov[key] = (track, (r.get("mode") or "").strip(),
                       (r.get("note") or "").strip())
    for row in rows:
        try:
            key = (str(int(row["chapter"])), int(row["rec"]),
                   int(row["ps_cmd_pos"]))
        except (KeyError, TypeError, ValueError):
            continue
        hit = ov.get(key)
        if hit is None:
            continue
        track, mode, why = hit
        row["track"] = str(track)
        if mode:
            row["mode"] = mode
        notes = [n for n in str(row.get("note") or "").split(";") if n]
        notes.append("psp_audio_entry")
        if why:
            notes.append(why)
        row["note"] = ";".join(dict.fromkeys(notes))
    return rows


def apply_psp_prologue_sync(rows):
    """Merge real-PSP prologue cues that the PS2 op script anchoring misses.

    The prologue inject table is aligned from the PS2 op script.  A few cues sit
    before a PS2 display line that the PC prologue does not contain (the
    mother's-letter header), so they were dropped.  The real PSP soundtrack
    proves the opening theme (track 1) plays over the letter and track 9 starts
    at the first 「うわっ！」.  Those cues are recorded from the PSP audio in
    psp_bgm_prologue_sync.tsv and merged here.  Existing rows are overwritten
    only when the same (rec, mode) is explicitly present in the sync table.
    """
    if not os.path.exists(PSP_PROLOGUE_SYNC):
        return rows
    by_key = {(str(int(r["chapter"])), int(r["rec"]), str(r["mode"])): r
              for r in rows}
    for psp in csv.DictReader(
            open(PSP_PROLOGUE_SYNC, encoding="utf-8-sig", newline=""),
            delimiter="\t"):
        try:
            ch = str(int(psp["chapter"]))
            rec = int(psp["rec"])
            mode = str(int(psp["mode"]))
            track = int(psp["track"])
        except (KeyError, TypeError, ValueError):
            continue
        if ch != "1000":
            continue
        key = (ch, rec, mode)
        row = by_key.get(key)
        if row is None:
            row = collections.OrderedDict([
                ("chapter", ch), ("rec", rec), ("ps_cmd_pos", "0"),
                ("mode", mode), ("track", str(track)),
                ("action", "INJECT_PS"), ("status", "prologue"),
                ("policy", "common"), ("confidence", "psp_audio_measured"),
                ("note", "psp_prologue_sync"),
            ])
            rows.append(row)
            by_key[key] = row
        else:
            row["track"] = str(track)
            notes = [n for n in str(row.get("note") or "").split(";") if n]
            notes.append("psp_prologue_sync")
            row["note"] = ";".join(dict.fromkeys(notes))
        why = (psp.get("note") or "").strip()
        if why:
            row["note"] = (str(row.get("note") or "") + ";" + why).strip(";")
    rows.sort(key=lambda r: (int(r["chapter"]), int(r["rec"]),
                             int(r["ps_cmd_pos"])))
    return rows


def write_pc_remap_table():
    """Write the PC command remap table consumed by the DLL.

    Two sources are merged:
      * psp_bgm_pc_remap.tsv          - explicit/shared-branch remaps
      * psp_bgm_entry_cue_remap.tsv   - PC entry cues that should start the
        measured PSP entry track (derived from runtime logs + entry table)
    """
    rows = []
    seen = {}
    for path in (PSP_PC_REMAP, PSP_ENTRY_CUE_REMAP):
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8-sig", newline="") as f:
            src = list(csv.DictReader(f, delimiter="\t"))
        for r in src:
            try:
                key = (str(int(r["chapter"])), str(int(r["pc_ip"])))
                row = collections.OrderedDict([
                    ("chapter", key[0]),
                    ("pc_ip", key[1]),
                    ("to_track", str(int(r["to_track"]))),
                    ("from_track", (r.get("from_track") or "").strip()),
                    ("note", (r.get("note") or "").strip()),
                ])
            except (KeyError, TypeError, ValueError):
                continue
            old = seen.get(key)
            if old is not None:
                if old["to_track"] != row["to_track"]:
                    print("  remap conflict", key, old["to_track"], row["to_track"])
                continue
            seen[key] = row
            rows.append(row)
    rows.sort(key=lambda r: (int(r["chapter"]), int(r["pc_ip"])))
    write_tsv(os.path.join(AN, "bgm_runtime_pc_remap.tsv"), rows)
    return len(rows)


# ---------------------------------------------------------------------------
# Event-local PS cue anchoring.  The older PS anchor used the next *voiced* line
# (scene_*.tsv only maps voice IDs), so a BGM command before a block of silent
# narration could collapse onto a much later voiced line, together with several
# other cues.  For the two rain events in 0304 this put track 23 / track 8 / stop
# all on rec 611 even though the PS script puts them on three different lines.
#
# Here each PC activity-photo ledger is aligned to the complete PS displayed-line
# sequence (including narration) and every PS cue is attached to the PC line
# corresponding to its next displayed PS line.  A cue in a branch that the
# event does not execute is therefore dropped for that event.

_ALIGN_NL = chr(92)
_PS_RES = re.compile(r"^(bg|ta|sc|ev|se|m2/|jy|ju|ka)")


def event_align_norm(s):
    """Normalize a line for PC/PS event alignment; strip the speaker prefix."""
    s = (s or "").replace(_ALIGN_NL + "r", "").replace(_ALIGN_NL + "n", "")
    s = s.replace("\r", "").replace("\n", "")
    for q in "「『":
        k = s.find(q)
        if 0 <= k <= 12:
            s = s[k:]
    return nrm(s)


def load_ps_display_lines():
    """chapter -> [(vmc rec index, pos, line no, normalized text), ...]."""
    out = collections.defaultdict(list)
    path = os.path.join(AN, "vmc_pairs.tsv")
    if not os.path.exists(path):
        return out
    for r in csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"):
        ch = r.get("file") or ""
        raw = r.get("text") or ""
        try:
            no = int(r.get("no")) if r.get("no") not in ("", "None") else 0
        except (TypeError, ValueError):
            no = 0
        t = raw.replace(_ALIGN_NL + "r", "").replace(_ALIGN_NL + "n", "").strip()
        if not t or no == 0 or _PS_RES.match(t):
            continue
        n = event_align_norm(raw)
        if not n:
            continue
        try:
            rec = int(r["rec"])
            pos = int(r["pos"])
        except (KeyError, TypeError, ValueError):
            continue
        out[ch].append((rec, pos, no, n))
    for ch in out:
        out[ch].sort()
    return out


def build_event_aligned_injections(ctx, recs):
    """Build the runtime PS-cue table from PC-event -> PS-line alignment.

    Rows are keyed by (chapter, rec) at runtime.  Identical effects that several
    events happen to attach to the same line are merged; stop-then-play cues at
    the same line stay in PS command order so the final state is the PS one.
    """
    ps_lines = load_ps_display_lines()
    cues = collections.defaultdict(list)
    path = os.path.join(AN, "ps2_bgm_events.tsv")
    for r in csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"):
        cues[r.get("chapter") or ""].append(r)
    seqs = load_event_sequences()

    # key = (chapter, pc_rec, mode, track) -> [(tag, cmd_pos, is_entry), ...]
    # A PS cue whose next displayed line is the event's very first line is the
    # *previous* scene's BGM setup (the event replay starts at that line), so
    # it must not override ENTRY_SYNC.  Only drop such a cue when it is an
    # entry cue for every event that uses it; a mixed shared line is kept and
    # noted.
    usage = collections.defaultdict(list)
    for tag in sorted(ctx.meta):
        if ctx.event_policy(tag) != "C":
            continue
        chap, rec_list = seqs.get(tag, (None, []))
        if not chap:
            continue
        first_rec = rec_list[0] if rec_list else None
        ch3 = str(int(chap))
        A = []
        for r in rec_list:
            vs = recs.get(ch3, {}).get(r)
            if not vs:
                continue
            t = event_align_norm(vs[0])
            if t:
                A.append((r, t))
        B = [(x[0], x[3]) for x in ps_lines.get(chap, [])]
        if not A or not B:
            continue
        sm = difflib.SequenceMatcher(None, [x[1] for x in A],
                                     [x[1] for x in B], autojunk=False)
        ps2pc = {}
        for a, b, size in sm.get_matching_blocks():
            for k in range(size):
                ps2pc[B[b + k][0]] = A[a + k][0]
        if not ps2pc:
            continue
        plist = ps_lines.get(chap, [])
        for c in cues.get(chap, []):
            try:
                pos = int(c["cmd_pos"])
            except (KeyError, TypeError, ValueError):
                continue
            nd = next(((x[0], x[1]) for x in plist if x[1] > pos), None)
            if not nd:
                continue
            pcrec = ps2pc.get(nd[0])
            if pcrec is None:
                continue
            mode = str(c.get("mode", ""))
            track = str(c.get("track", ""))
            usage[(chap, pcrec, mode, track)].append(
                (tag, c["cmd_pos"], pcrec == first_rec))

    merged = {}
    for key, uses in usage.items():
        if all(u[2] for u in uses):
            continue
        chap, pcrec, mode, track = key
        cmds = [str(u[1]) for u in uses if str(u[1]).isdigit()]
        merged[key] = collections.OrderedDict([
            ("chapter", chap), ("rec", pcrec),
            ("ps_cmd_pos", min(cmds, key=int) if cmds else ""),
            ("mode", mode), ("track", ps_bgm_play_track(mode, track)),
            ("action", "INJECT_PS"),
            ("status", "common"), ("policy", "common"),
            ("confidence", "event_align"),
            ("note", "events=" + ",".join(sorted({u[0] for u in uses}))),
        ])

    # A stop immediately followed by a play at the same line must remain in PS
    # command order.  Different (mode, track) rows are both kept.
    out = list(merged.values())
    out.sort(key=lambda r: (CH_ORDER.get(r["chapter"], 999),
                            int(r["rec"]), int(r["ps_cmd_pos"])))
    return out


def _ps2_op_display_lines():
    """PS2 op.vmc displayed lines, including narration, in script order."""
    import vmc_pairs as V
    recs, exact, info = V.extract("op")
    out = []
    for idx, r in enumerate(recs):
        raw = r.get("txt") or ""
        t = raw.replace("\r", "").replace("\n", "").strip()
        try:
            no = r.get("no")
            if no in (None, 0):
                continue
        except TypeError:
            continue
        if not t or _PS_RES.match(t):
            continue
        n = event_align_norm(raw)
        if not n:
            continue
        out.append((idx, int(r["pos"]), int(no), n))
    return out


def build_prologue_injections(recs):
    """Align the PC prologue (chapter 1000) to the PS2 op script.

    The prologue is outside the activity-photo event table, but the user wants
    it to follow the PS2 BGM timeline too.  The PS2 op script has a few scenes
    which the PC build does not show; their cues are dropped for the PC path.
    """
    ps_lines = _ps2_op_display_lines()
    if not ps_lines:
        return []
    pc_items = sorted(recs.get("1000", {}).items())
    A = []
    for r, vs in pc_items:
        if vs:
            t = event_align_norm(vs[0])
            if t:
                A.append((r, t))
    B = [(x[0], x[3]) for x in ps_lines]
    if not A or not B:
        return []
    sm = difflib.SequenceMatcher(None, [x[1] for x in A],
                                 [x[1] for x in B], autojunk=False)
    ps2pc = {}
    for a, b, size in sm.get_matching_blocks():
        for k in range(size):
            ps2pc[B[b + k][0]] = A[a + k][0]
    if not ps2pc:
        return []
    cues = []
    path = os.path.join(AN, "ps2_bgm_events.tsv")
    for r in csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"):
        if (r.get("chapter") or "") == "op":
            cues.append(r)
    merged = {}
    for c in cues:
        try:
            pos = int(c["cmd_pos"])
        except (KeyError, TypeError, ValueError):
            continue
        nd = next(((x[0], x[1]) for x in ps_lines if x[1] > pos), None)
        if not nd:
            continue
        pcrec = ps2pc.get(nd[0])
        if pcrec is None:
            continue
        mode = str(c.get("mode", ""))
        track = str(c.get("track", ""))
        key = (pcrec, mode, track)
        row = merged.get(key)
        if row is None:
            row = collections.OrderedDict([
                ("chapter", "1000"), ("rec", pcrec),
                ("ps_cmd_pos", c["cmd_pos"]), ("mode", mode),
                ("track", ps_bgm_play_track(mode, track)), ("action", "INJECT_PS"),
                ("status", "prologue"), ("policy", "common"),
                ("confidence", "prologue_align"), ("note", "op"),
            ])
            merged[key] = row
    out = list(merged.values())
    out.sort(key=lambda r: (int(r["rec"]), int(r["ps_cmd_pos"])))
    return out


def build_prologue_line_policy(recs):
    """Prologue story lines are PS-driven; the trailing menu/UI records are not."""
    out = []
    for r in sorted(recs.get("1000", {})):
        vs = recs.get("1000", {}).get(r) or []
        if any(v.startswith("オープニングを見ますか") for v in vs):
            break
        out.append(collections.OrderedDict([
            ("chapter", "1000"), ("rec", r), ("policy", "common"),
            ("tags", "op"),
        ]))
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


def apply_mixed_line_entry_guard(entry_rows, line_rows):
    """Do not force an entry sync at a line shared by common and PC-only events.

    The entry table is keyed by (chapter, rec).  A PC-only event can start on
    the same rec that a common event also displays (for example 0103/1979,
    g01_s030 vs g01_s032).  Without branch state the entry sync would clobber
    the common branch's current BGM.  The line policy already knows the line
    is `mixed`, so degrade such entry syncs to CONFLICT (no-op) and preserve
    the current BGM until the per-line policy/PC queue decides.
    """
    lp = {(str(int(r["chapter"])), str(r["rec"])): r for r in line_rows}
    n = 0
    for e in entry_rows:
        try:
            key = (str(int(e["chapter"])), str(e["entry_rec"]))
        except (KeyError, TypeError, ValueError):
            continue
        lr = lp.get(key)
        if not lr or lr.get("policy") != "mixed":
            continue
        if e.get("action") not in ("SYNC_PS", "SYNC_PC"):
            continue
        e["action"] = "CONFLICT"
        e["desired_track"] = ""
        note = e.get("note") or ""
        if "linepolicy_mixed" not in note:
            e["note"] = (note + "," if note else "") + "linepolicy_mixed"
        n += 1
    if n:
        print("mixed-line entry conflicts:", n)
    return entry_rows


def apply_linepolicy_overrides(line_rows):
    """Overlay manual per-line PC/PS decisions proved by live runtime logs.

    The event policy can label a shared line `common` even when one particular
    PC BGM command there must still run (for example the stop at 0102/2934,
    where the PS entry state belongs only to the g06 branch).  A small local
    table lets such a line be marked explicitly without weakening the general
    common/PC-only policy.
    """
    if not os.path.exists(LINE_POLICY_OVERRIDE):
        return line_rows
    ov = {}
    with open(LINE_POLICY_OVERRIDE, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            try:
                key = (str(int(r["chapter"])), str(r["rec"]))
            except (KeyError, TypeError, ValueError):
                continue
            pol = (r.get("policy") or "").strip()
            if pol:
                ov[key] = pol
    for row in line_rows:
        key = (str(int(row["chapter"])), str(row["rec"]))
        if key in ov:
            row["policy"] = ov[key]
    if ov:
        print("manual line-policy overrides:", len(ov))
    return line_rows


def apply_shared_entry_guard(entry_rows, line_rows):
    """Make branch-shared event entries apply only at a fresh scene start.

    The entry table is keyed by (chapter, rec).  A line may be the first line
    of one event while also appearing in the middle of other events.  Example:
    0102/2934 starts g06_s040 (心中END), but the same line is mid-scene in all
    five final-duel branches.  An unconditional entry sync sets track 1 for
    those other branches, where the music should stay unchanged.  Mark such
    entries ``*_FRESH``; the DLL then applies them only when this is the first
    displayed line after a scene/script open (LastRecOf(chap) < 0).  Entries
    whose line belongs only to the entering event keep the old behaviour.
    """
    lp = {(str(int(r["chapter"])), str(r["rec"])): r for r in line_rows}
    n = 0
    for e in entry_rows:
        try:
            key = (str(int(e["chapter"])), str(e["entry_rec"]))
        except (KeyError, TypeError, ValueError):
            continue
        lr = lp.get(key)
        if not lr:
            continue
        owners = set(t for t in str(lr.get("tags") or "").split(",") if t)
        entrants = set(t for t in str(e.get("event_tags") or "").split(",") if t)
        if not entrants or not (entrants < owners):
            continue
        act = e.get("action")
        if act == "SYNC_PS":
            e["action"] = "SYNC_PS_FRESH"
        elif act == "SYNC_PC":
            e["action"] = "SYNC_PC_FRESH"
        else:
            continue
        note = e.get("note") or ""
        if "linepolicy_shared_fresh" not in note:
            e["note"] = (note + "," if note else "") + "linepolicy_shared_fresh"
        n += 1
    if n:
        print("shared-line fresh-only entries:", n)
    return entry_rows


def write_runtime_tables(maps, pc_rows, ps_rows, entry_rows, line_rows,
                         event_inj_rows=None, extra_inj_rows=None,
                         extra_line_rows=None):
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
    # The early prologue is now driven entirely by the PSP-audio inject rows;
    # suppress the matching original PC cues so they cannot stale-pass before
    # the explicit rec4/rec11/rec13 cues (which would restart the same track).
    if os.path.exists(PSP_PROLOGUE_PC_SUPPRESS):
        for r in csv.DictReader(
                open(PSP_PROLOGUE_PC_SUPPRESS, encoding="utf-8-sig", newline=""),
                delimiter="\t"):
            try:
                ch = str(int(r["chapter"]))
                ip = str(int(r["pc_ip"]))
            except (KeyError, TypeError, ValueError):
                continue
            rows.append(collections.OrderedDict([
                ("chapter", ch), ("pc_ip", ip),
                ("action", (r.get("action") or "SUPPRESS_PC").strip()),
                ("policy", "common"), ("status", "prologue"),
                ("confidence", "psp_audio_measured"),
                ("note", (r.get("note") or "").strip()),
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
    if event_inj_rows is not None:
        rows = event_inj_rows
    if extra_inj_rows:
        rows = list(rows) + list(extra_inj_rows)
    rows.sort(key=lambda r: (int(r["chapter"]), int(r["rec"]),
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
    if extra_line_rows:
        lines.extend(extra_line_rows)
    lines.sort(key=lambda r: (int(r["chapter"]), int(r["rec"])))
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
    recs = load_recs()
    event_inj_rows = build_event_aligned_injections(ctx, recs)
    event_inj_rows = apply_psp_inject_overrides(event_inj_rows)
    prologue_inj_rows = build_prologue_injections(recs)
    prologue_inj_rows = apply_psp_prologue_sync(prologue_inj_rows)
    prologue_line_rows = build_prologue_line_policy(recs)
    print("event-aligned PS injection rows:", len(event_inj_rows),
          "+ prologue", len(prologue_inj_rows))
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
    entry_rows = apply_entry_runtime_overrides(entry_rows)
    entry_rows = apply_psp_entry_overrides(entry_rows)
    line_rows = build_line_rows(ctx, led_rec)
    line_rows = apply_linepolicy_overrides(line_rows)
    entry_rows = apply_mixed_line_entry_guard(entry_rows, line_rows)
    entry_rows = apply_shared_entry_guard(entry_rows, line_rows)
    write_runtime_tables(maps, pc_rows, ps_rows, entry_rows, line_rows,
                         event_inj_rows, prologue_inj_rows,
                         prologue_line_rows)
    print("PC command remap rows:", write_pc_remap_table())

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
                        line_rows,
                        len(event_inj_rows) + len(prologue_inj_rows),
                        len(prologue_line_rows))
    print("PC event-scoped", len(pc_rows),
          "PS event-scoped", len([r for r in ps_rows if r["scope"] == "event"]),
          "PC out", len(pc_out))
    print("conflicts", len(conflicts), "entry groups", len(entry_rows),
          "first recs", len(firsts))
    print("wrote event_bgm_policy.tsv / event_bgm_conflicts.tsv / "
          "event_bgm_events.tsv / event_bgm_out_of_scope.tsv / "
          "event_bgm_entry.tsv + runtime tables")


def write_summary_fixed(path, event_rows, all_rows, conflicts, ctx, entry_rows,
                        line_rows, inj_count=None, prologue_line_count=0):
    entry_remap_n = 0
    if os.path.exists(PSP_ENTRY_CUE_REMAP):
        with open(PSP_ENTRY_CUE_REMAP, encoding="utf-8-sig", newline="") as f:
            entry_remap_n = len(list(csv.DictReader(f, delimiter="\t")))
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
    lines.append("说明：PS BGM cue 的 `common`/`pc_only` 计数仍按旧的有声台词"
                 "锚点归组，只用于候选统计；运行期注入表已改用事件级台词对齐"
                 "（见“运行期实现”）。\n")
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
        lines.append("- %s BGM cue：%d 条（`ROSE_backscript`/`syuki` 或 "
                     "PS-only 脚本；`op` 序章另见运行期序章策略；主表中标 "
                     "`PASS_PC` / `SKIP_PS_ONLY` / `NO_EVENT_OP`）。" %
                     (label, len(rows)))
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
        for a in ("SYNC_PS", "SYNC_PC", "SYNC_PS_FRESH", "SYNC_PC_FRESH",
                  "SKIP_PC_ENTRY", "CONFLICT", "UNRESOLVED"):
            lines.append("  - %s：%d" % (a, ec.get(a, 0)))
        lines.append("- 入口表的 `desired_track` = 该事件入口前、所选版本原始 BGM 状态；"
                     "common 取 PS，PC-only 取 PC。PC-only 事件若入口行本身有 PC BGM cue，"
                     "标 `SKIP_PC_ENTRY`，让原 PC 命令自己设置，避免覆盖。")
        psp_n = sum(1 for r in entry_rows
                    if r.get("confidence") == "psp_audio_measured")
        psp_skip = sum(1 for r in entry_rows
                       if r.get("confidence") == "psp_audio_measured" and
                       r.get("action") == "SKIP_PC_ENTRY")
        if psp_n:
            lines.append("- 其中 %d 条入口的 desired/动作已由 PSP 实机录音覆盖"
                         "（`psp_bgm_entry_sync.tsv`，数据来自 `bgm_detail_all_groups.tsv`）："
                         "%d 条 SKIP_PC_ENTRY 处理同一入口行对应多个 PSP 入口曲的分支冲突，"
                         "交回 PC 原 cue。PSP 入口无法确认的场次（6:11）保留原状。"
                         % (psp_n, psp_skip))
        mixed_line_n = sum(1 for r in entry_rows
                           if "linepolicy_mixed" in (r.get("note") or ""))
        if mixed_line_n:
            lines.append("- 另有 %d 条入口的入口行本身是 common / PC-only 共享台词"
                         "（`linepolicy=mixed`），仅凭 `(章, rec)` 无法判定分支，"
                         "已降级为 `CONFLICT`（不强制同步），避免在另一分支误切 BGM；"
                         "例如 0103/1979（g01_s030 与 g01_s032）和 0607/1809。" % mixed_line_n)
        shared_line_n = sum(1 for r in entry_rows
                            if "linepolicy_shared_fresh" in (r.get("note") or ""))
        if shared_line_n:
            lines.append("- 另有 %d 条入口是某个事件的第一句，但同一句也在别的事件中途出现"
                         "（入口事件的标签是逐行事件标签的真子集），仅凭 `(章, rec)` 无法区分；"
                         "已标为 `SYNC_PS_FRESH` / `SYNC_PC_FRESH`，只在本场第一句"
                         "（`LastRecOf(chap) < 0`）时同步，避免中途误切。"
                         "例如 0102/2934：g06_s040 从这里开始，但五个最终对决分支只是经过。" % shared_line_n)
        lines.append("- 手工逐行覆盖（`bgm_linepolicy_overrides.tsv`）：0102/2934 设为 "
                     "`pc_only`，让该共享台词处 PC 的 BGM 停止命令通过（其他五条最终对决分支"
                     "应静音）；g06_s040 作为事件入口仍由 `SYNC_PS_FRESH` 切到 track 1。")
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
                 "按事件处理。事件逐行策略表共 %d 行。" % len(line_rows) + "\n")
    lines.append("- PS BGM cue **改用事件级台词对齐**：先把活动写真 PC 账本里的事件"
                 "台词序列与 PS 全量显示台词（含旁白）对齐，再把每个 PS cue 挂到"
                 "“下一句显示台词”对应的 PC 旧条号。旧实现按“下一句有声台词”挂点，"
                 "中间隔着旁白时会把多个 cue 一起塌到后面同一句。"
                 "事件第一句之前的 PS cue 属于上一段场景，不再注入（否则会覆盖"
                 "ENTRY_SYNC）；序章不适用这条规则。"
                 "已实测 `雨（光伸在学中）`：旧表把 track 23 / track 8 / stop 都挂在"
                 "rec 611，雨前就变成 23→8→停止；新表经 PSP 实机（PPSSPP）核对，"
                 "入口继承活动写真画廊的 track 9（それは当たり前の日々），而不是脚本"
                 "推导出的 track 5（鳥）；入口曲由 `event_bgm_entry_runtime.tsv` 覆盖为 9。"
                 "PSP 实测 rec 631 处是 track 24（おもいわずらい），不是 PS2 脚本的 track 23"
                 "（自鳴琴）；`psp_bgm_inject_sync.tsv` 已将 0304/631 注入改为 24。"
                 "rec 603 停止、rec 631 注入 track 24、rec 942 停止。"
                 "PC 实测 rec 631 时 CGame BGM 字段应为 23（track 24），rec 611 不再有旧的三连 cue。"
                 + "\n")
    lines.append("- 序章（`op` / 运行时章 1000）也按 PS BGM 时间线处理："
                 "逐行策略覆盖 rec 0..814（尾部“オープニングを見ますか？”等菜单/UI"
                 "条目不覆盖），注入 %d 条 PS cue（PS2 对齐 15 条 + PSP 实机补充 3 条早期 cue）。"
                 "PC 实测 rec 0 停止、rec 110 丢弃 PC 队列并停止→track 9，CGame BGM 字段为 8（track 9）。"
                 "逐行序章策略 %d 行。" % (18, prologue_line_count) + "\n")
    lines.append("- 序章早期 PSP 实机对齐（2026-12-26）：`psp_bgm_prologue_sync.tsv` 补充 "
                 "rec 4 play track 1（母の手紙）、rec 11 stop（走廊）、rec 13 play track 9。"
                 "此前 PS2 op 对齐把 play@777 挂到 PC 不存在的“要へ”行而丢弃，导致第一句"
                 "「うわっ！」（display line 16 / PC rec 13）起 silent；PSP 实际在此处播放"
                 "「それは当たり前の日々」（track 9）。同时 `psp_bgm_prologue_pc_suppress.tsv` "
                 "把对应 PC 原始 cue（ip 2136/6612/7732/8204）标为 SUPPRESS_PC，避免 1.5s "
                 "stale 先放原曲或重复重启；启动日志由 ov=1001 增至 ov=1005，inject 由 347 "
                 "增至 350。\n")
    lines.append("- `event_bgm_entry.tsv` 的 ENTRY_SYNC 在事件第一句先同步 PS/PC 目标状态；"
                 "同一点的 PS cue 随后注入。已实测事件入口 `rec=84` 将 BGM 从 track 9 "
                 "切到 PS 的 track 25，并实测 0304 的 `お願い`/0105 主线的 PS cue 注入"
                 "与 PC BGM 丢弃。\n")
    lines.append("- PSP 入口对齐（2026-12-25）：255 条活动写真入口由实机录音覆盖。"
                 "0102/2017 的共享入口分别需要 track 10（6:32）与 27（6:37），"
                 "ENTRY_SYNC 交回 PC 原 cue，并对 `ip=279504` 加 PC remap 10→27"
                 "（6:36/6:37 都因此得到 track 27）；0307/0、0307/362 同样交回 PC 原 cue。"
                 "0507/1177 的事件入口 PS cue 由 `psp_bgm_inject_sync.tsv` 改为 track 6；"
                 "0304/631 的雨场景中间注入由 track 23 改为 PSP 实测的 track 24（おもいわずらい）。"
                 "另有 %d 条 PC 开场入口 cue 由 `psp_bgm_entry_cue_remap.tsv` remap 到 PSP 入口曲，"
                 "避免第一句台词到来前先播放 PC 原曲（与 PC-only 共用的一条 cue 未改，见报告）。"
                 "运行期新增 `bgm_runtime_pc_remap.tsv`（DLL `bgm_pcremap` 可改路径）。\n"
                 % entry_remap_n)
    lines.append("- PS2/PSP BGM 脚本的 `track` 参数是 CGame BGM 字段号（0-based）；生成器写入运行期 inject 时"
                 "对所有 `mode=0` 播放行统一 +1 转成实际曲目号（例：脚本字段23 → 实际 track24，"
                 "0304/631 即此例）。活动写真事件与序章的 inject 播放行都按这个规则转换；"
                 "入口表使用 PSP 实测入口曲，不依赖这个脚本字段。\n")
    lines.append("- 运行期表：`bgm_runtime_override.tsv`、`bgm_runtime_inject.tsv`（%s 条）、"
                 "`bgm_runtime_entry.tsv`、`bgm_runtime_pc_remap.tsv`、"
                 "`bgm_runtime_linepolicy.tsv`、`bgm_runtime_chapters.tsv`。" %
                 ("%d" % inj_count if inj_count is not None else "?") + "\n")
    lines.append("- 注意：本摘要里的 1001 条 PC cue 是静态 SPT 线性抽取的集合；"
                 "运行期的队列 + 逐行策略还覆盖未抽到的分支 BGM 命令，因此实际"
                 "被抑制/放行的 PC BGM 点数会多于 1001。\n")
    lines.append("## 当前限制\n")
    lines.append("- `mixed` 5 个 PC 点、6 个 PS 点尚需事件路径/flag 消歧；"
                 "`unresolved` 12 个 PC 点、11 个 PS 点没有事件标签或没有 PC anchor。"
                 "运行期这些点默认按 PC（`bgmconflict=0`）；`bgmconflict=1` 可让 "
                 "LINE 层的 mixed 点也丢弃 PC 命令，但不会补 PS，且可能误伤 PC-only "
                 "分支，未启用。\n")
    lines.append("- 注入表仍按 `(章, rec)` 查询。若多个活动写真共享同一 PC rec 但 PS "
                 "路径不同，按 rec 合并后无法完全区分；事件入口 cue 已按第一句规则"
                 "排除，剩余共享行需要更精细的运行时事件状态推断。\n")
    lines.append("- `ROSE_backscript`、`syuki` 与 PS-only 额外脚本不在事件表本体内，"
                 "已放入 `event_bgm_out_of_scope.tsv`；`op` 序章见上一节。\n")
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
