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

KANA = re.compile(r"[\u3041-\u309f\u30a0-\u30ff]")
CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
PURE_PUNCT = set("「」『』（）()…―—－-〜~!！?？、。,.・:：♪☆★")
LEAD_JUNK = re.compile(r"^[\x20-\x7e\uff61-\uff9f\ufffd]+")


def _ok_text(s):
    if KANA.search(s):
        return True
    if not CJK.search(s):
        return False
    ascii_n = sum(1 for c in s if ord(c) < 0x80)
    return len(s) > 0 and ascii_n <= len(s) * 0.45


def spt_records_v3(path, names):
    """qb.spt_records 的修好版。

    spt 是 XOR 0xFF 的字节串、每条记录以 0x00 分隔，记录前面有 1~2 字节引擎指令。
    旧代码：`if "\\ufffd" in s: continue` —— 只要开头那个指令字节不是合法 cp932 首字节
    （例如单独一个 0xEF），整条台词就被丢掉（全语料 2674 条）。
    这里改成：先把开头的非法/半角垃圾剥掉，正文里**还有** U+FFFD 才丢。
    """
    b = bytes(v ^ 0xFF for v in open(path, "rb").read())
    out = []
    for raw in b.split(b"\x00"):
        if len(raw) < 4:
            continue
        s = raw.decode("cp932", "replace")
        s = LEAD_JUNK.sub("", s)             # ← 关键：先剥开头
        if "\ufffd" in s or not _ok_text(s):  # 正文里还有乱码 → 确实该丢
            continue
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
        if not s or not _ok_text(s):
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
    """{归一化正文: (ps_num, score)} —— 旧答案（旧编号，所以按文本对）。"""
    p = os.path.join(ROOT, "_answer", "scene_%s.tsv" % ch)
    out = {}
    if not os.path.exists(p):
        return out
    for line in open(p, encoding="utf-8", errors="replace"):
        c = line.rstrip("\n").split("\t")
        if len(c) < 10 or c[0] == "chapter" or not c[3].isdigit():
            continue
        txt = c[4].replace("⏎", "\n")
        key = qb.norm(qb.body_of(txt))
        if not key:
            continue
        num = c[5].strip()
        if not num.isdigit():
            continue
        try:
            score = float(c[9])
        except ValueError:
            score = 1.0
        prev = out.get(key)
        if prev is None or score > prev[1]:
            out[key] = (int(num), score)
    return out


def is_pure(s):
    b = "".join(ch for ch in (s or "") if not ch.isspace())
    return bool(b) and all(ch in PURE_PUNCT for ch in b)


def main():
    only = None
    dry = False
    for a in sys.argv[1:]:
        if a == "--dry":
            dry = True
        elif re.fullmatch(r"\d{4}", a):
            only = a

    qb.spt_records = spt_records_v3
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

        # 预填第一层：quiz_full 自带的"全章文本完全相同的配对"（可靠但可能撞重复句）
        pre = dict(data.get("pre") or {})
        auto_n = len(pre)
        # 预填第二层：旧答案按文本覆盖（人工填过，优先）
        old = load_old_answers(ch)
        n_old = 0
        for u in units:
            key = u["key"]
            if not key:
                continue
            hit = old.get(key)
            if not hit:
                continue
            pre[str(u["no"])] = [hit[0], hit[1]]
            n_old += 1
        # 纯标点行（「…………」这种）文本都一样，预填只能靠位置猜 → 标低分提醒核对
        for u in units:
            if is_pure(u["text"]):
                v = pre.get(str(u["no"]))
                if v:
                    v[1] = 0.5
        data["pre"] = pre
        n_new = len(units)
        n_dial = sum(1 for u in units if u["kind"] in ("line", "psych"))
        n_todo = sum(1 for e in data["pc"] if e["mapped"])
        print("%s  PC 行 %d（台词行 %d）｜待补 %d｜预填 %d（旧答案 %d / 文本自动 %d）"
              % (ch, n_new, n_dial, n_todo, len(pre), n_old, auto_n))
        if not dry:
            qf.OUT = OUT
            p = qf.gen(ch, data)
            made.append((ch, p, n_todo, len(pre), n_old, n_dial))

    if not dry and len(made) > 1:
        # 索引里点章节号 = 新窗口打开（原来的问卷是原地跳转，容易把索引页面刷掉）
        rows = "\n".join(
            '<tr><td>%d</td><td><a href="%s.html" target="_blank" rel="noopener">%s</a></td><td>%d</td><td>%d</td><td>%d</td><td>%d</td></tr>'
            % (i + 1, htmllib.escape(ch), htmllib.escape(ch), ntodo, ndial, npre, nold)
            for i, (ch, p, ntodo, npre, nold, ndial) in enumerate(made))
        h = """<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>问卷 quiz6</title>
<style>body{font:14px/1.7 system-ui,"Microsoft YaHei",sans-serif;margin:24px;background:#f5f7fa}
table{border-collapse:collapse;background:#fff}th,td{border:1px solid #dde3ea;padding:6px 10px}
th{background:#f0f3f7}a{color:#2563eb}small{color:#666}.note{background:#fff8e1;border:1px solid #f0d78c;padding:8px 12px;border-radius:6px}</style></head><body>
<h1 style="font-size:17px">问卷 quiz6（修好解析器之后的完整剧本）</h1>
<p class="note"><b>和 quiz5 的区别</b>：这次修掉了"记录开头那个字节不是合法 cp932 就整条丢弃"的 bug，
全语料<b>恢复了 2674 条</b>被吃掉的记录（0106 恢复 238 条）。<br>
因为插进了这些行，<b>行号会和 quiz5 不一样</b>（同一章里从被恢复的那一行起整体后移）。<br>
旧答案已经<b>按文本</b>预填回来了（不是按行号对的），所以大部分行还是原来的编号；
预填分两档：人工填过的沿用原分数，靠"全章文本完全相同"自动配的是黄框，请顺手核对。</p>
<p><small>行号是<b>新编号</b>。导出的文件名是 <code>scene6_XXX.tsv</code>，不会覆盖旧答案。</small></p>
<table><thead><tr><th>#</th><th>章</th><th>待补台词</th><th>台词行</th><th>已预填</th><th>其中旧答案</th></tr></thead>
<tbody>%s</tbody></table></body></html>""" % rows
        open(os.path.join(OUT, "index.html"), "w", encoding="utf-8", newline="\n").write(h)
        print("写出 %s\\index.html" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
