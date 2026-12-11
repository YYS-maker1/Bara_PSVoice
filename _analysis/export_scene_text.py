"""export_scene_text.py — 把 PC / PS2 / PSP 的剧本按"章（spt/vmc 文件）"整章导出成文本。

现阶段还没有"章内场景边界"（活动写真场景 → rec 区间要等你连完线才能定），
所以先按章导出、并且**保留脚本自带的换行**（PC 是 spt 里的 \\r\\n；PS2/PSP 是记录文本里的
`\\n`），后面再按场景切。

输出：
  _analysis/scene_text/pc/<章>.txt      PC 每章全文（显示行，换行保留）
  _analysis/scene_text/ps2/<章>.txt     PS2 每章：`记录号<TAB>语音ID<TAB>文本`（文本内换行用 ⏎ 表示，另存 .lines）
  _analysis/scene_text/psp/<章>.txt     同上（PSP）
  _analysis/scene_text/index.tsv        章 / 版本 / 行数 / 字符数
"""
import collections
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
A = os.path.join(ROOT, "_analysis")
SPT = os.path.join(ROOT, "spt")
OUT = os.path.join(A, "scene_text")


def extract_pc_texts(path):
    """解密 PC 的 spt（XOR 0xFF），抽出所有含换行的 cp932 文本块。"""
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
                if t and re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", t):
                    out.append(t)
            i = j
        i += 1
    return out


def load_pairs(path):
    """vmc_pairs.tsv / psp_pairs.tsv -> {chapter: [(rec, voice_id, text)]}"""
    out = collections.defaultdict(list)
    for line in open(path, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if p[0] == "file":
            continue
        # vmc_pairs.tsv 7 列(file rec pos no voice_id txtpos text)
        # psp_pairs.tsv 5 列(file rec no voice_id text)
        if len(p) >= 7:
            rec, vid, text = p[1], p[4], p[6]
        elif len(p) >= 5:
            rec, vid, text = p[1], p[3], p[4]
        else:
            continue
        out[p[0]].append((int(rec), vid, text.replace("\\n", "\n")))
    for k in out:
        out[k].sort()
    return out


def main():
    for d in ("pc", "ps2", "psp"):
        os.makedirs(os.path.join(OUT, d), exist_ok=True)
    index = [("chapter", "version", "lines", "chars")]

    # ---- PC ----
    for f in sorted(os.listdir(SPT)):
        if not f.endswith(".spt") or not f[:4].isdigit():
            continue
        ch = f[:4]
        texts = extract_pc_texts(os.path.join(SPT, f))
        lines = []
        for t in texts:
            for part in t.split("\r\n"):
                s = part.strip()
                if s:
                    lines.append(s)
        with open(os.path.join(OUT, "pc", "%s.txt" % ch), "w", encoding="utf-8", newline="\n") as o:
            o.write("\n".join(lines) + "\n")
        index.append((ch, "pc", len(lines), sum(len(x) for x in lines)))
        print("pc  %s: %d 行" % (ch, len(lines)), flush=True)

    # ---- PS2 / PSP ----
    for ver, path in (("ps2", os.path.join(A, "vmc_pairs.tsv")),
                      ("psp", os.path.join(A, "psp_pairs.tsv"))):
        tab = load_pairs(path)
        for ch, recs in sorted(tab.items()):
            rows = []
            for rec, vid, text in recs:
                t = text.replace("\n", "⏎")
                rows.append("%d\t%s\t%s" % (rec, vid, t))
            with open(os.path.join(OUT, ver, "%s.tsv" % ch), "w", encoding="utf-8", newline="\n") as o:
                o.write("rec\tvoice_id\ttext\n")
                o.write("\n".join(rows) + "\n")
            with open(os.path.join(OUT, ver, "%s.txt" % ch), "w", encoding="utf-8", newline="\n") as o:
                for rec, vid, text in recs:
                    if text.strip():
                        o.write(text + "\n")
            index.append((ch, ver, len(rows), sum(len(t) for _, _, t in recs)))
            print("%s %s: %d 条记录" % (ver, ch, len(rows)), flush=True)

    with open(os.path.join(OUT, "index.tsv"), "w", encoding="utf-8", newline="\n") as o:
        for r in index:
            o.write("\t".join(str(x) for x in r) + "\n")
    print("\n写出 _analysis/scene_text/{pc,ps2,psp}/ + index.tsv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
