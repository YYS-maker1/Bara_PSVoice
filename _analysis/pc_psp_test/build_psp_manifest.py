# -*- coding: utf-8 -*-
"""Map PC activity scenes to actual PSP gallery groups/pages.

scene_match.tsv's ps_index is the quiz/PS-group index.  One pairing is merged
for the quiz: PS group 要＆誠司 (22 scenes) is appended after 要＆幹彦 (38
scenes), so ps_index 39..60 are actually 要＆誠司 1..22.  In the real PSP
gallery 要＆誠司 is a separate matrix row (row 8, col 1), not part of 要＆幹彦.
"""
import csv, math, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))
import common as C


def parse_psp_groups():
    t = open(os.path.join(C.AN, "scenevoice_psp.txt"), encoding="utf-8", errors="replace").read()
    cur = None
    groups = {}
    for line in t.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            cur = line[1:-1]
            groups[cur] = []
            continue
        if line.startswith("@sc") and cur:
            p = line.split()
            if len(p) >= 3:
                groups[cur].append({"place": p[0][3:], "vid": p[1], "title": p[2]})
    return groups


def main():
    psp = parse_psp_groups()
    manifest = list(csv.DictReader(open(os.path.join(C.BASE, "manifest.tsv"), encoding="utf-8"), delimiter="\t"))
    extra = {"要＆誠司": (8, 1)}   # PSP matrix row/col (1-based, from PSP screenshot)
    out = []
    checks = []
    for r in manifest:
        ps_has = r["ps_has"] == "1"
        psp_group = ""
        psp_idx = ""
        psp_pages = ""
        psp_page = ""
        psp_slot = ""
        if ps_has:
            gname = r["group_name"]
            pidx = int(r["ps_index"])
            ps_title = r["ps_title"]
            if gname == "要＆幹彦" and ps_title.startswith("［要＆誠司］"):
                psp_group = "要＆誠司"
                psp_idx = pidx - len(psp.get("要＆幹彦", []))
                # locate by title as a cross-check
                want = ps_title.split("］", 1)[-1]
                for i, s in enumerate(psp.get("要＆誠司", []), 1):
                    if s["title"] == want:
                        checks.append((r["group_id"], r["scene_idx"], "title", psp_idx, i, want))
                        if psp_idx != i:
                            checks.append((r["group_id"], r["scene_idx"], "TITLE_IDX_MISMATCH", psp_idx, i, want))
                        break
                else:
                    checks.append((r["group_id"], r["scene_idx"], "TITLE_NOT_FOUND", psp_idx, "", want))
            else:
                psp_group = gname
                psp_idx = pidx
            count = len(psp.get(psp_group, []))
            if count:
                psp_pages = int(math.ceil(count / 12.0))
                psp_page = (int(psp_idx) - 1) // 12 + 1
                psp_slot = (int(psp_idx) - 1) % 12
            if int(psp_idx) > count or int(psp_idx) < 1:
                checks.append((r["group_id"], r["scene_idx"], "OUT_OF_RANGE", psp_group, psp_idx, count))
            # matrix row/col (PSP) for the group
            row, col = int(r["group_row"]), int(r["group_col"])
            if psp_group == "要＆誠司":
                row, col = extra["要＆誠司"]
            r["psp_group"] = psp_group
            r["psp_group_count"] = count
            r["psp_scene_idx"] = psp_idx
            r["psp_pages"] = psp_pages
            r["psp_page"] = psp_page
            r["psp_slot"] = psp_slot
            r["psp_matrix_row"] = row
            r["psp_matrix_col"] = col
        else:
            for k in ("psp_group", "psp_group_count", "psp_scene_idx", "psp_pages", "psp_page", "psp_slot", "psp_matrix_row", "psp_matrix_col"):
                r[k] = ""
        out.append(r)
    fields = list(out[0].keys())
    with open(os.path.join(C.BASE, "psp_manifest.tsv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter="\t", lineterminator="\n")
        w.writeheader(); w.writerows(out)
    print("wrote psp_manifest.tsv rows=%d matched=%d" % (len(out), sum(1 for r in out if r["ps_has"] == "1")))
    bad = [c for c in checks if "MATCH" in c[2] or "FOUND" in c[2] or "RANGE" in c[2]]
    print("checks", len(checks), "bad", len(bad))
    for c in bad[:20]:
        print("BAD", c)
    # group6 summary
    g6 = [r for r in out if r["group_id"] == "6" and r["ps_has"] == "1"]
    print("group6 ps scenes", len(g6), "by psp group", sorted({r["psp_group"] for r in g6}))
    for r in g6:
        print(r["scene_idx"], r["title"], r["note"], "->", r["psp_group"], r["psp_scene_idx"], "page", r["psp_page"], "slot", r["psp_slot"])


if __name__ == "__main__":
    main()
