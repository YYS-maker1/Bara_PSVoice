import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
for f in ("kumi3.vmc.bin", "kumi.vmc.bin", "date.vmc.bin"):
    B = open("vmc/" + f, "rb").read()
    print("=" * 70)
    print(f, len(B))
    for o in range(0, len(B), 16):
        print(f"{o:04x}  {B[o:o+16].hex(' ')}  " + "".join(chr(c) if 32 <= c < 127 else "." for c in B[o:o+16]))
    print(" u32:", [struct.unpack("<I", B[i:i+4])[0] for i in range(0, len(B)//4*4, 4)][:40])
