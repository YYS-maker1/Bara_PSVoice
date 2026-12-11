"""_spt_lost.py — 统计 PC 剧本解析（quiz_build.spt_records）因为"开头那个字节不是合法 cp932"
而整条丢掉的台词，并列出清单。

背景：spt 是 XOR 0xFF 后的字节串（每条记录用 0x00 分隔），每条记录前面有 1~2 字节引擎指令。多数指令字节恰好能解成
半角字符（ｩ/ﾇ/c…），被 `^[\\x20-\\x7e\\uFF61-\\uFF9F]+` 剥掉；
但有些落在非法首字节（比如 0xEF 单独出现）→ decode 出 U+FFFD → 旧代码
`if "\\ufffd" in s: continue` 把整条台词丢掉。

用法：
    py _analysis\\re\\_spt_lost.py            # 统计 + 清单
    py _analysis\\re\\_spt_lost.py 0106       # 只看一章
"""
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SPT = r"D:\Cyc Rose\Bara_re\spt"
KANA = re.compile(r"[\u3041-\u309f\u30a0-\u30ff]")
CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HALF = re.compile(r"^[\x20-\x7e\uff61-\uff9f\ufffd]+")


def ok_text(s):
    if KANA.search(s):
        return True
    if not CJK.search(s):
        return False
    ascii_n = sum(1 for c in s if ord(c) < 0x80)
    return len(s) > 0 and ascii_n <= len(s) * 0.45


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    tot = 0
    bad = 0
    lost = []
    for f in sorted(os.listdir(SPT)):
        if not f.endswith(".spt"):
            continue
        ch = f[:-4]
        if only and ch != only:
            continue
        b = bytes(v ^ 0xFF for v in open(os.path.join(SPT, f), "rb").read())
        for raw in b.split(b"\x00"):
            if len(raw) < 4:
                continue
            s = raw.decode("cp932", "replace")
            if "\ufffd" not in s:
                continue
            bad += 1
            s2 = HALF.sub("", s)
            if "\ufffd" in s2:
                continue                       # 正文里也有乱码 → 确实该丢
            if not ok_text(s2):
                continue
            tot += 1
            lost.append((ch, raw[:4].hex(" "), s2.replace("\r", "").replace("\n", "⏎")[:70]))

    print("含替换字符的记录 %d 条，其中「只在开头」被误丢的 %d 条" % (bad, tot))
    c = Counter(x[0] for x in lost)
    print("按章：", dict(sorted(c.items())))
    for ch, hx, t in lost:
        print("  %-6s %-12s %s" % (ch, hx, t))


main()
