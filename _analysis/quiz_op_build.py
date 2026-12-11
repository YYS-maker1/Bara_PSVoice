# -*- coding: utf-8 -*-
"""quiz_op_build.py — 给「序章」（点开始游戏后那段，PC `spt/op.spt`）出一份独立问卷。

为什么单独出：
  · 序章不在 16 章里（`spt/0102.spt` 里没有这段），所以 quiz5 一份问卷都没覆盖它；
  · PC 复刻版这一段是**挑着配的**：主要角色（要/あずさ/真弓/光伸/幹彦/純弥…）几乎全配了，
    次要角色（子供/教授/親衛隊/学生/大家/小使い長）一句都没有；PSP 版这些都有。

数据来源：
  PC 侧  = `spt/op.spt`（按 quiz5 的放宽解析成单元；单元号就是将来的"章内条号"）
  PSP 侧 = `_analysis/psp_pairs.tsv` 里的 `op` + `op_bg_test` 两份脚本（同一段内容的两个版本，
           语音 ID 完全一致、0 冲突；bg_test 多出 18 行带 ID 的，用来补 `op` 缺的）

输出：`_analysis/quiz_op/op.html` + `index.html`；导出 `scene5_op.tsv`，缓存键 `quiz5:op`。
用法：python _analysis/quiz_op_build.py [--dry]
"""
import collections
import difflib
import html as htmllib
import io
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb
import quiz_full as qf
import quiz5_build as q5

A = qb.A
OUT = os.path.join(A, "quiz_op")
JP = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")


# ---------------------------------------------------------------- PSP 侧
def psp_raw():
    tab = collections.defaultdict(list)
    for line in open(os.path.join(A, "psp_pairs.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) < 5 or p[0] not in ("op", "op_bg_test"):
            continue
        tab[p[0]].append((int(p[1]), p[3].strip(), p[4].replace("\\n", "\n")))
    for k in tab:
        tab[k].sort()
    return tab


def merge_psp(raw, units):
    """op 打底（顺序正确），op_bg_test 补语音/插行。

    两份是同一段脚本的两个版本：同一条文本以 `op` 为准（bg_test 有 ID 而 op 没有
    就补上 ID）；bg_test 独有的带 ID 的行，按它对应到的 **PC 单元位置**插进去
    （bg_test 自己的行序不可靠，它是测试脚本）。
    """
    def rows_of(f):
        out = []
        for rec, vid, text in raw[f]:
            if not text.strip() or not JP.search(text):
                continue
            sp, body, _k = qb.ps_info(text)
            key = qb.norm(body)
            if not key:
                continue
            out.append([vid, text, key])
        return out

    a = rows_of("op")
    b = rows_of("op_bg_test")
    out = [list(r) for r in a]
    first = {}
    for i, row in enumerate(out):
        first.setdefault(row[2], i)

    new = []
    seen = set(first)
    for row in b:
        if row[2] in seen:
            if row[0] and not out[first[row[2]]][0]:
                out[first[row[2]]][0] = row[0]     # op 没配、bg_test 配了 → 补上
            continue
        if not row[0]:
            continue                               # bg_test 独有的没配音行，不收
        seen.add(row[2])
        new.append(row)

    # op 每行落在哪个 PC 单元 —— 只作参考。插行不做"按 PC 位置插入"：
    # bg_test 是测试脚本，行序和 op 并不一一对应（同一句话在两边位置可能不同），
    # 按位置插会把整栏顺序搅乱。统一追加在后面，编号照样唯一，按文本对号入座。
    del units
    out.extend(list(r) for r in new)
    # bg 切换（只用来在页面上插分隔行）
    bgs = [t.strip().replace("\n", "") for _r, _v, t in raw["op"]
           if t.strip().replace("\n", "").startswith("bg_")]
    return out, bgs


def psp_tab(rows):
    """-> {rec: [(rec, vid, text)]}，rec 重排成 0..N-1（原来的 rec 只在文件内部有意义）。"""
    return {"op": [(i, vid, text) for i, (vid, text, _k) in enumerate(rows)]}


def pc_ids():
    return {i for i in qb.spt_ids("op") if not i.startswith("ev")}


def scene_meta(rows, units, hits, bgs):
    """按 PSP 脚本里的 bg_ 数量把序章切成几段（只为插分隔行）。"""
    n = max(2, min(8, len(bgs) or 2))
    per = max(1, len(rows) // n)
    out = []
    for gi in range(n):
        lo, hi = gi * per, (len(rows) if gi == n - 1 else (gi + 1) * per)
        recs = list(range(lo, hi))
        pcs = [hits[r][0] for r in recs if r in hits]
        if not pcs and not recs:
            continue
        out.append({"rec": lo, "pair": "序章", "pc_index": gi + 1,
                    "pc_title": "オープニング %d" % (gi + 1), "ps_title": "",
                    "ps_recs": recs,
                    "window": (min(pcs), max(pcs) + 1) if pcs else (0, len(units))})
    return out


def op_native_set():
    """序章里"PC 复刻版本来就有语音"的行号 -> 原生语音 ID。

    判据：① op.spt 内嵌的语音 ID 能靠文本锚点对上的行（qb.native_map）；
          ② 预填到的 PSP ID 如果 PC 自己也录过（同一个 ID）。
    这些行不给输入框；落 recvoice 时写成 "-"（认领但按原版放，不补音）。
    """
    qb.spt_records = q5.spt_records_relaxed
    raw = psp_raw()
    names = qb.ps_speakers({"op": [(r, v, t) for f in ("op", "op_bg_test")
                                   for r, v, t in raw[f]]}) \
        | qb.ps_speakers(qb.ps_records())
    units = q5.chapter_units("op", names)
    rows, bgs = merge_psp(raw, units)
    tab = psp_tab(rows)
    hits = qf.best_hits("op", units, tab)
    data = qf.build_chapter("op", units, tab, scene_meta(rows, units, hits, bgs),
                            qb.load_map_keys())
    ids = pc_ids()
    n2row = {r["n"]: r for r in data["ps"] if r["n"]}
    nat = qb.native_map("op", units, tab)
    out = {}
    for e in data["pc"]:
        vid = nat.get(e["no"])
        if not vid:
            v = data["pre"].get(str(e["no"]))
            if v:
                r = n2row.get(v[0])
                if r and r["vid"] in ids:
                    vid = r["vid"]
        if vid:
            out[e["no"]] = vid
    return units, data, out


def main():
    dry = "--dry" in sys.argv
    qb.spt_records = q5.spt_records_relaxed
    raw = psp_raw()
    names = qb.ps_speakers({"op": [(r, v, t) for f in ("op", "op_bg_test")
                                   for r, v, t in raw[f]]}) \
        | qb.ps_speakers(qb.ps_records())
    units = q5.chapter_units("op", names)
    rows, bgs = merge_psp(raw, units)
    tab = psp_tab(rows)
    ids = pc_ids()

    hits = qf.best_hits("op", units, tab)
    data = qf.build_chapter("op", units, tab, scene_meta(rows, units, hits, bgs),
                            qb.load_map_keys())

    n2row = {r["n"]: r for r in data["ps"] if r["n"]}
    nat = qb.native_map("op", units, tab)
    native = pre_native = gap = 0
    for e in data["pc"]:
        v = data["pre"].get(str(e["no"]))
        vid = nat.get(e["no"])
        if not vid and v:
            r = n2row.get(v[0])
            if r and r["vid"] in ids:
                vid = r["vid"]
                pre_native += 1
        if vid:
            e["state"] = "native"
            e["nvid"] = vid
            e["native"] = True
            e["mapped"] = False
            e["voiced"] = True
            native += 1
        elif v:
            gap += 1
    need = sum(1 for e in data["pc"] if e["mapped"])
    print("PSP 合并后 %d 行（带 ID %d）；PC 序章单元 %d（台词/心理 %d，旁白 %d）"
          % (len(rows), sum(1 for v, _t, _k in rows if v), len(units),
             sum(1 for u in units if u["kind"] in ("line", "psych")),
             sum(1 for u in units if u["kind"] == "nar")))
    print("PC 已有语音 %d 行（其中 %d 行是靠 PSP 对照认出来的）" % (native, pre_native))
    print("要补、且已经有 PSP 编号（等核对）：%d 行" % gap)
    print("还没有编号、要给输入框的：%d 行" % need)
    if dry:
        return 0

    qf.OUT = OUT
    qf.TPL = (qf.TPL
              .replace('const KEY = "quiz3:" + DATA.chapter;',
                       'const KEY = "quiz5:" + DATA.chapter;')
              .replace('a.download = "scene_" + DATA.chapter + ".tsv";',
                       'a.download = "scene5_" + DATA.chapter + ".tsv";')
              .replace('<label style="font-size:12px;color:#555"><input type="checkbox" id="onlyTodo"',
                       '<label style="font-size:12px;color:#555"><input type="checkbox" id="allRows" '
                       'onchange="toggleAll()" style="width:auto">旁白也显示输入框</label>\n  '
                       '<label style="font-size:12px;color:#555"><input type="checkbox" id="onlyTodo"')
              .replace('function render(){',
                       'let SHOWALL = false;\nfunction toggleAll(){ SHOWALL = document.getElementById("allRows").checked; render(); }\nfunction render(){')
              .replace('    if (p.mapped) {',
                       '    if (p.mapped || (SHOWALL && p.kind === "nar")) {'))
    p = qf.gen("op", data)
    print("写出 %s" % p)

    gaps = [r for r in data["ps"] if r["vid"] and r["vid"] not in ids]
    h = """<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>序章问卷（op）</title>
<style>body{font:14px/1.7 system-ui,"Microsoft YaHei",sans-serif;margin:24px;background:#f5f7fa}
table{border-collapse:collapse;background:#fff}th,td{border:1px solid #dde3ea;padding:6px 10px}
th{background:#f0f3f7}a{color:#2563eb}small{color:#666}</style></head><body>
<h1 style="font-size:17px">序章（オープニング）台词配对问卷</h1>
<p><small>左栏 = PSP 脚本（<code>op</code> + <code>op_bg_test</code> 合并，%d 行，其中 <?b>%d</b> 行有语音 ID）；
右栏 = PC <code>op.spt</code> 共 %d 行。<br>
绿色 = PC 自己就录过（不用填，填了会双声）；橙色 = 已按 PSP 对照预填，请核对；空白框 = 都没录。</small></p>
<table><thead><tr><th>#</th><th>文件</th><th>段</th><th>待补台词</th><th>待核对预填</th></tr></thead>
<tbody><tr><td>1</td><td><a href="op.html">op</a></td><td>%d</td><td>%d</td><td>%d</td></tr></tbody></table>
<p><small>PSP 录过、PC 没录的 ID 共 %d 个：<br>%s</small></p>
</body></html>""" % (len(rows), sum(1 for v, _t, _k in rows if v), len(units),
                   len(data["scenes"]), need, gap,
                   len(gaps), htmllib.escape(" ".join(r["vid"] for r in gaps[:60])))
    h = h.replace("<?b>%d</b>", "<b>%d</b>")
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8", newline="\n").write(h)
    print("写出 %s" % os.path.join(OUT, "index.html"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
