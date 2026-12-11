"""_quiz6_check.py — 交叉验证 quiz6：被误丢的那些记录有多少回到了问卷里。

对比三份东西：
  · _spt_lost 的口径 → 每章"开头非法字节导致被丢"的记录（归一化正文）
  · _analysis/quiz6/<章>.html 的 DATA.pc（归一化 key）
  · _analysis/quiz5/<章>.html 的 DATA.pc（作为对照：以前缺多少）

用法：
    py _analysis\\re\\_quiz6_check.py [章]
"""
import io
import json
import os
import re
import sys

ROOT = r"D:\Cyc Rose\Bara_re"
Q5 = os.path.join(ROOT, "_analysis", "quiz5")
Q6 = os.path.join(ROOT, "_analysis", "quiz6")
PUNCT = set("「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★")


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def body_of(t):
    for ch in "「『（(":
        k = t.find(ch)
        if k >= 0 and k <= 12:
            return t[k:]
    return t


def quiz_keys(path):
    if not os.path.exists(path):
        return None
    h = io.open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S)
    if not m:
        return None
    d = json.loads(m.group(1))
    return {norm(body_of(p["text"])): p for p in d["pc"]}


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    # 口径自己算一遍，和 _spt_lost.py 一致
    SPT = os.path.join(ROOT, "spt")
    KANA = re.compile(r"[\u3041-\u309f\u30a0-\u30ff]")
    CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
    HALF = re.compile(r"^[\x20-\x7e\uff61-\uff9f\ufffd]+")

    def ok_text(s):
        if KANA.search(s):
            return True
        if not CJK.search(s):
            return False
        a = sum(1 for c in s if ord(c) < 0x80)
        return len(s) > 0 and a <= len(s) * 0.45

    per = {}
    for f in sorted(os.listdir(SPT)):
        if not f.endswith(".spt"):
            continue
        ch = f[:-4]
        if only and ch != only:
            continue
        b = bytes(v ^ 0xFF for v in open(os.path.join(SPT, f), "rb").read())
        items = []
        for raw in b.split(b"\x00"):
            if len(raw) < 4:
                continue
            s = raw.decode("cp932", "replace")
            if "\ufffd" not in s:
                continue
            s2 = HALF.sub("", s)
            if "\ufffd" in s2 or not ok_text(s2):
                continue
            lines = [x.strip("\u3000 ") for x in s2.replace("\r\n", "\n").split("\n") if x.strip()]
            if lines:
                items.append(norm(body_of("\n".join(lines))))
        per[ch] = items

    tot = 0
    back6 = 0
    back5 = 0
    for ch, items in sorted(per.items()):
        k6 = quiz_keys(os.path.join(Q6, ch + ".html"))
        k5 = quiz_keys(os.path.join(Q5, ch + ".html"))
        if k6 is None:
            print("%s  没有 quiz6" % ch)
            continue
        n6 = sum(1 for k in items if k in k6)
        n5 = sum(1 for k in items if k5 and k in k5) if k5 else -1
        tot += len(items)
        back6 += n6
        if n5 > 0:
            back5 += n5
        print("%s  被误丢 %3d 条 → quiz6 回来 %3d 条（quiz5 原有 %s 条）"
              % (ch, len(items), n6, n5 if n5 >= 0 else "?"))
    print("总计：被误丢 %d 条，quiz6 回来 %d 条（%.1f%%）"
          % (tot, back6, 100.0 * back6 / max(1, tot)))


main()
