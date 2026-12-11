#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""记录号第二步的判读：从 JPVoice.log 里找"当前读到脚本第几条"的游标。

探针（ini: recprobe=1）会写这些记录：
    RECTBL  行表：t/h/count/data（128 字节一格）
    RECPOS  窗口里某个索引（+0x20C）
    COMPOSE 每次文本合成：src=原始台词指针、ret=调用点、a1..a4
    CMPTXT  同一条的台词（UTF-8）
    RECMAT  在 128 字节行表里按原文找格号（n=命中数，a/b/c=前三格）
    RECBASE 基址候选：off=窗口对象里的偏移、base=指针、slot1024=(src-base)/1024
    WDIFF   每行一次的窗口对象差分：off=偏移 old=旧值 new=新值（arg=new-old）

用法：
    python _analysis/rec_probe_report.py [日志路径]
"""

import os
import re
import sys

REC = re.compile(r"^(?P<ms>\d+)\t(?P<kind>[A-Z0-9\-]+)\t(?P<arg>-?\d+)\t(?P<rest>.*)$", re.S)
WDIFF_KV = re.compile(r"off=([0-9A-Fa-f]+) old=([0-9A-Fa-f]+) new=([0-9A-Fa-f]+)")
REMBASE_KV = re.compile(r"off=([0-9A-Fa-f]+) base=([0-9A-Fa-f]+) d=(\d+) slot128=(-?\d+) slot1024=(-?\d+)")
RECMAT_KV = re.compile(r"n=(\d+) a=(-?\d+) b=(-?\d+) c=(-?\d+) src=([0-9A-Fa-f]+)")
COMPOSE_KV = re.compile(r"src=([0-9A-Fa-f]+) d=(-?\d+) ret=([0-9A-Fa-f]+) a1=(-?\d+) a2=(-?\d+) a3=(-?\d+) a4=(-?\d+) self=([0-9A-Fa-f]+)")


def read_log(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8", "cp932", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", "replace")


def parse(path):
    lines = []          # 每个元素 = 一条"画面上的行"及其差分
    cur = None
    tbl = None
    composes = []
    recmats = []
    for s in read_log(path).splitlines():
        m = REC.match(s)
        if not m:
            continue
        kind, arg, rest = m.group("kind"), int(m.group("arg")), m.group("rest")
        if kind == "RECTBL":
            tbl = rest
        elif kind == "LINE":
            cur = dict(text=rest, ms=int(m.group("ms")), diffs=[], slot1024=None,
                       slot128=None, recmat=None)
            lines.append(cur)
        elif kind in ("WDIFF", "SDIFF") and cur is not None:
            mm = WDIFF_KV.search(rest)
            if mm:
                cur["diffs"].append((int(mm.group(1), 16),
                                     int(mm.group(2), 16), int(mm.group(3), 16)))
        elif kind == "RECBASE" and cur is not None:
            mm = REMBASE_KV.search(rest)
            if mm:
                cur["slot128"] = int(mm.group(4))
                cur["slot1024"] = int(mm.group(5))
        elif kind == "RECMAT" and cur is not None:
            mm = RECMAT_KV.search(rest)
            if mm:
                cur["recmat"] = (int(mm.group(1)), int(mm.group(2)), int(mm.group(3)),
                                 int(mm.group(4)))
                recmats.append(cur["recmat"])
        elif kind == "COMPOSE":
            mm = COMPOSE_KV.search(rest)
            if mm:
                composes.append(dict(ms=int(m.group("ms")), slot=arg,
                                     src=int(mm.group(1), 16),
                                     ret=int(mm.group(3), 16),
                                     a1=int(mm.group(4)), a2=int(mm.group(5)),
                                     a3=int(mm.group(6)), a4=int(mm.group(7))))
    return tbl, lines, composes, recmats


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.environ.get("TEMP", "."), "JPVoice.log")
    if not os.path.exists(path):
        print("找不到日志：%s" % path)
        return 2
    tbl, lines, composes, recmats = parse(path)
    print("日志：%s" % path)
    print("行表：%s" % (tbl or "（没有 RECTBL 记录）"))
    print("LINE %d 条 / COMPOSE %d 条 / RECMAT %d 条" % (len(lines), len(composes), len(recmats)))

    # ---- 1. 调用点分布：哪些 ret 是对白，哪些是菜单 ----
    byret = {}
    for c in composes:
        byret.setdefault(c["ret"], []).append(c)
    print("\n== 合成调用点分布（ret = 调用点 RVA）==")
    for ret, cs in sorted(byret.items(), key=lambda kv: -len(kv[1]))[:8]:
        print("  ret=%06X  %4d 次   a2 取值:%s" % (
            ret, len(cs), sorted({c["a2"] for c in cs})[:5]))

    # ---- 2. 128 字节行表的命中情况 ----
    if recmats:
        hit = sum(1 for r in recmats if r[0] > 0)
        print("\n== 行表命中 ==\n  %d/%d 条命中（n>0），唯一命中 %d 条，多条命中 %d 条" % (
            hit, len(recmats),
            sum(1 for r in recmats if r[0] == 1),
            sum(1 for r in recmats if r[0] > 1)))

    # ---- 3. 窗口对象差分：找"每行 +1"的字段 ----
    series = {}
    for i, ln in enumerate(lines):
        for off, old, new in ln["diffs"]:
            series.setdefault(off, {})[i] = new
    print("\n== 窗口对象里会变的字段（按变化次数排序）==")
    cands = []
    for off, vals in series.items():
        idx = sorted(vals)
        seq = [vals[i] for i in idx]
        n = len(seq)
        if n < 3:
            continue
        inc1 = sum(1 for a, b in zip(seq, seq[1:]) if b - a == 1)
        cands.append((off, n, seq, inc1))
    cands.sort(key=lambda t: -t[1])
    for off, n, seq, inc1 in cands[:12]:
        tag = "  <= 每行 +1，像游标" if inc1 >= max(2, n - 2) else ""
        print("  off=%03X 变化%2d次  %s%s" % (
            off, n, " ".join("%X" % v for v in seq[:14]), tag))

    # ---- 4. 每行明细 ----
    print("\n== 每行明细（前 40 行）==")
    for i, ln in enumerate(lines[:40]):
        txt = ln["text"][:22]
        s1024 = "-" if ln["slot1024"] is None else str(ln["slot1024"])
        rm = "-" if not ln["recmat"] else "n=%d a=%d b=%d" % ln["recmat"][:3]
        print("  %2d ms=%-7d slot1024=%-5s %-12s %s" % (i, ln["ms"], s1024, rm, txt))
    return 0


if __name__ == "__main__":
    sys.exit(main())
