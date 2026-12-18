r"""_q7_text_raw.py —— 把实机里**画到屏幕上的每一句原文**全量存下来（不依赖识别）。

为什么不能只靠 REC2
-------------------
补丁的 `REC2 chap=N rec=M` 是拿画面文字去查 `JPVoice.recs`（那张表是 quiz6 问卷来的）。
**问卷缺句** → 表里没有 → 查不到 → 永远不产生 REC2 → 观测也永远抓不到那一句。
所以「章/条号 → 文本」的那份（observed_text.tsv）只能覆盖"问卷认识的行"。

这里改成**只认屏幕**：`CMPTXT` 每来一条就记下原文；**同一次 compose（同一时间戳 t）的
多个片段拼成一句**（引擎会把一句折成 2~3 行，每行一条 CMPTXT），这样才是整句。
顺带记下当时最后一条 REC2 的 (章,条号)（认得出就填，认不出留空）。

输出 `_analysis\quiz7\observed_text_raw.tsv`：
    seq  chap  rec  text        （seq = 出现顺序；同一句反复出现只记第一次）

用法: python _analysis\_q7_text_raw.py [日志路径]
"""
import os
import re
import sys

ROOT = r"D:\Cyc Rose\Bara_re"
QUIZ7 = os.path.join(ROOT, "_analysis", "quiz7")
OUT = os.path.join(QUIZ7, "observed_text_raw.tsv")
LOG = os.path.join(os.environ.get("TEMP", "."), "JPVoice.log")

REC_RE = re.compile(r"chap=(\d+) rec=(\d+)")


def main():
    log = sys.argv[1] if len(sys.argv) > 1 else LOG
    if not os.path.exists(log):
        raise SystemExit("没有日志 %s" % log)

    out_rows = []
    seen = set()
    chap = rec = 0
    cur_t = None
    cur_parts = []
    n_cmptxt = 0

    def flush():
        if not cur_parts:
            return
        txt = "".join(cur_parts).replace("\u3000", " ").strip()
        if txt and txt not in seen:
            seen.add(txt)
            out_rows.append((len(out_rows), chap, rec, txt))

    with open(log, "rb") as f:
        for raw in f:
            if b"\tCMPTXT\t" in raw:
                p = raw.rstrip(b"\r\n").split(b"\t", 3)
                if len(p) < 4:
                    continue
                n_cmptxt += 1
                t = int(p[0]) if p[0].isdigit() else None
                txt = p[3].decode("utf-8", "replace")
                if cur_t is not None and t != cur_t:
                    flush()
                    cur_parts = []
                cur_t = t
                cur_parts.append(txt.strip())
                continue
            if b"\tREC2\t" in raw or b"\tREC2B\t" in raw:
                m = REC_RE.search(raw.decode("utf-8", "replace"))
                if m:
                    flush()
                    cur_parts = []
                    cur_t = None
                    chap, rec = int(m.group(1)), int(m.group(2))
    flush()

    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("seq\tchap\trec\ttext\n")
        for r in out_rows:
            f.write("%d\t%d\t%d\t%s\n" % r)
    os.replace(tmp, OUT)
    print("CMPTXT 行 %d → 拼成整句后去重 %d 句" % (n_cmptxt, len(out_rows)))
    print("写出 %s" % OUT)


main()
