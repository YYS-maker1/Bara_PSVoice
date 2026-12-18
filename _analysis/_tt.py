import numpy as np, os, io
AN=r"D:\Cyc Rose\Bara_re\_analysis"
out=io.open(os.path.join(AN,"_tt.txt"),"w",encoding="utf-8")
for name,data in (("_pz12231.raw",77696),("_pz6606.raw",187264),("_pz6607.raw",1066368)):
    p=os.path.join(AN,name)
    if not os.path.exists(p): out.write("%s missing\n"%name); continue
    a=np.fromfile(p,dtype="<i2").astype(np.float64); d=data//2
    r=float(np.sqrt((a[d-2400:d]**2).mean()))
    last=-1
    for i in range(min(len(a),d)-1, max(0,d-96000), -1):
        if abs(a[i])>200: last=(d-1-i)/48.0; break
    out.write("%-14s data=%.3fs 最后50ms rms=%.0f 距末尾有声=%.0fms\n" % (name, d/48000, r, last))
out.close(); print("ok")
