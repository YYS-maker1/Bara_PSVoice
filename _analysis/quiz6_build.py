"""quiz6_build.py — 出第 6 版问卷（修掉"开头那个字节非法就整条丢"的解析 bug）。

和 quiz5 的区别：
1. **解析器修好了**：`spt_records_v3` 在判 U+FFFD 之前先剥掉开头的非法字节/半角垃圾，
   于是像「おや、今日はこの間よりも頑なだね…」这种记录不再被整条丢掉
   （全语料恢复 2674 条，0106 恢复 238 条）。
2. **输出到新目录** `_analysis/quiz6/`，不覆盖 quiz3/quiz4/quiz5。
3. **旧答案按文本预填**（不是按行号）：`_answer/scene_<章>.tsv` 里的 pc_no 是旧编号，
   这次改了编号，所以按"归一化正文"去对；对不上的用 quiz_full 自带的"全文完全相同的
   配对"预填（分数低一点，页面上是黄框，提醒核对）。
4. 页面功能/外观和 quiz5 完全一致（同一个 TPL，只换 localStorage 命名空间与导出文件名）。

用法：
    py _analysis\\quiz6_build.py            # 全部章节
    py _analysis\\quiz6_build.py 0106       # 只出一章
    py _analysis\\quiz6_build.py --dry      # 只打印统计，不写文件
"""
import collections
import difflib
import html as htmllib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb
import quiz_full as qf

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = qb.A
ROOT = qb.ROOT
OUT = os.path.join(A, "quiz6")

INS_ROW = []          # 补回来的行：(章, 新行下标, PS编号, 说话人, 正文)，最后写到 quiz6/inserted.tsv
PS_ROW = []           # 按 PS 正文自动预填的行：(章, 显示行号, PS编号, 正文)，写到 quiz6/prefilled_ps.tsv

KANA = re.compile(r"[\u3041-\u309f\u30a0-\u30ff]")
CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
PURE_PUNCT = set("「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★")
LEAD_JUNK = re.compile(r"^[\x20-\x7e\uff61-\uff9f\ufffd]+")

# 原始（严格）解析：旧答案文件 `_answer/scene_<章>.tsv` 的 pc_no 是按它算的，
# 所以预填要先用它还原"旧行号 → 旧行文本"，再按文本/顺序对到新编号上。
_STRICT = qb.spt_records
_ORIG_NATIVE = qb.native_map

# 说话人名 → 语音 id 前缀家族；同一个角色可能有多个前缀（要 = ka/kn，光伸 = mt/mn…）
NAME_FAM = {"要": "ka", "幹彦": "mi", "あずさ": "az", "抱月": "ho",
            "繁": "sh", "真弓": "ma", "光伸": "mt", "憲実": "nr"}
PREFIX_FAM = {"ka": "ka", "kn": "ka", "mi": "mi", "m1": "mi", "az": "az", "a1": "az",
              "ho": "ho", "h1": "ho", "h5": "ho", "48": "ho", "sh": "sh", "h2": "sh",
              "ma": "ma", "my": "ma", "mt": "mt", "mn": "mt", "nr": "nr", "nz": "nr", "35": "nr"}


def native_map_family(ch, units, tab, loose=False):
    """在 qb.native_map（严格文本锚点）之上，**只补"两个锚点之间 id 数与行数正好相等"的情况**。

    为什么要补：`native_map` 只认"PS 文本 ↔ PC 行"完全相同的锚点，
    复刻版**新加**的录音（比如 0102 的 mi030185）在 PS 数据里没有文本，
    就永远判不成原生 → 问卷会让人白填一遍（用户实测 0102 第 2969 行）。

    为什么不用宽松版（loose=True）：它整章按顺序硬填，会串位。实测 0102
    多判 645 条、其中 193 条连"id 前缀 ↔ 说话人"都对不上；拿实机日志核对，
    好几条它判成原生的句子其实是补丁播的（`AV-PLAY` 而不是 `AV-PC`）。

    这里的判据很紧，三个条件同时成立才补：
      1. 两个相邻锚点（都靠文本对上的）之间，**属于同一角色的未分配 id 数**
         与**同一角色的未分配台词行数**正好相等；
      2. 这些 id 在 PS 数据里**没有任何文本**（= 复刻版新加的录音，本来就没法锚）；
      3. 按顺序一一配对（同一个角色内部，顺序是单调的）。
    """
    out = dict(_ORIG_NATIVE(ch, units, tab))
    ids = qb.spt_ids(ch)
    ps_text = {}
    for rec, vid, text in tab.get(ch, []):
        if vid:
            ps_text.setdefault(vid, []).append(qb.norm(qb.ps_info(text)[1]))
    pos = {}
    for i, vid in enumerate(ids):
        pos.setdefault(vid, i)

    # 锚点：(id 序号, 行号)，按 id 序号排
    anchors = sorted((pos[v], u_no) for u_no, v in out.items() if v in pos)
    used = set(out.values())
    added = 0
    for (i0, u0), (i1, u1) in zip(anchors, anchors[1:]):
        if i1 <= i0 or u1 <= u0:
            continue
        gap_ids = [ids[k] for k in range(i0 + 1, i1) if ids[k] not in used]
        if not gap_ids:
            continue
        fam = None
        ok = True
        for vid in gap_ids:
            f = PREFIX_FAM.get(vid[:2])
            if f is None or ps_text.get(vid):
                ok = False
                break
            if fam is None:
                fam = f
            elif fam != f:
                ok = False
                break
        if not ok:
            continue
        rows = [u for u in units if u0 < u["no"] < u1
                and u["kind"] in ("line", "psych")
                and u["no"] not in out and NAME_FAM.get(u["speaker"] or "") == fam]
        if len(rows) != len(gap_ids):
            continue                     # 数目对不上就不赌
        for u, vid in zip(rows, gap_ids):
            out[u["no"]] = vid
            used.add(vid)
            added += 1
    return out



def old_units_of(ch, names):
    qb.spt_records = _STRICT
    try:
        return qb.pc_units(ch, names)
    finally:
        qb.spt_records = spt_records_v3


def _ok_text(s):
    if KANA.search(s):
        return True
    if not CJK.search(s):
        return False
    # 只数"非空白"的字：以前 CR/LF 也算 ASCII，于是像 `要\r\n「？」` 这种
    # 短记录会被判成"ASCII 为主"整条丢掉（用户实测 0102 的 要「？」）。
    body = "".join(c for c in s if not c.isspace())
    ascii_n = sum(1 for c in body if ord(c) < 0x80)
    return len(body) > 0 and ascii_n <= len(body) * 0.45


def _pure_punct(s):
    """整句只有标点（「？」「…………」「！？」这种）。

    这类行原版**是有录音的**，但旧解析器的 `_ok_text` 要求"含假名或汉字"，
    于是它们被整条丢掉（用户实测 0102 第 71/72 行之间的 要「？」）。
    全语料只有 20 条这种，且全是正常台词，所以放行。
    """
    t = "".join(c for c in s if not c.isspace())
    return len(t) >= 2 and all(c in PURE_PUNCT for c in t)


def _fix_junk(s, names):
    """记录开头沾着乱码时先补救，再判"要不要整条丢掉"。

    实测 0104 记录 203836 是 `黒\\ue62b\\ufffd\\r\\n「それにしても驚いたなあ。…」`：
    垃圾**独占第一行**（后面没有名字），正文从第二行的引号开始。
    旧规则只处理"垃圾紧贴名字/引号"（junk_head），这种"垃圾单独一行"就整条被丢了
    （用户实测 0104 第 311/312 之间少了 抱月「それにしても驚いたなあ…」）。
    """
    if "\ufffd" not in s and not re.search(r"[\ue000-\uf8ff]", s):
        return s
    s2 = s.replace("\r\n", "\n")
    lines = s2.split("\n")
    if len(lines) > 1 and len(lines[0].strip()) <= 6:
        cleaned = re.sub(r"[\ufffd\ue000-\uf8ff]", "", lines[0]).strip()
        rest = "\n".join(lines[1:])
        first = rest.split("\n")[0].strip()
        if cleaned and cleaned in names:                 # 剥完正好是名字 → 留着说话人
            s2 = "\n".join([cleaned] + lines[1:])
        elif cleaned not in names and len(cleaned) <= 2 \
                and (first[:1] in "「『（(" or first in names):
            s2 = "\n".join(lines[1:])                    # 整行都是垃圾 → 丢掉这一行
    if "\ufffd" in s2:
        ks = [k for k in (s2.find(c) for c in "「『（(") if k >= 0]
        if ks:
            k = min(ks)
            if k > 0 and "\ufffd" in s2[:k] and "\ufffd" not in s2[k:]:
                s2 = s2[k:]                              # 乱码在正文之前 → 切到引号
    return s2


def spt_records_v3(path, names):
    """qb.spt_records 的修好版。

    spt 是 XOR 0xFF 的字节串、每条记录以 0x00 分隔，记录前面有 1~2 字节引擎指令。
    旧代码：`if "\\ufffd" in s: continue` —— 只要开头那个指令字节不是合法 cp932 首字节
    （例如单独一个 0xEF），整条台词就被丢掉（全语料 2674 条）。
    这里改成：先把开头的非法/半角垃圾剥掉，正文里**还有** U+FFFD 才丢。
    """
    b = bytes(v ^ 0xFF for v in open(path, "rb").read())
    # 开头"一两个杂字 + 乱码"再紧跟说话人/引号：例如 0103 的 chunk 235639 是
    # `闔\ufffdあずさ\r\n「仕方ないなあ…」`。`闔` 是合法汉字，LEAD_JUNK 会停在它上面，
    # 后面那个 U+FFFD 就留下来 → 整条被判掉。
    # 只在"乱码后面紧跟着说话人名字或引号"时才剥，避免把正文开头当成垃圾剪掉。
    junk_head = re.compile(
        r"^[^\ufffd]{0,3}\ufffd+(?=(?:「|（|『|" +
        "|".join(re.escape(nm) for nm in sorted(names, key=len, reverse=True)) + r"))")
    out = []
    for raw in b.split(b"\x00"):
        if len(raw) < 4:
            continue
        s = raw.decode("cp932", "replace")
        s = junk_head.sub("", s)             # ← 「闔\ufffd + あずさ」这种
        s = LEAD_JUNK.sub("", s)             # ← 关键：先剥开头
        s = _fix_junk(s, names)              # ← 「垃圾独占首行」这种（0104 抱月那句）
        if "\ufffd" in s or not (_ok_text(s) or _pure_punct(s)):
            continue                         # 正文里还有乱码 → 确实该丢
        s = s.replace("\r\n", "\n")
        s = re.sub(r"^[\x20-\x7e\uff61-\uff9f]+", "", s).lstrip("\n")
        if not s:
            continue
        head, sep, rest = s.partition("\n")
        # 记录开头沾着 1~2 个杂字（0xEF 这种非法首字节解出来的残留）要剥掉，
        # 好让「し光伸」变成「光伸」。判据必须是「名字正好独占整行」：
        # 旧代码用 startswith + 往前找 6 个字，会把正文一起削掉 ——
        # 「唇を噛んだ要に、光伸は…」被截成「要に、光伸は…」，
        # 「以前光伸とここまで来た…」被截成「光伸とここまで来た…」。
        for cut in range(0, 3):
            if (head[cut:] or "").strip() in names:
                head, s = head[cut:], head[cut:] + sep + rest
                break
        lines = s.split("\n")
        if len(lines) > 1 and 0 < len(lines[0].strip()) <= 2 \
                and not lines[0].strip().startswith(("「", "（", "『")) \
                and not any(lines[0].strip() == nm for nm in names):
            lines = lines[1:]
        if (len(lines) > 1 and len(lines[0].strip()) <= 8
                and not lines[0].strip().startswith(("「", "（", "『"))
                and lines[1].strip()[:1] in ("「", "（", "『")
                and not any(lines[0].strip() == nm for nm in names)):
            lines = lines[1:]
        lines = [l.strip("\u3000 ") for l in lines if l.strip()]
        s = "\n".join(lines)
        if not s or not (_ok_text(s) or _pure_punct(s)):
            continue
        if "＿" in s:
            break
        if re.search(r"[0-9]", s):
            continue
        out.append(s)
    return out


def chapter_units(ch, names):
    """新的 PC 单元列表（和 quiz5 一样：折行断掉的台词尾巴改回 line、纯标点也收）。"""
    units = qb.pc_units(ch, names)
    for u in units:
        t = (u["text"] or "").rstrip()
        if u["kind"] == "nar" and t.endswith(("」", "』")) \
                and t.count("「") + t.count("『") < t.count("」") + t.count("』"):
            u["kind"] = "line"
    for i, u in enumerate(units):
        u["no"] = i
    return units


def load_old_answers(ch):
    """旧答案：{旧 pc_no: (ps_num, score, 归一化正文)}（旧编号，见 _STRICT）。

    旧问卷的 pc_no 是"严格解析"的行号，而这次修了解析器（多了行、也修了几条被削的），
    所以这里既保留 pc_no，也带上正文，供"顺序对齐"和"文本兜底"两条路用。
    """
    p = os.path.join(ROOT, "_answer", "scene_%s.tsv" % ch)
    out = {}
    if not os.path.exists(p):
        return out
    for line in open(p, encoding="utf-8", errors="replace"):
        c = line.rstrip("\n").split("\t")
        if len(c) < 10 or c[0] == "chapter" or not c[3].isdigit():
            continue
        num = c[5].strip()
        if not num.isdigit():
            continue
        try:
            score = float(c[9])
        except ValueError:
            score = 1.0
        txt = c[4].replace("⏎", "\n")
        out[int(c[3])] = (int(num), score, qb.norm(qb.body_of(txt)))
    return out


def align_units(old_units, new_units):
    """旧单元下标 -> 新单元下标（按正文 key 序列对齐，重复句靠位置区分）。"""
    ok = [u["key"] for u in old_units]
    nk = [u["key"] for u in new_units]
    sm = difflib.SequenceMatcher(None, ok, nk, autojunk=False)
    m = {}
    for a, b, size in sm.get_matching_blocks():
        for i in range(size):
            m[a + i] = b + i
    return m


def old_prefill(ch, units, names):
    """旧答案 -> 新行号。三条路，优先级从高到低：

    1) **顺序对齐**：旧（严格）解析 vs quiz6 解析的正文序列做 difflib 对齐，按位置搬 ——
       重复句（「…………」这种）也各归各位，和 quiz5 的做法一致；
    2) **位置估计**：difflib 在"短句/重复句扎堆"的地方会漏掉几行（0306 就漏了 31 条），
       这些按正文找回候选，多个候选时用"左右已对齐答案的新位置"估一个期望位置，挑最近的；
    3) **suffix 容错**：旧解析被 bug ② 削过开头的行（「要に、光伸は…」），
       正文变成新行的后缀 —— 唯一匹配才认，分数压到 0.9 提醒看一眼。
    """
    ans = load_old_answers(ch)
    pre = {}
    n_seq = n_txt = n_suf = 0

    old_units = old_units_of(ch, names)
    amap = align_units(old_units, units)
    for oi, ni in amap.items():
        a = ans.get(oi + 1)
        if not a:
            continue
        pre[str(ni)] = [a[0], a[1]]
        n_seq += 1

    def estimate(oi):
        """按已对齐的邻居估一个"应该在的位置"（新行号）。"""
        lo = [(o, n) for o, n in amap.items() if o < oi]
        hi = [(o, n) for o, n in amap.items() if o > oi]
        if lo:
            o0, n0 = max(lo)
            base = n0 + (oi - o0)
        elif hi:
            o1, n1 = min(hi)
            base = n1 - (o1 - oi)
        else:
            return None
        if hi:
            o1, n1 = min(hi)
            cap = n1 - (o1 - oi)
            return min(base, cap)
        return base

    # 2) 顺序漏掉的：按正文找候选，挑离"估计位置"最近的
    #    注意 ans 的键是 pc_no（1 起），amap 的键是旧数组下标（0 起）——这里统一用下标。
    bykey = {}
    for u in units:
        if u["key"]:
            bykey.setdefault(u["key"], []).append(u["no"])
    for oi in sorted(ans):
        if (oi - 1) in amap:
            continue
        num, score, key = ans[oi]
        if not key or len(key) < 2:
            continue
        cand = [n for n in bykey.get(key, []) if str(n) not in pre]
        if not cand:
            continue
        est = estimate(oi - 1)
        if est is None:
            pick = cand[0] if len(cand) == 1 else None
        else:
            pick = min(cand, key=lambda n: abs(n - est))
            if len(cand) > 1:
                score = min(score, 0.9)      # 有歧义，提醒核对
        if pick is None:
            continue
        pre[str(pick)] = [num, score]
        n_txt += 1

    # 3) 旧解析被削过开头的行：正文是新行的后缀（唯一才认）
    #    用过的答案不能再给第二行（同一条台词不会有两行；否则会出现"多预填几条"）
    used_num = {v[0] for v in pre.values()}
    for oi in sorted(ans):
        num, score, key = ans[oi]
        if not key or len(key) < 8 or num in used_num:
            continue
        cand = [u["no"] for u in units
                if u["key"] and len(u["key"]) > len(key) and u["key"].endswith(key)
                and str(u["no"]) not in pre]
        if len(cand) == 1:
            pre[str(cand[0])] = [num, min(score, 0.9)]
            used_num.add(num)
            n_suf += 1

    return pre, n_seq, n_txt, n_suf


def is_pure(s):
    """整句只有标点（「…………」「！！」这种）。"""
    b = "".join(ch for ch in (s or "") if not ch.isspace())
    return bool(b) and all(ch in PURE_PUNCT for ch in b)


def ps_numbering(ch, tab):
    """PS 侧的编号（和 quiz_full.build_chapter 里的算法一致：先过滤，再按 rec 排，给带 vid 的行编号）。"""
    rows = []
    for rec, vid, text in tab.get(ch, []):
        sp, body, kind = qb.ps_info(text)
        if not body:
            continue
        if re.match(r"^[a-z]{2,4}[0-9]{3,}[a-z]?$", body.strip()):
            continue
        if re.match(r"^bg[\u3040-\u30ff\u4e00-\u9fff_A-Za-z0-9]+$", body):
            continue
        rows.append((rec, vid, body, sp))
    rows.sort(key=lambda r: r[0])
    num = {}
    n = 0
    for rec, vid, body, sp in rows:
        if vid and not vid.startswith("!"):
            n += 1
            num[n] = (qb.norm(body), sp, body)
    return num


def insert_shared_lines(ch, units, tab, pre):
    """spt 里**同一个字面量只存一份**时，另一处场景在扁平文本里就"少一行"（记录整个没有，
    或者只剩一条空记录）。判断（只看编号，不靠序列对齐）：

      相邻两条已填（有旧答案）的单元，编号 nA、nB，2 ≤ nB-nA ≤ 4；
      缺的号 m 的 PS 正文在 PC 整章里**恰好出现一次**（= 共享字面量）；
      → 在这两条之间补一行（文本取 PS 的）。

    返回 (前一条的下标, PS 编号, 单元)；顺带把**已有那一份**也标上同一个编号
    （PS 只有一条这行，两处场景放的本来就是同一段录音）。
    """
    num_text = ps_numbering(ch, tab)
    keys = [u["key"] for u in units]
    have = collections.Counter(k for k in keys if k)
    where = collections.defaultdict(list)
    for u in units:
        if u["key"]:
            where[u["key"]].append(u["no"])
    idxs = sorted(int(k) for k in pre)
    out, also = [], []
    for a, b in zip(idxs, idxs[1:]):
        if b != a + 1:
            continue
        nA, nB = pre[str(a)][0], pre[str(b)][0]
        if not (2 <= nB - nA <= 4):
            continue                       # 大跳多半是换段，不当缺口
        for m in range(nA + 1, nB):
            t = num_text.get(m)
            if not t:
                continue
            k, sp, body = t
            if not k or have.get(k) != 1:
                continue
            body0 = qb.body_of(body)
            kind = "line" if body0[:1] in ("「", "『") else ("psych" if body0[:1] in ("（", "(") else "nar")
            out.append((a, m, {"kind": kind, "speaker": sp, "text": body0,
                               "body": body0, "key": qb.norm(body0)}))
            for un in where.get(k, []):    # 已有那一份 → 同一个 PS 编号
                also.append((un, m))
    return out, also


def _qkey(t):
    """第二档比较键：**保留标点**，但把两种引号当成同一种（『』=「」），并去掉空白。

    实测 0102 PS 1306 是 『…………』、问卷那边同一行是 「…………」：
    按 `qb.norm`（把标点全删掉）两边都变成空串，永远对不上；按"去空白后逐字相同、
    引号统一"就能对上。用户要求这种情况也算一样。
    """
    s = qb.body_of(t)
    s = s.replace("\r\n", "").replace("\n", "").replace("\u3000", "").replace(" ", "")
    return s.replace("『", "「").replace("』", "」")


def _anchors(rows, pre):
    """每行前后最近的已填编号（prv[i] / nxt[i]）。"""
    n = len(rows)
    prv = [None] * n
    cur = None
    for i in range(n):
        if str(i) in pre:
            cur = pre[str(i)][0]
        prv[i] = cur
    nxt = [None] * n
    cur = None
    for i in range(n - 1, -1, -1):
        if str(i) in pre:
            cur = pre[str(i)][0]
        nxt[i] = cur
    return prv, nxt


def _sim(a, b):
    """两句"像不像"（0~1）：按 _qkey 去空白、统一引号后算编辑相似度。"""
    a, b = _qkey(a), _qkey(b)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def pref_by_ps_text(ch, rows, tab, pre, skip_states=("native",), max_rounds=8):
    """把"编号被前后两条已填行夹成差 2"的空行自动填上那个号（分数 0.5）。

    用户要求（2026-12-12）：
      · 正文对不上也照填 —— PS 里写成 「Ｊ．Ａ……」、PC 里是 「，　Ａ……」这种只是写法差异，
        编号被夹在 873 和 875 之间时，中间那行只能是 874；
      · **多轮扫描**：填好一轮后重新算前后锚点，直到没有新填的为止（有上限，不会死循环）。

    安全边界：
      · 只处理"缺口正好差 2"（中间只漏一个号），且该号没被别的行占用；
      · 一个缺口里有好几行待填时，只填"正文对得上"的那一行（两档比较键），对不上就都留空；
      · 缺口里只有一行待填 → 直接按位置填，不核对正文。
    """
    num_text = ps_numbering(ch, tab)
    num_body = {n: v[2] for n, v in num_text.items()}
    psnum = collections.defaultdict(set)
    psq = collections.defaultdict(set)
    for n, (k, sp, body) in num_text.items():
        if k:
            psnum[k].add(n)
        q = _qkey(body)
        if q:
            psq[q].add(n)

    def match(text, m):
        key = qb.norm(qb.body_of(text))
        if key and m in psnum.get(key, ()):
            return True
        return m in psq.get(_qkey(text), ())

    used = {v[0] for v in pre.values()}
    added, rounds = [], 0
    for rounds in range(1, max_rounds + 1):
        prv, nxt = _anchors(rows, pre)
        buckets = collections.OrderedDict()
        for i, r in enumerate(rows):
            if str(i) in pre or not r.get("mapped") or r.get("state") in skip_states:
                continue
            lo, hi = prv[i], nxt[i]
            if lo is None or hi is None or hi - lo < 2:
                continue
            buckets.setdefault((lo, hi), []).append(i)
        got = 0
        for (lo, hi), idxs in buckets.items():
            nums = [x for x in range(lo + 1, hi) if x not in used]
            if not nums:
                continue
            if len(nums) == 1:
                # 缺口只剩一个号 → 中间那行就是它（用户要求：这种不必逐字核对正文）。
                # 但完全不沾边的不填：PC 有时会多出一句 PS 没有的台词（实测 0103「淫売って…」
                # 对到 PS「恥知らず。…」），所以留一条"至少有点像"的下限。
                if len(idxs) == 1:
                    pick = [(idxs[0], nums[0])] if _sim(rows[idxs[0]]["text"], num_body.get(nums[0], "")) >= 0.4 else []
                else:
                    cand = [i for i in idxs if match(rows[i]["text"], nums[0])]
                    pick = [(cand[0], nums[0])] if len(cand) == 1 else []
            else:
                # 缺口里还有好几个号 → 先认"完全一致"的唯一配对，再认"很像(≥0.8)"的唯一配对
                pick = []
                rem_rows, rem_nums = list(idxs), list(nums)
                for use_sim in (False, True):
                    if not rem_rows or not rem_nums:
                        break
                    claim = collections.defaultdict(list)
                    for i in rem_rows:
                        ms = [x for x in rem_nums if match(rows[i]["text"], x)
                              or (use_sim and _sim(rows[i]["text"], num_body.get(x, "")) >= 0.8)]
                        if len(ms) == 1:
                            claim[ms[0]].append(i)
                    got_pairs = sorted((rr[0], x) for x, rr in claim.items() if len(rr) == 1)
                    keep, lastn = [], None
                    for i, x in got_pairs:                # 号码必须随行号递增，否则丢后面的
                        if lastn is None or x > lastn:
                            keep.append((i, x))
                            lastn = x
                    pick += keep
                    done_i = {i for i, _ in pick}
                    done_x = {x for _, x in pick}
                    rem_rows = [i for i in rem_rows if i not in done_i]
                    rem_nums = [x for x in rem_nums if x not in done_x]
            for i, x in pick:
                if x in used or str(i) in pre:
                    continue
                pre[str(i)] = [x, 0.5]
                used.add(x)
                added.append((i, x, rows[i]["text"]))
                got += 1
        if not got:
            break
    return added, rounds


# ---------------------------------------------------------------- 序章（op）
_OP_PS = None


def op_ps_rows():
    """序章 op.vmc.bin 的 PS 记录 [(rec, 语音ID, 正文)]。

    为什么要单独解：`vmc_pairs.py` 生成 vmc_pairs.tsv 时只收"文件名前 4 位是数字"的
    vmc（`f[:4].isdigit()`），所以 op / ed / date 这些剧本一直不在表里 —— quiz6 也就
    少了序章那一页。op.vmc 本身能完整解析（全长解析=True，1075 条记录 / 315 条带语音
    ID），直接复用同一个解析器，格式和 vmc_pairs.tsv 的 text 列一致（换行用 \\n）。
    """
    global _OP_PS
    if _OP_PS is None:
        import vmc_pairs as _vp
        recs, _exact, _info = _vp.extract("op")
        _OP_PS = [(i, r["id"] or "",
                   (r["txt"] or "").replace("\t", " ").replace("\r\n", "\n"))
                  for i, r in enumerate(recs)]
    return _OP_PS


def main():
    only = None
    dry = False
    INS_ROW.clear()
    PS_ROW.clear()
    for a in sys.argv[1:]:
        if a == "--dry":
            dry = True
        elif re.fullmatch(r"\d{4}|op", a):
            only = a

    qb.spt_records = spt_records_v3
    # 原生语音的判定换成"按角色家族"的版本：只认文本锚点会漏掉复刻版新加的录音
    # （用户实测 0102 第 2969 行有原生语音却被要求填空），而宽松版会串角色。
    qb.native_map = native_map_family
    qf.TPL = (qf.TPL
              .replace('const KEY = "quiz3:" + DATA.chapter;',
                       'const KEY = "quiz6:" + DATA.chapter;')
              .replace('a.download = "scene_" + DATA.chapter + ".tsv";',
                       'a.download = "scene6_" + DATA.chapter + ".tsv";')
              .replace('<label style="font-size:12px;color:#555"><input type="checkbox" id="onlyTodo"',
                       '<label style="font-size:12px;color:#555"><input type="checkbox" id="allRows" '
                       'onchange="toggleAll()" style="width:auto">旁白也显示输入框</label>\n  '
                       '<label style="font-size:12px;color:#555"><input type="checkbox" id="onlyTodo"')
              .replace('function render(){',
                       'let SHOWALL = false;\nfunction toggleAll(){ SHOWALL = document.getElementById("allRows").checked; render(); }\nfunction render(){')
              .replace('    if (p.mapped) {',
                       '    if (p.mapped || (SHOWALL && p.kind === "nar")) {'))
    tab = qb.ps_records()
    names = qb.ps_speakers(tab)
    # 序章：PS 侧数据不在 vmc_pairs.tsv 里，单独并进来（只有 "op" 这一章用得上）。
    # 说话人名也要**单独**算：直接把 op 的人名并进全局，会改掉 0104/0305/0307 的解析
    # （实测 0104 多认 2 处「？？？」、0305 多 1 行、0307 多 2 处），所以两句名字表分开。
    base_names = names
    tab = dict(tab)
    tab["op"] = op_ps_rows()
    op_names = base_names | qb.ps_speakers({"op": tab["op"]})
    answers = qb.load_answers()
    anchor = qb.load_anchor()
    mapkeys = qb.load_map_keys()

    by_ch = collections.defaultdict(list)
    for a in answers:
        key = (a["pair"], a["pc_index"])
        if key in anchor and a["ps_index"].isdigit() and int(a["ps_index"]) > 0:
            ch, rec = anchor[key]
            by_ch[ch].append(dict(a, chapter=ch, rec=rec))

    made = []
    dropped = []
    # 序章没有问卷锚点，按"整章一段"处理（PS 侧 1075 条记录、PC 侧 830 个单元 / 台词行 358）。
    by_ch["op"] = []
    order = ["op"] + [c for c in sorted(by_ch) if c != "op"]
    for ch in order:
        if only and ch != only:
            continue
        ch_names = op_names if ch == "op" else base_names
        units = chapter_units(ch, ch_names)
        if ch == "op":
            scenes_meta = [{"rec": 0, "pair": "序章", "pc_index": 0, "pc_title": "序章",
                            "ps_title": "op.vmc（PS2 序章）", "ps_recs": [],
                            "window": (0, len(units))}]
        else:
            meta = by_ch[ch]
            slots = collections.OrderedDict()
            for m in meta:
                slots.setdefault(m["rec"], []).append((m["pair"], m["pc_index"]))
            scenes_in = [(rec, metas) for rec, metas in sorted(slots.items())]
            infos = qb.scene_windows(ch, scenes_in, units, tab)
            by_key = {(m["pair"], m["pc_index"]): m for m in meta}
            scenes_meta = []
            for info in infos:
                for key in info["meta"]:
                    m = by_key[key]
                    scenes_meta.append({"rec": info["rec"], "pair": m["pair"],
                                        "pc_index": m["pc_index"], "pc_title": m["pc_title"],
                                        "ps_title": m.get("ps_title", ""),
                                        "ps_recs": info["matched_recs"] or [],
                                        "window": info["window"] or (0, 0)})
        data = qf.build_chapter(ch, units, tab, scenes_meta, mapkeys)
        if ch == "op" and data["scenes"]:
            # build_chapter 的场景标题是 "PC%02d %s"，序章没有 PC 场景号 → 直接写成「序章」
            data["scenes"][0]["title"] = "序章"
            data["title"] = "序章 op"      # 只影响页面标题（文件名/导出名仍是 op）

        # 预填**只来自旧问卷答案**（不掺 quiz_full 的自动文本配对）
        if ch == "op":
            # 序章没有旧问卷答案（问卷里从来没有序章这一页），所以改用 build_chapter 里
            # 那套"整章正文完全相同"的配对（分数 1.0；重复句按左右邻居挑最近的）。
            pre = dict(data["pre"])
            n_seq = n_txt = n_suf = 0
            print("  ※ 序章没有旧答案 → 用正文完全相同的自动配对预填 %d 行（分数 1.0）" % len(pre))
        else:
            pre, n_seq, n_txt, n_suf = old_prefill(ch, units, ch_names)

        # spt 里同一个字面量只存一份时，第二处场景在扁平文本里会"少一行"（0102 的「先生……？」）。
        # 这里按"编号缺口 + 该正文在 PC 里恰好出现一次"找出来，**直接插进 data["pc"]**
        # （不重建 units —— 重建会改变"原生语音"的判定，牵连一片旧答案）。
        ins, also = insert_shared_lines(ch, units, tab, pre)
        if ins:
            ins_at = collections.defaultdict(list)
            for a, m, u in ins:
                ins_at[a].append((m, u))
            pc2, mapping, add = [], {}, 0
            for i, row in enumerate(data["pc"]):
                mapping[i] = i + add
                pc2.append(row)
                for m, nu in ins_at.get(i, []):
                    pc2.append({
                        "kind": nu["kind"], "speaker": nu["speaker"], "text": nu["text"],
                        "state": "map", "nvid": "", "mps": "",
                        "native": False, "voiced": True, "mapped": True, "no": 0,
                    })
                    add += 1
            newpre = {}
            for kk, v in pre.items():
                oi = int(kk)
                if oi in mapping:
                    newpre[str(mapping[oi])] = v
            for i, row in enumerate(pc2):
                row["no"] = i
            for i in range(len(data["pc"])):
                base = mapping[i]
                for j, (m, nu) in enumerate(ins_at.get(i, [])):
                    newpre[str(base + 1 + j)] = [m, 0.5]     # 插进来的行按 PS 编号预填（黄框提醒核对）
            n_also = 0
            for un, m in also:                               # 已有那一份也补上同一个编号
                kk = str(mapping.get(un, un))
                if kk not in newpre:
                    newpre[kk] = [m, 0.5]
                    n_also += 1
            pre = newpre
            data["pc"] = pc2
            print("  ※ 补回共享字面量 %d 行：%s（另有 %d 处已有副本补上同一编号）"
                  % (len(ins), "、".join("%s→%d" % (nu["text"][:10], m) for _, m, nu in ins[:6]), n_also))
            for a, lst in ins_at.items():
                for j, (m, nu) in enumerate(lst):
                    INS_ROW.append((ch, mapping[a] + 1 + j, m, nu["speaker"] or "-", nu["text"]))

        # 新补回来的行没有旧答案，但 PS 正文一字不差、编号又被前后夹住 → 直接预填（黄框）
        added, n_round = pref_by_ps_text(ch, data["pc"], tab, pre)
        n_ps = len(added)
        if added:
            print("  ※ 自动预填 %d 行（缺口内按位置/唯一正文配对，%d 轮，分数 0.5）：%s"
                  % (n_ps, n_round, "、".join("%d→%d" % (i + 1, m) for i, m, _ in added[:8])))
            for i, m, text in added:
                PS_ROW.append((ch, i + 1, m, text))

        # 已经判成"原生语音"的行不需要答案：旧答案落在这些行上的就丢掉，
        # 否则导出时会给原生行也写一个补丁 id（= 双声）。这类行会显示「原生语音」。
        nat_nos = {p["no"] for p in data["pc"] if p["state"] == "native"}
        n_drop = sum(1 for k in list(pre) if int(k) in nat_nos)
        for k in list(pre):
            if int(k) in nat_nos:
                dropped.append((ch, int(k) + 1, data["pc"][int(k)]["spk"] or "",
                                data["pc"][int(k)]["text"].replace("\n", " "),
                                pre[k][0], data["pc"][int(k)].get("nvid", "")))
                del pre[k]
        # 纯标点行（「…………」这种）文本都一样，位置对上了也可能错 → 标低分提醒核对
        for u in units:
            if is_pure(u["text"]):
                v = pre.get(str(u["no"]))
                if v:
                    v[1] = min(v[1], 0.5)
        data["pre"] = pre
        n_new = len(units)
        n_dial = sum(1 for u in units if u["kind"] in ("line", "psych"))
        n_todo = sum(1 for e in data["pc"] if e["mapped"])
        print("%s  PC 行 %d（台词行 %d）｜待补 %d｜预填 %d（旧答案 %d+%d+%d，PS正文 %d，落在原生行丢掉 %d）"
              % (ch, n_new, n_dial, n_todo, len(pre), n_seq, n_txt, n_suf, n_ps, n_drop))
        if not dry:
            qf.OUT = OUT
            p = qf.gen(ch, data)
            made.append((ch, p, n_todo, len(pre), n_seq, n_dial))

    if not dry and len(made) > 1:
        # 索引里点章节号 = 新窗口打开（原来的问卷是原地跳转，容易把索引页面刷掉）
        rows = "\n".join(
            '<tr><td>%d</td><td><a href="%s.html" target="_blank" rel="noopener">%s</a></td><td>%d</td><td>%d</td><td>%d</td><td>%d</td></tr>'
            % (i + 1, htmllib.escape(ch), htmllib.escape("序章 op" if ch == "op" else ch),
               ntodo, ndial, npre, nold)
            for i, (ch, p, ntodo, npre, nold, ndial) in enumerate(made))
        h = """<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>问卷 quiz6</title>
<style>body{font:14px/1.7 system-ui,"Microsoft YaHei",sans-serif;margin:24px;background:#f5f7fa}
table{border-collapse:collapse;background:#fff}th,td{border:1px solid #dde3ea;padding:6px 10px}
th{background:#f0f3f7}a{color:#2563eb}small{color:#666}.note{background:#fff8e1;border:1px solid #f0d78c;padding:8px 12px;border-radius:6px}</style></head><body>
<h1 style="font-size:17px">问卷 quiz6（修好解析器之后的完整剧本）</h1>
<p class="note"><b>补上了序章</b>：第 1 行 <a href="op.html" target="_blank" rel="noopener">序章 op</a> 是这次新加的
—— 以前 `vmc_pairs.py` 只解"文件名前 4 位是数字"的 vmc，`op.vmc`（序章）一直被漏掉，
所以 quiz6 少了一章。序章 PS 侧 1,075 条记录（315 条带语音 ID），PC 侧 830 个单元（台词行 358）。
它没有旧问卷答案可预填，只能靠"正文完全相同"的自动配对（分数 1.0，重复句按左右邻居挑最近的），需要你核对。<br>
<b>和 quiz5 的区别</b>：修掉了两个解析 bug（"记录开头那个字节不是合法 cp932 就整条丢弃"、
"名字回溯把正文削掉"），全语料<b>恢复了 2,031 行</b>被吃掉的记录。<br>
因为插进了这些行，<b>行号会和 quiz5 不一样</b>（同一章里从插入点起整体后移）。<br>
<b>预填只来自旧问卷答案</b>（`_answer/scene_XXX.tsv`，按正文顺序对齐搬过来，重复句也各归各位）；
这次新恢复的行<b>没有预填</b>，需要你填。<br>
<b>「原生语音」的判定也补了一条</b>：以前只认"PS 文本完全对得上"的锚点，复刻版自己新加的录音
（例如 0102 第 2969 行 `mi030185`）会被当成缺口要求填 ID。现在只要<b>两个锚点之间
"同角色的 id 数"和"同角色的未填台词行数"正好相等</b>，就按顺序认作原生（保守，不乱配）。
绿底「原生语音」的行都<b>不用填</b>；旧答案里落在原生行上的会被丢掉，
清单在 <code>native_dropped.txt</code>（这些行本来就不需要补丁 ID）。</p>
<p><small>行号是<b>新编号</b>。导出的文件名是 <code>scene6_XXX.tsv</code>，不会覆盖旧答案。</small></p>
<table><thead><tr><th>#</th><th>章</th><th>待补台词</th><th>台词行</th><th>已预填</th><th>其中旧答案</th></tr></thead>
<tbody>%s</tbody></table></body></html>""" % rows
        open(os.path.join(OUT, "index.html"), "w", encoding="utf-8", newline="\n").write(h)
        print("写出 %s\\index.html" % OUT)

    if not dry and dropped:
        p = os.path.join(OUT, "native_dropped.txt")
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write("# 旧答案落在「原生语音」行上、被丢掉的那些（这些行不用填 ID）\n")
            f.write("# 章\t行号\t说话人\t台词\t旧答案(PS编号)\t判定出的原生ID\n")
            for ch, no, spk, text, num, nvid in dropped:
                f.write("%s\t%d\t%s\t%s\t%d\t%s\n" % (ch, no, spk, text, num, nvid))
        print("写出 %s（%d 条）" % (p, len(dropped)))

    if not dry and INS_ROW:
        p = os.path.join(OUT, "inserted.tsv")
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write("# spt 文本表里被去重、扁平文本看不见，按 PS 编号缺口补回来的行\n")
            f.write("# 章\t新行下标\tPS编号\t说话人\t正文\n")
            for ch, idx, m, spk, text in INS_ROW:
                f.write("%s\t%d\t%d\t%s\t%s\n" % (ch, idx, m, spk, text.replace("\n", "\\n")))
        print("写出 %s（%d 行）" % (p, len(INS_ROW)))

    if not dry and PS_ROW:
        p = os.path.join(OUT, "prefilled_ps.tsv")
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write("# 没有旧答案、但正文和 PS 某行完全相同且编号正好夹在前后两行之间 —— 自动预填 0.5\n")
            f.write("# 章\t显示行号\tPS编号\t正文\n")
            for ch, no, m, text in PS_ROW:
                f.write("%s\t%d\t%d\t%s\n" % (ch, no, m, text.replace("\n", "\\n")))
        print("写出 %s（%d 行）" % (p, len(PS_ROW)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
