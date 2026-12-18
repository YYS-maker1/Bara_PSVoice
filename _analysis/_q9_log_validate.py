# -*- coding: utf-8 -*-
"""quiz9（実機ログ分段版）产物自检。"""
import collections
import csv
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
Q6 = os.path.join(A, "quiz6")
Q9 = os.path.join(A, "quiz9")
OBS = os.path.join(A, "quiz9_all_obs")
LEDGER = os.path.join(OBS, "scene_lines.tsv")
SCENE_LIST = os.path.join(OBS, "scene_list.json")
NODE = r"C:\Users\Cecil\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe"

sys.path.insert(0, A)
import quiz9_log_build as LB  # noqa: E402


def parse(path):
    s = open(path, encoding="utf-8").read()
    m = re.search(r"const DATA\s*=\s*", s)
    d, end = json.JSONDecoder().raw_decode(s[m.end():])
    return s, d, m, end


# scene_lines.tsv
led = collections.OrderedDict()
with open(LEDGER, encoding="utf-8") as f:
    rd = csv.DictReader(f, delimiter="\t")
    for r in rd:
        led.setdefault(int(r["chap"]), []).append(r)

groups = LB.load_groups()
ok = True
files = sorted(f for f in glob.glob(os.path.join(Q9, "*.html")) if not f.endswith("index.html"))
for f in files:
    lb = os.path.basename(f)[:-5]
    s, d, m, end = parse(f)
    s6, d6, _, _ = parse(os.path.join(Q6, lb + ".html"))
    ch = 1000 if lb == "op" else int(lb)
    errs = []
    if d["ps"] != d6["ps"]:
        errs.append("ps differs from quiz6")
    if d.get("chapter") != lb:
        errs.append("chapter field %r" % d.get("chapter"))
    if 'const KEY = "quiz9log:" + DATA.chapter;' not in s:
        errs.append("KEY namespace not quiz9log")
    if 'scene9_' not in s:
        errs.append("export name not scene9_")
    if 'const KEY = "quiz6:' in s or 'scene6_' in s:
        errs.append("leftover quiz6 JS")
    rows = led.get(ch, [])
    if len(d["pc"]) != len(rows):
        errs.append("pc row count %d != ledger %d" % (len(d["pc"]), len(rows)))
    for i, (p, r) in enumerate(zip(d["pc"], rows)):
        if p["no"] != i:
            errs.append("pc no mismatch at %d" % i); break
        if p["text"] != r["text"] or p["spk"] != r["speaker"]:
            errs.append("row text/spk mismatch at %d" % (i + 1)); break
        if p["nvid"] != r["pc_vid"]:
            errs.append("nvid mismatch at %d" % (i + 1)); break
        native = bool(r["pc_vid"])
        if p["state"] != ("native" if native else "todo"):
            errs.append("state mismatch at %d" % (i + 1)); break
        kind = p["kind"]
        if p["mapped"] != (kind in ("line", "psych") and not native):
            errs.append("mapped mismatch at %d" % (i + 1)); break
    scenes = d.get("scenes", [])
    if not scenes:
        errs.append("no scenes")
    else:
        ps_entry = scenes[0]
        if ps_entry.get("ps_at") != 0 or ps_entry.get("ps_end") != len(d["ps"]):
            errs.append("PS entry range bad")
        if ps_entry.get("pc_end", 0) > ps_entry.get("pc_at", 0):
            errs.append("PS entry has PC range")
        exp_scenes = []
        if ch == 1000:
            exp_scenes = [("序章（实机观测）", "序章", "op_0001.tsv", 1)]
        else:
            g = groups[LB.GROUP_OF_CHAP[ch]]
            for sc in sorted(g["scenes"], key=lambda x: x["idx"]):
                if (ch != 102 and LB.GROUP_OF_CHAP[ch] in (1, 2, 3, 4, 5)
                        and LB.moved_to_0102(sc)):
                    continue
                exp_scenes.append((LB.title_note(sc), g.get("name") or "",
                                   "g%02d_s%03d.tsv" % (g["gid"], sc["idx"]), sc["idx"]))
            if ch == 102:
                for g2 in (1, 2, 3, 4, 5):
                    grp = groups[g2]
                    for sc in sorted(grp["scenes"], key=lambda x: x["idx"]):
                        if LB.moved_to_0102(sc):
                            exp_scenes.append((LB.title_note(sc), grp.get("name") or "",
                                               "g%02d_s%03d.tsv" % (grp["gid"], sc["idx"]), sc["idx"]))
        if len(scenes) - 1 != len(exp_scenes):
            errs.append("scene count %d != %d" % (len(scenes) - 1, len(exp_scenes)))
        else:
            for si, (sc, exp) in enumerate(zip(scenes[1:], exp_scenes)):
                if sc.get("title") != exp[0] or sc.get("pair") != exp[1]:
                    errs.append("scene %d expected %r/%r got %r/%r"
                                % (si + 1, exp[0], exp[1], sc.get("title"), sc.get("pair")))
                    break
        pos = 0
        # ledger is grouped by scene; compute expected ranges from ledger
        byscene = collections.OrderedDict()
        for r in rows:
            byscene.setdefault((r["scene_idx"], r["scene_title"], r["pair"]), 0)
            byscene[(r["scene_idx"], r["scene_title"], r["pair"])] += 1
        led_scenes = list(byscene.items())
        for si, (sc, (key, n)) in enumerate(zip(scenes[1:], led_scenes)):
            idx, title, pair = key
            if sc.get("title") != title:
                errs.append("scene %d title %r != %r" % (si + 1, sc.get("title"), title)); break
            if sc.get("pair") != pair:
                errs.append("scene %d pair %r != %r" % (si + 1, sc.get("pair"), pair)); break
            if sc.get("pc_at") != pos or sc.get("pc_end") != pos + n:
                errs.append("scene %d range (%r,%r) != (%d,%d)" % (si + 1, sc.get("pc_at"), sc.get("pc_end"), pos, pos + n)); break
            pos += n
        if pos != len(rows):
            errs.append("scene ranges cover %d != %d" % (pos, len(rows)))
    for k, v in d.get("pre", {}).items():
        no = int(k)
        if not (0 <= no < len(d["pc"])) or not d["pc"][no]["mapped"]:
            errs.append("pre on non-mapped row %s" % k)
        if not (isinstance(v, list) and len(v) == 2):
            errs.append("bad pre value %s" % k)
    i = s.find("<script>")
    j = s.rfind("</script>")
    js = s[i + len("<script>"):j]
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
        tf.write(js)
        tp = tf.name
    r = subprocess.run([NODE, "--check", tp], capture_output=True)
    os.unlink(tp)
    if r.returncode != 0:
        errs.append("node --check failed: " + r.stderr.decode("utf-8", "replace")[:300])
    print("%-5s scenes %3d PC %5d pre %5d %s" % (lb, max(0, len(scenes) - 1), len(d["pc"]),
                                                 len(d.get("pre", {})),
                                                 "OK" if not errs else "ERR " + "; ".join(errs)))
    if errs:
        ok = False

idx = open(os.path.join(Q9, "index.html"), encoding="utf-8").read()
for f in files:
    lb = os.path.basename(f)[:-5]
    if 'href="%s.html"' % lb not in idx:
        print("index missing link", lb)
        ok = False
print("ALL OK" if ok else "HAS ERRORS")
