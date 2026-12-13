"""_quiz6_audit.py — 审 quiz6 的 PC 行有没有被"截断/削掉开头"。

做法：拿 PS 侧的同一句话当参照。PC 行如果只是 PS 行的**后缀**（前面少了几个字），
就说明解析器又把正文削掉了（历史上两次：名字回溯 range(0,7)、开头非法字节整条丢）。

用法：
    py _analysis\\re\\_quiz6_audit.py [章]
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
Q6 = os.path.join(ROOT, "_analysis", "quiz6")
PS2 = os.path.join(ROOT, "_analysis", "scene_text", "ps2")
PUNCT = set("「」『』（）()…―—－-〜〜~!！?？、。,.・:：♪☆★")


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
    only = sys.argv[1] if len(sys.argv) > 1 else None
    total = 0
    clipped = []
    for f in sorted(os.listdir(Q6)):
        if not f.endswith(".html") or f == "index.html":
            continue
        ch = f[:-5]
        if only and ch != only:
            continue
        h = io.open(os.path.join(Q6, f), encoding="utf-8", errors="replace").read()
        m = re.search(r"const DATA = (\{.*?\});\s*\n", h, re.S)
        if not m:
            continue
        d = json.loads(m.group(1))
        ps = [norm(body_of(p["text"])) for p in d["ps"] if p.get("text")]
        psset = set(ps)
        for p in d["pc"]:
            k = norm(body_of(p["text"]))
            if not k or k in psset:
                continue
            total += 1
            # 比 PS 侧任意一句短、且是它的后缀 → 开头被削了
            for s in ps:
                if len(s) > len(k) and s.endswith(k):
                    clipped.append((ch, p["no"] + 1, p["text"].replace("\n", "⏎")[:60],
                                    s[:len(s) - len(k) + 6]))
                    break
    print("PC 行与 PS 侧不完全一致：%d 条，其中疑似开头被削：%d 条" % (total, len(clipped)))
    for ch, no, t, head in clipped[:20]:
        print("  %-6s 行%-5d 少了开头「%s」  %s" % (ch, no, head, t))


main()
