# -*- coding: utf-8 -*-
"""quiz9 产物自检：结构/来源一致 + JS 语法（node --check）。"""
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
Q7 = os.path.join(A, "quiz7")
NODE = r"C:\Users\Cecil\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe"


def parse(path):
    s = open(path, encoding="utf-8").read()
    m = re.search(r"const DATA\s*=\s*", s)
    d, end = json.JSONDecoder().raw_decode(s[m.end():])
    return s, d, m, end


obs = collections.defaultdict(list)
sys.path.insert(0, A)
import quiz9_all_build as _q9
obs = _q9.load_obs()      # 与构建同一套读取（含序章首句补丁）

files = sorted(f for f in glob.glob(os.path.join(Q9, "*.html")) if not f.endswith("index.html"))
ok = True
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
    if len(d["pc"]) != len(obs[ch]):
        errs.append("pc row count %d != obs %d" % (len(d["pc"]), len(obs[ch])))
    # rows match observation
    for p, r in zip(d["pc"], obs[ch]):
        if p["text"] != r[4] or p["spk"] != r[3]:
            errs.append("row text/spk mismatch at %s" % p["no"]); break
        if p["nvid"] != r[5]:
            errs.append("nvid mismatch at %s" % p["no"]); break
        if p["state"] != ("native" if r[5] else "todo"):
            errs.append("state mismatch at %s" % p["no"]); break
        if p["mapped"] != (p["kind"] in ("line", "psych") and not r[5]):
            errs.append("mapped mismatch at %s" % p["no"]); break
    for k, v in d["pre"].items():
        no = int(k)
        if not (0 <= no < len(d["pc"])) or not d["pc"][no]["mapped"]:
            errs.append("pre on non-mapped row %s" % k)
        if not (isinstance(v, list) and len(v) == 2):
            errs.append("bad pre value %s" % k)
    if 'const KEY = "quiz6:' in s or 'scene6_' in s:
        errs.append("leftover quiz6/scene6_ JS")
    if 'const KEY = "quiz9:"' not in s or 'scene9_' not in s:
        errs.append("namespace not switched")
    # JS syntax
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
    pre_n = len(d["pre"])
    print("%-5s PS %4d PC %5d pre %5d %s" % (lb, len(d["ps"]), len(d["pc"]), pre_n,
                                             "OK" if not errs else "ERR " + "; ".join(errs)))
    if errs:
        ok = False

# index link check
idx = open(os.path.join(Q9, "index.html"), encoding="utf-8").read()
for f in files:
    lb = os.path.basename(f)[:-5]
    if 'href="%s.html"' % lb not in idx:
        print("index missing link", lb); ok = False
print("ALL OK" if ok else "HAS ERRORS")
