"""_spt_gap.py — 被解析器误丢的那些台词，到底有多少"从来没进过 recs / map"。

回答："问卷里丢的那一行，是不是也就没声音？影响多大？"

判定口径和 quiz_build 一致：
    norm(s) = 去掉 \\r\\n / \\u3000 / 空格 / 标点
    body_of(t) = 去掉说话人，从第一个「『（( 开始

用法：
    py _analysis\\re\\_spt_gap.py
"""
import io
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
SPT = os.path.join(ROOT, "spt")
KANA = re.compile(r"[\u3041-\u309f\u30a0-\u30ff]")
CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HALF = re.compile(r"^[\x20-\x7e\uff61-\uff9f\ufffd]+")
PUNCT = set("「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★")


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


def dropped_lines():
    """-> [(章, 原样文本)]，只算"开头那个字节非法"导致被丢的"""
    out = []
    for f in sorted(os.listdir(SPT)):
        if not f.endswith(".spt"):
            continue
        ch = f[:-4]
        b = bytes(v ^ 0xFF for v in open(os.path.join(SPT, f), "rb").read())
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
            out.append((ch, "\n".join(lines)))
    return out


def kind_of(t):
    t = t.lstrip()
    if t[:1] in "「『":
        return "line"
    if t[:1] in "（(":
        return "psych"
    return "nar"


def ps2_voiced():
    """PS2 剧本里"有语音"的那些句子的归一化正文（用来判断这句本来该不该有声）"""
    d = os.path.join(ROOT, "_analysis", "scene_text", "ps2")
    out = set()
    if not os.path.isdir(d):
        return out
    for f in os.listdir(d):
        if not f.endswith(".tsv"):
            continue
        for line in io.open(os.path.join(d, f), encoding="utf-8", errors="replace"):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 3 and p[1].strip() and not p[0].startswith("#"):
                out.add(norm(body_of(p[2].replace("⏎", "\n"))))
    return out


def main():
    recs_keys = set()
    for line in io.open(os.path.join(ROOT, "JPVoice.recs"), encoding="utf-8", errors="replace"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 3 and not p[0].startswith("#"):
            recs_keys.add(norm(p[2]))
    map_keys = set()
    for line in io.open(os.path.join(ROOT, "JPVoice.map"), encoding="utf-8", errors="replace"):
        p = line.rstrip("\n").split("\t")
        if p and not p[0].startswith("#"):
            map_keys.add(norm(p[0]))
    map_bodies = set()
    for k in map_keys:
        map_bodies.add(norm(body_of(k)))
    voiced = ps2_voiced()

    lost = dropped_lines()
    print("被误丢的记录：%d 条" % len(lost))
    miss_recs = miss_both = 0
    real = []          # 台词 + PS2 那边确实有语音 + recs/map 都没有
    bych = Counter()
    for ch, text in lost:
        k = norm(body_of(text))
        if not k:
            continue
        in_recs = k in recs_keys
        in_map = k in map_bodies
        if not in_recs:
            miss_recs += 1
        if not in_recs and not in_map:
            miss_both += 1
            if kind_of(body_of(text)) != "nar" and k in voiced:
                bych[ch] += 1
                real.append((ch, text))
    print("  其中 recs 里没有的：%d 条" % miss_recs)
    print("  recs、map 两边都没有的：%d 条" % miss_both)
    print("  **其中是台词、且 PS2 那边确实有配音的：%d 条（这些是真的丢了声音）**" % len(real))
    print("  按章：", dict(sorted(bych.items())))
    for ch, text in real[:14]:
        print("   %-6s %s" % (ch, text.replace("\n", "⏎")[:76]))


main()
