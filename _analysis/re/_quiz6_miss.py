"""_quiz6_miss.py — 为什么还有一部分"被误丢的记录"没回到 quiz6：逐条给出卡在哪个过滤条件。

用法：
    py _analysis\\re\\_quiz6_miss.py 0106
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
SPT = os.path.join(ROOT, "spt")
PUNCT = set("「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★")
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


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def body_of(t):
    for ch in "「『（(":
        k = t.find(ch)
        if k >= 0 and k <= 12:
            return t[k:]
    return t


def main():
    ch = sys.argv[1] if len(sys.argv) > 1 else "0106"
    h = io.open(os.path.join(ROOT, "_analysis", "quiz6", ch + ".html"), encoding="utf-8", errors="replace").read()
    d = json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S).group(1))
    have = {norm(body_of(p["text"])) for p in d["pc"]}
    alltext = "\n".join(norm(body_of(p["text"])) for p in d["pc"])

    def covered(sample):
        """容忍"开头那个杂字被解析器剥掉了"：用最长那一行做包含判定。"""
        lines = [x.strip("\u3000 ") for x in sample.split("\n") if x.strip()]
        if not lines:
            return True
        best = max(lines, key=len)
        k = norm(body_of(best))
        if not k:
            return True
        return k in have or k in alltext

    b = bytes(v ^ 0xFF for v in open(os.path.join(SPT, ch + ".spt"), "rb").read())
    miss = []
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
        if not lines:
            continue
        if covered(s2.replace("\r", "")):
            continue
        miss.append(s2.replace("\r", ""))

    print("%s：还没回来的 %d 条" % (ch, len(miss)))
    for t in miss:
        why = []
        joined = "\n".join(x.strip("\u3000 ") for x in t.split("\n") if x.strip())
        if re.search(r"[0-9]", joined):
            why.append("含数字")
        if "＿" in joined:
            why.append("含＿")
        if joined.count("「") != joined.count("」"):
            why.append("引号不配对")
        print("   [%s] %s" % (",".join(why) or "?", joined.replace("\n", "⏎")[:88]))


main()
