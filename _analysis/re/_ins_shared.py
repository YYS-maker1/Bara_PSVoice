"""_ins_shared.py — 用"编号缺口 + 共享字面量"找出该补的 PC 行。

判据（不做序列对齐，只看编号）：
  相邻两条**已填**的 PC 行，编号 nA、nB 且 nB >= nA+2；
  中间缺的每个号 m = nA+1 … nB-1：
    · PS 侧有唯一一行 n == m；
    · 它的正文在 PC 的整章单元里**恰好出现一次**（说明是共享字面量，第二处只是引用）；
    · 那一处不在 i 与 i+1 之间（当然）。
  → 在 i+1 处补一行（文本取 PS 的）。

用法：
    py _analysis\\re\\_ins_shared.py [章]
"""
import collections
import os
import sys

sys.path.insert(0, r"D:\Cyc Rose\Bara_re\_analysis")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import quiz_build as qb          # noqa: E402
import quiz6_build as q6         # noqa: E402

qb.spt_records = q6.spt_records_v3
tab = qb.ps_records()
names = qb.ps_speakers(tab)


def find_inserts(ch):
    units = q6.chapter_units(ch, names)
    keys = [u["key"] for u in units]
    have = collections.Counter(k for k in keys if k)
    pre, _, _, _ = q6.old_prefill(ch, units, names)

    ps_text = {}
    for rec, vid, text in sorted(tab.get(ch, [])):
        if vid:
            sp, body, kind = qb.ps_info(text)
            k = qb.norm(body)
            if k and k not in ps_text:
                ps_text[k] = (rec, sp, body)
    num2key = {}
    for rec, vid, text in sorted(tab.get(ch, []), key=lambda r: r[0]):
        pass
    # 编号 -> 正文
    import io
    h = None
    idx = {}
    return units, keys, have, pre, ps_text


def main():
    ch = sys.argv[1] if len(sys.argv) > 1 else "0102"
    units, keys, have, pre, ps_text = find_inserts(ch)
    # 编号 -> PS 正文：借用页面的 n 编号（从 quiz5/6 的 DATA 里拿不到，这里用 rec 顺序 + vid 重新编号）
    ps = [(rec, vid, text) for rec, vid, text in sorted(tab.get(ch, [])) if vid]
    num_text = {}
    n = 0
    for rec, vid, text in sorted(tab.get(ch, [])):
        if vid:
            n += 1
            num_text[n] = qb.norm(qb.ps_info(text)[1])
    print("%s：PS 带语音的行 %d 条（编号 1..%d）" % (ch, len(ps), n))

    ins = []
    idxs = sorted(int(k) for k in pre)
    for a, b in zip(idxs, idxs[1:]):
        if b != a + 1:
            continue
        nA, nB = pre[str(a)][0], pre[str(b)][0]
        if nB - nA < 2 or nB - nA > 4:   # 大跳多半是换段，不当缺口
            continue
        for m in range(nA + 1, nB):
            k = num_text.get(m)
            if not k or have.get(k) != 1:
                continue
            ins.append((a, m, k[:26]))
    print("该补的行 %d 条" % len(ins))
    for a, m, k in ins[:20]:
        print("   在第 %d 条之后（编号 %d）%s" % (a + 1, m, k))


main()
