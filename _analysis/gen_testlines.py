"""gen_testlines.py：把某个 .vmc 的一段连续记录，按剧本自带的换行拆成屏幕行，
生成自测文本（模拟游戏 TextOut 逐行输出）。"""
import sys, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A = r"D:\Cyc Rose\Bara_re\_analysis"
tag = sys.argv[1] if len(sys.argv) > 1 else "0106"
lo = int(sys.argv[2]) if len(sys.argv) > 2 else 20
hi = int(sys.argv[3]) if len(sys.argv) > 3 else 50
OUT = sys.argv[4] if len(sys.argv) > 4 else r"D:\Cyc Rose\Bara_re\_analysis\testlines.txt"

NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fff]{1,6}$")
out = []
expect = []
for line in open(A + r"\vmc_pairs.tsv", encoding="utf-8"):
    p = line.rstrip("\n").split("\t")
    if len(p) < 7 or p[0] != tag:
        continue
    rec = int(p[1])
    if rec < lo or rec > hi:
        continue
    text = p[6].replace("\\n", "\n")
    parts = [x for x in text.split("\n") if x.strip() != ""]
    if parts and NAME.fullmatch(parts[0].strip()):
        parts = parts[1:]        # 说话人名由名字框显示，不进正文
    for x in parts:
        out.append(x.rstrip())
    expect.append((rec, p[4], p[6].replace("\\n", "|")[:40]))

open(OUT, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
print(f"{tag} rec {lo}..{hi} -> {len(out)} 屏幕行, {len(expect)} 条记录")
for e in expect:
    print(f"   rec={e[0]:<5} id={e[1]:<10} {e[2]}")
print("写出", OUT)
