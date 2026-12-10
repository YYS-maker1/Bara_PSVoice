# -*- coding: utf-8 -*-
"""quiz5_build.py — 出「新版」整章问卷（quiz5/），旧问卷（quiz3/）和旧答案一个字节都不动。

和 quiz3 的区别只有两条：

1. **解析放宽**：旧版 spt 解析要求每条记录里至少有一个假名，纯汉字的台词
   （「要君」「先生！」「何故……」）会被整条扔掉，问卷里就没有这一行。
   这里改成：只要含汉字/假名、且不是 ASCII 为主的 ID/立绘串就收。
   于是新问卷的行号（pc_no）是**新编号**，比旧的多出这些行。

2. **预填 = 旧问卷的答案**：旧 `_answer/scene_<章>.tsv` 里的每一行
   （pc_no + ps_rec）按"文本序列对齐"搬到新编号上，作为默认值写进 DATA.pre。
   新多出来的汉字行没有旧答案，留给自动预填/人工填。

用法：
    python _analysis/quiz5_build.py            # 全部 16 章
    python _analysis/quiz5_build.py 0105       # 只出这一章
    python _analysis/quiz5_build.py 0105 --dry # 只报告，不写文件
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
OUT = os.path.join(A, "quiz5")
OLD_QUIZ = os.path.join(A, "quiz3")

KANA = re.compile(r"[\u3041-\u309f\u30a0-\u30ff]")
CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
PURE_PUNCT = set("「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★")

_STRICT = qb.spt_records          # 旧（严格）解析，用来还原旧编号


def _ok_text(s):
    """旧版只认"含假名"；这里放宽成"含假名，或含汉字且不是 ASCII 为主的乱串"。"""
    if KANA.search(s):
        return True
    if not CJK.search(s):
        return False
    ascii_n = sum(1 for c in s if ord(c) < 0x80)
    return len(s) > 0 and ascii_n <= len(s) * 0.45


def spt_records_relaxed(path, names):
    """qb.spt_records 的副本：只把"必须含假名"这一条换掉，其余逐字不动。"""
    b = bytes(v ^ 0xFF for v in open(path, "rb").read())
    out = []
    for raw in b.split(b"\x00"):
        if len(raw) < 4:
            continue
        s = raw.decode("cp932", "replace")
        if "\ufffd" in s or not _ok_text(s):
            continue
        s = s.replace("\r\n", "\n")
        s = re.sub(r"^[\x20-\x7e\uFF61-\uFF9F]+", "", s).lstrip("\n")
        if not s:
            continue
        head, sep, rest = s.partition("\n")
        for cut in range(0, 7):
            if any((head[cut:] or "").startswith(nm) for nm in names):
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
        if not s or not _ok_text(s):
            continue
        if "＿" in s:
            break
        if re.search(r"[0-9]", s):
            continue
        out.append(s)
    return out


def old_units_of(ch, names):
    """用旧（严格）解析还原旧问卷的 PC 行序，用来把旧 pc_no 对齐到新编号。"""
    qb.spt_records = _STRICT
    try:
        return qb.pc_units(ch, names)
    finally:
        qb.spt_records = spt_records_relaxed


def load_old_answers(ch):
    """{旧 pc_no(1 起) : (ps_rec, ps_vid, ps_num)}"""
    p = os.path.join(ROOT, "_answer", "scene_%s.tsv" % ch)
    out = {}
    if not os.path.exists(p):
        return out
    for line in open(p, encoding="utf-8", errors="replace"):
        c = line.rstrip("\n").split("\t")
        if len(c) < 8 or c[0] == "chapter" or not c[3].isdigit():
            continue
        out[int(c[3])] = (c[6].strip(), c[7].strip(), c[5].strip())
    return out


def align_units(old_units, new_units):
    """旧单元下标 -> 新单元下标（按文本 key 序列对齐）。"""
    ok = [u["key"] for u in old_units]
    nk = [u["key"] for u in new_units]
    sm = difflib.SequenceMatcher(None, ok, nk, autojunk=False)
    m = {}
    for a, b, size in sm.get_matching_blocks():
        for i in range(size):
            m[a + i] = b + i
    return m


def old_prefill(ch, units, data, names):
    old_units = old_units_of(ch, names)
    amap = align_units(old_units, units)
    rec2n = {r["rec"]: r["n"] for r in data["ps"] if r["n"]}
    old = load_old_answers(ch)
    pre = dict(data.get("pre") or {})
    from_old = 0
    for old_i, new_i in amap.items():
        ans = old.get(old_i + 1)
        if not ans:
            continue
        ps_rec, ps_vid, ps_num = ans
        n = None
        if ps_rec.isdigit():
            n = rec2n.get(int(ps_rec))
        if n is None and ps_num.isdigit():
            n = int(ps_num)
        if not n:
            continue
        pre[str(new_i)] = [n, 1.0]
        from_old += 1
    return pre, from_old, len(amap), len(old_units), len(units)


def is_pure(s):
    """整句只有标点（「…………」「！！」这种）。"""
    b = "".join(ch for ch in (s or "") if not ch.isspace())
    return bool(b) and all(ch in PURE_PUNCT for ch in b)


def chapter_units(ch, names):
    """新的 PC 单元列表。

    旧问卷里有的行**一条不少**；新多出来的行也全收 —— 包括「…………」「！！」
    这种"只有标点"的句子（原版这类行大多是有录音的，不能丢）。最后重新编号。
    """
    units = qb.pc_units(ch, names)
    # 被折行切断的台词尾巴（以 」/』 收尾、但没有配对的「）原来会被当成旁白，
    # 页面上就没有编号输入框。这类其实是台词，改回 line。
    for u in units:
        t = (u["text"] or "").rstrip()
        if u["kind"] == "nar" and t.endswith(("」", "』")) \
                and t.count("「") + t.count("『") < t.count("」") + t.count("』"):
            u["kind"] = "line"
    for i, u in enumerate(units):
        u["no"] = i
    return units


def main():
    only = None
    dry = False
    for a in sys.argv[1:]:
        if a == "--dry":
            dry = True
        elif re.fullmatch(r"\d{4}", a):
            only = a

    qb.spt_records = spt_records_relaxed
    # 新问卷用独立的 localStorage 命名空间，避免把旧问卷（旧编号）的本地缓存混进来；
    # 导出的文件名也改成 scene5_XXX.tsv，绝不覆盖 _answer/scene_XXX.tsv。
    qf.TPL = (qf.TPL
              .replace('const KEY = "quiz3:" + DATA.chapter;',
                       'const KEY = "quiz5:" + DATA.chapter;')
              .replace('a.download = "scene_" + DATA.chapter + ".tsv";',
                       'a.download = "scene5_" + DATA.chapter + ".tsv";')
              # 旁白行也给输入框（默认关）：折行切断的台词尾巴、或者被判成旁白的行，
              # 勾上就能填编号。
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
    for ch in sorted(by_ch):
        if only and ch != only:
            continue
        units = chapter_units(ch, names)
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
        # 「…………」「！！」这种整句只有标点的行，文本都一样，预填只能靠"位置猜"，
        # 所以在页面上把它们标成低分（黄框），提醒逐条核对。
        pre0 = data.get("pre") or {}
        for u in units:
            if is_pure(u["text"]):
                v = pre0.get(str(u["no"]))
                if v:
                    v[1] = 0.5
        pre, n_old, n_align, n_oldu, n_newu = old_prefill(ch, units, data, names)
        data["pre"] = pre
        n_pre = len(pre)
        print("%s  PC 行 %d（旧 %d，新增 %d）｜预填 %d（来自旧答案 %d / 对齐 %d 行）"
              % (ch, n_newu, n_oldu, n_newu - n_oldu, n_pre, n_old, n_align))
        if not dry:
            qf.OUT = OUT
            p = qf.gen(ch, data)
            made.append((ch, p, len(data["scenes"]),
                         sum(1 for e in data["pc"] if e["mapped"]), n_pre))

    if not dry and len(made) > 1:
        rows = "\n".join(
            '<tr><td>%d</td><td><a href="%s.html">%s</a></td><td>%d</td><td>%d</td><td>%d</td></tr>'
            % (i + 1, htmllib.escape(ch), htmllib.escape(ch), n, nm, npre)
            for i, (ch, p, n, nm, npre) in enumerate(made))
        h = """<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>新版问卷 quiz5</title>
<style>body{font:14px/1.7 system-ui,"Microsoft YaHei",sans-serif;margin:24px;background:#f5f7fa}
table{border-collapse:collapse;background:#fff}th,td{border:1px solid #dde3ea;padding:6px 10px}
th{background:#f0f3f7}a{color:#2563eb}small{color:#666}</style></head><body>
<h1 style="font-size:17px">新版完整剧本问卷（含纯汉字台词；预填＝旧问卷答案）</h1>
<p><small>行号是<b>新编号</b>，和旧问卷不同。填完各自导出 TSV。</small></p>
<table><thead><tr><th>#</th><th>章</th><th>场景</th><th>待补台词</th><th>已预填</th></tr></thead>
<tbody>%s</tbody></table></body></html>""" % rows
        open(os.path.join(OUT, "index.html"), "w", encoding="utf-8", newline="\n").write(h)
        print("写出 %s\\index.html" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
