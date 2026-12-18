import re, os, io
log=os.path.join(os.environ["TEMP"],"JPVoice.log")
raw=open(log,"rb").read()
best=None
for enc in ("utf-8","cp932"):
    try:
        t=raw.decode(enc); best=(enc,t); break
    except Exception:
        continue
if best is None:
    t=raw.decode("utf-8","replace"); enc="utf-8(replace)"
else:
    enc,t=best
out=io.open(os.path.join(r"D:\Cyc Rose\Bara_re\_analysis","_rows_out.txt"),"w",encoding="utf-8")
out.write("log decoded as %s\n" % enc)
a4=None; pend=None; rows=[]
for ln in t.splitlines():
    m=re.search(r"\tCOMPOSE\t.*a4=(-?\d+)", ln)
    if m: a4=int(m.group(1)); pend=None; continue
    m=re.search(r"\tCMPTXT\t-?\d*\t(.*)$", ln)
    if m and a4 is not None: pend=m.group(1); continue
    m=re.search(r"\tREC2B\t(\d+)\t", ln)
    if m and a4 is not None:
        rows.append((a4,int(m.group(1)),pend)); a4=None
for a4,rec,tx in rows[-11:]:
    out.write("a4=%4d client_y=%4d rec=%3d  %s\n" % (a4,a4+11,rec,tx or ""))
out.close()
print("written")
