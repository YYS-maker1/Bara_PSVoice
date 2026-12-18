# -*- coding: utf-8 -*-
r"""quiz9_build.py —— quiz8：PC 侧=实机观测（lines_all.tsv），PS 侧=quiz6 原样；自动预填=引号内容+上下文。

要点：
  · 页面模板/CSS/JS 全部直接取 quiz6 的 HTML；只换 DATA、localStorage 命名空间、导出文件名。
  · PS 侧（DATA.ps）逐字复制 quiz6（同为 quiz6 的章节划分/编号）。
  · PC 侧（DATA.pc）只来自实机证据 `_analysis/quiz7/lines_all2.tsv`（2026-12-15 重做的块级台账）：
        chap,rec(可空),order,speaker,text,pc_vid,avdry_vid,n_scenes,scenes
    按 chap 分页（102→0102 … 607→0607，1000→op），行序按 order（正常记录=rec，额外块=夹在前后 rec 之间的分数）。
    rec 为空的「额外块」是实机显示了、但补丁 REC2 表里没有对应条号的句子（PC 新增/共享字面量），照样给输入框。
    state: PC 日志里引擎真播了 → native（显示 原生语音 + id，不用填）；
           没播 → todo（line/psych 给输入框要填；nar 显示（叙述））。
    不复用任何旧 quiz 的 PC 行、old pre、JPVoice.map。

  · 自动预填（2026-12-15 用户要求：**不能只看引号内容，还要看前后上下文；一行 PS 语音允许对应多行 PC 语音**）：
      用「邻域 key 链 + 锚点位置」做上下文打分：
        key = 台词取引号内内容（去空白/标点归一），旁白取正文（去空白/标点归一）；
        锚点 = (a) 本行 key 在 PS 里唯一 的行； (b) 原生行 pc_vid ↔ PS vid 唯一的行（仅在没有 key 锚点时用）。
        上下文分 = 前后 ±4 行 PC 与 ±8 行 PS 的 key 顺序链（加权 LIS）
                 + 前后 ±12 行锚点的相对位置一致性（含「候选是否夹在最近两锚点之间」）
                 + 说话人（两边都有名且相同 +0.25）
      分档：
        1.00  引号内容在 PS 唯一，且上下文支持
        0.50  引号内容在 PS 唯一，但上下文不支持/对不上（黄框，别当确定答案）
        0.90  引号内容多处，上下文明显胜出（best 的上下文分 >0.1 且领先 ≥0.5）
        0.80  引号内容多处，上下文较弱但胜出（领先 ≥0.2；或位置锚点强）
        0.70  引号内容只在去标点后对得上（如「え…？」vs「え？」），上下文唯一/胜出
        0.60  PS 没有同内容，但本行被前后紧邻锚点（各 ≤12 行）夹住，区间内 PS 有且仅有一句
              近似内容（去标点编辑相似度 ≥0.55 且明显领先、上下文支持）→ 按上下文补配
        其余 → 留空不猜（miss / unresolved / noquote）
      同一个 PS 编号允许重复填给多行 PC（同一句共享录音）。

用法：
    py _analysis\quiz9_build.py            # 全部
    py _analysis\quiz9_build.py --dry      # 只统计不写文件
    py _analysis\quiz9_build.py 0102 op    # 只出指定章
"""
import bisect
import collections
import csv
import difflib
import html as htmllib
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
Q6 = os.path.join(A, "quiz6")
Q7 = os.path.join(A, "quiz7")
OUT = os.path.join(A, "quiz9")
LINES = os.path.join(A, "quiz9_all_obs", "lines.tsv")
# 活动写真组 → 剧本章：quiz9 每个章只用它自己那组「活动写真」的 PC 行
GROUP_OF_CHAP = {
    103: 1, 104: 2, 105: 3, 106: 4, 107: 5, 102: 6,
    304: 7, 305: 8, 306: 9, 307: 10,
    405: 11, 406: 12, 407: 13, 506: 14, 507: 15, 607: 16,
}

# 序章（1000）第一句 rec=0 的观测补丁：
#   跑序章时 _q7_prologue.py 是从「正文已经在画面上」那一刻才开始截日志的，
#   所以打开序章时立刻显示的第一句 子供「…おかあさま？」 在日志起点之前，op_0001.tsv 里没有它。
#   同一句在章 102 的 g06_s035 里被实机观测到（lines_all 102:2195：子供「…おかあさま？」，
#   无 PC 原生语音、patch 本会自播 m4020001），quiz6/op.html 的 PC 首行与 JPVoice.recs 的 1000:0
#   也都是这一句。这里把它补回 op 侧 PC 行首（rec=0），状态按「没观测到原生语音」= todo。
#   新台账列：chap rec order speaker text pc_vid avdry_vid n_scenes scenes
OP_FIRST = ["1000", "0", "-0.5", "子供", "「…おかあさま？」", "", "m4020001", "1", "op_0001.tsv"]

QOPEN = "「『\"'"
QCLOSE = "」』\"'"
CTX_PUNCT = set("「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★ 　\r\n\t")

R1, R2 = 4, 8          # 上下文窗口：PC ±4 行、PS ±8 行
R_ANCHOR = 12          # 锚点位置一致性窗口（PC 行）
R_GAP = 12             # 补配时允许离最近锚点多少行

SCORE_LABEL = {1.0: "A_uniq", 0.9: "B_ctx", 0.8: "B_ctx_weak",
               0.7: "C_near", 0.6: "C_gap", 0.5: "A_ctx_weak"}


def core(s):
    """引号里的内容（只取这一层，去掉所有空白和引号/括号字符）。

    · 有 「」/『』/直引号 → 取第一个开引号到最后一个闭引号之间；
    · 否则开头是（/（ → 取括号内（独白行）；
    · 都没有 → None。
    保留内容里的标点（…？等）用于精确比较；上下文比较时再用 ctxnorm 去标点。
    """
    s = s or ""
    i = None
    for k, ch in enumerate(s):
        if ch in QOPEN:
            i = k
            break
    if i is not None:
        j = None
        for k in range(len(s) - 1, i, -1):
            if s[k] in QCLOSE:
                j = k
                break
        c = s[i + 1:j] if j is not None else s[i + 1:]
    else:
        t = s.lstrip()
        if t[:1] in "（(":
            j = None
            for k in range(len(t) - 1, 0, -1):
                if t[k] in "）)":
                    j = k
                    break
            c = t[1:j] if j is not None else t[1:]
        else:
            return None
    c = c.replace("\r", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return "".join(ch for ch in c if ch not in QOPEN + QCLOSE + "（）()")


def ctxnorm(s):
    """上下文比较用：去掉空白和各类标点/引号。"""
    return "".join(ch for ch in (s or "") if ch not in CTX_PUNCT)


def rowkey(text):
    """上下文 key：台词取引号内内容，旁白取全文；都去标点归一。空则 None。"""
    t = (text or "").lstrip()
    kind = "line" if t[:1] in "「『" else ("psych" if t[:1] in "（(" else "nar")
    if kind in ("line", "psych"):
        c = core(text)
        if c:
            cc = ctxnorm(c)
            if cc:
                return "q:" + cc
    n = ctxnorm(text)
    return "t:" + n if n else None


def kind_of(t):
    t = (t or "").lstrip()
    if t[:1] in "「『":
        return "line"
    if t[:1] in "（(":
        return "psych"
    return "nar"


def label(ch):
    return "op" if ch == 1000 else "%04d" % ch


def load_q6(lb):
    p = os.path.join(Q6, lb + ".html")
    s = open(p, encoding="utf-8").read()
    m = re.search(r"const DATA\s*=\s*", s)
    if not m:
        raise RuntimeError("no DATA: " + p)
    d, _ = json.JSONDecoder().raw_decode(s[m.end():])
    return d


def load_obs():
    obs = collections.defaultdict(list)
    ix = {}
    with open(LINES, encoding="utf-8") as f:
        head = f.readline().rstrip("\n").split("\t")
        ix = {h: i for i, h in enumerate(head)}
        for ln in f:
            if not ln.strip():
                continue
            r = ln.rstrip("\n").split("\t")
            obs[int(r[ix["chap"]])].append(r)
    if 1000 in obs and not any(r[ix["rec"]] == "0" for r in obs[1000]):
        obs[1000].append(OP_FIRST)
    for ch in list(obs):
        # quiz9 每章只用自己那组活动写真的 PC 行（序章不在此表，不筛）
        gid = GROUP_OF_CHAP.get(ch)
        if gid:
            tag = "g%02d_" % gid
            obs[ch] = [r for r in obs[ch]
                       if any(x.startswith(tag) for x in (r[ix["scenes"]] or "").split(","))]
        obs[ch].sort(key=lambda r: float(r[ix["order"]]))
    return obs


def ctx_chain(i, pkeys, j, skeys):
    """上下文相似度：PC[i±R1] 与 PS[j±R2] 的 key 做加权顺序链（空 key 跳过，自己不算）。"""
    A_ = []
    for d in range(-R1, R1 + 1):
        if d == 0:
            continue
        k = i + d
        if 0 <= k < len(pkeys) and pkeys[k]:
            A_.append((d, pkeys[k]))
    B_ = []
    for e in range(-R2, R2 + 1):
        if e == 0:
            continue
        k = j + e
        if 0 <= k < len(skeys) and skeys[k]:
            B_.append((e, skeys[k]))
    if not A_ or not B_:
        return 0.0
    pairs = [(d, e) for d, ka in A_ for e, kb in B_ if ka == kb]
    if not pairs:
        return 0.0
    pairs.sort()
    dp = []
    best = 0.0
    for x, (d, e) in enumerate(pairs):
        w = 2.0 / ((1 + abs(d)) * (1 + abs(e)))
        b = w
        for y in range(x):
            d0, e0 = pairs[y]
            if d0 < d and e0 < e and dp[y] + w > b:
                b = dp[y] + w
        dp.append(b)
        if b > best:
            best = b
    return best


def anchor_score(i, j, aidx, anchors, R=R_ANCHOR):
    """锚点位置一致性：附近锚点 (ia→ja) 的行序/PS 序是否同向；候选是否夹在最近前后锚点之间。"""
    lo = bisect.bisect_left(aidx, i - R)
    total_w = 0.0
    ok_w = 0.0
    prev = None
    nxt = None
    for q in range(lo, len(aidx)):
        ia = aidx[q]
        if ia > i + R:
            break
        if ia == i:
            continue
        ja = anchors[ia]
        da = i - ia
        w = 1.0 / (1 + abs(da))
        total_w += w
        dj = j - ja
        if da * dj > 0:
            ok_w += w
        elif da * dj < 0:
            ok_w -= w * 0.5
        if ia < i:
            prev = (ia, ja)
        elif nxt is None:
            nxt = (ia, ja)
    s = (ok_w / total_w) if total_w > 0 else 0.0      # 约 -0.5 .. 1
    if prev and nxt and prev[1] < nxt[1]:
        i0, j0 = prev
        i1, j1 = nxt
        jexp = j0 + (j1 - j0) * (i - i0) / (i1 - i0)
        if j0 < j < j1:
            s += 0.5 * (1.0 - abs(j - jexp) / max(1.0, (j1 - j0)))
        else:
            s -= 0.5
    return s


def build_pc(rows):
    pc = []
    meta = []
    for i, r in enumerate(rows):
        chap = int(r[0])
        rec = r[1]           # 可空：实机看到但 REC2 表里没有条号的「额外块」
        spk = r[3]
        text = r[4]
        pcv = r[5]
        kind = kind_of(text)
        if kind == "nar":
            spk = ""            # 叙述/心理没有名字牌；415 往往是上一句名字的延迟重合成
        native = bool(pcv)
        state = "native" if native else "todo"
        mapped = kind in ("line", "psych") and not native
        pc.append({"no": i, "spk": spk, "text": text, "kind": kind,
                   "state": state, "nvid": pcv, "mps": "",
                   "native": native, "voiced": native, "mapped": mapped})
        meta.append({"rec": rec, "chap": chap, "kind": kind})
    return pc, meta


def build_pre(ps, pc, meta, chapter=""):
    """返回 (pre, stat, why)。

    pre: {"<no>": [ps_n, score]}
    why: 没预填的 mapped 行的原因（unresolved / miss / noquote）
    """
    spk_ok = 0
    spk_bad = 0
    n_conflict = 0

    pkeys = [rowkey(p["text"]) for p in pc]
    skeys = [rowkey(r.get("text", "")) for r in ps]

    # --- PS 侧索引
    keyps = collections.defaultdict(list)
    for j, k in enumerate(skeys):
        if k:
            keyps[k].append(j)
    cidx = collections.defaultdict(list)        # 引号内容（标点保留）→ [(j,n)]
    near_idx = collections.defaultdict(list)    # 引号内容去标点 → [(j,n)]
    vid_idx = collections.defaultdict(list)
    ps_core = [None] * len(ps)
    ps_n = [r.get("n") for r in ps]
    ps_spk = [(r.get("spk") or "").strip() for r in ps]
    for j, r in enumerate(ps):
        if r.get("vid"):
            vid_idx[r["vid"]].append(j)
        if not r.get("n"):
            continue
        c = core(r.get("text", ""))
        ps_core[j] = c
        if c:
            cidx[c].append((j, r["n"]))
            cc = ctxnorm(c)
            if cc:
                near_idx[cc].append((j, r["n"]))

    # --- 锚点
    anchors = {}
    for i, k in enumerate(pkeys):
        if k:
            js = keyps.get(k, [])
            if len(js) == 1:
                anchors[i] = js[0]
    for i, p in enumerate(pc):
        if i in anchors:
            continue
        v = p["nvid"]
        if v and len(vid_idx.get(v, [])) == 1:
            anchors[i] = vid_idx[v][0]
    # 原生行 vid 与文本锚点冲突时以文本为准（只统计）
    for i, p in enumerate(pc):
        v = p["nvid"]
        if i in anchors and v and len(vid_idx.get(v, [])) == 1 and anchors[i] != vid_idx[v][0]:
            n_conflict += 1
    aidx = sorted(anchors)

    pre = {}
    stat = collections.Counter()
    why = {}

    def spk_bonus(spk, j):
        nonlocal spk_ok, spk_bad
        psp = ps_spk[j]
        if spk and psp:
            if spk == psp:
                spk_ok += 1
                return 0.25
            spk_bad += 1
        return 0.0

    for i, p in enumerate(pc):
        if not p["mapped"]:
            continue
        no = p["no"]
        c = core(p["text"])
        if c is None:
            stat["noquote"] += 1
            why[no] = "noquote"
            continue
        cands = cidx.get(c, [])
        spk = (p["spk"] or "").strip()

        if len(cands) == 1:
            # A 档：引号内容在 PS 唯一
            j, n = cands[0]
            ct = ctx_chain(i, pkeys, j, skeys)
            ap = anchor_score(i, j, aidx, anchors)
            sb = spk_bonus(spk, j)
            if ct > 0.1 or ap >= 0.3:
                pre[str(no)] = [n, 1.0]
                stat["A"] += 1
            else:
                # 内容唯一但前后文一点对不上：宁可留空，不要硬填（用户 2026-12-16 要求）
                stat["unresolved"] += 1
                why[no] = "noctx"
            continue

        if len(cands) > 1:
            # B 档：引号内容多处 → 上下文选位置
            scored = []
            for (j, n) in cands:
                ct = ctx_chain(i, pkeys, j, skeys)
                ap = anchor_score(i, j, aidx, anchors)
                sb = spk_bonus(spk, j)
                scored.append((ct + 0.8 * ap + sb, ct, ap, j, n))
            scored.sort(key=lambda x: x[0], reverse=True)
            best = scored[0]
            margin = best[0] - scored[1][0]
            if best[1] > 0.1 and margin >= 0.5:
                pre[str(no)] = [best[4], 0.9]
                stat["B"] += 1
            elif best[1] > 0.1 and margin >= 0.2:
                pre[str(no)] = [best[4], 0.8]
                stat["Bweak"] += 1
            else:
                # 只有位置锚点、正文上下文完全对不上 → 留空（用户 2026-12-16）
                stat["unresolved"] += 1
                why[no] = "unresolved"
            continue

        # C 档：引号内容没有精确对应
        cc = ctxnorm(c)
        nc = near_idx.get(cc, []) if cc else []
        handled = False
        if nc:
            scored = []
            for (j, n) in nc:
                ct = ctx_chain(i, pkeys, j, skeys)
                ap = anchor_score(i, j, aidx, anchors)
                sb = spk_bonus(spk, j)
                scored.append((ct + 0.8 * ap + sb, ct, ap, j, n))
            scored.sort(key=lambda x: x[0], reverse=True)
            best = scored[0]
            margin = (best[0] - scored[1][0]) if len(scored) > 1 else 99.0
            if len(nc) == 1:
                if best[1] > 0.1 or best[2] >= 0.3:
                    pre[str(no)] = [best[4], 0.7]
                    stat["Cnear"] += 1
                    handled = True
            elif best[1] > 0.1 and margin >= 0.3:
                pre[str(no)] = [best[4], 0.7]
                stat["Cnear"] += 1
                handled = True
        if handled:
            continue

        # C2：上下文补配（前后紧邻锚点夹住的 PS 区间里找近似内容）
        prev = None
        nxt = None
        q = bisect.bisect_left(aidx, i) - 1
        if q >= 0 and i - aidx[q] <= R_GAP:
            prev = (aidx[q], anchors[aidx[q]])
        q = bisect.bisect_right(aidx, i)
        if q < len(aidx) and aidx[q] - i <= R_GAP:
            nxt = (aidx[q], anchors[aidx[q]])
        if prev and nxt and prev[1] < nxt[1]:
            cands2 = []
            for jj in range(prev[1] + 1, nxt[1]):
                if not ps_n[jj] or not ps_core[jj]:
                    continue
                sim = difflib.SequenceMatcher(None, cc, ctxnorm(ps_core[jj])).ratio()
                ct = ctx_chain(i, pkeys, jj, skeys)
                cands2.append((sim, ct, jj, ps_n[jj]))
            if cands2:
                cands2.sort(key=lambda x: (x[0], x[1]), reverse=True)
                best = cands2[0]
                second = cands2[1][0] if len(cands2) > 1 else 0.0
                if (best[0] >= 0.55 and best[1] > 0.05
                        and (best[0] - second) >= 0.15):
                    pre[str(no)] = [best[3], 0.6]
                    stat["Cgap"] += 1
                    handled = True
        if not handled:
            stat["miss"] += 1
            why[no] = "miss"

    # 2026-12-16 用户实机/上下文确认的行。它们要么是同一句在脚本里重复（例如
    # PS 771-773 还有一份 870-872，自动打分完全打平），要么是引号/标点型差异；
    # 按前后已确认的 PS 768-775 顺序明确补上。用户也确认「」和『』等价。
    if str(chapter).zfill(4) == "0102":
        manual = {
            "277": 1352, "278": 1353, "279": 1354,
            "2404": 770, "2406": 771, "2407": 772, "2408": 773,
            "2414": 774, "2419": 775,
        }
        by_rec = {}
        for mi, mm in enumerate(meta):
            if str(mm.get("rec", "")) in manual:
                by_rec[str(mm["rec"])] = mi
        for rec, psn in manual.items():
            pno = by_rec.get(rec)
            if pno is None or str(pno) in pre:
                continue
            pre[str(pno)] = [psn, 0.9]
            stat["B"] += 1
            old = why.pop(pno, None)
            if old in ("unresolved", "noctx"):
                stat["unresolved"] -= 1
            elif old == "miss":
                stat["miss"] -= 1

    stat["anchors"] = len(anchors)
    stat["anchor_conflict"] = n_conflict
    stat["spk_ok"] = spk_ok
    stat["spk_bad"] = spk_bad
    return pre, stat, why


def gen_page(lb, data):
    src = open(os.path.join(Q6, lb + ".html"), encoding="utf-8").read()
    m = re.search(r"const DATA\s*=\s*", src)
    if not m:
        raise RuntimeError("no DATA: " + lb)
    _, end = json.JSONDecoder().raw_decode(src[m.end():])
    js = json.dumps(data, ensure_ascii=False)
    s = src[:m.end()] + js + src[m.end() + end:]
    s = s.replace('const KEY = "quiz6:" + DATA.chapter;',
                  'const KEY = "quiz9:" + DATA.chapter;')
    s = s.replace('a.download = "scene6_" + DATA.chapter + ".tsv";',
                  'a.download = "scene9_" + DATA.chapter + ".tsv";')
    s = s.replace("左 PS / 右 PC 全是整章全文", "左 PS 同 quiz6 / 右 PC 实机观测")
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, lb + ".html")
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    return out


def main():
    dry = False
    only = set()
    for a in sys.argv[1:]:
        if a == "--dry":
            dry = True
        elif re.fullmatch(r"\d{4}|op", a):
            only.add(a)
    obs = load_obs()
    os.makedirs(OUT, exist_ok=True)

    made = []
    report = ["chapter\tpc_no\trec\tkind\tspeaker\ttext\tps_num\tscore\tstatus"]
    order = ["op"] + [label(c) for c in sorted(obs) if c != 1000]
    for lb in order:
        ch = 1000 if lb == "op" else int(lb)
        if only and lb not in only:
            continue
        rows = obs.get(ch, [])
        gid = GROUP_OF_CHAP.get(ch)
        if gid:
            tag = "g%02d_" % gid
            rows = [r for r in rows if any(x.startswith(tag) for x in (r[8] or "").split(","))]
        if not rows:
            continue
        ps_data = load_q6(lb)
        ps = ps_data["ps"]
        pc, meta = build_pc(rows)
        pre, stat, why = build_pre(ps, pc, meta, lb)

        n_nat = sum(1 for p in pc if p["state"] == "native")
        n_map = sum(1 for p in pc if p["mapped"])
        data = {
            "chapter": lb,
            "ps": ps,
            "pc": pc,
            "scenes": [{"title": "整章", "pair": "PC 实机观测", "ps_title": "同 quiz6",
                        "rec": 0, "ps_at": 0, "pc_at": 0,
                        "ps_end": len(ps), "pc_end": len(pc)}],
            "pre": pre,
        }
        n_a = stat["A"]
        n_b = stat["B"] + stat["Bweak"]
        n_c = stat["Cnear"] + stat["Cgap"]
        n_w = stat["Aweak"]
        print("%-5s PC %5d | 原生 %5d | 要填 %5d | 预填 %5d = 唯一1.0 %4d + 多处 %4d + 补配 %3d + 弱0.5 %3d | 留空 %4d (未决 %3d / 无同内容 %4d) | 锚点 %5d"
              % (lb, len(pc), n_nat, n_map, len(pre), n_a, n_b, n_c, n_w,
                 n_map - len(pre), stat["unresolved"], stat["miss"], stat["anchors"]))
        made.append((lb, len(pc), n_nat, n_map, len(pre), n_a, n_b, n_c, n_w,
                     n_map - len(pre), stat["unresolved"], stat["miss"]))

        for p, m in zip(pc, meta):
            if not p["mapped"]:
                continue
            v = pre.get(str(p["no"]))
            if v:
                stt = SCORE_LABEL.get(v[1], "?")
            else:
                stt = why.get(p["no"], "miss")
            report.append("\t".join([
                lb, str(p["no"] + 1), str(m["rec"]), p["kind"], p["spk"],
                p["text"].replace("\t", " ").replace("\n", " "),
                str(v[0]) if v else "", ("%.2f" % v[1]) if v else "", stt]))

        if not dry:
            gen_page(lb, data)

    if not dry and not only:
        rows_html = "\n".join(
            '<tr><td>%d</td><td><a href="%s.html" target="_blank" rel="noopener">%s</a></td>'
            '<td>%d</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td></tr>'
            % (i + 1, lb, ("序章 op" if lb == "op" else lb), n_pc, n_nat, n_map, n_pre,
               n_a, n_b, n_c, n_w)
            for i, (lb, n_pc, n_nat, n_map, n_pre, n_a, n_b, n_c, n_w, n_blank, n_unres, n_miss) in enumerate(made))
        h = """<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>问卷 quiz9</title>
<style>body{font:14px/1.7 system-ui,"Microsoft YaHei",sans-serif;margin:24px;background:#f5f7fa}
table{border-collapse:collapse;background:#fff}th,td{border:1px solid #dde3ea;padding:6px 10px}
th{background:#f0f3f7}a{color:#2563eb}small{color:#666}.note{background:#fff8e1;border:1px solid #f0d78c;padding:8px 12px;border-radius:6px}</style></head><body>
<h1 style="font-size:17px">问卷 quiz9 — PC 侧按实机观测、PS 侧同 quiz6</h1>
<p class="note"><b>右栏（PC）完全来自实机观测</b>（<code>quiz9_all_obs/lines.tsv</code> 块级台账：由 482 个活动写真场景 + 序章切片按显示块 465/497/529 切句、旁白/台词/心理不再跨行合并；每个正章只用它自己那组活动写真的行，序章用序章切片；按章内 order 排）：
<b>绿底「原生语音」</b>行 = 引擎真播了（带 <code>PC</code> id，不用填）；
<b>要填</b>行 = 实机没播原生语音（<code>line</code>/<code>psych</code> 给输入框；旁白显示「叙述」不给框，勾“旁白也显示输入框”可看）；
rec 空的「额外块」= 实机显示了、但补丁 REC2 表里没有条号的句子（PC 新增/共享字面量），也照样列出来。
说话人优先用实机 <code>415</code> 名字层事件；没抓到 415 时用实机语音 id 前缀统计补（纯度 ≥0.85 才用）。
不用任何旧 quiz 的 PC 内容/旧答案/旧 map。<br>
<b>序章第一句已补回</b>：跑序章时日志是从正文开始才截的，打开序章的第一句 子供「…おかあさま？」 在日志起点之前；
同一句在 102:2195 实机观测到（无原生语音、AV-DRY m4020001），quiz6 op 首行、JPVoice.recs 1000:0 也一致。<br>
<b>左栏（PS）原样复制 quiz6</b>（编号、文本、说话人、rec 都不变）。<br>
<b>自动预填 = 引号内容（「」『』、直引号单/双同等；独白取（）内）+ 前后上下文</b>（邻域文本顺序链 + 前后锚点位置 + 说话人）：
<b>绿框 1.00</b>=引号内容全章唯一且上下文支持；<b>黄框 0.50</b>=内容唯一但上下文对不上（别当确定答案）；
<b>绿框 0.90</b>=内容多处、上下文明显选中一处；<b>黄框 0.80</b>=多处但上下文胜幅小；
<b>黄框 0.70/0.60</b>=内容只差标点 / 内容不同但被前后锚点夹住、区间内唯一近似句（按上下文补配）；
同一 PS 编号允许对应多行 PC（同一句共享录音）。其余留空不猜。
逐行明细在 <code>prefill.tsv</code>。导出文件名 <code>scene9_&lt;章&gt;.tsv</code>（只导要填的行，格式同 quiz6）。</p>
<table><thead><tr><th>#</th><th>章</th><th>PC 行</th><th>原生语音</th><th>要填</th><th>预填</th><th>唯一1.0</th><th>多处0.9/0.8</th><th>补配0.7/0.6</th><th>弱0.5</th></tr></thead>
<tbody>%s</tbody></table></body></html>""" % rows_html
        open(os.path.join(OUT, "index.html"), "w", encoding="utf-8", newline="\n").write(h)
        open(os.path.join(OUT, "prefill.tsv"), "w", encoding="utf-8", newline="\n").write(
            "\n".join(report) + "\n")

    print("写出 %d 个页面 → %s" % (len(made), OUT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
