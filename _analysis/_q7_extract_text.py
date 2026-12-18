r"""_q7_extract_text.py —— 从 JPVoice.log 里把「章/条号 → 台词文本」全量抽出来。

为什么要这一步
--------------
`observed_native.tsv` 只有 **有原生语音** 的行（PC 配对成功才有 text 列）——
2702 行、text 全覆盖。但「剧本文本」不止这些：482 个场景里还有一大半是无语音场景，
它们的文本只在日志的 `CMPTXT` 里，而**日志每次启动游戏都会被重写**。

所以这里把日志里出现过的每个 (章,条号) 的文本都抓下来存成一份，作为剧本文本底稿：

    输出 _analysis\quiz7\observed_text.tsv
        chap  rec  rec2_vid  text

用法: python _analysis\_q7_extract_text.py [日志路径]
"""
import os
import re
import sys

ROOT = r"D:\Cyc Rose\Bara_re"
QUIZ7 = os.path.join(ROOT, "_analysis", "quiz7")
OUT = os.path.join(QUIZ7, "observed_text.tsv")
LOG = os.path.join(os.environ.get("TEMP", "."), "JPVoice.log")

REC_RE = re.compile(r"chap=(\d+) rec=(\d+) vid=(\S+)")


def main():
    log = sys.argv[1] if len(sys.argv) > 1 else LOG
    if not os.path.exists(log):
        raise SystemExit("没有日志 %s" % log)

    rows = {}          # (chap,rec) -> (vid, text)
    last_text = ""
    n_rec2 = n_txt = 0
    with open(log, "rb") as f:
        for raw in f:
            if b"\tCMPTXT\t" in raw:
                parts = raw.split(b"\t", 3)
                if len(parts) >= 4:
                    last_text = parts[3].decode("utf-8", "replace").rstrip("\r\n")
                    n_txt += 1
                continue
            if b"\tREC2\t" not in raw and b"\tREC2B\t" not in raw:
                continue
            ln = raw.decode("utf-8", "replace")
            m = REC_RE.search(ln)
            if not m:
                continue
            n_rec2 += 1
            chap, rec, vid = int(m.group(1)), int(m.group(2)), m.group(3)
            k = (chap, rec)
            if k not in rows or not rows[k][1]:
                rows[k] = (vid, last_text)

    print("CMPTXT 行 %d，REC2 行 %d，唯一 (章,条号) = %d" % (n_txt, n_rec2, len(rows)))
    full = sum(1 for v in rows.values() if v[1])
    print("有文本的 %d（%.1f%%）；有 vid 的 %d" % (full, 100.0 * full / max(1, len(rows)),
                                              sum(1 for v in rows.values() if v[0] != "-")))

    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("chap\trec\trec2_vid\ttext\n")
        for (chap, rec) in sorted(rows):
            vid, txt = rows[(chap, rec)]
            f.write("%d\t%d\t%s\t%s\n" % (chap, rec, vid, txt.replace("\t", " ")))
    os.replace(tmp, OUT)
    print("写出 %s（%d 行）" % (OUT, len(rows)))


main()
