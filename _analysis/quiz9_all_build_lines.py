# -*- coding: utf-8 -*-
r"""_q7_build_lines2.py —— 重做句子级台账（块切分，修掉旧 _q7_build_lines.py 的三个解析 bug）。

旧解析器的问题（用户 2026-12-15 指出的 0102 行 6、行 174/175 等）：
  1. **换行续行（a4=497/529）在没有对应 REC2 时被挂到"下一条 REC2"上** →
     上一句的尾巴跑到下一句开头（0102 rec175 少了「で」、rec176 变成「で」「へえ……」）。
  2. **漏 REC2 的显示块（如 0102 rec5「？」）整块并进下一条记录**。
  3. **a4=415 说话人名常常比 REC2 晚 ~50ms（或多行记录的末行之后）** → 旧逻辑把它算到下一条记录上
     （0102 行 6 的「要」、行 176 的「幹彦」都是这么来的）。

新做法：
  · 以 CMPTXT 465 为一个"显示块"的开头，497/529 都拼到当前块（不管 REC2 来没来）。
  · 块的主记录号 = 块时间窗里**最早一条 REC2** 的 (chap, rec)。共享字面量会出现同一块里
    REC2 后来跳到别的 rec（如 103 rec108→rec189），以后面的 REC2 为准会把句子切碎，所以只认最早的。
  · 没有 REC2 的块：若夹在两条相邻记录之间、且块数正好等于 rec 差 → 补推记录号（如 rec4 和 rec6 之间的
    rec5「？」）；否则是「PC 新增/表里没有的显示块」，保留为 rec 空的额外行（按上下记录的分数位置排序，不丢句）。
  · 说话人 415 归属：若离该块正文行（任意 465/497/529）≤120ms → 归该块；否则归"当前块"；
    若当前块与下一块之间有 REC2 缺口（中间有缺失记录），这期间的 415 是缺失记录的名字 → 丢弃（不污染邻行）。
    一块收到多个 415 时取离该块最后一行正文最近的那个。
  · 输出 `_analysis\quiz9_all_obs\lines.tsv`：
        chap  rec(可空)  order  speaker  text  pc_vid  avdry_vid  n_scenes  scenes
    order 是章内排序键（正常记录 = rec；额外块 = 夹在前后 rec 之间的分数）。
"""
import bisect
import collections
import glob
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
SC = os.path.join(A, "quiz9_all_obs", "scenes")
OUT = os.path.join(A, "quiz9_all_obs", "lines.tsv")
FULLLOG = os.path.join(A, "quiz9_all_obs", "JPVoice_full.log")
PROLOGUE_LOG = os.path.join(A, "quiz9_all_obs", "JPVoice_prologue.log")
Q6 = os.path.join(A, "quiz6")
REC_RE = re.compile(r"chap=(\d+) rec=(\d+) vid=(\S+)(?: k=(\d+))?")


def parse_slice(f):
    events = []
    for line in open(f, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        p = line.rstrip("\n").split("\t")
        if len(p) < 3 or not p[0].isdigit():
            continue
        events.append((int(p[0]), p[1], p[2], p[3] if len(p) > 3 else ""))
    blocks = []
    recs = []
    spks = []
    pcs = []
    avs = []
    for (t, kind, a4, payload) in events:
        if kind == "CMPTXT":
            if a4.isdigit() and int(a4) >= 465:
                if a4 == "465" or not blocks:
                    blocks.append({"t0": t, "parts": [payload], "tlines": [t], "labs": []})
                else:
                    blocks[-1]["parts"].append(payload)
                    blocks[-1]["tlines"].append(t)
            elif a4 == "415" and payload.strip():
                spks.append((t, payload.strip()))
        elif kind == "REC2":
            mm = REC_RE.search(payload)
            if mm:
                recs.append((t, int(mm.group(1)), int(mm.group(2)), int(mm.group(4) or 0)))
        elif kind == "PC":
            if payload.strip():
                pcs.append((t, payload.strip()))
        elif kind == "AV-DRY":
            if payload.strip():
                avs.append((t, payload.strip()))
    if not blocks:
        return []
    starts = [b["t0"] for b in blocks]
    for (t, ch, rec, kk) in recs:
        i = bisect.bisect_right(starts, t) - 1
        if i < 0:
            i = 0
        blocks[i]["labs"].append((t, ch, rec, kk))
    for b in blocks:
        b["labs"].sort()
        # 同一块里可能先有一条上一条记录的 REC2 k=2（STALE），紧接着才是本块
        # 真正的 REC2 k=1（例：2873172 rec163 k=2 + rec164 k=1）。优先选 k=1。
        if b["labs"]:
            k1 = [x for x in b["labs"] if x[3] == 1]
            sel = min(k1, key=lambda x: x[0]) if k1 else min(b["labs"], key=lambda x: x[0])
            b["rec"] = (sel[1], sel[2])
        else:
            b["rec"] = None
        b["text"] = "".join(p.strip() for p in b["parts"])
        b["spk"] = []
        b["pc"] = []
        b["av"] = []

    # 共享字面量/重复台词/跨章误认：RecProbe 有时会把中间一句认成另一个重号记录，
    # 甚至认成别的章（g08_s016 的 305 rec1288「そうかな？」被认成 102 rec2350，
    # 把 az100207 张冠李戴给 0102 的要）。以本切片出现最多的章为真实章，
    # 在连续的两个同章锚点之间，若块数正好等于条号差-1、且每块正文都与缺号
    # 一一对应，就把中间块全部改回缺号（0102 526→527(真)/2334、g01_s005
    # 188→189(真)/108、g08_s016 1287→[1288,1289]/[102:2350,102:2537]）。
    chapcnt = collections.Counter(b["rec"][0] for b in blocks if b["rec"])
    if chapcnt:
        dom = chapcnt.most_common(1)[0][0]
        # 先处理"中间几块被认成远处的同文记录"：例如 g06_s009 的 526 → 527(被认成2334) → 528、
        # g06_s032 的 2037 → 2038-2040(被认成2244-2246) → 2041、g06_s033 的 2138 → 2139-2141(被认成3072-3074) → 2142。
        # 这些中间块已经带着"另一个章内记录"的标签，所以下面只看连续锚点的旧逻辑会漏掉；
        # 这里向前找下一个同章且条号更大的锚点，要求中间块数 = 条号差-1、中间标签落在区间外、
        # 且正文与缺号逐条对应，才改回。
        labeled = [i for i, b in enumerate(blocks)
                   if b["rec"] and b["rec"][0] == dom]

        def _qtext_ok(b):
            """标签正文和 Q6 对得上（允许 Q6 旁白多一个前引号的写法）。"""
            if not b["rec"]:
                return False
            q = q6_row(*b["rec"])
            if not q:
                return False
            qt, bt = nl(q.get("text")), nl(b.get("text"))
            return qt == bt or qt == "「" + bt or bt == "「" + qt

        for pos, ia in enumerate(labeled):
            if not blocks[ia]["rec"]:
                continue
            ra = blocks[ia]["rec"][1]
            for jb in labeled[pos + 1:]:
                if not blocks[jb]["rec"]:
                    continue
                rc = blocks[jb]["rec"][1]
                if rc <= ra:
                    continue
                n = jb - ia - 1
                if n <= 0 or rc - ra - 1 != n:
                    continue
                bad = False
                for k in range(ia + 1, jb):
                    rr = blocks[k]["rec"]
                    if rr and rr[0] == dom and ra < rr[1] < rc:
                        bad = True
                        break
                if bad:
                    continue
                assigns = []
                ok = True
                for k in range(ia + 1, jb):
                    r = ra + (k - ia)
                    q = q6_row(dom, r)
                    if not q or nl(q.get("text")) != nl(blocks[k]["text"]):
                        ok = False
                        break
                    assigns.append((k, r))
                if not ok:
                    continue
                for idx, r in assigns:
                    if blocks[idx]["rec"] != (dom, r):
                        blocks[idx]["rec"] = (dom, r)
                        blocks[idx]["relabeled"] = True
                break
        anchors = [i for i, b in enumerate(blocks)
                   if b["rec"] and b["rec"][0] == dom]
        for ai in range(len(anchors) - 1):
            ia, ic = anchors[ai], anchors[ai + 1]
            ca, ra = blocks[ia]["rec"]
            cc, rc = blocks[ic]["rec"]
            n = ic - ia - 1
            if ca != dom or cc != dom or n <= 0 or rc - ra - 1 != n:
                continue
            assigns = []
            ok = True
            for kk in range(1, n + 1):
                r = ra + kk
                q = q6_row(dom, r)
                if not q or nl(q.get("text")) != nl(blocks[ia + kk]["text"]):
                    ok = False
                    break
                assigns.append((ia + kk, r))
            if not ok:
                continue
            for idx, r in assigns:
                if blocks[idx]["rec"] != (dom, r):
                    blocks[idx]["rec"] = (dom, r)
                    blocks[idx]["relabeled"] = True

        # 标签正文对不上、但相邻锚点之间正好有另一条正文完全相同的记录：
        # 典型是场景第一句带着上一句留下的 k=2 标签（g06_s034 开头「……え？」被认成 2148，
        # 实际是 2156）。只在范围内唯一命中时才改。
        def _q_ok(b):
            if not b["rec"] or b["rec"][0] != dom:
                return False
            q = q6_row(*b["rec"])
            if not q:
                return False
            qt, bt = nl(q.get("text")), nl(b.get("text"))
            return qt == bt or qt == "「" + bt or bt == "「" + qt

        _trusted = set(i for i, b in enumerate(blocks) if _q_ok(b))
        for i, b in enumerate(blocks):
            if not b["rec"] or b["rec"][0] != dom or _q_ok(b):
                continue
            pi = None
            for k in range(i - 1, -1, -1):
                if k in _trusted:
                    pi = k
                    break
            ni = None
            for k in range(i + 1, len(blocks)):
                if k in _trusted:
                    ni = k
                    break
            if pi is not None and ni is not None and blocks[ni]["rec"][1] > blocks[pi]["rec"][1] + 1:
                lo, hi = blocks[pi]["rec"][1] + 1, blocks[ni]["rec"][1]
            elif ni is not None:
                hi = blocks[ni]["rec"][1]
                lo = max(0, hi - 12)
            elif pi is not None:
                lo = blocks[pi]["rec"][1] + 1
                hi = lo + 12
            else:
                continue
            bt = nl(b.get("text"))
            cands = [r for r in range(lo, hi)
                     if (q6_row(dom, r) or {}).get("text") is not None
                     and nl(q6_row(dom, r).get("text")) == bt]
            if len(cands) == 1 and cands[0] != b["rec"][1]:
                b["rec"] = (dom, cands[0])
                b["relabeled"] = True

        # 区间里缺 N 个条号、中间却多了块（例：g04_s030 的 2159→2161 中间有
        # 要「はい？」（被认成远处的 343）和一句无 REC2 的旁白；g07_s016 的 665→673
        # 中间 8 个块对应 7 个缺号 + 1 句额外旁白）。按 quiz6 正文顺序把缺号贪心配给
        # 中间块；配不上的块去掉标签当额外块。只处理"下一个可信且条号更大的锚点"区间。
        def _text_eq_r(b, r):
            q = q6_row(dom, r)
            if not q:
                return False
            qt, bt = nl(q.get("text")), nl(b.get("text"))
            return qt == bt or qt == "「" + bt or bt == "「" + qt

        _trusted3 = [i for i, b in enumerate(blocks)
                     if b["rec"] and b["rec"][0] == dom and _q_ok(b)]
        for pos, ia in enumerate(_trusted3):
            if not blocks[ia]["rec"]:
                continue
            ra = blocks[ia]["rec"][1]
            jb = None
            for cand in _trusted3[pos + 1:]:
                if blocks[cand]["rec"] and blocks[cand]["rec"][1] > ra:
                    jb = cand
                    break
            if jb is None:
                continue
            rc = blocks[jb]["rec"][1]
            N = rc - ra - 1
            if N <= 0:
                continue
            mids = list(range(ia + 1, jb))
            if len(mids) < N:
                continue
            if (len(mids) == N
                    and all(blocks[k]["rec"] == (dom, ra + 1 + idx)
                            for idx, k in enumerate(mids))):
                continue
            matched = {}
            mi = 0
            ok = True
            for r in range(ra + 1, rc):
                while mi < len(mids):
                    k = mids[mi]
                    mi += 1
                    if _text_eq_r(blocks[k], r):
                        matched[k] = r
                        break
                else:
                    ok = False
                    break
            if not ok or len(matched) != N:
                continue
            for k in mids:
                if k in matched:
                    r = matched[k]
                    if blocks[k]["rec"] != (dom, r):
                        blocks[k]["rec"] = (dom, r)
                        blocks[k]["relabeled"] = True
                elif blocks[k]["rec"]:
                    blocks[k]["rec"] = None
                    blocks[k]["extra_dropped"] = True

        # 最后处理一种很窄的坏标签：两个正文都对得上 Q6、条号本来就连号（rc = ra+1）的
        # 可信锚点之间**只夹着 1 个块**，而且这个块被认成了更远的记录（label > rc）。
        # 例：g02_s027 的 Ｍ「…………」夹在 104:2125 和 104:2126 之间，却被认成 104:2148。
        # 这种块不可能是缺号，只能是 Q6 里没有的额外显示句 → 去掉标签，当额外块处理。
        # 只做 n==1 的窄情形，避免伤到"中间一大段其实是正常连续记录、只是右锚点带了
        # 远处旧标签"的长区间（g08_s002/g16_s004/g07_s016 等）。
        labeled2 = [i for i, b in enumerate(blocks)
                    if b["rec"] and b["rec"][0] == dom]
        for pos, ia in enumerate(labeled2):
            if not blocks[ia]["rec"]:
                continue
            ra = blocks[ia]["rec"][1]
            for jb in labeled2[pos + 1:]:
                if not blocks[jb]["rec"]:
                    continue
                rc = blocks[jb]["rec"][1]
                if rc <= ra:
                    continue
                if (jb - ia == 2 and rc - ra == 1
                        and _q_ok(blocks[ia]) and _q_ok(blocks[jb])):
                    k = ia + 1
                    rr = blocks[k]["rec"]
                    if rr and (rr[0] != dom or rr[1] > rc):
                        blocks[k]["rec"] = None
                        blocks[k]["extra_dropped"] = True
                    break

    # 415 归属
    tt = sorted((tl, i) for i, b in enumerate(blocks) for tl in b["tlines"])
    ttimes = [x[0] for x in tt]
    for (t, txt) in spks:
        j = bisect.bisect_left(ttimes, t)
        di = None
        if j < len(ttimes) and ttimes[j] == t:
            di = tt[j][1]
        if di is None:
            dp = t - ttimes[j - 1] if j > 0 else None
            dn = ttimes[j] - t if j < len(ttimes) else None
            if dp is not None and dp <= 120 and (dn is None or dp <= dn):
                di = tt[j - 1][1]
            elif dn is not None and dn <= 120 and (dp is None or dn < dp):
                di = tt[j][1]
            else:
                k = bisect.bisect_right(starts, t) - 1
                if k < 0:
                    continue
                if k + 1 < len(blocks):
                    a = blocks[k]["rec"]
                    nb = blocks[k + 1]["rec"]
                    if a and nb and a[0] == nb[0] and nb[1] - a[1] > 1 and t < blocks[k + 1]["t0"]:
                        continue        # 缺失记录的名字，别污染邻行
                di = k
        if di is not None:
            blocks[di]["spk"].append((t, txt))

    # PC / AV-DRY 归属
    pc_starts = starts
    for (t, v) in pcs:
        j = bisect.bisect_left(pc_starts, t)
        if j < len(pc_starts):
            # 语音常在正文前 ~47ms；偶尔提前几百 ms（304 rec1021 那种 641ms），放宽到 3s
            if pc_starts[j] - t <= 3000:
                blocks[j]["pc"].append((t, v))
    for (t, v) in avs:
        k = bisect.bisect_right(starts, t) - 1
        if k >= 0:
            blocks[k]["av"].append((t, v))
    for b in blocks:
        if b["spk"]:
            b["speaker"] = min(b["spk"], key=lambda x: abs(x[0] - b["tlines"][-1]))[1]
        else:
            b["speaker"] = ""
        # 叙述/心理没有名字牌；415 经常是上一句名字的延迟重合成（0102 rec502 的「要」）。
        # 台词/心理只有以引号/括号开头时才保留说话人。
        if b["text"].lstrip()[:1] not in ("「", "『", "（", "("):
            b["speaker"] = ""
    return blocks


def read_events(f):
    out = []
    for line in open(f, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        p = line.rstrip("\n").split("\t")
        if len(p) < 3 or not p[0].isdigit():
            continue
        out.append((int(p[0]), p[1], p[2], p[3] if len(p) > 3 else ""))
    return out


def gap_spks(blocks, events):
    """被 parse_slice 丢弃的 415：夹在两个相邻块之间、REC2 有缺口时的名字牌。"""
    spks = [(t, pl.strip()) for (t, k, a4, pl) in events
            if k == "CMPTXT" and a4 == "415" and pl.strip()]
    ttimes = sorted((tl, i) for i, b in enumerate(blocks) for tl in b["tlines"])
    ts = [x[0] for x in ttimes]
    starts = [b["t0"] for b in blocks]
    for (t, txt) in spks:
        j = bisect.bisect_left(ts, t)
        if j < len(ts) and ts[j] == t:
            continue
        dp = t - ts[j - 1] if j > 0 else None
        dn = ts[j] - t if j < len(ts) else None
        if (dp is not None and dp <= 120 and (dn is None or dp <= dn)) or \
           (dn is not None and dn <= 120 and (dp is None or dn < dp)):
            continue
        k = bisect.bisect_right(starts, t) - 1
        if k < 0 or k + 1 >= len(blocks):
            continue
        a = blocks[k]["rec"]
        nb = blocks[k + 1]["rec"]
        if a and nb and a[0] == nb[0] and nb[1] - a[1] > 1 and t < blocks[k + 1]["t0"]:
            yield t, txt, k


_q6cache = {}


def q6_row(chap, rec):
    """回到脚本记录（quiz6 的 pc 序列）取缺失记录的正文/说话人。"""
    if chap not in _q6cache:
        label = "op" if chap == 1000 else "%04d" % chap
        p = os.path.join(Q6, label + ".html")
        s = open(p, encoding="utf-8").read()
        m = re.search(r"const DATA\s*=\s*", s)
        d, _ = json.JSONDecoder().raw_decode(s[m.end():])
        _q6cache[chap] = d["pc"]
    rows = _q6cache[chap]
    return rows[rec] if 0 <= rec < len(rows) else None


def nl(s):
    return (s or "").replace("\r", "").replace("\n", "")


def load_glyph_lines(path):
    """读全量日志里的 LINE（文字层 L=0）：这是显示层真正画出的行长，
    不受 CMPTXT 72 字节截断/去重影响。"""
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for ln in f:
            p = ln.rstrip("\r\n").split("\t")
            if len(p) >= 4 and p[0].isdigit() and p[1] == "LINE" and p[2] == "0":
                out.append((int(p[0]), p[3].strip()))
    out.sort(key=lambda x: x[0])
    return out


def load_chap_timeline(path):
    """全量日志里的 CHAP 切换时间线：[(t, chap), ...]（日志每次重启游戏会从头记，只覆盖那一轮）。"""
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for ln in f:
            p = ln.rstrip("\r\n").split("\t")
            if len(p) >= 3 and p[0].isdigit() and p[1] == "CHAP":
                ch = int(p[2])
                if not out or out[-1][1] != ch:
                    out.append((int(p[0]), ch))
    return out


def slice_in_timeline(blocks, timeline):
    """切片的时间段是否落在全量日志同一轮的同一章里（同一轮才适合拿 LINE 补字）。"""
    if not blocks or not timeline:
        return False
    chapcnt = collections.Counter(b["rec"][0] for b in blocks if b["rec"])
    if not chapcnt:
        return False
    dom = chapcnt.most_common(1)[0][0]
    t0 = blocks[0]["t0"] + 1          # 跳过日志头/启动阶段（t≈0）
    t1 = blocks[-1]["t0"]
    times = [x[0] for x in timeline]
    k = bisect.bisect_right(times, t0) - 1
    if k < 0:
        return False
    te = timeline[k + 1][0] if k + 1 < len(timeline) else 10 ** 12
    return timeline[k][1] == dom and t1 <= te


def enrich_glyph_text(blocks, events, glines):
    """用 LINE 层的整行文字补全 CMPTXT 被截断的续行。
    只把“本块还没有的字形行”接在已捕获的 CMPTXT 正文后面，并过滤说话人名/场景标题。"""
    names = set()
    for (_t, kind, a4, pl) in events:
        if kind == "CMPTXT" and a4 == "415" and pl.strip():
            names.add(pl.strip())
    for b in blocks:
        if b.get("rec"):
            q = q6_row(*b["rec"])
            if q and (q.get("spk") or "").strip():
                names.add((q.get("spk") or "").strip())
    # 最后一页的场景列表/标题在个别切片里会落在本块时间窗后面；过滤掉它们
    titles = set()
    try:
        d = json.load(open(os.path.join(A, "quiz9_all_obs", "scene_list.json"), encoding="utf-8"))
        for g in d.get("groups", []):
            for sc in g.get("scenes", []):
                if sc.get("title"):
                    titles.add(sc["title"])
    except Exception:
        pass
    times = [x[0] for x in glines]
    for i, b in enumerate(blocks):
        t0 = b["t0"]
        t1 = blocks[i + 1]["t0"] if i + 1 < len(blocks) else t0 + 10000
        lo = bisect.bisect_left(times, t0)
        hi = bisect.bisect_left(times, t1)
        parts = []
        for (_t, txt) in glines[lo:hi]:
            if not txt or txt in names or txt in titles:
                continue
            if parts and parts[-1] == txt:
                continue
            parts.append(txt)
        base = b.get("text", "")
        if not parts:
            continue
        text = base
        for g in parts:
            if not g or g in text:
                continue
            if text and g.startswith(text):
                text = g
                continue
            text += g
        # 如果 CMPTXT 只是脚本正文的前缀（被 72 字节截断/续行被吞），
        # 用脚本全文补全；若字形行已完整且与脚本一致则等价。
        if b.get("rec"):
            q = q6_row(*b["rec"])
            if q:
                qtxt = nl(q.get("text"))
                if qtxt.startswith(base):
                    text = qtxt
        b["text"] = text
    return blocks


def meta_tag(f):
    meta = open(f, encoding="utf-8").readline()
    m = re.search(r"gid=(\d+) idx=(\d+)", meta)
    return "g%02d_s%03d" % (int(m.group(1)), int(m.group(2))) if m else os.path.basename(f)


def main():
    stat = collections.Counter()
    agg = collections.OrderedDict()
    # key: ("R",chap,rec) 或 ("E",chap,round(order,4),text)
    def add(key, chap, rec, order, speaker, text, pc, av, tag):
        d = agg.get(key)
        if d is None:
            agg[key] = {"chap": chap, "rec": rec, "order": order,
                        "speaker": collections.Counter([speaker] if speaker else []),
                        "text": text,
                        "pc": collections.Counter(pc), "av": collections.Counter(av),
                        "scenes": {tag}}
        else:
            if speaker:
                d["speaker"][speaker] += 1
            if len(text) > len(d["text"]):
                d["text"] = text
            for v in pc:
                d["pc"][v] += 1
            for v in av:
                d["av"][v] += 1
            d["scenes"].add(tag)

    recovered = {}
    glines = load_glyph_lines(FULLLOG) if os.path.exists(FULLLOG) else []
    timeline = load_chap_timeline(FULLLOG) if os.path.exists(FULLLOG) else []
    glines_op = load_glyph_lines(PROLOGUE_LOG) if os.path.exists(PROLOGUE_LOG) else []
    for f in sorted(glob.glob(os.path.join(SC, "*.tsv"))):
        tag = meta_tag(f)
        blocks = parse_slice(f)
        events = read_events(f)
        if not blocks:
            continue
        # 每个场景切片都来自某一轮游戏进程；日志重启后会从头记，所以只有和全量日志同一轮、
        # 同一章的切片才能用那轮的 LINE 补字，否则会把另一章的文字拼进来（早几轮的切片用不到全量日志）。
        if tag.startswith("op_"):
            gl = glines_op
        else:
            gl = glines if slice_in_timeline(blocks, timeline) else []
        if gl:
            blocks = enrich_glyph_text(blocks, events, gl)
        # 最后的兜底：即使没有同一轮的 LINE 可补，只要 CMPTXT 正文是 quiz6 脚本全文的
        # 前缀（续行被吞/截断），就用脚本全文补全（g03_s018/s019 rec919）。
        for b in blocks:
            if not b.get("rec"):
                continue
            q = q6_row(*b["rec"])
            if q:
                qtxt = nl(q.get("text"))
                bt = nl(b.get("text", ""))
                if qtxt.startswith(bt) and len(qtxt) > len(bt):
                    b["text"] = qtxt
        # 补推 rec
        lab_idx = [i for i, b in enumerate(blocks) if b["rec"]]
        # leading
        if blocks and not blocks[0]["rec"] and lab_idx:
            first = blocks[lab_idx[0]]["rec"]
            n = lab_idx[0]
            stat["leading"] += n
            for k in range(n):
                rec = first[1] - (n - k)
                if rec >= 0:
                    blocks[k]["rec"] = (first[0], rec)
                    blocks[k]["inferred"] = True
        for a, b in zip(lab_idx, lab_idx[1:]):
            if b == a + 1:
                continue
            ca, ra = blocks[a]["rec"]
            cb, rb = blocks[b]["rec"]
            mid = list(range(a + 1, b))
            if ca == cb and rb > ra and (b - a) == (rb - ra):
                for k, i in enumerate(mid):
                    blocks[i]["rec"] = (ca, ra + 1 + k)
                    blocks[i]["inferred"] = True
                    stat["inferred_gap"] += 1
            else:
                stat["unresolved_gap_blocks"] += len(mid)
        # trailing
        if blocks and not blocks[-1]["rec"]:
            n = 0
            for i in range(len(blocks) - 1, -1, -1):
                if blocks[i]["rec"]:
                    break
                n += 1
            if n < len(blocks):
                last = blocks[len(blocks) - n - 1]["rec"]
                for k in range(n):
                    blocks[len(blocks) - n + k]["rec"] = (last[0], last[1] + 1 + k)
                    blocks[len(blocks) - n + k]["inferred"] = True
                    stat["inferred_trail"] += 1

        # 额外块 order：夹在最近前后带 rec 的块之间
        for i, b in enumerate(blocks):
            if b["rec"]:
                b["order"] = float(b["rec"][1])
                continue
            prev = next_ = None
            for j in range(i - 1, -1, -1):
                if blocks[j]["rec"]:
                    prev = j
                    break
            for j in range(i + 1, len(blocks)):
                if blocks[j]["rec"]:
                    next_ = j
                    break
            if prev is not None and next_ is not None:
                m = 0
                for j in range(prev + 1, next_):
                    if not blocks[j]["rec"]:
                        m += 1
                k = 0
                for j in range(prev + 1, i + 1):
                    if not blocks[j]["rec"]:
                        k += 1
                pr = blocks[prev]["rec"][1]
                nr = blocks[next_]["rec"][1]
                span = nr - pr if nr > pr else 1.0
                b["order"] = pr + span * k / (m + 1.0)
            elif prev is not None:
                pr = blocks[prev]["rec"][1]
                k = sum(1 for j in range(prev + 1, i + 1) if not blocks[j]["rec"])
                b["order"] = pr + 0.5 * k
            elif next_ is not None:
                nr = blocks[next_]["rec"][1]
                k = sum(1 for j in range(i, next_) if not blocks[j]["rec"])
                b["order"] = nr - 0.5 * k
            else:
                b["order"] = 0.0

        for b in blocks:
            if b["rec"]:
                chap, rec = b["rec"]
                key = ("R", chap, rec)
                pcs = [v for _, v in b["pc"]]
                avs = [v for _, v in b["av"]]
                add(key, chap, rec, float(rec), b["speaker"], b["text"], pcs, avs, tag)
                stat["blocks_labeled"] += 1
            else:
                prev_chap = blocks[0]["rec"][0] if any(x["rec"] for x in blocks) else 0
                # 用最近的 rec 的 chap；没有就用块里任何信息（不可能）
                c = None
                for j in range(len(blocks)):
                    if blocks[j]["rec"]:
                        c = blocks[j]["rec"][0]
                        break
                if c is None:
                    continue
                key = ("E", c, round(b["order"], 4), b["text"])
                pcs = [v for _, v in b["pc"]]
                avs = [v for _, v in b["av"]]
                add(key, c, "", b["order"], b["speaker"], b["text"], pcs, avs, tag)
                stat["blocks_extra"] += 1

        # 修复 CmpRecent 吞行：同一 src+文本 5 秒内重复时，DLL 把第二次合成整个吞掉
        # （既不写 CMPTXT/REC2 也不播补丁音）。两个观测块之间恰好缺一个脚本记录、
        # 且该记录正文在缺口前 5 秒内已经显示过，就补回这个显示块：
        # 正文取观测到的重复块（CMPTXT 原文），条号/说话人用脚本记录与 415 确认。
        # 注意：415 名字牌本身也会被 CmpRecent 吞，所以不能把“缺口里有 415”当成必要条件；
        # 0102 rec408 要「…………」 就没有任何 415/CMPTXT/REC2，只有 CmpRecent 能解释。
        drops = list(gap_spks(blocks, events))
        by_k = collections.defaultdict(list)
        for (tt, ss, kk) in drops:
            by_k[kk].append((tt, ss))
        for k in range(len(blocks) - 1):
            a, b = blocks[k], blocks[k + 1]
            if not a["rec"] or not b["rec"]:
                continue
            ca, ra = a["rec"]
            cb, rb = b["rec"]
            if ca != cb or rb - ra != 2:
                continue
            r = ra + 1
            q = q6_row(ca, r)
            if not q:
                continue
            qt = nl(q.get("text"))
            if not qt:
                continue
            hit = None
            for j in range(k, -1, -1):
                if a["tlines"][-1] - blocks[j]["t0"] > 5000:
                    break
                if nl(blocks[j]["text"]) == qt:
                    hit = blocks[j]
                    break
            if hit is None:
                continue
            qspk = (q.get("spk") or "").strip()
            if q.get("kind") == "nar":
                qspk = ""
            elif not qspk:
                # 415 本身也会被 CmpRecent 吞（同名 5 秒内重合成）：用缺口里
                # 前一句结束之后出现的最后一个名字牌；等于上一块首字时刻的 415 是上一句延迟名字，排除。
                gsp = [s for (tt, s) in by_k.get(k, []) if tt > a["tlines"][-1] + 120]
                if gsp:
                    qspk = gsp[-1]
                elif (hit["rec"] and hit["rec"][0] == ca and
                      2 <= r - hit["rec"][1] <= 4 and hit["speaker"] and
                      hit["speaker"] != (a["speaker"] or (q6_row(ca, ra) or {}).get("spk", ""))):
                    # 没有 415 时，若同文重复块就在前面两三句内且说话人和前一句不同，
                    # 用它的名字牌；相同则多半是对话另一方在沉默，不能乱套（306 rec712 是あずさ不是光伸）
                    qspk = hit["speaker"]
            key = ("R", ca, r)
            d = recovered.get(key)
            if d is None:
                d = recovered[key] = {"chap": ca, "rec": r, "speakers": collections.Counter(),
                                      "text": hit["text"], "scenes": set()}
            if qspk:
                d["speakers"][qspk] += 1
            if len(hit["text"]) > len(d["text"]):
                d["text"] = hit["text"]
            d["scenes"].add(tag)

    # 只补台账里确实没有的条号（别的场景已经观测到的不动）
    n_recov = 0
    for key, d in recovered.items():
        if key in agg:
            continue
        agg[key] = {"chap": d["chap"], "rec": d["rec"], "order": float(d["rec"]),
                    "speaker": d["speakers"], "text": d["text"],
                    "pc": collections.Counter(), "av": collections.Counter(),
                    "scenes": d["scenes"]}
        n_recov += 1
    stat["recovered_suppressed"] = n_recov

    rows = []
    for k, d in agg.items():
        spk = d["speaker"].most_common(1)[0][0] if d["speaker"] else ""
        pc = d["pc"].most_common(1)[0][0] if d["pc"] else ""
        av = d["av"].most_common(1)[0][0] if d["av"] else ""
        rows.append((d["chap"], d["rec"], d["order"], spk, d["text"], pc, av,
                     len(d["scenes"]), ",".join(sorted(d["scenes"]))))

    # 415 没抓到的行：用「实机同现」学出来的 (语音 id 前两位 → 说话人名) 补
    # （只用本台账里同时看到过 id 和 415 名的行统计；纯度 ≥85% 且样本 ≥5 才学）
    pref = collections.defaultdict(collections.Counter)
    for r in rows:
        if not r[3]:
            continue
        t = 0
        for v in (r[5], r[6]):
            if v and len(v) >= 2:
                pref[v[:2]][r[3]] += 1
    vmap = {}
    for p, c in pref.items():
        tot = sum(c.values())
        if tot >= 5 and c.most_common(1)[0][1] / tot >= 0.85:
            vmap[p] = c.most_common(1)[0][0]
    n_fill = 0
    rows2 = []
    for r in rows:
        if not r[3] and r[4].lstrip()[:1] in ("「", "『", "（", "("):
            v = r[5] or r[6]
            if v and len(v) >= 2 and v[:2] in vmap:
                r = (r[0], r[1], r[2], vmap[v[:2]]) + r[4:]
                n_fill += 1
        rows2.append(r)
    rows = rows2
    rows.sort(key=lambda r: (r[0], r[2], str(r[1])))
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("chap\trec\torder\tspeaker\ttext\tpc_vid\tavdry_vid\tn_scenes\tscenes\n")
        for r in rows:
            f.write("%d\t%s\t%.4f\t%s\t%s\t%s\t%s\t%d\t%s\n"
                    % (r[0], r[1], r[2], r[3], r[4].replace("\t", " "), r[5], r[6], r[7], r[8]))
    os.replace(tmp, OUT)
    print("STATS", dict(stat), "vid_prefix_filled", n_fill, "prefix_map", vmap)
    print("写出 %s：%d 行（其中 rec 空=额外块 %d）"
          % (OUT, len(rows), sum(1 for r in rows if r[1] == "")))


if __name__ == "__main__":
    main()
