"""script_show.py — 把指定场景的"剧本本身"排成 HTML 供核对（左 PS / 右 PC）。

场景用「标题:rec_lo-rec_hi」指定（PS 记录号闭区间）。
PC 侧不切窗口：拿该 PS 块的首句、末句去 PC 里定位，取两者之间；定位不到就取最近的锚点。

用法: python _analysis/script_show.py 0103 "嫌悪感壱:2771-2799" "猫:2735-2762" "嫌悪感弐:2615-2670"
"""
import html as H
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quiz_build as qb

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
OUT = os.path.join(qb.A, "script")


def locate(matcher, units, text, lo=None, hi=None):
    """给一句 PS 文本，返回最像的 PC 单元号（可限定搜索区间）。"""
    k = qb.norm(qb.body_of(text))
    if len(k) < 4:
        return None
    best = None
    for n, r in matcher.find(k, topk=10):
        if lo is not None and not (lo <= n <= hi):
            continue
        if best is None or r > best[1]:
            best = (n, r)
    return best


def main():
    ch = sys.argv[1]
    specs = sys.argv[2:]
    tab = qb.ps_records()
    names = qb.ps_speakers(tab)
    units = qb.pc_units(ch, names)
    m = qb.Matcher(units)
    recs = {r[0]: r for r in tab.get(ch, [])}

    blocks = []
    for spec in specs:
        title, rng = spec.split(":", 1)
        lo, hi = [int(x) for x in rng.split("-")]
        prs = [recs[r] for r in sorted(recs) if lo <= r <= hi and recs[r][2].strip()
               and not qb.ps_info(recs[r][2])[1].startswith("bg")]
        usable = [x for x in prs if len(qb.norm(qb.body_of(x[2]))) >= 6]
        first = usable[0] if usable else None
        last = usable[-1] if usable else None
        a = locate(m, units, first[2]) if first else None
        b = locate(m, units, last[2]) if last else None
        if a and b:
            lo_pc, hi_pc = min(a[0], b[0]), max(a[0], b[0])
        elif a:
            lo_pc, hi_pc = a[0], min(len(units) - 1, a[0] + 40)
        else:
            lo_pc, hi_pc = 0, 20
        pcs = [u for u in units if lo_pc <= u["no"] <= hi_pc]
        blocks.append((title, prs, pcs, (a, b), (lo_pc, hi_pc)))

    rows = []
    for title, prs, pcs, anchors, rng in blocks:
        rows.append('<h2>%s <small>PS rec %d–%d（%d 条） ／ PC %d–%d（%d 条）'
                    '　首句锚 %.2f / 末句锚 %.2f</small></h2>'
                    % (H.escape(title), min(r[0] for r in prs), max(r[0] for r in prs), len(prs),
                       rng[0] + 1, rng[1] + 1, len(pcs),
                       anchors[0][1] if anchors[0] else 0, anchors[1][1] if anchors[1] else 0))
        left = "".join(
            '<p class="nar"><i>%d</i> %s%s</p>' % (rec, ('<b>%s</b> ' % H.escape(sp)) if sp else "",
                                                   H.escape(qb.ps_info(text)[1]))
            for rec, vid, text, sp in [(r[0], r[1], r[2], qb.ps_info(r[2])[0]) for r in prs])
        right = "".join(
            '<p class="%s"><i>%d</i> %s%s</p>' % ("nar" if u["kind"] == "nar" else "vo", u["no"] + 1,
                                                  ('<b>%s</b> ' % H.escape(u["speaker"])) if u["speaker"] else "",
                                                  H.escape(u["text"]).replace("\n", "<br>"))
            for u in pcs)
        rows.append('<div class="cols"><div class="col">%s</div><div class="col">%s</div></div>'
                    % (left or "（空）", right or "（空）"))

    h = """<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>%s 剧本</title>
<style>body{font:14px/1.8 system-ui,"Microsoft YaHei",sans-serif;margin:0;background:#f7f8fa;color:#1d2129}
h1{font-size:16px;margin:16px}
h2{font-size:14px;margin:24px 16px 6px;padding-top:10px;border-top:2px solid #c9d2dd}
h2 small{font-weight:400;color:#66707c}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:0;background:#fff;border:1px solid #dfe4ea;margin:0 16px 18px}
.col{padding:10px 14px;border-right:1px solid #eef1f4}
p{margin:0 0 7px}
p.nar{color:#8b95a1}
i{color:#b6bec8;font-style:normal;font-size:11px;margin-right:3px}
b{color:#0f766e}</style></head><body>
<h1>%s — 剧本核对（左 PS 原样 / 右 PC 原样）</h1>
%s
</body></html>""" % (ch, ch, "\n".join(rows))
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, "%s.html" % ch)
    open(p, "w", encoding="utf-8", newline="\n").write(h)
    print("写出 %s" % p)
    for title, prs, pcs, anchors, rng in blocks:
        print("   %-10s PS %3d 条  PC %3d 条  (首 %.2f 末 %.2f)"
              % (title, len(prs), len(pcs),
                 anchors[0][1] if anchors[0] else 0, anchors[1][1] if anchors[1] else 0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
