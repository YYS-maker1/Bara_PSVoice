import numpy as np, os, io
AN=r"D:\Cyc Rose\Bara_re\_analysis"; MIX=os.path.join(os.environ["TEMP"],"JPVoice.mix")
b=np.fromfile(os.path.join(MIX,"pz_81031_n77696.raw"),dtype="<i2").astype(np.float64)
c=np.fromfile(os.path.join(AN,"_pz6606.raw"),dtype="<i2").astype(np.float64)
out=io.open(os.path.join(AN,"_gain2.txt"),"w",encoding="utf-8")
seg=b[24000:38848]; ref=c[24000:38848]
num=(seg*ref).sum(); den=(ref*ref).sum(); k=num/den if den else 0
res=seg-k*ref
out.write("stale区 vs 6606同偏移: 增益=%.4f (%.2f dB)  残差rms=%.0f (信号rms=%.0f)\n"
          % (k, 20*np.log10(abs(k)) if k else 0, float(np.sqrt((res**2).mean())), float(np.sqrt((seg**2).mean()))))
# 用比例逐样本看是否恒定
rat=[]
for a,x in zip(seg,ref):
    if abs(x)>500: rat.append(a/x)
rat=np.array(rat)
out.write("样本比(只在|ref|>500处): 中位=%.3f 5%%=%.3f 95%%=%.3f\n" % (np.median(rat), np.percentile(rat,5), np.percentile(rat,95)))
out.close(); print("ok")
