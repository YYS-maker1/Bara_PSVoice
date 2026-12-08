import sys, re
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p=r"D:\Cyc Rose\Bara_re\nya\scenevoice.xtx"
txt=open(p,"rb").read().decode("cp932","replace")
lines=[l.rstrip("\r") for l in txt.split("\n")]
# 找 [要＆光伸] 分组
cur=None; out=[]
for ln in lines:
    if ln.startswith("[") and ln.endswith("]"):
        cur=ln[1:-1]; continue
    if cur and "光伸" in cur:
        out.append((cur,ln))
print("=== PC scenevoice.xtx 中「要＆光伸」分组 ===")
for g,l in out[:14]:
    print("  ", l.strip())
print("  ... 共", len(out), "条")
print()
print("=== 该分组第一条的完整上下文 ===")
for g,l in out[:3]:
    print(repr(l))
