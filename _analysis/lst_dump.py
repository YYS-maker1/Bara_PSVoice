import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
for f in ("0106.lst", "0102.lst", "0304.lst", "evcheck.lst", "special.lst", "sys.lst", "op.lst"):
    B = open(f"lst/{f}.bin", "rb").read()
    n = struct.unpack("<I", B[:4])[0]
    print("=" * 70)
    print(f, len(B), "count=", n)
    if n * 12 + 4 == len(B):
        for k in range(n):
            rec = B[4+k*12: 4+k*12+12]
            nm = rec[:8]; off = struct.unpack("<I", rec[8:12])[0]
            print(f"   [{k:2d}] name={nm.rstrip(chr(0).encode())!r:<14} off={off} {off:#x}")
    else:
        print("   head hex:", B[:36].hex(" "))
        print("   (闀垮害涓嶇 12*n+4)")

