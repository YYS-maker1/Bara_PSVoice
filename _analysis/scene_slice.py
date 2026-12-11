"""scene_slice.py — 把一章切成"场景"，并统计每个场景两侧的台词数（先做样例验证）。

做法：
  1) 场景锚点来自 scene_anchor_rev.tsv（PC 场景 → 章 + rec）；
  2) 同章场景按 rec 排序，区间 = [本场景 rec, 下一场景 rec)；
  3) PS 侧台词 = vmc_pairs 里该章 rec 落在区间的记录（带 voice_id）；
  4) PC 侧台词 = 跑 JVTest 得到"PC 显示行 → 命中的 rec"，落在区间的那些行。

用法: python _analysis/scene_slice.py 0103
"""
import collections
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
SPT = os.path.join(ROOT, "spt")
JVTEST = os.path.join(ROOT, "JVTest.exe")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp"), "JPVoice.log")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fffA-Za-zＡ-Ｚａ-ｚ]{1,8}$")


def extract_texts(path):
    b = bytes(v ^ 0xFF for v in open(path, "rb").read())
    out, i, n = [], 0, len(b)
    while i < n:
        if b[i] in (0x0D, 0x0A) or b[i] >= 0x80 or 0x20 <= b[i] < 0x7F:
            j = i
            while j < n and (b[j] in (0x0D, 0x0A) or b[j] >= 0x80 or 0x20 <= b[j] < 0x7F):
                j += 1
            seg = b[i:j]
            if len(seg) >= 12 and b"\r\n" in seg:
                try:
                    t = seg.decode("cp932")
                except Exception:
                    t = None
                if t and re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", t):
                    k = t.find("\r\n")
                    if k > 0 and not re.fullmatch(r"[\u3040-\u30ff\u4e00-\u9fffA-Za-z]{1,6}", t[:k]):
                        t = t[k:]
                    out.append(t)
            i = j
        i += 1
    return out


def pc_lines(ch):
    p = os.path.join(SPT, "%s.spt" % ch)
    out = []
    for t in extract_texts(p):
        for part in t.split("\r\n"):
            s = part.strip()
            if s:
                out.append(s)
    return out


def run(ch, feed):
    if os.path.exists(LOG):
        os.remove(LOG)
    fp = os.path.join(A, "eval", "slice_%s.txt" % ch)
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    open(fp, "w", encoding="utf-8", newline="\n").write("\n".join(feed) + "\n")
    subprocess.run([JVTEST, "-c", str(int(ch)), fp], cwd=ROOT, capture_output=True)
    pairs, acc = [], []
    for line in open(LOG, encoding="utf-8", errors="replace"):
        if not line or line[0] == "#":
            continue
        f = line.rstrip("\r\n").split("\t")
        if len(f) < 4:
            continue
        if f[1] == "SELF":
            acc.append(f[3])
            if len(acc) > 12:
                acc = acc[-12:]
        elif f[1] in ("AV-DRY", "AV-PLAY"):
            rec = int(f[2]) if f[2].lstrip("-").isdigit() else -1
            pairs.append(("".join(acc), rec))
            acc = []
    return pairs


def main():
    ch = sys.argv[1] if len(sys.argv) > 1 else "0103"
    # 场景锚点
    sc = collections.defaultdict(list)
    for r in open(os.path.join(A, "scene_anchor_rev.tsv"), encoding="utf-8"):
        p = r.rstrip("\n").split("\t")
        if len(p) < 8 or p[0] == "pair":
            continue
        if p[5] == ch and p[6]:
            sc[p[5]].append((int(p[6]), p[0], p[2]))
    # PS 记录
    ps = collections.defaultdict(list)
    for line in open(os.path.join(A, "vmc_pairs.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file":
            continue
        if p[0] == ch and p[4]:
            ps[ch].append((int(p[1]), p[4], p[6].replace("\\n", "\n")))
    recs = sorted(ps[ch])
    scenes = sorted(set(sc[ch]))
    print("章 %s：场景 %d 个，PS 有语音记录 %d 条" % (ch, len(scenes), len(recs)))
    # PC 侧：跑一次 JVTest
    pairs = run(ch, pc_lines(ch))
    print("PC 侧匹配到 %d 处语音" % len(pairs))
    bounds = [s[0] for s in scenes] + [10 ** 9]
    for i, (rec, pair, title) in enumerate(scenes):
        lo, hi = bounds[i], bounds[i + 1]
        n_ps = sum(1 for r in recs if lo <= r[0] < hi)
        n_pc = sum(1 for t, r in pairs if lo <= r < hi)
        print("  rec %6d..%-6d  PS %3d 条  PC %3d 处  %s / %s" %
              (lo, hi if hi < 10 ** 9 else -1, n_ps, n_pc, pair, title[:24]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
