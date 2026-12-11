# -*- coding: utf-8 -*-
"""核对补回来的 14 行：引擎到底有没有在屏幕上显示过这些话？

数据来源：%TEMP%\\JPVoice.log 的 CMPTXT 记录（补丁每次合成文本时打下来的屏幕原文，
已验证 0102 第二处场景确实合成过「先生……？」）。
对每一行，同时检查它前后两行有没有在日志里出现过 —— 判断"日志没覆盖到这里"还是"这行有问题"。
"""
import io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
AN = os.path.abspath(os.path.join(HERE, ".."))
LOG = os.path.join(os.environ["TEMP"], "JPVoice.log")
OUT = os.path.join(AN, "quiz6")
BAN = "「」『』（）()\u3000 \r\n\t…―—－-〜~!！?？、。,.・:：・"


def norm(s):
    return "".join(ch for ch in s if ch not in BAN)


seen = set()          # 归一化正文（前 16 字）
n = 0
with open(LOG, "rb") as f:
    for raw in f:
        if b"CMPTXT" not in raw:
            continue
        t = raw.decode("utf-8", "replace").rstrip("\r\n")
        parts = t.split("\t")
        if len(parts) < 4:
            continue
        n += 1
        k = norm(parts[3])[:16]
        if k:
            seen.add(k)
print("CMPTXT 行 %d，唯一前缀 %d" % (n, len(seen)))


def has(text):
    k = norm(text)[:16]
    return bool(k) and k in seen


def load(ch):
    html = open(os.path.join(OUT, ch + ".html"), encoding="utf-8").read()
    return json.loads(re.search(r"const DATA = (\{.*?\});\s*\n", html, re.S).group(1))


cache = {}
rows = []
for line in open(os.path.join(OUT, "inserted.tsv"), encoding="utf-8"):
    if line.startswith("#") or not line.strip():
        continue
    rows.append(line.rstrip("\n").split("\t"))

print("\n%-5s %-6s %-7s %-4s %-4s %-4s %s" % ("章", "PS号", "说话人", "本行", "前句", "后句", "正文"))
stat = {"ok": 0, "bad": 0, "na": 0}
for ch, m, spk, text in rows:
    text = text.replace("\\n", "\n")
    if ch not in cache:
        cache[ch] = load(ch)
    data = cache[ch]
    pc = data["pc"]
    idx = None
    for i, r in enumerate(pc):
        if r["text"].replace("\n", "\\n") == text.replace("\n", "\\n") and str((data["pre"].get(str(i)) or [None])[0]) == m:
            idx = i
            break
    me = has(text)
    prev = has(pc[idx - 1]["text"]) if idx else None
    nxt = has(pc[idx + 1]["text"]) if idx else None
    if me:
        tag, st = "✓", "ok"
    elif prev and nxt:
        tag, st = "✗", "bad"
    else:
        tag, st = "?", "na"
    stat[st] += 1
    print("%-5s %-6s %-7s %-4s %-4s %-4s %s"
          % (ch, m, spk, tag, {True: "有", False: "无", None: "-"}[prev],
             {True: "有", False: "无", None: "-"}[nxt], text.replace("\n", "\\n")[:40]))

print("\n日志证实显示过 %d 行；前后句都显示过但本行没有 %d 行；日志没覆盖到 %d 行"
      % (stat["ok"], stat["bad"], stat["na"]))
