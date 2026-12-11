import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P = r"D:\Cyc Rose\Bara_re\对话记录.md"
b = open(P, "rb").read()
mark = "# 第 19 轮".encode("utf-8")
pos = []
i = 0
while True:
    i = b.find(mark, i)
    if i < 0:
        break
    pos.append(i)
    i += 1
print("找到第19轮段落:", len(pos), pos)
if len(pos) >= 2:
    # 找第一个段落前的 "---" 分隔行
    cut_start = b.rfind("---".encode(), 0, pos[0])
    cut_start = b.rfind("\n".encode(), 0, cut_start) + 1
    cut_end = pos[1]
    cut_end = b.rfind("\n".encode(), 0, cut_end) + 1
    print(f"删除区间 {cut_start}..{cut_end}，共 {cut_end-cut_start} 字节")
    print("被删首行:", b[cut_start:cut_start+80].decode("utf-8", "replace")[:80])
    out = b[:cut_start] + b[cut_end:]
    open(P, "wb").write(out)
    print("新大小:", len(out))
else:
    print("无需处理")
