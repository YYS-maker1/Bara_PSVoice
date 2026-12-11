# -*- coding: utf-8 -*-
"""gen_test_chvol.py - 生成"临时"角色表，用来验证「人物別音量」是否真的作用到补丁语音。

背景：序章里补丁语音的 id 都是 3102/2202/3202/m4 这类路人（親衛隊・子供），
本来就不该受 8 个主角的音量影响，因此没法在序章直接看到效果。
这个脚本把这几类 id 临时映射到 0 号（薫），只为跑通验证，不作为发布物。

输出：_analysis/_test_chvol.chara（与 JPVoice.chara 同样的三列，按 id 排序 ——
DLL 是**二分查找**，必须先排序。）
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
SRC = os.path.join(ROOT, "JPVoice.chara")
IDX = os.path.join(ROOT, "_analysis", "id_dur.tsv")
OUT = os.path.join(ROOT, "_analysis", "_test_chvol.chara")

PREF_FORCE = ("3102", "2202", "3202", "1102", "1103", "m4")


def main():
    rows = {}
    order = []
    with io.open(SRC, "r", encoding="utf-8", errors="replace") as f:
        for ln in f:
            ln = ln.rstrip("\n")
            if not ln or ln.startswith("#"):
                continue
            p = ln.split("\t")
            if len(p) < 2:
                continue
            if p[0] not in rows:
                order.append(p[0])
            rows[p[0]] = ln

    added = 0
    with io.open(IDX, "r", encoding="utf-8", errors="replace") as f:
        for ln in f:
            if ln.startswith("id\t"):
                continue
            p = ln.rstrip("\n").split("\t")
            if len(p) < 2:
                continue
            vid = p[0]
            if not vid.startswith(PREF_FORCE):
                continue
            if vid in rows:
                continue
            rows[vid] = "%s\t0\tTEST" % vid
            order.append(vid)
            added += 1

    order.sort()
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("# TEST ONLY - 把路人类 id 临时归到 0 号角色，用于验证人物別音量\n")
        for vid in order:
            f.write(rows[vid] + "\n")
    print("orig ids=%d  added=%d  total=%d -> %s" % (len(order) - added, added, len(order), OUT))


main()
