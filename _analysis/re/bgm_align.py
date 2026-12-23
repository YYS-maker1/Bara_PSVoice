"""Align PC BGM events with PS2/PSP BGM events.

The PC and PS BGM scripts have different command counts and different cue
positions.  We anchor an event by the *next PC dialogue unit* (the quiz/scene
unit order):

  * For a PC BGM event, map its next message text-table index to the PC unit
    list (see `pc_units_offsets`), then take the first aligned scene row at or
    after that unit.
  * PS2 BGM events already carry the analogous `next_pc_no` produced by
    vmc_bgm_extract.py from `_answer/scene_*.tsv`; for the prologue (`op`) we
    build the same anchor from `_scene5_answer/scene5_op.tsv`.

Events with the same anchor are paired in story order.  If one side has more
events at an anchor, an order-preserving DP picks the best subsequence using
mode/track similarity (play/stop and equal track); extras become PC-only or
PS-only.  This does **not** force a pairing when either side has no event at
that anchor.

Outputs:
  _analysis/bgm_alignment.tsv
  _analysis/BGM对齐摘要.md
"""
import bisect
import csv
import os
import re
import struct
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
AN = os.path.join(ROOT, "_analysis")
sys.path.insert(0, AN)
sys.path.insert(0, os.path.join(AN, "re"))

import quiz_build as qb  # noqa: E402
from spt_parse import load as spt_load, parse as spt_parse  # noqa: E402
import vmc_pairs as V  # noqa: E402
import vmc_decode as VD  # noqa: E402
from vmc_bgm_extract import decode_words as bgm_decode_words, extract_bgm  # noqa: E402

BGM = (0x66660007, 0x33330007)
MSG = (0x66660007, 0x3333001B)

CHAPTERS = ["0102", "0103", "0104", "0105", "0106", "0107", "0304", "0305",
            "0306", "0307", "0405", "0406", "0407", "0506", "0507", "0607"]
SCRIPT_ORDER = ["0102", "0103", "0104", "0105", "0106", "0107", "0109",
                "0304", "0305", "0306", "0307", "0405", "0406", "0407",
                "0506", "0507", "0607", "op", "0102_2", "special",
                "syuki", "ROSE_backscript"]
PS_EXTRA_SCRIPTS = ["0102_2", "special", "syuki"]
PS_ONLY_CHAPTERS = ["0109"]
PC_ONLY_SCRIPTS = ["ROSE_backscript", "syuki"]

SCENE5 = os.path.join(ROOT, "_scene5_answer", "scene5_op.tsv")


# ---------------------------------------------------------------- PC units
def pc_units_offsets(ch, names):
    """Replicate quiz_build.pc_units, keeping each unit's raw string offset."""
    b = bytes(v ^ 0xFF for v in open(os.path.join(ROOT, "spt", ch + ".spt"),
                                     "rb").read())
    D = list(struct.unpack("<%dI" % (len(b) // 4), b))
    tbl = D[5]
    units = []
    pos = 0
    for raw in b.split(b"\x00"):
        start, pos = pos, pos + len(raw) + 1
        if len(raw) < 4:
            continue
        s = raw.decode("cp932", "replace")
        if "\ufffd" in s or not re.search(r"[\u3041-\u309f\u30a0-\u30ff]", s):
            continue
        s = s.replace("\r\n", "\n")
        s = re.sub(r"^[\x20-\x7e\uff61-\uff9f]+", "", s).lstrip("\n")
        if not s:
            continue
        head, sep, rest = s.partition("\n")
        for cut in range(0, 7):
            if any((head[cut:] or "").startswith(nm) for nm in names):
                head, s = head[cut:], head[cut:] + sep + rest
                break
        lines = s.split("\n")
        if len(lines) > 1 and 0 < len(lines[0].strip()) <= 2 and \
                not lines[0].strip().startswith(("「", "（", "『")):
            lines = lines[1:]
        if (len(lines) > 1 and len(lines[0].strip()) <= 8
                and not lines[0].strip().startswith(("「", "（", "『"))
                and lines[1].strip()[:1] in ("「", "（", "『")
                and not any(lines[0].strip() == nm for nm in names)):
            lines = lines[1:]
        lines = [x.strip("\u3000 ") for x in lines if x.strip()]
        s = "\n".join(lines)
        if not s or not re.search(r"[\u3041-\u309f\u30a0-\u30ff]", s):
            continue
        if "＿" in s:
            break
        if re.search(r"[0-9]", s):
            continue
        lines = [x.strip("\u3000 ") for x in s.split("\n") if x.strip()]
        if not lines:
            continue
        sp = qb.match_name(lines[0], names)
        if sp:
            lines = lines[1:]
        if not lines:
            continue
        text = "\n".join(lines)
        units.append({"no": len(units), "start": start, "end": pos - 1,
                      "text": text, "kind": qb.kind_of(text),
                      "key": qb.norm(qb.body_of(text))})
    return units, tbl, D


def unit_of_offset(units, off):
    starts = [u["start"] for u in units]
    i = bisect.bisect_right(starts, off) - 1
    if i >= 0 and units[i]["start"] <= off < units[i]["end"]:
        return units[i]
    j = bisect.bisect_right(starts, off)
    return units[j] if j < len(units) else None


# ---------------------------------------------------------------- scene maps
def vmc_rec_pos():
    out = defaultdict(dict)
    for line in open(os.path.join(AN, "vmc_pairs.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 7 and p[0].isdigit():
            out[p[0]][int(p[1])] = int(p[2])
    return out


def aligned_scene_rows(ch, rec_pos):
    rows = []
    path = os.path.join(ROOT, "_answer", "scene_%s.tsv" % ch)
    for r in csv.DictReader(open(path, encoding="utf-8", errors="replace"),
                            delimiter="\t"):
        try:
            pc_no = int(r["pc_no"] or 0)
            ps_rec = int(r["ps_rec"] or -1)
        except ValueError:
            continue
        if ps_rec < 0 or ps_rec not in rec_pos.get(ch, {}):
            continue
        rows.append({"pc_no": pc_no, "ps_rec": ps_rec,
                     "pc_text": r.get("pc_text") or "",
                     "ps_text": r.get("ps_text") or "",
                     "ps_vid": r.get("ps_vid") or ""})
    rows.sort(key=lambda x: x["pc_no"])
    return rows


def scene5_rows():
    rows = []
    for r in csv.DictReader(open(SCENE5, encoding="utf-8", errors="replace"),
                            delimiter="\t"):
        try:
            pc_no = int(r["pc_no"] or 0)
            ps_rec = int(r["ps_rec"] or -1)
        except ValueError:
            continue
        rows.append({"pc_no": pc_no, "ps_rec": ps_rec,
                     "pc_text": r.get("pc_text") or "",
                     "ps_text": r.get("ps_text") or "",
                     "ps_vid": (r.get("ps_vid") or "").strip()})
    rows.sort(key=lambda x: x["pc_no"])
    return rows


def text_one(b, D, tbl, k):
    if k is None or k < 0:
        return ""
    try:
        off = D[tbl + k] * 4
    except (IndexError, TypeError):
        return ""
    if off < 0 or off >= len(b):
        return ""
    raw = b[off:off + 600]
    e = raw.find(b"\x00")
    if e >= 0:
        raw = raw[:e]
    return raw.decode("cp932", "replace")


# ---------------------------------------------------------------- PC events
def extract_pc_events(ch, units, tbl, D):
    b = spt_load(ch + ".spt")
    ins = spt_parse(b)
    msgs = []
    for j, (ip, ln, op, sub, arg, extra) in enumerate(ins):
        if (op, sub) == MSG and extra and extra[0] != 0xFFFFFFFF:
            msgs.append((j, ip, extra[0]))
    msg_js = [m[0] for m in msgs]
    out = []
    for j, (ip, ln, op, sub, arg, extra) in enumerate(ins):
        if (op, sub) != BGM:
            continue
        argv = list(extra[:arg])
        track = argv[0] if argv else None
        if track == 0xFFFFFFFF:
            track = -1
        elif track == 0xFFFFFFFE:
            track = -2
        fade = argv[1] if len(argv) > 1 else None
        pos = bisect.bisect_right(msg_js, j)
        nxt = msgs[pos] if pos < len(msgs) else None
        k = nxt[2] if nxt else None
        u = unit_of_offset(units, D[tbl + k] * 4) if k is not None else None
        out.append({"idx": len(out), "ip": ip * 4, "track": track,
                    "fade": fade, "argc": arg, "next_msg_idx": k,
                    "next_text": text_one(b, D, tbl, k), "unit": u,
                    "anchor": None, "anchor_text": "", "note": ""})
    return out


def assign_chapter_anchors(events, rows):
    pc_nos = [r["pc_no"] for r in rows]
    for e in events:
        if e["unit"] is None:
            e["note"] = ("pc_unit_missing" if e["next_msg_idx"] is not None
                         else "pc_no_next_msg")
            continue
        j = bisect.bisect_left(pc_nos, e["unit"]["no"] + 1)
        if j < len(pc_nos):
            e["anchor"] = pc_nos[j]
            e["anchor_text"] = rows[j]["pc_text"]
        else:
            e["note"] = "pc_no_next_scene"


def op_pc_anchor_rows(units):
    """Map PC op dialogue rows to PC op units by normalized text, in order."""
    rows = scene5_rows()
    out = []
    last = -1
    for r in rows:
        key = qb.norm((r["pc_text"] or "").replace("⏎", ""))
        hit = None
        for u in units:
            if u["no"] > last and u["key"] == key:
                hit = u
                break
        if hit is not None:
            out.append((hit["no"], r["pc_no"], r["pc_text"], r["ps_vid"]))
            last = hit["no"]
    return out


def assign_op_anchors(events, anchors):
    for e in events:
        if e["unit"] is None:
            e["note"] = ("pc_unit_missing" if e["next_msg_idx"] is not None
                         else "pc_no_next_msg")
            continue
        hit = next((a for a in anchors if a[0] >= e["unit"]["no"]), None)
        if hit:
            e["anchor"] = hit[1]
            e["anchor_text"] = hit[2]
        else:
            e["note"] = "pc_no_op_scene"


# ---------------------------------------------------------------- PS events
def load_ps2_events(ch, op_anchors=None):
    rows = []
    for r in csv.DictReader(open(os.path.join(AN, "ps2_bgm_events.tsv"),
                                 encoding="utf-8"), delimiter="\t"):
        if r["chapter"] != ch:
            continue
        anchor = int(r["next_pc_no"]) if r["next_pc_no"].strip() else None
        anchor_text = r["next_pc_text"] or r["next_ps_text"] or ""
        note = ""
        if ch == "op" and op_anchors:
            anchors = op_anchors
            cmd = int(r["cmd_pos"])
            pos_list = [a[0] for a in anchors]
            j = bisect.bisect_right(pos_list, cmd)
            if j < len(anchors):
                anchor = anchors[j][1]
                anchor_text = anchors[j][2]
            else:
                anchor = None
                anchor_text = ""
                note = "ps_no_op_scene"
        if anchor is None and not note:
            note = "ps_no_next_scene"
        rows.append({"chapter": ch, "cmd_pos": int(r["cmd_pos"]),
                     "mode": int(r["mode"]), "track": int(r["track"]),
                     "argc": int(r["argc"]), "args": (r["arg0"], r["arg1"],
                                                       r["arg2"]),
                     "next_text": anchor_text, "anchor": anchor,
                     "anchor_text": anchor_text, "psp_same": 1,
                     "note": note})
    return rows


def op_ps2_anchor_rows():
    """Map scene5_op rows to PS2 op record positions via voice id/text."""
    recs, _, _ = V.extract("op")
    by_id = defaultdict(list)
    by_text = defaultdict(list)
    for r in recs:
        pos = r["pos"]
        rid = r.get("id")
        txt = r.get("txt") or ""
        if rid:
            by_id[rid].append((pos, txt))
        if txt:
            body = qb.body_of(txt.replace("\r\n", "\n"))
            by_text[qb.norm(body)].append((pos, txt))
    rows = scene5_rows()
    out = []
    prev = -1
    for r in rows:
        vid = r["ps_vid"]
        body = qb.norm((r["ps_text"] or "").replace("⏎", "\n"))
        cand = [x for x in by_id.get(vid, []) if x[0] > prev] if vid else []
        if not cand:
            cand = [x for x in by_text.get(body, []) if x[0] > prev]
        if not cand:
            continue
        x = cand[0]
        prev = x[0]
        out.append((x[0], r["pc_no"], r["pc_text"]))
    out.sort()
    return out


def load_extra_vmc_words(path):
    b = open(path, "rb").read()
    wc = struct.unpack("<I", b[:4])[0]
    ps = VD.pool_start(b, 4 + wc * 4)
    if ps is None:
        raise ValueError("pool start not found")
    return struct.unpack("<%dI" % ((ps - 4) // 4), b[4:ps])


def load_extra_events(script):
    path = os.path.join(AN, "vmc_extra", script + ".vmc.bin")
    words = load_extra_vmc_words(path)
    ins, _ = bgm_decode_words(words)
    bgms = extract_bgm(ins)
    out = []
    for cmd_pos, _exec, argc, argv in bgms:
        args = list(argv) + [0] * (3 - len(argv))
        out.append({"chapter": script, "cmd_pos": cmd_pos,
                    "mode": args[1] if len(args) > 1 else -1,
                    "track": args[2] if len(args) > 2 else -1,
                    "argc": argc, "args": tuple(args[:3]),
                    "next_text": "", "anchor": None, "anchor_text": "",
                    "psp_same": 0 if script == "syuki" else 1,
                    "note": "ps_only_extra_script"})
    return out


# ---------------------------------------------------------------- pairing
def pair_score(pc, ps):
    pc_track = pc.get("track")
    ps_track = ps.get("track")
    pc_stop = pc_track == -1
    ps_stop = ps.get("mode") == 2
    if pc_stop and ps_stop:
        return 4
    if (not pc_stop) and (not ps_stop):
        score = 2
        if pc_track == ps_track:
            score += 2
        return score
    return 0


def pair_all_smaller(small, large, score_fn):
    """Order-preserving max-score matching of all `small` to a subsequence of
    `large`.  Returns [(small, large), ...]."""
    n, m = len(small), len(large)
    NEG = -10 ** 9
    dp = [[NEG] * (m + 1) for _ in range(n + 1)]
    choice = [[0] * (m + 1) for _ in range(n + 1)]
    for j in range(m + 1):
        dp[0][j] = 0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            best = dp[i][j - 1]          # skip large[j-1]
            c = 0
            if dp[i - 1][j - 1] > NEG // 2:
                cand = dp[i - 1][j - 1] + score_fn(small[i - 1],
                                                   large[j - 1])
                if cand > best:
                    best = cand
                    c = 1
            dp[i][j] = best
            choice[i][j] = c
    pairs = []
    i, j = n, m
    while i > 0 and j > 0:
        if choice[i][j]:
            pairs.append((small[i - 1], large[j - 1]))
            i -= 1
            j -= 1
        else:
            j -= 1
    pairs.reverse()
    return pairs


def pair_group(pcg, psg):
    if not pcg:
        return [], [], list(psg)
    if not psg:
        return [], list(pcg), []
    if len(pcg) <= len(psg):
        raw = pair_all_smaller(pcg, psg, pair_score)
        pairs = [(p, q) for p, q in raw]
    else:
        raw = pair_all_smaller(psg, pcg,
                               lambda ps, pc: pair_score(pc, ps))
        pairs = [(pc, ps) for ps, pc in raw]
    paired_pc = {id(p) for p, _q in pairs}
    paired_ps = {id(q) for _p, q in pairs}
    return (pairs,
            [p for p in pcg if id(p) not in paired_pc],
            [q for q in psg if id(q) not in paired_ps])


# ---------------------------------------------------------------- output
def clean(s, limit=240):
    s = (s or "").replace("\t", " ").replace("\r", " ").replace("\n", " ")
    s = " ".join(s.split())
    return s[:limit]


HEADER = ["chapter", "status", "anchor_pc_no", "anchor_text",
          "pc_ip", "pc_track", "pc_fade", "pc_argc", "pc_next_text",
          "ps_cmd_pos", "ps_mode", "ps_track", "ps_argc", "ps_next_text",
          "ps_psp_same", "note"]


def make_row(ch, status, anchor, anchor_text, pc=None, ps=None, note=""):
    return {
        "chapter": ch, "status": status,
        "anchor_pc_no": anchor if anchor is not None else "",
        "anchor_text": clean(anchor_text),
        "pc_ip": pc["ip"] if pc else "",
        "pc_track": pc["track"] if pc else "",
        "pc_fade": pc["fade"] if pc and pc["fade"] is not None else "",
        "pc_argc": pc["argc"] if pc else "",
        "pc_next_text": clean(pc["next_text"]) if pc else "",
        "ps_cmd_pos": ps["cmd_pos"] if ps else "",
        "ps_mode": ps["mode"] if ps else "",
        "ps_track": ps["track"] if ps else "",
        "ps_argc": ps["argc"] if ps else "",
        "ps_next_text": clean(ps["next_text"]) if ps else "",
        "ps_psp_same": ps["psp_same"] if ps else "",
        "note": note,
    }


def add_anchor_groups(ch, pc_events, ps_events, rows):
    pc_by = defaultdict(list)
    ps_by = defaultdict(list)
    for e in pc_events:
        if e["anchor"] is not None:
            pc_by[e["anchor"]].append(e)
    for e in ps_events:
        if e["anchor"] is not None:
            ps_by[e["anchor"]].append(e)
    for anchor in sorted(set(pc_by) | set(ps_by)):
        pcg = sorted(pc_by.get(anchor, []), key=lambda x: x["idx"])
        psg = sorted(ps_by.get(anchor, []),
                     key=lambda x: x["cmd_pos"])
        pairs, un_pc, un_ps = pair_group(pcg, psg)
        atext = next((e["anchor_text"] for e in pcg + psg
                      if e.get("anchor_text")), "")
        for p, q in pairs:
            rows.append(make_row(ch, "both", anchor, atext, p, q))
        for p in un_pc:
            rows.append(make_row(ch, "pc_only", anchor, atext, p, None,
                                 note="pc_only_no_ps_counterpart"))
        for q in un_ps:
            rows.append(make_row(ch, "ps_only", anchor, atext, None, q,
                                 note="ps_only_no_pc_counterpart"))
    for e in pc_events:
        if e["anchor"] is None:
            rows.append(make_row(ch, "pc_only", None, "", e, None,
                                 note=e["note"] or "pc_only_no_anchor"))
    for q in ps_events:
        if q["anchor"] is None:
            rows.append(make_row(ch, "ps_only", None, "", None, q,
                                 note=q["note"] or "ps_no_next_scene"))


def add_pc_only_script(ch, pc_events, rows):
    for e in pc_events:
        rows.append(make_row(ch, "pc_only", None, "", e, None,
                             note=e["note"] or "pc_only_script_no_ps_alignment"))


def add_ps_only_script(ch, ps_events, rows, note):
    for q in ps_events:
        rows.append(make_row(ch, "ps_only", None, "", None, q,
                             note=note or q["note"]))


def write_summary(rows, path):
    by_ch = defaultdict(Counter)
    for r in rows:
        by_ch[r["chapter"]][r["status"]] += 1
    total = Counter(r["status"] for r in rows)
    new_status = Counter()
    new_tracks = Counter()
    new_by_ch = defaultdict(Counter)
    pc_with_new = 0
    for r in rows:
        if r["ps_track"] != "":
            tr = int(r["ps_track"])
            if 20 <= tr <= 30:
                new_status[r["status"]] += 1
                new_by_ch[r["chapter"]][r["status"]] += 1
                new_tracks[tr] += 1
                if r["status"] == "both":
                    pc_with_new += 1
    anchor_scripts = set(CHAPTERS) | {"op"}
    no_anchor_pc = sum(1 for r in rows
                       if r["status"] == "pc_only"
                       and r["anchor_pc_no"] == ""
                       and r["chapter"] in anchor_scripts)
    no_anchor_ps = sum(1 for r in rows
                       if r["status"] == "ps_only"
                       and r["anchor_pc_no"] == ""
                       and r["chapter"] in anchor_scripts)
    lines = []
    lines.append("# PC × PS2/PSP BGM 事件对齐摘要\n")
    lines.append("生成脚本：`_analysis/re/bgm_align.py`；完整表："
                 "`_analysis/bgm_alignment.tsv`。\n")
    lines.append("运行依赖工作区已解包的 `_analysis/vmc`、`_analysis/psp/vmc`、"
                 "`_analysis/vmc_extra`（PS2 AFS01 #2576 的额外脚本）。\n")
    lines.append("锚点 = 事件之后的下一条 **PC 单位**（`_answer/scene_*.tsv` / "
                 "`scene5_op.tsv` 的 `pc_no`）。同一锚点按顺序配对；"
                 "多余事件按 play/stop、同曲目做保序最优配对，未配上的标为 "
                 "`pc_only` / `ps_only`。没有下一条对齐台词的算 no-anchor，"
                 "不硬配。\n")
    lines.append("## 合计\n")
    lines.append(f"- 表行数：{len(rows)}")
    lines.append(f"- PC BGM 事件总数（both + pc_only）："
                 f"{total['both'] + total['pc_only']}")
    lines.append(f"- PS2/PSP BGM 事件总数（both + ps_only）："
                 f"{total['both'] + total['ps_only']}")
    lines.append(f"- 双方都有（both）：{total['both']}")
    lines.append(f"- PC 独有（pc_only）：{total['pc_only']}")
    lines.append(f"- PS2/PSP 独有（ps_only）：{total['ps_only']}")
    lines.append(f"- 无锚点（没有下一条对齐台词）：PC {no_anchor_pc}，"
                 f"PS {no_anchor_ps}")
    lines.append("")
    lines.append("## 按脚本\n")
    lines.append("| 脚本 | both | pc_only | ps_only |")
    lines.append("|---|---:|---:|---:|")
    for ch in SCRIPT_ORDER:
        if ch not in by_ch:
            continue
        c = by_ch[ch]
        lines.append(f"| {ch} | {c['both']} | {c['pc_only']} | {c['ps_only']} |")
    lines.append("")
    lines.append("## 新曲（20～30）\n")
    lines.append(f"- PS2/PSP 新曲事件总数：{sum(new_status.values())}")
    lines.append(f"  - 能对到 PC BGM 事件（both，可直接用 PS 曲替换）："
                 f"{new_status['both']}")
    lines.append(f"  - PS 独有（ps_only，PC 没有对应 BGM 事件；按约定跳过）："
                 f"{new_status['ps_only']}")
    lines.append("  - pc_only 不涉及 PS 新曲")
    lines.append(f"- 按曲目：{dict(sorted(new_tracks.items()))}")
    lines.append(f"- PC 事件被配对到 PS 新曲的数量：{pc_with_new}")
    lines.append("")
    lines.append("| 脚本 | 新曲总数 | 可覆盖(both) | PS独有(ps_only) |")
    lines.append("|---|---:|---:|---:|")
    for ch in SCRIPT_ORDER:
        if ch not in new_by_ch:
            continue
        c = new_by_ch[ch]
        lines.append(f"| {ch} | {c['both'] + c['ps_only']} | "
                     f"{c['both']} | {c['ps_only']} |")
    lines.append("")
    lines.append("按约定，`both` 的 PS 新曲可以直接替换 PC 事件；"
                 "`ps_only`（PC 在这些锚点没有 BGM 事件）若确实要发声，"
                 "需要另选插入点或改 PC 脚本，不能靠现有 PC 事件直接覆盖。")
    lines.append("")
    lines.append("> 说明：曲目 28、29 出现在 PS2/PSP 额外脚本 `0102_2`；"
                 "曲目 30 在目前解码到的脚本中未出现。`syuki` 的 PS2/PSP "
                 "序列略有差异（2 条 vs 1 条，均无新曲），表中以 PS2 为准并标 "
                 "`ps_psp_same=0`。\n")
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    return dict(total), dict(new_status), dict(new_tracks)


def main():
    names = qb.ps_speakers(qb.ps_records())
    rec_pos = vmc_rec_pos()
    rows = []
    ps_names = {}

    # 16 common chapters
    for ch in CHAPTERS:
        units, tbl, D = pc_units_offsets(ch, names)
        pc_events = extract_pc_events(ch, units, tbl, D)
        scene_rows = aligned_scene_rows(ch, rec_pos)
        assign_chapter_anchors(pc_events, scene_rows)
        ps_events = load_ps2_events(ch)
        add_anchor_groups(ch, pc_events, ps_events, rows)
        print(f"{ch}: PC={len(pc_events)} PS={len(ps_events)}")

    # prologue
    units, tbl, D = pc_units_offsets("op", names)
    pc_op = extract_pc_events("op", units, tbl, D)
    assign_op_anchors(pc_op, op_pc_anchor_rows(units))
    ps_op = load_ps2_events("op", op_ps2_anchor_rows())
    add_anchor_groups("op", pc_op, ps_op, rows)
    print(f"op: PC={len(pc_op)} PS={len(ps_op)}")

    # PS-only chapter 0109
    add_ps_only_script("0109", load_ps2_events("0109"), rows,
                       "ps_only_chapter_0109")

    # PS-only extra scripts
    for script in PS_EXTRA_SCRIPTS:
        add_ps_only_script(script, load_extra_events(script), rows,
                           "ps_only_extra_script")

    # PC-only scripts (no PS scene map)
    for script in PC_ONLY_SCRIPTS:
        units, tbl, D = pc_units_offsets(script, names)
        pc_events = extract_pc_events(script, units, tbl, D)
        for e in pc_events:
            e["note"] = "pc_only_script_no_ps_alignment"
        add_pc_only_script(script, pc_events, rows)
        print(f"{script}: PC={len(pc_events)}")

    # deterministic output order
    order = {s: i for i, s in enumerate(SCRIPT_ORDER)}
    status_order = {"both": 0, "pc_only": 1, "ps_only": 2}

    def sort_key(r):
        a = r["anchor_pc_no"]
        anchor = int(a) if a != "" else 10 ** 9
        pc_ip = int(r["pc_ip"]) if r["pc_ip"] != "" else 10 ** 18
        ps_pos = int(r["ps_cmd_pos"]) if r["ps_cmd_pos"] != "" else 10 ** 18
        return (order.get(r["chapter"], 999), anchor,
                status_order.get(r["status"], 9), pc_ip, ps_pos)

    rows.sort(key=sort_key)
    out = os.path.join(AN, "bgm_alignment.tsv")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=HEADER, delimiter="\t",
                           lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    summary_path = os.path.join(AN, "BGM对齐摘要.md")
    total, new_status, new_tracks = write_summary(rows, summary_path)
    print("TOTAL", total)
    print("NEW", new_status, new_tracks)
    print("WROTE", out, summary_path)


if __name__ == "__main__":
    main()
