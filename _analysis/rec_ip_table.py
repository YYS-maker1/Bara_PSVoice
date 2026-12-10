#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 VMIP 日志里的 (IP, 折行文本) 拼回整句，和剧本对一遍，产出 (章, IP) → 语音。

用法：
    python _analysis/rec_ip_table.py [日志] [--out 文件]

日志里每画一行就有一条 LINE + 紧跟着一条 VMIP（IP 是脚本虚拟机的位置）。
引擎把一句剧本拆成 1~3 行画出来，所以先把相邻的几行拼起来，
再去 jpvoice_map.tsv（file/rec/voice_id/text，PS2 侧整句）里找。
拼合时两边都去掉 ○ 省略号/破折号和空白 —— 引擎画的时候会把「……」吃掉。
"""

import os
import re
import sys

ROOT = r"D:\Cyc Rose\Bara_re"
REC = re.compile(r"^(\d+)\t([A-Z0-9\-]+)\t(-?\d+)\t(.*)$")

DROP = set("\u2026\u2015\u2014\u2010\uff0d")          # … ― — ‐ －
SPACE = set(" \t\r\n\u3000")


_END_CACHE = {}


def spt_end(chapter):
    """章号 → 脚本 end（= spt 文件长度/4）。游戏里 [vm+0x90C] 就是这个数，
    比章号可靠：活动写真那条路不开 spt 文件、没有章号，但 end 照样有。"""
    if chapter in _END_CACHE:
        return _END_CACHE[chapter]
    p = ROOT + r"\spt\%s.spt" % chapter
    v = os.path.getsize(p) // 4 if os.path.exists(p) else 0
    _END_CACHE[chapter] = v
    return v


def norm(s):
    out = []
    for ch in s:
        if ch in DROP or ch in SPACE:
            continue
        out.append(ch)
    return "".join(out)


def load_map():
    """优先用人工核对过的答案表 `_answer\\scene_*.tsv`：
         chapter scene pair pc_no pc_text ps_num ps_rec ps_vid ps_text score speaker
       pc_text 就是 PC 剧本里的原句（和引擎画出来的同一份），ps_vid 是原版语音 ID。
       另外把 jpvoice_map.tsv 也并进去（jpvoice_map 的文本来自 PS2 vmc，
       措辞可能和 PC 版不同，命中率低一些，但覆盖面大）。"""
    idx = {}
    name_re = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fff]{1,6}(?=「|『)")

    import glob
    for f in sorted(glob.glob(ROOT + r"\_answer\scene_*.tsv")):
        chap = os.path.basename(f)[6:10]
        with open(f, encoding="utf-8", errors="replace") as fh:
            fh.readline()
            for line in fh:
                c = line.rstrip("\n").split("\t")
                if len(c) < 9:
                    continue
                pc_no, pc_text, ps_rec, ps_vid = c[3], c[4], c[6], c[7]
                if not pc_text:
                    continue
                txt = pc_text.replace("⏎", "")
                for k in {norm(txt), norm(name_re.sub("", txt))}:
                    if len(k) >= 2:
                        idx.setdefault(k, []).append(
                            (chap, int(ps_rec or 0), ps_vid, txt, int(pc_no or 0)))

    with open(ROOT + r"\_analysis\jpvoice_map.tsv", encoding="utf-8", errors="replace") as f:
        f.readline()
        for line in f:
            c = line.rstrip("\n").split("\t")
            if len(c) < 9 or not c[3]:
                continue
            f_, rec, vid = c[0], c[1], c[3]
            key, text = c[7], c[8].replace("\\n", "")
            body = name_re.sub("", text)
            for k in {norm(key), norm(text), norm(body)}:
                if len(k) >= 2:
                    idx.setdefault(k, []).append((f_, int(rec), vid, text, 0))
    return idx


def load_log(path, want_end=0):
    """返回按时间顺序的 [((end, ip), text)]。
    - VMIP：旧格式（只看"最后进过的那个 VM"），end 记 0；
    - VMSTATE：新格式，一行里每台 VM 一条，带 end —— 用 want_end 挑出"跑剧情的那台"。
    同一个 (end, ip) 会连续出现好几行（同一条记录折成几行画），调用方按它分组。"""
    rows = []
    cur = None
    for s in open(path, encoding="utf-8", errors="replace"):
        m = REC.match(s.rstrip("\n"))
        if not m:
            continue
        k, arg, rest = m.group(2), int(m.group(3)), m.group(4)
        if k == "LINE":
            cur = rest
        elif k == "VMIP" and cur is not None:
            if not want_end:
                rows.append(((0, arg), cur))
            cur = None
        elif k == "VMSTATE" and cur is not None:
            dd = dict(re.findall(r"(\w+)=(\S+)", rest))
            if dd.get("end") is None:
                continue
            e = int(dd["end"], 16)
            if e != want_end:
                continue
            rows.append(((e, arg), cur))
            cur = None
    return rows


def merge(frags):
    """同一个 IP 下的几段文本合成一句。引擎会把同一句重复画出来
    （一次只有台词、一次带名字牌），所以遇到"包含"关系时取更完整的那份，
    真正接续的（谁都不包含谁）才拼起来。"""
    out = ""
    for t in frags:
        if not out:
            out = t
            continue
        a, b = norm(out), norm(t)
        if b in a:
            continue
        if a in b:
            out = t
            continue
        out += t
    return out


def group_by_ip(rows):
    """连续的同一个 IP 归成一条记录；文本按出现顺序合并"""
    out = []
    for ip, txt in rows:
        if out and out[-1][0] == ip:
            out[-1][1].append(txt)
        else:
            out.append((ip, [txt]))
    return [(ip, merge(ts)) for ip, ts in out]


def main():
    log = sys.argv[1] if len(sys.argv) > 1 else ROOT + r"\_analysis\记录号_VM日志_run3.log"
    out = ROOT + r"\_analysis\rec_ip_map.tsv"
    want_end = 0
    for i, a in enumerate(sys.argv):
        if a == "--out" and i + 1 < len(sys.argv):
            out = sys.argv[i + 1]
        if a == "--end" and i + 1 < len(sys.argv):
            want_end = int(sys.argv[i + 1], 0)

    idx = load_map()
    print("剧本整句索引 %d 条" % len(idx))
    rows = load_log(log, want_end)
    recs = group_by_ip(rows)
    print("日志里的 (end,IP, 行) %d 条 → 按 (end,IP) 归并成 %d 条记录" % (len(rows), len(recs)))

    table = []
    miss = 0
    for (e, ip), joined in recs:
        k = norm(joined)
        cands = idx.get(k)
        if not cands and len(joined) > 8:
            # 引擎画的时候可能从中间截断，退一步：用"尾部锚定"
            for cut in range(1, min(12, len(k))):
                cands = idx.get(k[cut:])
                if cands:
                    break
        if cands:
            f_, rec, vid, _, pcno = cands[0]
            table.append((f_, ip, rec, pcno, vid or "-", joined, len(cands)))
        else:
            miss += 1

    print("\n== (脚本 end, IP) → 剧本记录 ==")
    for f_, ip, rec, pcno, vid, txt, nc in table:
        flag = "" if nc == 1 else ("  (同句 %d 处)" % nc)
        print("  章%s end=%-6d ip=%-6d pc_no=%-5d rec=%-5d %-9s %s%s" % (
            f_, spt_end(f_), ip, pcno, rec, vid, txt[:30], flag))
    print("\n对上 %d 条（没对上 %d 条），涉及章：%s" % (
        len(table), miss, sorted({t[0] for t in table})))

    if table:
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write("# JPVoice.ipmap —— (脚本 end, 脚本 IP) → 语音 ID\n")
            f.write("# end = [vm+0x90C] = spt 文件长度/4（0405.spt=75857）\n")
            f.write("# end\tip\tvoice_id\tpc_no\tps_rec\ttext（前 3 列就是 JPVoice.ipmap 的格式）\n")
            for f_, ip, rec, pcno, vid, txt, nc in table:
                if not vid or vid == "-":
                    continue
                f.write("%d\t%d\t%s\t%d\t%d\t%s\n" % (
                    spt_end(f_), ip, vid, pcno, rec, txt))
        print("写出 %s（只写有语音 ID 的行）" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
