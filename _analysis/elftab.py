import sys, struct
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
P=r"E:\bara psp ps2\PS2\baranoki\SLPM_663.90"
b=open(P,"rb").read()
print("ELF size:", len(b), "magic:", b[:4])
N=15204
best=[]
# 扫 uint16 与 uint32 的"递增且都 < N"的最长连续段
for width in (2,4):
    fmt = "<H" if width==2 else "<I"
    i=0; L=len(b)-width
    run_start=None; prev=None; count=0
    while i < L - width:
        v=struct.unpack_from(fmt, b, i)[0]
        if 0 <= v < N:
            if run_start is None: run_start=i; prev=v; count=1
            elif v >= prev: prev=v; count+=1
            else:
                if count>50: best.append((count,width,run_start))
                run_start=i; prev=v; count=1
        else:
            if count>50: best.append((count,width,run_start))
            run_start=None; count=0
        i+=width
best.sort(reverse=True)
print("最长递增段(前5):")
for cnt,w,st in best[:5]:
    print(f"  width={w} 长度={cnt} 偏移={hex(st)}")
    vals=[struct.unpack_from("<H" if w==2 else "<I", b, st+k*w)[0] for k in range(min(cnt,12))]
    print("    前12个值:", vals)
