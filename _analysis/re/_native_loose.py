"""_native_loose.py — 对比 native_map 的"严格/宽松"两种判定，并用"id 前缀是否对得上说话人"来验宽松版靠不靠谱。

用法：
    py _analysis\\re\\_native_loose.py [章]
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, r"D:\Cyc Rose\Bara_re\_analysis")
import quiz_build as qb          # noqa: E402
import quiz6_build as q6         # noqa: E402

ROOT = r"D:\Cyc Rose\Bara_re"
PREF = {"ka": "要", "kn": "要", "mi": "幹彦", "m1": "幹彦", "az": "あずさ", "a1": "あずさ",
        "ho": "抱月", "h1": "抱月", "sh": "繁", "h2": "繁", "ma": "真弓", "my": "真弓",
        "mt": "光伸", "mn": "光伸", "nr": "憲実", "nz": "憲実"}


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    qb.spt_records = q6.spt_records_v3
    tab = qb.ps_records()
    names = qb.ps_speakers(tab)
    for f in sorted(os.listdir(os.path.join(ROOT, "_analysis", "quiz6"))):
        if not f.endswith(".html") or f == "index.html":
            continue
        ch = f[:-5]
        if only and ch != only:
            continue
        units = q6.chapter_units(ch, names)
        strict = qb.native_map(ch, units, tab)
        loose = qb.native_map(ch, units, tab, loose=True)
        dial = [u for u in units if u["kind"] in ("line", "psych")]
        flip = [u for u in dial if u["no"] in loose and u["no"] not in strict]
        good = bad = 0
        mism = []
        for u in flip:
            want = PREF.get(loose[u["no"]][:2])
            if want is None:
                good += 1                      # 非角色前缀（ev/ed…）不算错
            elif u["speaker"] and u["speaker"] == want:
                good += 1
            elif not u["speaker"]:
                good += 1                      # 认不出说话人，不判
            else:
                bad += 1
                mism.append((u["no"] + 1, u["speaker"], loose[u["no"]], u["text"][:30]))
        print("%-6s 台词行 %4d｜严格 %4d｜宽松 %4d｜多判 %4d（说话人对得上 %d / 对不上 %d）"
              % (ch, len(dial), len(strict), len(loose), len(flip), good, bad))
        for m in mism[:3]:
            print("      行%-5d 说话人 %-5s 判成 %-9s %s" % m)


main()
