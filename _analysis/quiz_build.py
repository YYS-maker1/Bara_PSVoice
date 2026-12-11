"""quiz_build.py — 场景切片（PC 侧按 PS 首末句定位）+ 台词级预填 + 生成 HTML 问卷。

用法:
  python _analysis/quiz_build.py                 # 只出诊断表 scene_slice.tsv
  python _analysis/quiz_build.py "要＆あずさ"    # 额外生成这一页的 HTML 预览

思路（对应交接 §4.1/§4.2）:
  1) PC 剧本按 spt 文本块重建「单元」：说话人 / 台词 / 心理 / 叙述；
  2) PS 场景区间 = [本场景 rec, 下一场景 rec)（同一章全部场景一起排）；
  3) 拿该区间内 PS 每句的正文去 PC 单元里找，取最密集的一簇作为这一场景的 PC 窗口；
     锚点不足的场景按前后已锚场景的 PC 位置插值；
  4) 场景内做三级预填（完全相同 → ≥0.9 → 单调 DP），剩下的留空。
"""
import collections
import difflib
import html as htmllib
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
SPT = os.path.join(ROOT, "spt")
QUIZ = os.path.join(A, "scene_quiz.html")
ANS = os.path.join(ROOT, "_answer", "scene_match.tsv")
OUT_HTML = os.path.join(A, "quiz2")

JP = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
NAME_RE = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fffA-Za-zＡ-Ｚａ-ｚ]{1,8}$")
JUNK_RE = re.compile(r"^[\x20-\x7e\uFF61-\uFF9F]{1,2}$")
LEAD_JUNK = re.compile(r"^[\x00-\x2f\x3a-\x40\x5b-\x60\x7b-\x7e\uFF61-\uFF9F]+")
PUNCT = set("‐—―－~〜 　")


# ---------------------------------------------------------------- 基础工具
def norm(s):
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(c for c in s if c not in PUNCT)


def body_of(t):
    """去掉说话人，只留正文：从第一个引号/括号开始。"""
    for ch in "「『（(":
        k = t.find(ch)
        if k >= 0 and k <= 12:
            return t[k:]
    return t


def kind_of(t):
    t = t.lstrip()
    if t[:1] in "「『":
        return "line"
    if t[:1] in "（(":
        return "psych"
    return "nar"


# ---------------------------------------------------------------- PC 剧本
def pc_blocks(path):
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
                if t and JP.search(t):
                    k = t.find("\r\n")
                    if k > 0 and not NAME_RE.fullmatch(t[:k]):
                        t = t[k:]
                    out.append(t)
            i = j
        i += 1
    return out


def strip_lead(s):
    s = s.lstrip("\u3000 ")
    m = LEAD_JUNK.match(s)
    if m and len(s) > len(m.group(0)):
        rest = s[len(m.group(0)):]
        if JP.search(rest[:1]) or rest[:1] in "「『（(":
            s = rest
    return s


def match_name(s, names):
    s = s.strip()
    if not s or len(s) > 10:
        return None
    for cut in range(0, 4):
        cand = s[cut:]
        if cand and cand in names:
            return cand
    if NAME_RE.fullmatch(s):
        return s
    return None


def is_open(cur):
    """当前单元还没收尾（引号/括号没闭上）。"""
    t = "".join(cur.get("parts") or [])
    if cur["kind"] == "line":
        return t.count("「") + t.count("『") > t.count("」") + t.count("』")
    if cur["kind"] == "psych":
        return t.count("（") + t.count("(") > t.count("）") + t.count(")")
    return False


def spt_records(path, names):
    """spt（XOR 0xFF）是按 NUL 分隔的字符串表；按记录整条取出，比"可打印串扫描"完整。"""
    b = bytes(v ^ 0xFF for v in open(path, "rb").read())
    out = []
    for raw in b.split(b"\x00"):
        if len(raw) < 4:
            continue
        s = raw.decode("cp932", "replace")
        if "\ufffd" in s or not re.search(r"[\u3041-\u309f\u30a0-\u30ff]", s):
            continue
        s = s.replace("\r\n", "\n")
        # 记录开头 1~3 字节的垃圾
        s = re.sub(r"^[\x20-\x7e\uFF61-\uFF9F]+", "", s).lstrip("\n")
        if not s:
            continue
        head, sep, rest = s.partition("\n")
        for cut in range(0, 7):
            if any((head[cut:] or "").startswith(nm) for nm in names):
                head, s = head[cut:], head[cut:] + sep + rest
                break
        lines = s.split("\n")
        if len(lines) > 1 and 0 < len(lines[0].strip()) <= 2 and not lines[0].strip().startswith(("「", "（", "『")):
            lines = lines[1:]
        # 首行不像名字、下一行才是台词 → 首行是垃圾
        if (len(lines) > 1 and len(lines[0].strip()) <= 8
                and not lines[0].strip().startswith(("「", "（", "『"))
                and lines[1].strip()[:1] in ("「", "（", "『")
                and not any(lines[0].strip() == nm for nm in names)):
            lines = lines[1:]
        lines = [l.strip("\u3000 ") for l in lines if l.strip()]
        s = "\n".join(lines)
        if not s or not re.search(r"[\u3041-\u309f\u30a0-\u30ff]", s):
            continue
        if "＿" in s:          # 后面的段名/事件名区，剧本到此为止
            break
        if re.search(r"[0-9]", s):   # 立绘表情 / 语音 id
            continue
        out.append(s)
    return out


def pc_units(chapter, names):
    """一章的 PC 剧本单元（一条记录 = 一句）。"""
    units = []
    for t in spt_records(os.path.join(SPT, chapter + ".spt"), names):
        lines = [x.strip("\u3000 ") for x in t.split("\n") if x.strip()]
        if not lines:
            continue
        sp = None
        nm = match_name(lines[0], names)
        if nm:
            sp = nm
            lines = lines[1:]
        if not lines:
            continue
        text = "\n".join(lines)
        k = kind_of(text)
        units.append({"kind": k, "speaker": sp, "text": text,
                      "body": body_of(text), "key": norm(body_of(text))})
    for i, u in enumerate(units):
        u["no"] = i
    return units


# ---------------------------------------------------------------- PS 剧本
def native_map(ch, units, tab, loose=False):
    """spt 里的语音 ID 序列 → PC 行号（= PC 原生有语音的行，带原生 ID）。

    先用「ID ↔ PS 文本 ↔ PC 行」完全相同的句子当锚点（实测单调、无逆序），
    再在相邻锚点之间用模糊匹配把剩下的 ID 分配掉；复刻版自己加的录音按顺序补位。
    """
    ids = spt_ids(ch)
    ps_text = {}
    for rec, vid, text in tab.get(ch, []):
        if vid:
            ps_text.setdefault(vid, []).append(ps_info(text)[1])
    idx = collections.defaultdict(list)
    for u in units:
        if u["kind"] in ("line", "psych") and u["key"]:
            idx[u["key"]].append(u["no"])
    anchors = []
    for i, vid in enumerate(ids):
        for t in ps_text.get(vid, []):
            k = norm(t)
            if len(k) >= 6 and len(idx.get(k, [])) == 1:
                anchors.append((idx[k][0], i, vid))
                break
    anchors.sort()
    out = {a[0]: a[2] for a in anchors}
    if not loose:
        return out
    # loose=True：实装时用的"宁可多判"版本。锚点之间用模糊匹配 + 按顺序补位，
    # 目的是尽量别把"游戏本来就有语音"的句子也写进 map（否则会双声）。
    taken = set(out)
    bounds = [(-1, -1)] + [(a[0], a[1]) for a in anchors] + [(len(units), len(ids))]
    for (l0, i0), (l1, i1) in zip(bounds, bounds[1:]):
        gap = [ids[k] for k in range(i0 + 1, i1)]
        if not gap:
            continue
        cand = [u for u in units if l0 < u["no"] < l1
                and u["kind"] in ("line", "psych") and u["no"] not in taken]
        if not cand:
            continue
        j = 0
        for vid in gap:
            texts = [norm(t) for t in ps_text.get(vid, [])]
            best = None
            if texts:
                for c in cand[j:]:
                    r = max(difflib.SequenceMatcher(None, c["key"], t).ratio() for t in texts)
                    if r >= 0.85 and (best is None or r > best[0]):
                        best = (r, c)
                    if best and r >= 0.98:
                        break
            if best:
                out[best[1]["no"]] = vid
                taken.add(best[1]["no"])
                j = cand.index(best[1]) + 1
            else:
                while j < len(cand) and cand[j]["no"] in taken:
                    j += 1
                if j < len(cand):
                    out[cand[j]["no"]] = vid
                    taken.add(cand[j]["no"])
                    j += 1
    return out


def spt_ids(ch):
    b = bytes(v ^ 0xFF for v in open(os.path.join(SPT, ch + ".spt"), "rb").read())
    return [m.group().decode() for m in re.finditer(rb"[a-z]{2}[0-9]{6}", b)]


def ps_records():
    tab = collections.defaultdict(list)
    for line in open(os.path.join(A, "vmc_pairs.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 7 or p[0] == "file":
            continue
        text = p[6].replace("\\n", "\n")
        tab[p[0]].append((int(p[1]), p[4], text))
    for k in tab:
        tab[k].sort()
    return tab


def ps_info(text):
    """-> (speaker, body, kind)"""
    parts = [x for x in text.split("\n") if x.strip()]
    if not parts:
        return None, "", "nar"
    joined = "\n".join(parts)
    body = body_of(joined)
    sp = None
    k = joined.find(body) if body else 0
    if body and k > 0:
        head = joined[:k].strip()
        if head and len(head) <= 8:
            sp = head
    body = body.replace("\n\u3000", "").replace("\n", "")
    return sp, body, kind_of(body)


def ps_speakers(tab):
    s = set()
    for recs in tab.values():
        for _rec, _vid, text in recs:
            sp, _b, _k = ps_info(text)
            if sp:
                s.add(sp)
    return s


# ---------------------------------------------------------------- 问卷/答案
def load_pages():
    h = open(QUIZ, encoding="utf-8").read()
    return {p["pair"]: p for p in json.loads(
        re.search(r"const PAGES = (\[.*?\]);", h, re.S).group(1))}


def load_answers():
    rows = []
    for r in open(ANS, encoding="utf-8"):
        p = r.rstrip("\n").split("\t")
        if len(p) < 6 or p[0] == "pair":
            continue
        rows.append({"pair": p[0], "pc_index": int(p[1]), "pc_title": p[2],
                     "pc_id": p[3], "ps_index": p[4].strip()})
    return rows


def load_anchor():
    m = {}
    for r in open(os.path.join(A, "scene_anchor_rev.tsv"), encoding="utf-8"):
        p = r.rstrip("\n").split("\t")
        if len(p) < 8 or p[0] == "pair":
            continue
        if p[5]:
            m[(p[0], int(p[1]))] = (p[5], int(p[6]))
    return m


# ---------------------------------------------------------------- 匹配
class Matcher:
    def __init__(self, units):
        self.units = units
        self.exact = collections.defaultdict(list)
        self.tri = collections.defaultdict(list)
        for u in units:
            if not u["key"]:
                continue
            self.exact[u["key"]].append(u["no"])
            for t in {u["key"][i:i + 3] for i in range(max(1, len(u["key"]) - 2))}:
                self.tri[t].append(u["no"])

    def find(self, key, topk=6):
        """返回 [(unit_no, ratio)]，最多 topk 个。"""
        if not key:
            return []
        if key in self.exact:
            return [(n, 1.0) for n in self.exact[key]]
        cnt = collections.Counter()
        for t in {key[i:i + 3] for i in range(max(1, len(key) - 2))}:
            for n in self.tri.get(t, ()):
                cnt[n] += 1
        out = []
        for n, c in cnt.most_common(24):
            u = self.units[n]
            r = difflib.SequenceMatcher(None, key, u["key"]).ratio()
            out.append((n, r))
        out.sort(key=lambda x: -x[1])
        return out[:topk]


def scene_windows(chapter, scenes, units, tab):
    """scenes: [(rec, metas)]（已按 rec 升序）→ 每个场景的 PS 行与 PC 窗口。"""
    matcher = Matcher(units)
    info = []
    for i, (rec, meta) in enumerate(scenes):
        hi = scenes[i + 1][0] if i + 1 < len(scenes) else 10 ** 9
        psrows = [x for x in tab.get(chapter, []) if rec <= x[0] < hi and x[2].strip()]
        hits = []
        mrecs = []
        for _r, _v, text in psrows:
            sp, body, kind = ps_info(text)
            k = norm(body)
            if len(k) < 8:      # 太短/太通用的句子（「…………」之类）不能当锚点
                continue
            cands = matcher.find(k, topk=8)
            best = None
            for n, ratio in cands:
                u = units[n]
                sc = ratio
                if sp and u["speaker"]:
                    sc = sc + 0.12 if sp == u["speaker"] else sc * 0.6
                if u["kind"] != kind:
                    sc *= 0.8
                if best is None or sc > best[0]:
                    best = (sc, n, ratio)
            if not best or best[2] < 0.72:
                continue
            amb = max(1, sum(1 for _n, r in cands if r > 0.9))
            hits.append((best[1], best[2], len(k) / amb))
            mrecs.append(_r)
        # 场景锚点那一句自己的落点，作为聚簇的种子（避免被同区间里别的场景带跑）
        seed = None
        for _r, _v, text in psrows:
            if _r != rec:
                continue
            sp, body, kind = ps_info(text)
            k = norm(body)
            if len(k) < 4:
                continue
            for n, ratio in matcher.find(k, topk=8):
                u = units[n]
                sc = ratio
                if sp and u["speaker"]:
                    sc = sc + 0.12 if sp == u["speaker"] else sc * 0.6
                if u["kind"] != kind:
                    sc *= 0.8
                if seed is None or sc > seed[0]:
                    seed = (sc, n, ratio)
        # 按"落点间隔"聚簇：命中位置排序后，间隔 > GAP 就断成新的一簇
        bestw = None
        if hits:
            hs = sorted(hits, key=lambda h: h[0])
            groups, cur = [], [hs[0]]
            for h in hs[1:]:
                if h[0] - cur[-1][0] > 25 or h[0] - cur[0][0] > 160:
                    groups.append(cur)
                    cur = [h]
                else:
                    cur.append(h)
            groups.append(cur)
            cand = None
            gmax = max(groups, key=lambda g: sum(h[1] * min(h[2], 24) for h in g))
            if seed and seed[2] >= 0.72:
                for g in groups:
                    if any(abs(h[0] - seed[1]) <= 20 for h in g):
                        cand = g
                        break
            def wt(g):
                return sum(h[1] * min(h[2], 24) for h in g)
            if cand is None or wt(cand) < 0.55 * wt(gmax):
                cand = gmax
            bestw = cand
            if seed and seed[2] >= 0.72:
                seed_h = [h for h in hits if h[0] == seed[1]]
                if not seed_h and abs(seed[1] - bestw[0][0]) <= 200:
                    bestw = bestw + [(seed[1], seed[2], 12)]
                    bestw.sort(key=lambda h: h[0])
        if bestw:
            window = (min(h[0] for h in bestw), max(h[0] for h in bestw))
            quality = sum(h[1] for h in bestw) / len(bestw)
        else:
            window, quality = None, 0.0
        info.append({"rec": rec, "meta": meta, "psrows": psrows,
                     "window": window, "quality": quality, "hits": len(hits),
                     "positions": sorted(h[0] for h in hits),
                     "matched_recs": mrecs})
    # 插值：没有窗口的场景用前后已锚场景在 PC 里的位置线性插值
    known = [(i, info[i]["window"]) for i in range(len(info)) if info[i]["window"]]
    for i in range(len(info)):
        if info[i]["window"]:
            continue
        prev = [k for k in known if k[0] < i]
        nxt = [k for k in known if k[0] > i]
        if prev and nxt:
            (pi, pw), (ni, nw) = prev[-1], nxt[0]
            t = (i - pi) / (ni - pi)
            p = int(pw[0] + (nw[0] - pw[0]) * t)
            info[i]["window"] = (p, p)
        elif prev:
            info[i]["window"] = (prev[-1][1][1], prev[-1][1][1])
        elif nxt:
            info[i]["window"] = (nxt[0][1][0], nxt[0][1][0])
        else:
            info[i]["window"] = (0, 0)
    return info


# ---------------------------------------------------------------- 预填
def align_global(units, ps, th=0.5):
    """整章范围的单调对齐：先用"文本完全相同"的点做骨架（取最长递增子序列），
    再在骨架之间的空档里做小规模 DP。返回 {pc_no: (ps_num, score)}。

    比"按场景块各自对齐"稳得多——场景块的划分本身是猜的。
    """
    import bisect
    text2nums = collections.defaultdict(list)
    for r in ps:
        if r.get("n"):
            text2nums[norm(r["text"])].append(r["n"])
    idx_of = {r["n"]: i for i, r in enumerate(ps) if r.get("n")}

    cand = []
    last = 0
    for u in units:
        if u["kind"] not in ("line", "psych") or not u["key"]:
            continue
        ns = [n for n in text2nums.get(u["key"], ()) if n > last]
        if ns:
            last = min(ns)
            cand.append((u["no"], last))
    cand.sort()
    # 已按 pc 顺序贪心取到单调递增，直接当骨架
    chain = cand

    out = {}
    # 骨架本身
    anchors = [(-1, 0)] + chain + [(len(units), 10 ** 9)]
    for (pc1, n1), (pc2, n2) in zip(anchors, anchors[1:]):
        if pc1 >= 0:
            out[pc1] = (n1, 1.0)
        pcs = [u for u in units if pc1 < u["no"] < pc2 and u["kind"] in ("line", "psych")]
        pss = [(r["n"], r["spk"], r["text"], r["kind"]) for r in ps
               if r.get("n") and n1 < r["n"] < n2]
        if pcs and pss:
            for k2, v in align(pcs, pss).items():
                out[k2] = v
    return out


def align(pcs, ps_rows, anchors=None, th=0.5, gap=0.28):
    """场景内单调对齐（Needleman-Wunsch）。返回 {pc_no: (ps_num, score)}。

    pcs      : PC 单元列表（场景内，按顺序）
    ps_rows  : [(ps_num, spk, text, kind)]（场景内，按顺序）
    anchors  : {pc_no: ps_num} 已知的强对应（比如 JPVoice.map 里的 ID 反查结果）
    """
    n, m = len(pcs), len(ps_rows)
    if not n or not m:
        return {}
    keys = [norm(b) for _num, _spk, b, _kind in ps_rows]
    anchor_at = {}
    if anchors:
        num2j = {r[0]: j for j, r in enumerate(ps_rows)}
        for k, num in anchors.items():
            if num in num2j:
                anchor_at[k] = num2j[num]

    def score(i, j):
        u = pcs[i]
        num, spk, _text, kind = ps_rows[j]
        if u["no"] in anchor_at and anchor_at[u["no"]] == j:
            return 1.0
        k1, k2 = u["key"], keys[j]
        if len(k1) < 2 or len(k2) < 2:
            return 0.0
        if k1 == k2 and len(k1) >= 5:
            s = 1.0
        elif len(k1) >= 4 and len(k2) >= 4 and (k1 in k2 or k2 in k1):
            s = 0.92
        else:
            s = difflib.SequenceMatcher(None, k1, k2).ratio()
        if spk and u["speaker"]:
            s = s + 0.12 if spk == u["speaker"] else s - 0.22
        if kind != u["kind"]:
            s -= 0.18
        return max(0.0, min(1.0, s))

    S = [[0.0] * m for _ in range(n)]
    for i in range(n):
        for j in range(m):
            S[i][j] = score(i, j)

    NEG = -1e9
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    bk = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        dp[i][0] = -gap * i
        bk[i][0] = 1
    for j in range(1, m + 1):
        dp[0][j] = -gap * j
        bk[0][j] = 2
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            best, act = dp[i - 1][j] - gap, 1
            v = dp[i][j - 1] - gap
            if v > best:
                best, act = v, 2
            if S[i - 1][j - 1] >= th:
                v = dp[i - 1][j - 1] + S[i - 1][j - 1] - 0.35
                if v > best:
                    best, act = v, 3
            dp[i][j] = best
            bk[i][j] = act
    out = {}
    i, j = n, m
    while i > 0 and j > 0:
        act = bk[i][j]
        if act == 3:
            out[pcs[i - 1]["no"]] = (ps_rows[j - 1][0], round(S[i - 1][j - 1], 3))
            i, j = i - 1, j - 1
        elif act == 1:
            i -= 1
        else:
            j -= 1
    return out


def prefill(scene_units, ps_rows):
    """简单模糊匹配：每条 PC 台词/心理，按顺序在 PS 编号行里找最像的一句（只许往后找）。"""
    pcs = [u for u in scene_units if u["kind"] in ("line", "psych")
           and len(u["key"]) >= 8 and len(set(u["key"])) >= 4]
    out = {}
    if not pcs or not ps_rows:
        return out
    keys = [norm(b) for _n, _s, b, _k in ps_rows]
    used = set()
    # 短句（「外？」「…………」之类）：只在本场景里唯一且完全相同的情况下预填
    cnt = collections.Counter(k for k in keys if k)
    short_pcs = [u for u in scene_units if u["kind"] in ("line", "psych")
                 and 0 < len(u["key"]) < 8]
    for u in short_pcs:
        k = u["key"]
        if cnt.get(k, 0) != 1:
            continue
        j = keys.index(k)
        pno, sp, _body, kind = ps_rows[j]
        if kind != u["kind"]:
            continue
        if sp and u["speaker"] and sp != u["speaker"]:
            continue
        out[u["no"]] = (pno, 1.0)
        used.add(j)
    for u in pcs:
        best = None
        for j, k in enumerate(keys):
            if not k or len(k) < 6 or len(set(k)) < 4:
                continue
            if u["key"] == k and len(k) >= 6:
                s = 1.0
            else:
                s = difflib.SequenceMatcher(None, u["key"], k).ratio()
            if s < 0.3:
                continue
            pno, sp, _body, kind = ps_rows[j]
            if sp and u["speaker"]:
                s = s + 0.15 if sp == u["speaker"] else s * 0.55
            if u["kind"] != kind:
                s *= 0.7
            if j in used:
                s *= 0.8
            if best is None or s > best[0]:
                best = (s, j, pno)
        if best and best[0] >= 0.62:
            out[u["no"]] = (best[2], min(best[0], 1.0))
            used.add(best[1])
    return out


# ---------------------------------------------------------------- HTML
TPL = """<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>__TITLE__ — 台词级配对</title>
<style>
 body{font:14px/1.55 system-ui,"Microsoft YaHei",sans-serif;margin:0;background:#eef1f5;color:#1d2129}
 header{position:sticky;top:0;background:#fff;border-bottom:1px solid #ccd3dc;padding:8px 14px;z-index:20;box-shadow:0 1px 4px rgba(0,0,0,.06)}
 h1{font-size:15px;margin:0 0 6px;font-weight:700}
 .bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:13px}
 button{padding:5px 11px;border:1px solid #9aa4b1;background:#fff;border-radius:6px;cursor:pointer;font-size:13px}
 button:hover{background:#f2f5f9}
 button.primary{background:#2563eb;color:#fff;border-color:#2563eb}
 button.ghost{background:#fff}
 select{font-size:13px;padding:4px;border:1px solid #9aa4b1;border-radius:6px;max-width:300px}
 .prog{font-variant-numeric:tabular-nums;color:#39424e}
 .page{display:none;padding:12px}
 .page.on{display:block}
 .head{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap;margin-bottom:8px}
 .head h2{font-size:15px;margin:0}
 .tag{font-size:12px;color:#57606a;background:#e6ebf2;border-radius:10px;padding:1px 8px}
 .cols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:10px}
 .col{background:#fff;border:1px solid #d3dae3;border-radius:8px;overflow:auto;max-height:calc(100vh - 155px)}
 table{width:100%;border-collapse:collapse;font-size:13px}
 th{position:sticky;top:0;background:#f3f5f9;border-bottom:1px solid #d3dae3;padding:5px 6px;text-align:left;z-index:2;font-weight:600}
 td{border-bottom:1px solid #edf0f4;padding:4px 6px;vertical-align:top}
 tr.narr td{color:#98a2ad;background:#fcfcfd}
 tr.narr td .spk{color:#a9b3bd}
 tr.narr .txt{font-size:12.5px}
 tr.voiced td{color:#6b7f6b;background:#f7faf7}
 tr.voiced .spk{color:#7f9a7f}
 .vf{font-size:11px;color:#4d7c4d;background:#eef7ee;border:1px solid #cfe3cf;border-radius:8px;padding:0 6px}
 .num{display:inline-block;min-width:26px;text-align:center;font-weight:700;color:#fff;background:#2563eb;border-radius:5px;padding:1px 4px;font-variant-numeric:tabular-nums}
 .num.off{background:transparent;color:#aab3bf}
 .spk{color:#0f766e;font-weight:600;margin-right:4px}
 .txt{white-space:pre-wrap;word-break:break-all}
 input{width:56px;padding:3px 4px;border:1px solid #b8c0cc;border-radius:5px;font-size:13px;text-align:center;font-variant-numeric:tabular-nums}
 input.ok{background:#dcfce7;border-color:#4ade80}
 input.weak{background:#fef9c3;border-color:#facc15}
 .sc{font-size:11px;color:#8a949f}
 tr.cur td{outline:2px solid #93c5fd;outline-offset:-2px}
 .foot{padding:6px 14px;color:#57606a;font-size:12px}
 .kbd{font-family:ui-monospace,Consolas,monospace;background:#eceff3;border-radius:3px;padding:0 3px}
</style></head><body>
<header>
 <h1>__TITLE__ — 台词级配对（左 PS 编号 → 右 PC 填编号）</h1>
 <div class="bar">
  <button onclick="nav(-1)">← 上一场景</button>
  <select id="sel" onchange="goto(this.value)"></select>
  <button onclick="nav(1)">下一场景 →</button>
  <span class="prog" id="prog"></span>
  <button class="primary" onclick="exportTSV()">导出本文件 TSV</button>
  <button class="ghost" onclick="resetPre()">恢复预填</button>
  <button class="ghost" onclick="clearAll()">清空本文件</button>
 </div>
</header>
<div id="main"></div>
<div class="foot">只填「这句 PC 台词/心理对应左边几号」。留空 = 不对应；<span class="kbd">Tab</span> 下一格；填完自动保存在本机浏览器（每个文件独立）。</div>
<script>
const DATA = __DATA__;
const KEY = "scene_quiz2:" + DATA.pair;
let ans = {};
try { ans = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch(e){ ans = {}; }
let cur = 0;
(function(){
  const m = /#(\\d+)/.exec(location.hash || "");
  if (m) cur = Math.max(0, Math.min((DATA.scenes||[]).length - 1, parseInt(m[1],10) - 1));
})();

function esc(s){ return s.replace(/[&<>]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;"}[c])); }
function save(){ localStorage.setItem(KEY, JSON.stringify(ans)); refreshProg(); }
function val(si){
  if (!(si in ans)) {
    const o = {};
    DATA.scenes[si].pc.forEach(p => { if (p.def) o[p.no] = p.def; });
    ans[si] = o;
    localStorage.setItem(KEY, JSON.stringify(ans));
  }
  return ans[si];
}

function render(){
  const m = document.getElementById("main");
  const sel = document.getElementById("sel");
  m.innerHTML = ""; sel.innerHTML = "";
  DATA.scenes.forEach((sc, i) => {
    const o = document.createElement("option");
    o.value = i; o.textContent = (i+1) + ". " + sc.title + "  (PS " + sc.ps.length + " / PC " + sc.pc.length + ")";
    sel.appendChild(o);
    const d = document.createElement("div");
    d.className = "page" + (i === cur ? " on" : "");
    const psRows = sc.ps.map(p => {
      const num = p.num ? '<span class="num">' + p.num + '</span>' : '<span class="num off">·</span>';
      return '<tr class="' + (p.num ? '' : 'narr') + '"><td>' + num + '</td>' +
        '<td class="txt">' + (p.spk ? '<span class="spk">' + esc(p.spk) + '</span>' : '') + esc(p.text) + '</td></tr>';
    }).join("");
    const pcRows = sc.pc.map((p, k) => {
      const v = val(i)[p.no];
      const vv = (v === undefined || v === null) ? "" : v;
      const cls = vv === "" ? "" : (p.sc && p.sc >= 0.9 ? "ok" : "weak");
      const inp = p.mapped
        ? '<input id="in-' + i + '-' + k + '" type="number" min="1" value="' + vv + '" class="' + cls +
          '" oninput="setv(' + i + ',' + p.no + ',this.value)" onfocus="focusPC(' + i + ',' + p.no + ')">' +
          (p.sc !== undefined && p.sc !== null && vv !== "" ? ' <span class="sc">' + p.sc.toFixed(2) + '</span>' : '')
        : (p.voiced ? '<span class="vf">已有语音</span>' : '<span class="sc">（叙述）</span>');
      return '<tr class="' + (p.mapped ? '' : (p.voiced ? 'voiced' : 'narr')) + '" id="pc-' + i + '-' + p.no + '"><td class="sc">' + (p.no + 1) + '</td>' +
        '<td class="txt">' + (p.spk ? '<span class="spk">' + esc(p.spk) + '</span>' : '') + esc(p.text) + '</td>' +
        '<td>' + inp + '</td></tr>';
    }).join("");
    d.innerHTML =
      '<div class="head"><h2>' + sc.title + '</h2>' +
      '<span class="tag">' + sc.chapter + ' · PS rec ' + sc.rec + '</span>' +
      '<span class="tag">PS 有声 ' + sc.ps.filter(x=>x.num).length + ' 句 / PC 待补 ' + sc.pc.filter(x=>x.mapped).length + ' 句</span>' +
      '<span class="tag">锚点 ' + sc.anchors + '</span></div>' +
      '<div class="cols"><div class="col"><table><thead><tr><th style="width:38px">#</th><th>PS 剧本（编号=有语音）</th></tr></thead><tbody>' +
      (psRows || '<tr><td colspan=2>（无）</td></tr>') + '</tbody></table></div>' +
      '<div class="col"><table><thead><tr><th style="width:34px">行</th><th>PC 剧本</th><th style="width:96px">对应 PS 编号</th></tr></thead><tbody>' +
      (pcRows || '<tr><td colspan=3>（无）</td></tr>') + '</tbody></table></div></div>';
    m.appendChild(d);
  });
  sel.value = cur;
  show();
}
function show(){
  document.querySelectorAll(".page").forEach((e, i) => e.classList.toggle("on", i === cur));
  document.getElementById("sel").value = cur;
  refreshProg();
}
function nav(d){ cur = Math.max(0, Math.min(DATA.scenes.length - 1, cur + d)); show(); }
function goto(v){ cur = parseInt(v, 10) || 0; show(); }
function setv(si, pno, v){
  const o = ans[si] || (ans[si] = {});
  if (v === "") delete o[pno]; else o[pno] = parseInt(v, 10);
  save(); show();
}
function focusPC(si, pno){
  document.querySelectorAll("tr.cur").forEach(e => e.classList.remove("cur"));
  const tr = document.getElementById("pc-" + si + "-" + pno);
  if (tr) tr.classList.add("cur");
}
function refreshProg(){
  let done = 0, total = 0;
  DATA.scenes.forEach((sc, i) => {
    const o = ans[i] || {};
    sc.pc.forEach(p => { if (p.mapped) { total++; if (o[p.no]) done++; } });
  });
  document.getElementById("prog").textContent = "进度 " + done + " / " + total + "　（第 " + (cur+1) + " / " + DATA.scenes.length + " 场景）";
}
function clearAll(){ if (confirm("清空这个文件的所有填写？")) { ans = {}; DATA.scenes.forEach((_, i) => { ans[i] = {}; }); save(); render(); } }
function resetPre(){ if (confirm("恢复成自动预填的值？（你改过的会被覆盖）")) { ans = {}; Object.keys(ans).forEach(k => delete ans[k]); ans = {}; save(); render(); } }
function exportTSV(){
  const out = ["pair\\tscene\\tpc_line_no\\tpc_text\\tps_line_no\\tps_text\\tscore\\tspeaker"];
  DATA.scenes.forEach((sc, i) => {
    const o = ans[i] || {};
    sc.pc.forEach(p => {
      const v = o[p.no] || "";
      const ps = v ? sc.ps.find(x => x.num === v) : null;
      out.push([DATA.pair, sc.title, p.no + 1, p.text, v, ps ? ps.text : "",
                (v && p.sc !== undefined && p.sc !== null) ? p.sc.toFixed(3) : "", p.spk || ""].join("\\t"));
    });
  });
  const blob = new Blob([out.join("\\n")], {type:"text/tab-separated-values;charset=utf-8"});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = (DATA.pair || "quiz") + "_scene_match.tsv";
  a.click();
}
render();
</script></body></html>"""


def gen_html(pair, scenes):
    data = {"pair": pair, "scenes": scenes}
    h = TPL.replace("__DATA__", json.dumps(data, ensure_ascii=False)).replace(
        "__TITLE__", htmllib.escape(pair))
    os.makedirs(OUT_HTML, exist_ok=True)
    safe = re.sub(r"[^\w\u3040-\u30ff\u4e00-\u9fff]+", "_", pair)
    p = os.path.join(OUT_HTML, safe + ".html")
    open(p, "w", encoding="utf-8", newline="\n").write(h)
    return p


# ---------------------------------------------------------------- 主流程
def main():
    pair_filter = sys.argv[1] if len(sys.argv) > 1 else None
    tab = ps_records()
    names = ps_speakers(tab)
    pages = load_pages()
    answers = load_answers()
    anchor = load_anchor()

    # 每个配对：PC 场景 → PS 场景（问卷结果）
    by_pair = collections.defaultdict(list)
    for a in answers:
        key = (a["pair"], a["pc_index"])
        if key in anchor and a["ps_index"].isdigit() and int(a["ps_index"]) > 0:
            ch, rec = anchor[key]
            by_pair[a["pair"]].append(dict(a, chapter=ch, rec=rec))

    # 章级场景表（跨配对共用，决定 rec 区间）
    by_ch = collections.defaultdict(list)
    for pair, rows in by_pair.items():
        for r in rows:
            by_ch[r["chapter"]].append((r["rec"], (pair, r["pc_index"])))
    units = {ch: pc_units(ch, names) for ch in by_ch}
    print("章 %d 个，PC 单元数 %s" % (len(units), {k: len(v) for k, v in list(units.items())[:3]}))

    slice_rows = []
    scene_info = {}     # (pair, pc_index) -> dict
    for ch, lst in by_ch.items():
        lst.sort()
        # 同一 rec 的多个场景合并成一个场景槽
        slots = []
        for rec, meta in lst:
            if slots and slots[-1][0] == rec:
                slots[-1][1].append(meta)
            else:
                slots.append((rec, [meta]))
        scenes = [(rec, metas) for rec, metas in slots]
        infos = scene_windows(ch, scenes, units[ch], tab)
        for info in infos:
            for pair, pci in info["meta"]:
                scene_info[(pair, pci)] = {
                    "chapter": ch, "rec": info["rec"], "window": info["window"],
                    "quality": info["quality"], "hits": info["hits"],
                    "matched_recs": info["matched_recs"],
                    "psrows": info["psrows"]}
        # 排序：按 PC 窗口中心，得到本章场景在 PC 里的先后；
        # 每段先取自己的窗口（两侧留 2 格余量），相邻重叠的部分在重叠中点切开
        infos.sort(key=lambda x: (x["window"][0] + x["window"][1]) / 2.0)
        spans = [[max(0, x["window"][0] - 2), min(len(units[ch]), x["window"][1] + 3)] for x in infos]
        # 不做切分：差分/歧路场景在 PC 里本来就共用同一段文本，硬切会把两边都毁掉；
        # 重叠保留，页面上标出 PC 单元区间，用户按场景看即可。
        for k, info in enumerate(infos):
            lo, hi = spans[k]
            if hi <= lo:
                hi = lo + 1
            info["pc_range"] = (lo, hi)
            slice_rows.append((info["meta"][0][0], info["meta"][0][1], ch, info["rec"],
                               lo, hi, len(info["psrows"]), info["hits"], round(info["quality"], 3)))
            for pair, pci in info["meta"]:
                scene_info[(pair, pci)]["pc_range"] = (lo, hi)

    with open(os.path.join(A, "scene_slice.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("pair\tpc_index\tchapter\trec\tpc_lo\tpc_hi\tps_rows\tanchors\tquality\n")
        for r in slice_rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    print("写出 scene_slice.tsv（%d 行）" % len(slice_rows))

    if not pair_filter:
        return 0

    mapkeys = load_map_keys()
    print("JPVoice.map 键 %d 条" % len(mapkeys))

    # ---- 生成 HTML ----
    if pair_filter == "all":
        todo = [p for p in pages if p != "月村手記（付録）"]
    else:
        todo = [pair_filter]
    made = []
    for pair in todo:
        scenes = build_pair(pair, answers, scene_info, units, mapkeys)
        if not scenes:
            print("跳过 %s（没有可用场景）" % pair)
            continue
        p = gen_html(pair, scenes)
        n_pc = sum(1 for s in scenes for e in s["pc"] if e["mapped"])
        n_pre = sum(1 for s in scenes for e in s["pc"] if e.get("def"))
        made.append((pair, p, len(scenes), n_pc, n_pre))
        print("写出 %s（%d 场景 / 待补 %d 句 / 预填 %d）" % (p, len(scenes), n_pc, n_pre))

    if len(made) > 1 or pair_filter == "all":
        scenes = build_tokki()
        p = gen_html("月村手記（付録）", scenes)
        made.append(("月村手記（付録）", p, 1, 1, 1))
        print("写出 %s（付録・存在性确认）" % p)
        write_index(made)
    return 0


def load_map_keys():
    keys = set()
    for line in open(os.path.join(ROOT, "JPVoice.map"), encoding="utf-8"):
        p = line.split("\t")
        if p and p[0]:
            keys.add(p[0])
    return keys


def build_pair(pair, answers, scene_info, units, mapkeys):
    scenes = []
    for a in answers:
        if a["pair"] != pair:
            continue
        si = scene_info.get((a["pair"], a["pc_index"]))
        if not si:
            continue
        lo, hi = si["pc_range"]
        us = units[si["chapter"]]
        scene_units = [u for u in us[lo:hi]]
        psrows = si["psrows"]
        mr = si.get("matched_recs") or []
        if len(mr) >= 3:
            ra, rb = min(mr), max(mr)
            trimmed = [x for x in psrows if ra <= x[0] <= rb]
            if len(trimmed) >= max(3, 0.35 * len(psrows)):
                psrows = trimmed
        ps_rows, num = [], 0
        psn = []
        for rec, vid, text in psrows:
            sp, body, kind = ps_info(text)
            if not body:
                continue
            has_voice = bool(vid) and not vid.startswith("!")
            n = None
            if has_voice:
                num += 1
                n = num
                psn.append((n, sp, body, kind))
            ps_rows.append({"num": n, "spk": sp, "text": body,
                            "kind": kind})
        sc = prefill(scene_units, psn)
        pc_rows = []
        for u in scene_units:
            voiced = u["key"] in mapkeys
            mapped = u["kind"] in ("line", "psych") and not voiced
            e = {"no": u["no"], "spk": u["speaker"] or "", "text": u.get("text", ""),
                 "mapped": mapped, "voiced": voiced, "kind": u["kind"]}
            if mapped and u["no"] in sc:
                e["def"] = sc[u["no"]][0]
                e["sc"] = round(sc[u["no"]][1], 3)
            pc_rows.append(e)
        if not any(e["mapped"] for e in pc_rows):
            continue        # 这一场 PC 侧根本不缺语音，不用给用户看
        scenes.append({"title": "PC%02d %s" % (a["pc_index"], a["pc_title"]),
                       "chapter": si["chapter"], "rec": si["rec"],
                       "ps_title": a.get("ps_title", ""),
                       "ps": ps_rows, "pc": pc_rows, "anchors": si["hits"]})
    scenes.sort(key=lambda s: (s["chapter"], s["pc"][0]["no"] if s["pc"] else 0))
    return scenes


def build_tokki():
    """月村手記（付録）：全库找不到正文，只做存在性确认。"""
    return [{"title": "月村手記（確認）", "chapter": "-", "rec": 0, "ps_title": "",
             "ps": [{"num": 1, "spk": "", "text": "月村手記（PS 版・有配音）", "kind": "nar"}],
             "pc": [{"no": 0, "spk": "", "text": "月村手記（PC 版）", "mapped": True,
                     "kind": "nar", "def": 1, "sc": 1.0}],
             "anchors": 1}]


def write_index(made):
    rows = "\n".join(
        '<tr><td>%d</td><td><a href="%s">%s</a></td><td>%d</td><td>%d</td><td>%d</td></tr>'
        % (i + 1, htmllib.escape(os.path.basename(p)), htmllib.escape(pair), n, npc, npre)
        for i, (pair, p, n, npc, npre) in enumerate(made))
    h = """<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>台词级配对 — 17 个问卷</title>
<style>body{font:14px/1.7 system-ui,"Microsoft YaHei",sans-serif;margin:24px;color:#1d2129;background:#f5f7fa}
table{border-collapse:collapse;background:#fff;min-width:640px}th,td{border:1px solid #dde3ea;padding:6px 10px;text-align:left}
th{background:#f0f3f7}a{color:#2563eb}small{color:#666}</style></head><body>
<h1 style="font-size:17px">台词级配对 — 每个配对一个文件</h1>
<p><small>每个文件独立存进度、独立导出 TSV；填完把 TSV 放回 <code>_answer\\</code> 即可。</small></p>
<table><thead><tr><th>#</th><th>配对 / 文件</th><th>场景</th><th>待补台词</th><th>已预填</th></tr></thead>
<tbody>%s</tbody></table></body></html>""" % rows
    p = os.path.join(OUT_HTML, "index.html")
    open(p, "w", encoding="utf-8", newline="\n").write(h)
    print("写出 %s" % p)


if __name__ == "__main__":
    sys.exit(main())

