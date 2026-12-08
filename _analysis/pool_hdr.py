import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
a, b = 0x0A7A40, 0x0A7CB0
print("=== 原始字节 ===")
for o in range(a, b, 16):
    seg = B[o:o+16]
    txt = seg.decode("cp932", "replace").replace("\r\n", "⏎").replace("\x00", "·")
    print(f"{o:#08x}  {seg.hex(' '):<48} |{txt}")
print()
print("=== u32 视角 ===")
for o in range(a, b, 16):
    u = struct.unpack("<4I", B[o:o+16])
    print(f"{o:#08x}  " + " ".join(f"{v:>10d}({v:#x})" for v in u))
