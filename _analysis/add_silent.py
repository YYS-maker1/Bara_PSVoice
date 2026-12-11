"""把问卷里"留空"的行写成 map 里的**显式静音**条目（play=2）。

背景：匹配器是纯文本驱动的。问卷留空的行在 map 里根本没有条目，于是它可能被
"同名的别处台词"配上（0104 的 908「ええ……」被配到 rec 187 就是这么来的）。
收紧窗口只能减少误配，保证不了"留空即静音"。

做法：留空行也写一条记录，第三列 = 2（静音）。DLL 命中 play=2 时消费掉这一行、
不播放、也不再向别的条目兜底。

**位置锚**：留空行本身没有 PS rec，锚在"前一条已配的行"的 ps_rec + 1。
这样前向窗口（cursor+8）能命中它，而几百条之前的同名台词不会再被选中。

用法：
    python _analysis/add_silent.py            # 重写 map 里的 play=2 段
    python _analysis/add_silent.py --check    # 只统计，不改文件
"""
import argparse
import glob
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP = os.path.join(ROOT, "JPVoice.map")
ANS = os.path.join(ROOT, "_answer")


def norm(s):
    """和管线一致：去掉换行标记、半角/全角空格。"""
    s = s.replace("\u23ce", "").replace("\r", "").replace("\n", "")
    s = s.replace(" ", "").replace("\u3000", "")
    return s.strip()


def load():
    """-> {chapter(int): [(text, ps_num, ps_rec, speaker), ...] 按文件顺序}"""
    by_ch = {}
    for path in sorted(glob.glob(os.path.join(ANS, "scene_*.tsv"))):
        with io.open(path, encoding="utf-8-sig") as f:
            head = f.readline().rstrip("\n").split("\t")
            ix = {h: i for i, h in enumerate(head)}
            if "pc_text" not in ix or "ps_num" not in ix:
                continue
            for line in f:
                c = line.rstrip("\n").split("\t")
                if len(c) <= max(ix["pc_text"], ix["ps_num"]):
                    continue
                try:
                    chn = int(c[ix["chapter"]].strip())
                except (KeyError, ValueError):
                    continue
                get = lambda k: (c[ix[k]].strip() if k in ix and len(c) > ix[k] else "")
                by_ch.setdefault(chn, []).append(
                    (norm(c[ix["pc_text"]]), get("ps_num"), get("ps_rec"), get("speaker")))
    return by_ch


def map_recs():
    """从现有 map 反查 (chapter, key) -> rec。锚必须落在**匹配器自己的**编号空间里，
    不能用问卷 TSV 的 ps_rec（两套编号并不相同）。"""
    recs = {}
    with io.open(MAP, encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) < 5 or p[2] == "2":
                continue
            try:
                recs[(int(p[3]), p[0])] = int(p[4])
            except ValueError:
                pass
    return recs


def build_silent(by_ch, recs):
    """-> [(key, chapter, rec)]，每章按顺序锚定在 map 已有的 rec 上"""
    out = []
    seen = set()
    for chn, arr in sorted(by_ch.items()):
        anchor = None
        for text, num, rec, spk in arr:
            keys = {text}
            if spk:
                keys.add(spk + text)
            if num:
                # 用问卷自带的 ps_rec 当位置锚：它和 map 的 rec 同源（同一列 ps.rec），
                # 而且就是"这一行前一行的位置"。保持单调，避免被同名条目拖回去。
                if rec.isdigit():
                    r = int(rec)
                    if anchor is None or r > anchor:
                        anchor = r
                continue
            if not text or anchor is None:
                continue
            for k in keys:
                t = (k, chn, anchor + 1)
                if t in seen:
                    continue
                seen.add(t)
                out.append("%s\t\t2\t%d\t%d" % (k, chn, anchor + 1))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    by_ch = load()
    silent = build_silent(by_ch, map_recs())
    total = sum(len(v) for v in by_ch.values())
    print("问卷行 %d，遍及 %d 章；留空行产生静音条目 %d 条"
          % (total, len(by_ch), len(silent)))
    if a.check:
        for s in silent[:5]:
            print("  样例:", s)
        return 0

    keep = []
    dropped = 0
    with io.open(MAP, encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 3 and p[2] == "2":
                dropped += 1
                continue
            if line.strip():
                keep.append(line.rstrip("\n"))
    keep.extend(silent)
    with io.open(MAP, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(keep) + "\n")
    print("map: 去掉旧静音 %d 行 → 写入 %d 行，共 %d 行"
          % (dropped, len(silent), len(keep)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
