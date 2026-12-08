import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
start = 680848
print("=== 常量池起始处 0x%X .. +7200 ===" % start)
for o in range(start, start + 7200, 32):
    seg = B[o:o+32]
    u = struct.unpack("<8I", seg)
    txt = seg.decode("cp932", "replace").replace("\r\n", "⏎").replace("\x00", "·")
    print(f"{o:#08x} " + " ".join(f"{v:>7d}" for v in u) + "  | " + txt)
