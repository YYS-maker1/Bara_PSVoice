# -*- coding: utf-8 -*-
"""_rectest_check.py — 开游戏之前，用 JPVoice.dll 自己的识别器离线核对新数据表。

做法：
  1. 从 quiz6 页面 + 新答案里抽 N 行（默认每 10 行取 1，外加几处已知难点），
     把它们的正文按 cp932 写成一行一行；
  2. 跑 _jp\\out\\Rectest.exe（它加载 JPVoice.dll，调 JpVoice_RecTest，结果写 %TEMP%\\JPVoice.log）；
  3. 解析日志里的 REC2 行，比对"识别的 (章,条号) / 语音ID"是否等于答案。

用法：py _analysis\\re\\_rectest_check.py [每N行取1] [章...]
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
QUIZ = os.path.join(AN, "quiz6")
ANS = os.path.join(ROOT, "_answer", "quiz6")
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
EXE = os.path.join(ROOT, "_Rectest.exe")
if not os.path.exists(EXE):                 # 必须和 JPVoice.dll / 数据表同目录
    EXE = os.path.join(ROOT, "_jp", "out", "Rectest.exe")
CHS = ["0102", "0103", "0104", "0105", "0106", "0107",
       "0304", "0305", "0306", "0307", "0405", "0406", "0407",
       "0506", "0507", "0607"]
STEP = int(sys.argv[1]) if len(sys.argv) > 1 else 10


def page(ch):
    h = io.open(os.path.join(QUIZ, ch + ".html"), encoding="utf-8").read()
    return json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))


def main():
    # 期望表：喂进去的第 i 行 → (章, 条号, 期望 vid)。必须**按章、按行号单调**喂，
    # 因为 DLL 的识别器带"本章最近条号"游标，倒着喂会被当成重复行拒掉。
    picks = []                      # (章序, 章, 行号)
    for ci, ch in enumerate(CHS):
        d = page(ch)
        for line in io.open(os.path.join(ANS, "scene6_%s.tsv" % ch), encoding="utf-8"):
            c = line.rstrip("\n").split("\t")
            if len(c) >= 11 and c[3].isdigit() and c[5].strip().isdigit():
                no = int(c[3])
                if (no - 1) % STEP == 0:
                    picks.append((ci, ch, no))
    # 已知难点：0102「先生……？」两处、0104「それにしても驚いたなあ」、0102 行491「…………」
    for ch, no in [("0102", 532), ("0102", 2338), ("0104", 313), ("0102", 491)]:
        picks.append((CHS.index(ch), ch, no))
    picks.sort()

    feed, want = [], []
    for ci, ch, no in picks:
        d = page(ch)
        vid = None
        for line in io.open(os.path.join(ANS, "scene6_%s.tsv" % ch), encoding="utf-8"):
            c = line.rstrip("\n").split("\t")
            if len(c) >= 11 and c[3].isdigit() and int(c[3]) == no:
                vid = c[7].strip()
                break
        if vid is None:
            continue
        feed.append((ch, no, d["pc"][no - 1]["text"]))
        want.append((int(ch), no - 1, vid or "-"))
    print("喂 %d 行" % len(feed))

    src = os.path.join(os.environ["TEMP"], "_rectest_in.txt")
    with open(src, "wb") as f:
        for _ch, _no, t in feed:
            # 行内的折行去掉（DLL 归一化本来也去空白），保证"一行 = 一条记录"
            f.write(t.replace("\n", "").replace("\r", "").encode("cp932", "replace") + b"\r\n")
    if os.path.exists(LOG):
        shutil.move(LOG, LOG + ".bak-rectest-" + time.strftime("%Y%m%d-%H%M%S"))
    r = subprocess.run([EXE, src], capture_output=True, text=True, errors="replace")
    print((r.stdout or "").strip())
    if r.returncode != 0:
        print(r.stderr[:400])
        return
    got = []
    for line in io.open(LOG, encoding="utf-8", errors="replace"):
        if "\tREC2\t" in line or "\tREC2B\t" in line:
            m = re.search(r"chap=(\d+) rec=(\d+) vid=(\S+)", line)
            if m:
                got.append((int(m.group(1)), int(m.group(2)), m.group(3)))
    print("日志里 REC2 行 %d 条" % len(got))
    ok = bad = 0
    bads = []
    for i, (w, g) in enumerate(zip(want, got)):
        if w[0] == g[0] and w[1] == g[1] and (w[2] == g[2] or w[2] == "-"):
            ok += 1
        else:
            bad += 1
            if len(bads) < 12:
                bads.append((i, feed[i][2][:40].replace("\n", "⏎"), w, g))
    print("一致 %d / %d，不一致 %d" % (ok, len(want), bad))
    if len(got) != len(want):
        print("  !! 日志条数 %d ≠ 期望条数 %d" % (len(got), len(want)))
    for i, t, w, g in bads:
        print("  ✗ 第%d行 %s\n      期望 (章%d 条%d %s)  实得 (章%d 条%d %s)"
              % (i + 1, t, w[0], w[1], w[2], g[0], g[1], g[2]))


main()
