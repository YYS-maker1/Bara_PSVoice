import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B=open(r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90","rb").read()
LO,LV,LS=0x1000,0x100000,0x188280
def w(va):
    o=LO+(va-LV)
    return struct.unpack("<I",B[o:o+4])[0]
sites=[0x10b094,0x10b0a4,0x10c59c,0x10c5ac,0x10e34c,0x110754,0x112328,0x112db4]
print("LoadScript 的 8 个调用点所在函数：")
for s in sites:
    start=None
    for k in range(1,900):
        v=w(s-k*4)
        if (v>>16)==0x27BD and (v & 0x8000):
            start=s-k*4; break
    print(f"  调用@{s:#010x}  函数头@{start:#010x}" if start else f"  调用@{s:#010x}  未找到函数头")
