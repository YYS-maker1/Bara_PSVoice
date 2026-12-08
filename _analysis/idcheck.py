import sys, struct, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT=r"D:\Cyc Rose\Bara_re\cdvaw"
def vtb(ch):
    b=open(f"{ROOT}\\{ch}.vtb","rb").read()
    return {b[i:i+8].decode("latin1"): struct.unpack("<I",b[i+8:i+12])[0] for i in range(0,len(b)-11,12)}
mt, ka = vtb("mt"), vtb("ka")
for vid, d in (("mt070020",mt),("ka070023",ka),("ka070024",ka),("mt030013",mt),("mn070040",vtb("mn") if __import__("os").path.exists(f"{ROOT}\\mn.vtb") else {})):
    print(f"  {vid}: {'PC包内有' if vid in d else 'PC包内无'}")
print()
print("PC 包里 mt 开头的 ID 数量:", sum(1 for k in mt if k.startswith('mt')))
print("PC 现有包:", sorted({k[:2] for k in mt}))
