# -*- coding: utf-8 -*-
"""结构性核对：补回来的每一行，在 spt 文本表里是不是真的有一个"空记录槽"？

记录 = [1 字节 flag][可选 名字\\r\\n][正文\\r\\n]，以 0x00 结束。
flag 为 0x00 时，按 NUL 切会多出一个空元素，所以：
  正常相邻两条   : 前句 | 空(flag) | 后句                → 1 个空元素
  中间有去重槽位 : 前句 | 空(flag) | 空(空槽) | 空(flag) | 后句 → 2 个空元素
（0102 第二处场景就是这样，见 _spt_shared2.py 的字节 dump）
"""
import io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
SPT = os.path.join(os.path.dirname(AN), "spt")
OUT = os.path.join(AN, "quiz6")
BAN = "「」『』（）()\u3000 \r\n\t…―—－-〜~!！?？、。,.・:："


def norm(s):
    return "".join(ch for ch in s if ch not in BAN)


def records(ch):
    b = bytes(v ^ 0xFF for v in open(os.path.join(SPT, ch + ".spt"), "rb").read())
    out, i = [], 0
    while i < len(b):
        j = b.find(b"\x00", i)
        if j < 0:
            j = len(b)
        out.append(b[i:j].decode("cp932", "replace"))
        i = j + 1
    return out


def load(ch):
    html = open(os.path.join(OUT, ch + ".html"), encoding="utf-8").read()
    return json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S).group(1))


def slots(recs, prev_t, next_t):
    """返回 (前句↔后句之间空元素个数的集合)。"""
    out = set()
    for i, r in enumerate(recs):
        if prev_t not in norm(r):
            continue
        k, empt = i + 1, 0
        while k < len(recs) and k - i < 12:
            if recs[k].strip():
                if next_t in norm(recs[k]):
                    out.add(empt)
                break
            empt += 1
            k += 1
    return out


rows = []
for line in open(os.path.join(OUT, "inserted.tsv"), encoding="utf-8"):
    if line.startswith("#") or not line.strip():
        continue
    rows.append(line.rstrip("\n").split("\t"))

rc, dc = {}, {}
stat = {"OK": 0, "NOSLOT": 0, "OTHER": 0, "NOANCHOR": 0}
for ch, m, spk, text in rows:
    text = text.replace("\\n", "\n")
    if ch not in rc:
        rc[ch] = records(ch)
        dc[ch] = load(ch)
    recs, data = rc[ch], dc[ch]
    pc = data["pc"]
    idx = next((i for i, r in enumerate(pc)
                if r["text"].replace("\n", "\\n") == text.replace("\n", "\\n")
                and str((data["pre"].get(str(i)) or [None])[0]) == m), None)
    if idx is None:
        stat["NOANCHOR"] += 1
        print("%-5s %-6s %-7s %-9s 找不到对应行" % (ch, m, spk, "ERR"))
        continue
    prev_t = norm(pc[idx - 1]["text"])[:10]
    next_t = norm(pc[idx + 1]["text"])[:10]
    got = slots(recs, prev_t, next_t) if prev_t and next_t else set()
    if not got:
        res = "NOANCHOR"
    elif 2 in got:
        res = "OK"
    elif got == {1}:
        res = "NOSLOT"
    else:
        res = "OTHER"
    stat[res] += 1
    print("%-5s %-6s %-7s %-9s 空元素=%s  %s"
          % (ch, m, spk, res, sorted(got), text.replace("\n", "\\n")[:36]))

print("\n空槽证实 %d 行；只有普通边界(没空槽) %d 行；其它 %d 行；锚点缺失 %d 行"
      % (stat["OK"], stat["NOSLOT"], stat["OTHER"], stat["NOANCHOR"]))
