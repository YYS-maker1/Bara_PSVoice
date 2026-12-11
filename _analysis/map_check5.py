"""map_check5.py — 按 5 条原则复查「PC 台词 ↔ PS2/PSP 语音」的映射。

原则：
  R1 每条 PS2/PSP 语音最多对应一句 PC 台词（同一 ID 不喂两句）
  R2 PC 台词只能拿同一个场景（章）里的语音
  R3 语音和台词的说话人必须一致
  R4 引号内容允许不同；差异只是敏感词（小使/処女/犯…）算同一句
  R5 同一场景内 PC 台词顺序与语音顺序一致（rec 单调）

做法：
  1) 解 PC 的 `spt\\<章>.spt`（XOR 0xFF）拿全部显示行，按顺序喂 `JVTest.exe -c <章>`；
     日志里 `SELF <n> <文本>` 是喂进去的行，`AV-PLAY/AV-DRY <id>` 是它匹配到的语音，
     于是能得到 (PC 行 -> 实播 ID) 序列。
  2) 用 `vmc_pairs.tsv` / `psp_pairs.tsv` 建 ID -> (章, rec, 说话人, 台词)。
  3) 逐对照 R1~R5 判定，输出报告 + `_analysis/map_check5_violations.tsv`。

用法: python _analysis/map_check5.py [章...]
"""
import collections
import difflib
import os
import re
import struct
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
SPT = os.path.join(ROOT, "spt")
JVTEST = os.path.join(ROOT, "JVTest.exe")
LOG = os.path.join(os.environ.get("TEMP", r"C:\Users\Cecil\AppData\Local\Temp"), "JPVoice.log")
OUT = os.path.join(A, "map_check5_violations.tsv")

NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fffA-Za-zＡ-Ｚａ-ｚ]{1,8}$")
SENSITIVE = ["小使い", "小使", "処女", "犯", "淫", "陰間", "売春", "娼", "痴", "獣",
             "牝", "雌", "精", "孕", "堕", "姦", "虐", "豚", "便所", "穢", "非人",
             "乞食", "土方", "畜", "奴", "牴", "犠"]


def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in "、。！？…―─「」『』（）()・,.!?\"'")


def body(s):
    k = s.find("「")
    return norm(s[k:] if k >= 0 else s)


def extract_texts(path):
    b = bytes(v ^ 0xFF for v in open(path, "rb").read())
    out, i, n = [], 0, len(b)
    while i < n:
        if b[i] in (0x0D, 0x0A) or b[i] >= 0x80 or 0x20 <= b[i] < 0x7F:
            j = i
            while j < n and (b[j] in (0x0D, 0x0A) or b[j] >= 0x80 or 0x20 <= b[j] < 0x7F):
                j += 1
            seg = b[i:j]
            if len(seg) >= 12 and b"\r\n" in seg:
                try:
                    t = seg.decode("cp932")
                except Exception:
                    t = None
                if t and re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", t):
                    k = t.find("\r\n")
                    if k > 0 and not re.fullmatch(r"[\u3040-\u30ff\u4e00-\u9fffA-Za-z]{1,6}", t[:k]):
                        t = t[k:]
                    out.append(t)
            i = j
        i += 1
    return out


def pc_display_lines(chapter):
    p = os.path.join(SPT, "%s.spt" % chapter)
    if not os.path.exists(p):
        return []
    lines = []
    for t in extract_texts(p):
        for part in t.split("\r\n"):
            s = part.strip()
            if s:
                lines.append(s)
    return lines


def load_speakers():
    names = collections.Counter()
    for line in open(os.path.join(A, "vmc_pairs_all.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file":
            continue
        first = p[6].replace("\\n", "\n").split("\n")[0].strip()
        if NAME.fullmatch(first):
            names[first] += 1
    return [n for n, c in names.most_common() if c >= 3]


def load_script(path):
    out = collections.defaultdict(list)
    for line in open(path, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file":
            continue
        f, rec, vid, text = p[0], p[1], p[4], p[6]
        if not vid:
            continue
        raw = text.replace("\\n", "\n")
        first = raw.split("\n")[0].strip()
        spk = first if NAME.fullmatch(first) else ""
        out[f].append((int(rec), vid, spk, raw))
    for k in out:
        out[k].sort()
    return out


def speaker_of_pc(text, known):
    s = text.strip()
    for k in known:
        if s.endswith(k):
            return k
    return ""


def run_jvtest(chapter, feed):
    """-> [(累积PC文本, id)]；DLL 是"累积若干显示行再去匹配"，
    所以配对文本必须用累积缓冲，而不是触发匹配的那一行。"""
    if os.path.exists(LOG):
        os.remove(LOG)
    fp = os.path.join(A, "eval", "pcfeed_%s.txt" % chapter)
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    with open(fp, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(feed) + "\n")
    subprocess.run([JVTEST, "-c", str(int(chapter)), fp], cwd=ROOT, capture_output=True)
    pairs = []
    acc = []
    if not os.path.exists(LOG):
        return pairs
    for line in open(LOG, encoding="utf-8", errors="replace"):
        if not line or line[0] == "#":
            continue
        f = line.rstrip("\r\n").split("\t")
        if len(f) < 4:
            continue
        kind, ident = f[1], f[3]
        if kind == "SELF":
            acc.append(f[3] if len(f) > 3 else "")
            if len(acc) > 12:
                acc = acc[-12:]
        elif kind in ("AV-DRY", "AV-PLAY"):
            pairs.append(("".join(acc), ident))
            acc = []
    return pairs


def only_sensitive_diff(a, b):
    x, y = a, b
    for w in SENSITIVE:
        x = x.replace(w, "")
        y = y.replace(w, "")
    return x == y


def main():
    known = load_speakers()
    ps2 = load_script(os.path.join(A, "vmc_pairs.tsv"))
    psp = load_script(os.path.join(A, "psp_pairs.tsv"))
    # 一个 ID 可能出现在多条记录里（重复台词/分支），所以存列表，匹配时挑最贴合的那条
    where = collections.defaultdict(list)
    for src, tab in (("ps2", ps2), ("psp", psp)):
        for ch, recs in tab.items():
            for rec, vid, spk, raw in recs:
                where[vid].append((ch, rec, spk, raw, src))

    def pick(vid, pc_text, chapter):
        cand = where.get(vid)
        if not cand:
            return None
        a = body(pc_text)
        best, bestscore = None, -1.0
        for w in cand:
            b = body(w[3])
            if not b:
                score = 0.5
            elif b in a or a in b:
                score = 2.0
            else:
                score = difflib.SequenceMatcher(a=a[-max(len(b), 20):], b=b,
                                                autojunk=False).ratio()
            if w[0] == chapter:
                score += 0.25
            if score > bestscore:
                best, bestscore = w, score
        return best

    chapters = sys.argv[1:] or sorted(f[:4] for f in os.listdir(SPT)
                                      if f.endswith(".spt") and f[:4].isdigit())
    viol, tot = [], collections.Counter()
    for ch in chapters:
        feed = pc_display_lines(ch)
        if not feed:
            continue
        pairs = run_jvtest(ch, feed)
        used = collections.Counter()
        id_text = {}
        prev_rec = -1
        for t, vid in pairs:
            tot["pairs"] += 1
            w = pick(vid, t, ch)
            if not w:
                viol.append((ch, "R0", vid, t, "ID 不在 PS2/PSP 脚本里"))
                continue
            vch, vrec, vspk, vtext, src = w
            used[vid] += 1
            nt = norm(t)
            first = id_text.setdefault(vid, nt)
            if used[vid] == 2 and nt != first:
                # 同一 ID 喂给了两句**不同**台词 —— 真重复（同一句重复出现不算）
                viol.append((ch, "R1", vid, t, "同一语音被不同台词复用"))
            if vch != ch:
                viol.append((ch, "R2", vid, t, "语音来自别的场景 %s" % vch))
            pspk = speaker_of_pc(t, known)
            if pspk and vspk and pspk != vspk:
                viol.append((ch, "R3", vid, t, "说话人 %s != %s" % (pspk, vspk)))
            # R4：PS2 文本要么包含于累积文本，要么高度相似（≥0.90），
            # 要么差异只是敏感词 —— 其余才算不吻合。
            a, b = body(t), body(vtext)
            if a and b:
                ok = b in a or a in b or only_sensitive_diff(a, b)
                if not ok:
                    tail = a[-max(len(b) + 30, 40):]
                    sim = difflib.SequenceMatcher(a=tail, b=b, autojunk=False).ratio()
                    ok = sim >= 0.90
                if not ok:
                    viol.append((ch, "R4", vid, t, "文本不吻合 %.2f: %s" % (sim, vtext[:40])))
            if vch == ch:
                if prev_rec >= 0 and vrec < prev_rec - 50:
                    viol.append((ch, "R5", vid, t, "大幅倒退 rec %d -> %d" % (prev_rec, vrec)))
                prev_rec = vrec
        print("%s: 行 %d, 播 %d, 违规累计 %d" % (ch, len(feed), len(pairs), len(viol)), flush=True)

    def clean(s):
        return s.replace("\t", " ").replace("\r", " ").replace("\n", " ")[:90]

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("chapter\trule\tvoice_id\tpc_text\tdetail\n")
        for r in viol:
            f.write("\t".join([r[0], r[1], r[2], clean(r[3]), clean(r[4])]) + "\n")
    print("\n配对 %d，违规 %d：%s" % (tot["pairs"], len(viol),
                                   dict(collections.Counter(r[1] for r in viol))))
    print("写出 %s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
