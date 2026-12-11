import os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SPT=r"D:\Cyc Rose\Bara_re\spt"
def texts(path):
    b=bytes(v^0xFF for v in open(path,"rb").read())
    out=[];i=0;n=len(b)
    while i<n:
        if b[i] in (0x0D,0x0A) or b[i]>=0x80 or 0x20<=b[i]<0x7F:
            j=i
            while j<n and (b[j] in (0x0D,0x0A) or b[j]>=0x80 or 0x20<=b[j]<0x7F): j+=1
            seg=b[i:j]
            if len(seg)>=12 and b"\r\n" in seg:
                try: t=seg.decode("cp932")
                except Exception: t=None
                if t and re.search(r"[\u3040-\u30ff\u4e00-\u9fff]",t): out.append(t)
            i=j
        i+=1
    return out
for f in ("date.spt","kumi.spt","kumi3.spt","evcheck.spt","ed.spt","op.spt","ROSE_backscript.spt"):
    p=os.path.join(SPT,f)
    if not os.path.exists(p): print(f,"缺失"); continue
    ts=texts(p)
    lines=[]
    for t in ts:
        lines += [x.strip() for x in t.split("\r\n") if x.strip()]
    print("== %-20s %6d 字节, %5d 文本块, %5d 行 ==" % (f, os.path.getsize(p), len(ts), len(lines)))
    for l in lines[:4]: print("     ", l[:60])
