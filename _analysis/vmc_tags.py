import sys, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B=open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin","rb").read()
words=struct.unpack("<I",B[:4])[0]
W=struct.unpack("<%dI"%words, B[4:4+words*4])
tags=collections.Counter(); lows=collections.defaultdict(list)
for v in W:
    hi, lo = v>>16, v&0xFFFF
    if hi in (0x1111,0x2222,0x5556,0x4444,0x3333,0x6666):
        tags[hi]+=1; lows[hi].append(lo)
print("带 tag 的值分布:", {hex(k):v for k,v in tags.items()})
for t,lst in lows.items():
    uniq=len(set(lst))
    print(f"  tag {t:#06x}: n={len(lst)} 唯一低16位={uniq} min={min(lst)} max={max(lst)} 例={lst[:12]}")
