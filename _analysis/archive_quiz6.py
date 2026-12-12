# -*- coding: utf-8 -*-
"""archive_quiz6.py — 把这一轮的问卷（quiz6）与答案（answers6）归档到 成果归档。

写入：
  D:\\Cyc Rose\\成果归档\\02_问卷与答案\\quiz6\\    ← _analysis\\quiz6\\*.html + 三个辅助清单
  D:\\Cyc Rose\\成果归档\\02_问卷与答案\\answers6\\  ← _answer\\quiz6\\scene6_*.tsv
  D:\\Cyc Rose\\成果归档\\02_问卷与答案\\quiz6.sha256
不覆盖旧目录（quiz3 / quiz5 / answers / answers5 保持原样）。
"""
import hashlib
import io
import os
import shutil
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
ARCH = r"D:\Cyc Rose\成果归档\02_问卷与答案"
SRC_Q = os.path.join(ROOT, "_analysis", "quiz6")
SRC_A = os.path.join(ROOT, "_answer", "quiz6")
DST_Q = os.path.join(ARCH, "quiz6")
DST_A = os.path.join(ARCH, "answers6")
EXTRA = ["inserted.tsv", "prefilled_ps.tsv", "native_dropped.txt"]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def main():
    for d in (DST_Q, DST_A):
        os.makedirs(d, exist_ok=True)
    n = 0
    for f in sorted(os.listdir(SRC_Q)):
        if not f.endswith(".html"):
            continue
        shutil.copyfile(os.path.join(SRC_Q, f), os.path.join(DST_Q, f))
        n += 1
    print("quiz6：%d 个页面" % n)
    for f in EXTRA:
        p = os.path.join(SRC_Q, f)
        if os.path.exists(p):
            shutil.copyfile(p, os.path.join(DST_Q, f))
            print("  + %s" % f)
    m = 0
    for f in sorted(os.listdir(SRC_A)):
        if not f.endswith(".tsv"):
            continue
        shutil.copyfile(os.path.join(SRC_A, f), os.path.join(DST_A, f))
        m += 1
    print("answers6：%d 个答案文件" % m)

    lines = []
    for d, tag in ((DST_Q, "quiz6"), (DST_A, "answers6")):
        for f in sorted(os.listdir(d)):
            p = os.path.join(d, f)
            if os.path.isfile(p):
                lines.append("%s  %s/%s" % (sha(p), tag, f))
    io.open(os.path.join(ARCH, "quiz6.sha256"), "w", encoding="utf-8", newline="\n").write(
        "# quiz6 问卷与 answers6 答案（2026-12-12）\n" + "\n".join(lines) + "\n")
    print("写出 quiz6.sha256（%d 个文件）" % len(lines))
    for d in (DST_Q, DST_A):
        tot = sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d))
        print("  %-62s %6d 个文件  %.1f MB" % (d, len(os.listdir(d)), tot / 1e6))


main()
