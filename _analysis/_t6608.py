import numpy as np, os, io
AN=r"D:\Cyc Rose\Bara_re\_analysis"
a=np.fromfile(os.path.join(AN,"_pz6608.raw"),dtype="<i2").astype(np.float64)
data=737920//2
def rms(x): return float(np.sqrt((x*x).mean())) if len(x) else -1
last=-1
for i in range(min(len(a),data)-1, max(0,data-96000), -1):
    if abs(a[i])>200: last=(data-1-i)/48.0; break
out=io.open(os.path.join(AN,"_t6608.txt"),"w",encoding="utf-8")
out.write("pz006608 decoded=%.3fs data=%.3fs\n" % (len(a)/48000, data/48000))
out.write("clip 最后50ms rms=%.0f, 最后有声样本距末尾=%.0fms\n" % (rms(a[data-2400:data]), last))
out.write("PZBUF 实测: rms50=2404 lastns=0  <-- 对比\n")
out.close()
print("ok")
