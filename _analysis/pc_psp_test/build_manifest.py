# -*- coding: utf-8 -*-
"""Build PC/PSP activity-photo scene manifest + quiz9 expected-voice table."""
import collections, csv, glob, json, os, re, sys, unicodedata
sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"D:\Cyc Rose\Bara_re"
AN = os.path.join(ROOT, "_analysis")
OUT = os.path.join(AN, "pc_psp_test")
os.makedirs(OUT, exist_ok=True)

def read_tsv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))

def norm(s):
    s = s or ""
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("\r", "").replace("\n", "")
    return re.sub(r"\s+", "", s)

scenes = json.load(open(os.path.join(AN, "quiz9_all_obs", "scene_list.json"), encoding="utf-8"))
sm = read_tsv(os.path.join(ROOT, "_answer", "scene_match.tsv"))
sm_idx = {}
for r in sm:
    try:
        sm_idx[(r["pair"], int(r["pc_index"]))] = r
    except Exception:
        pass

# scene_lines: group by (pair, scene_idx); keep chapter and per-line records
sl = read_tsv(os.path.join(AN, "quiz9_all_obs", "scene_lines.tsv"))
sl_by = collections.defaultdict(list)
for r in sl:
    try:
        sl_by[(r["pair"], int(r["scene_idx"]))].append(r)
    except Exception:
        pass

# canon quiz9 answers; skip old copies with "(n)" and op for now
quiz = collections.defaultdict(dict)   # chapter -> pc_no -> row
quiz_file = {}
for f in glob.glob(os.path.join(ROOT, "_answer", "quiz9", "scene9_*.tsv")):
    base = os.path.basename(f)
    if "(" in base or base == "scene9_op.tsv":
        continue
    ch = base.replace("scene9_", "").replace(".tsv", "")
    quiz_file[ch] = f
    for r in read_tsv(f):
        quiz[ch][r["pc_no"]] = r

def chap_key(ch):
    try:
        return str(int(ch)).zfill(4)
    except Exception:
        return str(ch)

def scene_join(pair, idx):
    smr = sm_idx.get((pair, idx))
    lines = sl_by.get((pair, idx), [])
    chaps = sorted({chap_key(r["chap"]) for r in lines})
    chapter = chaps[0] if len(chaps) == 1 else ""
    return smr, lines, chapter, chaps

manifest = []
voice_rows = []
stats = collections.Counter()
chap_mismatch = []
text_mismatch = []
voiced_no_rec = []
for g in scenes["groups"]:
    gid = g["gid"]; pair = g["name"]
    for s in g["scenes"]:
        idx = s["idx"]
        smr, lines, chapter, chaps = scene_join(pair, idx)
        ps_has = bool(smr and (smr.get("ps_index") or "").strip())
        if len(chaps) != 1:
            chap_mismatch.append((gid, idx, chaps))
        # line-level quiz join: use each line's own actual chap
        line_expected = []
        for ln in lines:
            ck = chap_key(ln["chap"])
            qrow = quiz.get(ck, {}).get(ln["pc_no"])
            exp_vid = qrow["ps_vid"].strip() if qrow else ""
            if qrow:
                stats["quiz_rows"] += 1
                if norm(ln["text"]) != norm(qrow.get("pc_text", "")):
                    text_mismatch.append((gid, idx, ln["pc_no"], ln["text"], qrow.get("pc_text", "")))
                if exp_vid:
                    stats["quiz_voiced"] += 1
                    if not ln["rec"]:
                        voiced_no_rec.append((gid, idx, ln["pc_no"], exp_vid))
                else:
                    stats["quiz_blank"] += 1
                voice_rows.append({
                    "group_id": gid, "group_name": pair, "scene_idx": idx,
                    "scene_title": s["title"], "scene_note": s.get("note", ""),
                    "chapter": ck, "pc_no": ln["pc_no"], "rec": ln["rec"],
                    "expected_ps_vid": exp_vid, "expected_ps_rec": qrow.get("ps_rec", ""),
                    "expected_score": qrow.get("score", ""),
                    "pc_vid": ln.get("pc_vid", ""), "avdry_vid": ln.get("avdry_vid", ""),
                    "speaker": ln.get("speaker", ""), "line_text": ln["text"],
                })
            line_expected.append({"pc_no": ln["pc_no"], "rec": ln["rec"], "expected_ps_vid": exp_vid, "has_quiz": qrow is not None})
        manifest.append({
            "group_id": gid, "group_name": pair, "group_row": g["row"], "group_col": g["col"],
            "group_cell_x": g["cell_center"][0], "group_cell_y": g["cell_center"][1],
            "group_pages": g.get("pages", ""),
            "scene_idx": idx, "title": s["title"], "note": s.get("note", ""),
            "title_full": s["title"] + ((" " + s["note"]) if s.get("note") else ""),
            "place": s.get("place", ""), "vid": s.get("vid", ""),
            "pc_title_sm": (smr or {}).get("pc_title", ""),
            "ps_has": "1" if ps_has else "0",
            "ps_index": (smr or {}).get("ps_index", ""),
            "ps_title": (smr or {}).get("ps_title", ""),
            "chapter": chapter, "chapters": ",".join(chaps),
            "line_count": len(lines),
            "quiz9_rows": sum(1 for x in line_expected if x["has_quiz"]),
            "quiz9_voiced": sum(1 for x in line_expected if x["expected_ps_vid"]),
            "quiz9_expected_total": sum(1 for x in line_expected if x["has_quiz"]),
            "first_rec": lines[0]["rec"] if lines else "",
            "last_rec": lines[-1]["rec"] if lines else "",
            "first_text": lines[0]["text"] if lines else "",
        })
        stats["scenes"] += 1
        stats["ps_has"] += 1 if ps_has else 0
        stats["pc_only"] += 0 if ps_has else 1

header = ["group_id","group_name","group_row","group_col","group_cell_x","group_cell_y","group_pages",
          "scene_idx","title","note","title_full","place","vid","pc_title_sm","ps_has","ps_index","ps_title",
          "chapter","chapters","line_count","quiz9_rows","quiz9_voiced","quiz9_expected_total","first_rec","last_rec","first_text"]
with open(os.path.join(OUT, "manifest.tsv"), "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=header, delimiter="\t", lineterminator="\n")
    w.writeheader()
    for r in manifest:
        w.writerow({k: r.get(k, "") for k in header})
with open(os.path.join(OUT, "quiz9_expected_voice.tsv"), "w", encoding="utf-8", newline="") as f:
    vh = ["group_id","group_name","scene_idx","scene_title","scene_note","chapter","pc_no","rec",
          "expected_ps_vid","expected_ps_rec","expected_score","pc_vid","avdry_vid","speaker","line_text"]
    w = csv.DictWriter(f, fieldnames=vh, delimiter="\t", lineterminator="\n")
    w.writeheader(); w.writerows(voice_rows)
# subset 0102 / group 6
m102 = [r for r in manifest if r["group_id"] == 6]
with open(os.path.join(OUT, "manifest_0102.tsv"), "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=header, delimiter="\t", lineterminator="\n")
    w.writeheader(); w.writerows({k: r.get(k, "") for k in header} for r in m102)
print("manifest", len(manifest), "scenes; ps_has", stats["ps_has"], "pc_only", stats["pc_only"])
print("quiz joined rows", stats["quiz_rows"], "voiced", stats["quiz_voiced"], "blank", stats["quiz_blank"])
print("chapter conflicts", len(chap_mismatch), "text mismatches", len(text_mismatch), "voiced-no-rec", len(voiced_no_rec))
print("group6", len(m102), "ps_has", sum(1 for r in m102 if r["ps_has"]=="1"), "voice rows", sum(1 for r in voice_rows if r["group_id"]==6))
print("sample 0102 scenes:")
for r in m102[:5]: print(r["scene_idx"], r["title"], r["note"], "ps", r["ps_index"], r["ps_title"], "chapter", r["chapter"], "voiced", r["quiz9_voiced"])
