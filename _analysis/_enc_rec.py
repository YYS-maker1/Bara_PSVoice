"""_enc_rec.py — 评估/修复被 GBK 读写搞坏的源文件。

思路：代码行是纯 ASCII，一定完好；坏掉的只有含中文的行。
1. 把两边的"非 ASCII 连续段"替换成 \\x01，做结构比对（只看代码结构）。
2. 结构一致的行直接用 git HEAD 的原文（那份中文是对的）。
3. 结构不一致的行（本次未提交的新增）从坏文件里取，单独列出来人工修。

用法：
    python _enc_rec.py <坏文件> <HEAD副本> <输出文件>
"""
import difflib
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"


def norm(line):
    """把非 ASCII 段折叠成单字节标记，方便比较代码结构。"""
    out = []
    i = 0
    while i < len(line):
        ch = line[i]
        if ord(ch) > 126:
            out.append("\x01")
            while i < len(line) and ord(line[i]) > 126:
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def main():
    bad_path, head_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    bad = open(bad_path, encoding="utf-8", newline="").read()
    if bad.startswith("\ufeff"):
        bad = bad[1:]
    head = subprocess.run(["git", "show", "HEAD:_jp/jpvoice.c"], cwd=ROOT,
                          capture_output=True).stdout.decode("utf-8", "replace")
    bl = bad.splitlines(keepends=True)
    hl = head.splitlines(keepends=True)
    bn = [norm(x) for x in bl]
    hn = [norm(x) for x in hl]
    sm = difflib.SequenceMatcher(None, hn, bn, autojunk=False)
    same = add = rem = 0
    added_blocks = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            same += i2 - i1
        else:
            if tag in ("insert", "replace"):
                add += j2 - j1
                added_blocks.append((j1, j2))
            if tag in ("delete", "replace"):
                rem += i2 - i1
    print("结构比对：相同 %d 行，新增/改动 %d 行，删除 %d 行（HEAD %d 行，坏文件 %d 行）"
          % (same, add, rem, len(hl), len(bl)))
    # 重建：equal 段用 HEAD 原文，其余用坏文件
    res = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            res.extend(hl[i1:i2])
        elif tag in ("insert", "replace"):
            res.extend(bl[j1:j2])
    open(out_path, "w", encoding="utf-8", newline="").write("".join(res))
    print("已写出 %s（%d 行）" % (out_path, len(res)))
    print("\n新增/改动的块（行号按坏文件 1-based）：")
    for j1, j2 in added_blocks:
        print("  %d..%d (%d 行)" % (j1 + 1, j2, j2 - j1))
        for k in range(j1, min(j2, j1 + 6)):
            print("     %s" % bl[k].rstrip()[:110])


main()
