r"""quiz7_build.py —— 出 quiz7 页面（在 quiz6 页面上改：状态换成**实机观测**的三态）。

三态来自 `_analysis\quiz7\quiz7_status.tsv`（由 `_q7_status.py` 汇总）：
    native   —— 引擎 `PC` 响了（实机真值），nvid=引擎真播的 id
    novoice  —— 回放里放到过、但 PC 没响 → 没有原生语音（要填）
    unknown  —— 这轮回放没覆盖到

做法：读 quiz6 的 HTML，把内嵌 `DATA` 里的 pc 行按 (章, no) 重新打状态，再改几处 JS：
  · localStorage 命名空间 quiz7:、导出文件名 scene7_
  · 原生行显示「原生语音 + id」；novoice 行给输入框；unknown 行显示「未确认」不填
  · 导出 TSV 每行都出，并多两列 state / native_id
写 `_analysis\quiz7\*.html` 和 `index.html`。
"""
import glob
import json
import os
import re

ROOT = r"D:\Cyc Rose\Bara_re"
QUIZ6 = os.path.join(ROOT, "_analysis", "quiz6")
OUT = os.path.join(ROOT, "_analysis", "quiz7")
STATUS = os.path.join(OUT, "quiz7_status.tsv")

CSS_ADD = """
 tr.unkrow td{color:#9aa4ae;background:#f4f6f8}
 tr.unkrow .vf{color:#b45309}
 input.unk{background:#e8eef7;border-color:#7c93b4;color:#1e3a5f}
"""


def load_status():
    st = {}
    with open(STATUS, encoding="utf-8") as f:
        head = f.readline().rstrip("\n").split("\t")
        for ln in f:
            p = ln.rstrip("\n").split("\t")
            d = dict(zip(head, p))
            st[(int(d["chap"]), int(d["rec"]))] = (d["state"], d["native_id"], d["avdry_id"])
    return st


def chap_key(ch):
    return 1000 if ch == "op" else int(ch)


def main():
    status = load_status()
    os.makedirs(OUT, exist_ok=True)
    made = []
    for f in sorted(glob.glob(os.path.join(QUIZ6, "*.html"))):
        base = os.path.basename(f)
        if base == "index.html":
            continue
        s = open(f, encoding="utf-8").read()
        m = re.search(r"const DATA\s*=\s*", s)
        if not m:
            print("跳过（没有 DATA）:", base)
            continue
        dec = json.JSONDecoder()
        data, end = dec.raw_decode(s[m.end():])
        ch = chap_key(data["chapter"])

        cnt = {"native": 0, "novoice": 0, "unknown": 0}
        for p in data["pc"]:
            rec = p["no"]
            row = status.get((ch, rec))
            state, nid, _ad = row if row else ("unknown", "", "")
            cnt[state] = cnt.get(state, 0) + 1
            if state == "native":
                p["state"] = "native"
                p["nvid"] = nid
                p["native"] = True
                p["voiced"] = True
                p["mapped"] = False
            elif state == "novoice":
                p["state"] = "todo"
                p["nvid"] = ""
                p["native"] = False
                p["voiced"] = False
                p["mapped"] = p.get("kind") in ("line", "psych")
            else:
                p["state"] = "unknown"
                p["nvid"] = ""
                p["native"] = False
                p["voiced"] = False
                # 用户要求：未确认的**全部**给输入框（旁白也给）——浅蓝灰底区分，别当成「要填」
                p["mapped"] = True

        # native 行不再需要预填
        if isinstance(data.get("pre"), dict):
            data["pre"] = {k: v for k, v in data["pre"].items()
                           if not (k.isdigit() and 0 <= int(k) < len(data["pc"])
                                   and data["pc"][int(k)]["state"] == "native")}

        newjson = json.dumps(data, ensure_ascii=False)
        s0 = s[:m.end()]
        s1 = s[m.end() + end:]
        s = s0 + newjson + s1

        # JS 补丁
        s = s.replace('const KEY = "quiz6:" + DATA.chapter;', 'const KEY = "quiz7:" + DATA.chapter;')
        s = s.replace('a.download = "scene6_" + DATA.chapter + ".tsv";',
                      'a.download = "scene7_" + DATA.chapter + ".tsv";')
        s = s.replace("</style>", CSS_ADD + "\n</style>", 1)

        # unknown 的显示 + row class
        s = s.replace(
            "      cell = isNar ? '<span class=\"sc\">（叙述）</span>'\n"
            "                   : '<span class=\"vf\">原生语音</span>' + (p.nvid ? ' <span class=\"sc\">' + p.nvid + '</span>' : '');",
            "      cell = (p.state === \"unknown\") ? '<span class=\"sc\">未确认</span>'\n"
            "                   : (isNar ? '<span class=\"sc\">（叙述）</span>'\n"
            "                   : '<span class=\"vf\">原生语音</span>' + (p.nvid ? ' <span class=\"sc\">' + p.nvid + '</span>' : ''));")
        s = s.replace(
            'const rowCls = isNar ? "narr" : (p.state === "native" ? "nativo" : (p.state === "map" ? "maprow" : ""));',
            'const rowCls = isNar ? "narr" : (p.state === "native" ? "nativo" : (p.state === "unknown" ? "unkrow" : (p.state === "map" ? "maprow" : "")));')
        # 未确认行的输入框用浅蓝灰底（input.unk）
        s = s.replace(
            'let cls = (p.state === "map") ? "mapped" : ((v === undefined || v === "") ? "" : (st && st[1] >= 0.9 ? "ok" : "weak"));',
            'let cls = (p.state === "unknown") ? "unk" : ((p.state === "map") ? "mapped" : ((v === undefined || v === "") ? "" : (st && st[1] >= 0.9 ? "ok" : "weak")));')

        # 导出：全部行 + 多两列
        i = s.find("function exportTSV()")
        if i >= 0:
            j = s.find("a.click();", i)
            blk = s[i:j]
            blk2 = blk.replace('"chapter\\tscene\\tpair\\tpc_no\\tpc_text\\tps_num\\tps_rec\\tps_vid\\tps_text\\tscore\\tspeaker"',
                               '"chapter\\tscene\\tpair\\tpc_no\\tpc_text\\tps_num\\tps_rec\\tps_vid\\tps_text\\tscore\\tspeaker\\tstate\\tnative_id"')
            blk2 = blk2.replace('if (p.mapped || (SHOWALL && p.kind === "nar")) {', "if (true) {")
            blk2 = blk2.replace('st ? st[1] : "", p.spk || ""].join("\\t")',
                                'st ? st[1] : "", p.spk || "", p.state || "", p.nvid || ""].join("\\t")')
            s = s[:i] + blk2 + s[j:]

        out = os.path.join(OUT, base)
        open(out, "w", encoding="utf-8").write(s)
        made.append((data["chapter"], cnt))

    # index
    rows = "\n".join(
        '<tr><td>%d</td><td><a href="%s.html" target="_blank">%s</a></td>'
        '<td>%d</td><td>%d</td><td>%d</td></tr>'
        % (i + 1, ch, ("序章 op" if ch == "op" else ch),
           c.get("native", 0), c.get("novoice", 0), c.get("unknown", 0))
        for i, (ch, c) in enumerate(made))
    h = """<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>quiz7</title>
<style>body{font:14px/1.7 system-ui,"Microsoft YaHei",sans-serif;margin:24px;background:#f5f7fa}
table{border-collapse:collapse;background:#fff}th,td{border:1px solid #dde3ea;padding:6px 10px}
th{background:#f0f3f7}a{color:#2563eb}.note{background:#fff8e1;border:1px solid #f0d78c;padding:8px 12px;margin:12px 0}</style>
</head><body><h1>quiz7 — 实机观测后的三态问卷</h1>
<div class="note"><b>三态由实机日志定：</b>
<b>原生语音</b>（引擎真播了 <code>PC</code>，带 id，不用填）／<b>要填</b>（回放放到过、引擎没播 → 没有原生语音）／
<b>未确认</b>（这轮回放没覆盖到；输入框是浅蓝灰底，<b>也可以填</b>，但请留意还没被实机证实）。<br>
导出文件名 <code>scene7_&lt;章&gt;.tsv</code>，每行都导出，带 <code>state</code> / <code>native_id</code> 两列。</div>
<table><tr><th>#</th><th>章</th><th>原生(已观测)</th><th>要填</th><th>未确认</th></tr>
%s
</table></body></html>""" % rows
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(h)

    print("%-8s %8s %8s %8s" % ("章", "native", "要填", "未确认"))
    for ch, c in made:
        print("%-8s %8d %8d %8d" % (ch, c.get("native", 0), c.get("novoice", 0), c.get("unknown", 0)))
    print("写出 %d 个页面 + index.html → %s" % (len(made), OUT))


main()
