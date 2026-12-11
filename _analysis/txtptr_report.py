#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""记录号（脚本记录）第一步的判读工具：读 JPVoice.log 里的 TXTPTR 记录。

背景
----
现在语音是靠"屏幕上画出来的文字"去 JPVoice.map 里查的，文本不唯一就会误配。
要改成"按 (章, 记录号) 查表"，第一步必须先确认：引擎交给 TextOutA 的那个
LPCSTR 指针，到底是不是指向脚本缓冲区里那一行的起点。

DLL 现在每吐一行会多记一条：
    TXTPTR  <与上一条的差>   L=<图层> y=<基线> n=<utf8字节> p=<首字指针> e=<末字指针> cb=<那一调用的字节数>
和同一行的 LINE 记录紧挨着。

用法
----
    python _analysis/txtptr_report.py                 # 读 %TEMP%\\JPVoice.log
    python _analysis/txtptr_report.py <日志路径>

判据（脚本会自动给结论）
------------------------
成立：p 单调递增，且相邻差值多在几十到几千字节（像脚本记录）
作废：p 反复出现同一个值（引擎每行都用同一块暂存缓冲）
      或者差值基本是个位数（每一调用的指针就在字符串里按字符走）
      或者忽正忽负乱跳
"""

import os
import re
import statistics
import sys

REC = re.compile(r"^(?P<ms>\d+)\t(?P<kind>[A-Z0-9\-]+)\t(?P<arg>-?\d+)\t(?P<rest>.*)$", re.S)
MOD_KV = re.compile(r"base=([0-9A-Fa-f]+) size=([0-9A-Fa-f]+)")
# L/y/n/cb 是十进制，p/e 是十六进制 —— 分开解析，别混
TT_KV = re.compile(r"L=(-?\d+) y=(-?\d+) n=(-?\d+) p=([0-9A-Fa-f]+) e=([0-9A-Fa-f]+) cb=(-?\d+)")


def read_log(path):
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8", "cp932", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", "replace")


def parse(path):
    """returns (module_base, module_size, records)

    records: list of dict(chapter, ms, p, e, n, y, layer, cb, text)
    """
    base = size = 0
    chap = 0
    text = ""
    out = []
    textptr_ok = None
    for line in read_log(path).splitlines():
        m = REC.match(line)
        if not m:
            continue
        kind = m.group("kind")
        rest = m.group("rest")

        if kind == "TEXT-PTR":
            textptr_ok = "ok" in rest
        elif kind == "MOD":
            mm = MOD_KV.search(rest)
            if mm:
                base = int(mm.group(1), 16)
                size = int(mm.group(2), 16)
        elif kind == "CHAP":
            try:
                chap = int(m.group("arg"))
            except ValueError:
                chap = 0
        elif kind == "LINE":
            text = rest
        elif kind == "TXTPTR":
            mm = TT_KV.search(rest)
            if not mm:
                continue
            out.append(dict(chapter=chap, ms=int(m.group("ms")),
                            layer=int(mm.group(1)), y=int(mm.group(2)),
                            n=int(mm.group(3)), p=int(mm.group(4), 16),
                            e=int(mm.group(5), 16), cb=int(mm.group(6)),
                            text=text))
    return base, size, textptr_ok, out


def region(p, base, size):
    if base and size and base <= p < base + size:
        return "exe"
    if p < 0x10000:
        return "low"
    if p < 0x00400000:
        return "heap/stack"
    if base and p >= base:
        return "above-exe"
    return "other"


def fmt_delta(d):
    if d is None:
        return "  -"
    return "%+6d" % d


def chapter_table(recs):
    """每章一行统计"""
    rows = []
    by = {}
    for r in recs:
        by.setdefault(r["chapter"], []).append(r)
    for ch in sorted(by):
        rs = by[ch]
        ps = [r["p"] for r in rs]
        deltas = [b - a for a, b in zip(ps, ps[1:])]
        same = sum(1 for d in deltas if d == 0)
        mono = sum(1 for d in deltas if d > 0)
        neg = sum(1 for d in deltas if d < 0)
        small = sum(1 for d in deltas if 0 < d <= 16)
        mid = sum(1 for d in deltas if 64 <= d <= 8192)
        n = max(1, len(deltas))
        rows.append(dict(
            ch=ch, n=len(rs), uniq=len(set(ps)),
            adv=max(ps) - min(ps), lo=min(ps), hi=max(ps),
            same=same / n, mono=mono / n, neg=neg / n,
            small=small / n, mid=mid / n,
            med=statistics.median(deltas) if deltas else 0,
            dmin=min(deltas) if deltas else 0,
            dmax=max(deltas) if deltas else 0,
        ))
    return rows


def verdict(recs, rows):
    """returns (中文结论, ASCII 标记, 理由列表)"""
    if not recs:
        return "数据不足", "LOW-DATA", ["日志里没有 TXTPTR 记录：确认用的是新 JPShim.dll + 新 JPVoice.dll，verbose=1"]
    if len(recs) < 20:
        return "数据不足", "LOW-DATA", ["TXTPTR 只有 %d 条，至少走 20 行再判" % len(recs)]

    ps = [r["p"] for r in recs]
    deltas = [b - a for a, b in zip(ps, ps[1:])]
    n = max(1, len(deltas))
    same = sum(1 for d in deltas if d == 0) / n
    mono = sum(1 for d in deltas if d > 0) / n
    neg = sum(1 for d in deltas if d < 0) / n
    small = sum(1 for d in deltas if 0 < d <= 16) / n
    mid = sum(1 for d in deltas if 64 <= d <= 8192) / n
    zeros = sum(1 for p in ps if p == 0)

    why = []
    if zeros:
        why.append("有 %d 条 p=0（没取到指针）" % zeros)
    if len(set(ps)) == 1:
        return "作废", "REC-DEAD", ["所有行都是同一个指针 %08X：引擎每行都复用同一块缓冲" % ps[0]]
    if same >= 0.5:
        return "作废", "REC-DEAD", why + ["%.0f%% 的行与上一行指针相同：同一块暂存缓冲反复用" % (same * 100)]
    if small >= 0.5:
        return "作废", "REC-DEAD", why + ["%.0f%% 的相邻差是 1..16 字节：指针在字符串里按字符走，是打印用的临时缓冲" % (small * 100)]
    if mono >= 0.85 and mid >= 0.50:
        return "成立", "REC-OK", why + ["%.0f%% 相邻递增、%.0f%% 的步长在 64..8192 字节：它指向脚本缓冲区，按记录推进" % (mono * 100, mid * 100)]
    if mono >= 0.85:
        return "成立(步长待查)", "REC-MAYBE", why + ["%.0f%% 相邻递增，但只有 %.0f%% 的步长像记录长度（中位 %d）" % (mono * 100, mid * 100, statistics.median(deltas))]
    if neg >= 0.30:
        return "作废", "REC-DEAD", why + ["%.0f%% 的相邻差是负的：指针乱跳" % (neg * 100)]
    return "不确定", "REC-UNKNOWN", why + ["单调 %.0f%%、小步 %.0f%%、记录步长 %.0f%%、负跳 %.0f%%" % (mono * 100, small * 100, mid * 100, neg * 100)]


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.environ.get("TEMP", "."), "JPVoice.log")
    if not os.path.exists(path):
        print("找不到日志：%s" % path)
        return 2

    base, size, textptr_ok, recs = parse(path)
    print("日志：%s" % path)
    print("主模块：base=%08X size=%X" % (base, size) if base else "主模块：日志里没有 MOD 记录")
    print("TEXT-PTR：%s" % ("ok" if textptr_ok else "缺失（JPShim.dll 是旧版？）" if textptr_ok is False else "没记录"))
    print("TXTPTR 记录：%d 条，涉及章节：%s" % (
        len(recs), ", ".join(str(c) for c in sorted(set(r["chapter"] for r in recs))) or "-"))
    if not recs:
        print("\n结论：数据不足")
        return 1

    print("\n== 每章统计 ==")
    print(" 章   条数  唯一p      区间               跨度     同值   递增   小步(1-16)  记录步(64-8k)  中位差")
    rows = chapter_table(recs)
    for r in rows:
        print(" %3d %5d %6d  %08X-%08X %8X %5.0f%% %5.0f%% %8.0f%% %10.0f%% %9d" % (
            r["ch"], r["n"], r["uniq"], r["lo"], r["hi"], r["adv"],
            r["same"] * 100, r["mono"] * 100, r["small"] * 100, r["mid"] * 100, r["med"]))

    print("\n== 地址落在哪 ==")
    seen = {}
    for r in recs:
        seen[region(r["p"], base, size)] = seen.get(region(r["p"], base, size), 0) + 1
    for k, v in sorted(seen.items(), key=lambda kv: -kv[1]):
        print("  %-12s %5d 条" % (k, v))

    v, code, why = verdict(recs, rows)
    print("\n== 结论：%s (%s) ==" % (v, code))
    for w in why:
        print("  - " + w)

    print("\n== 前 25 条明细 ==")
    prev = None
    for i, r in enumerate(recs[:25]):
        d = None if prev is None else r["p"] - prev
        txt = r["text"][:28]
        print("  %2d ch%-3d %08X %s  n=%-3d y=%-4d L=%d cb=%d  %s" % (
            i, r["chapter"], r["p"], fmt_delta(d), r["n"], r["y"], r["layer"], r["cb"], txt))
        prev = r["p"]

    # 同一条 LINE 被重复画出来时 p 会重复出现，这里单独给个数
    dup = sum(1 for a, b in zip(recs, recs[1:]) if a["p"] == b["p"] and a["text"] == b["text"])
    if dup:
        print("\n注意：有 %d 条记录是同一行文字重复出现（引擎重画同一行），判读时按第一次算" % dup)
    return 0


if __name__ == "__main__":
    sys.exit(main())
