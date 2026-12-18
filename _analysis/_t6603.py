import numpy as np, os, io
AN=r"D:\Cyc Rose\Bara_re\_analysis"
out=io.open(os.path.join(AN,"_t6603.txt"),"w",encoding="utf-8")
a=np.fromfile(os.path.join(AN,"_pz6603.raw"),dtype="<i2").astype(np.float64)
d=148096//2
out.write("pz006603 decoded=%.3fs (%d 样本)  data=%.3fs\n" % (len(a)/48000, len(a), d/48000))
out.write("data 处最后50ms rms=%.0f\n" % float(np.sqrt((a[d-2400:d]**2).mean())))
last=-1
for i in range(d-1, max(0,d-96000), -1):
    if abs(a[i])>200: last=(d-1-i)/48.0; break
out.write("最后有声样本距末尾=%.0fms\n" % last)
out.write("PZBUF 实测(连点时): rms50=2588 lastns=0\n")
out.close(); print("ok")
