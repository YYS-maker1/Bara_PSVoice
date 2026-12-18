import numpy as np, os, struct
AN=r"D:\Cyc Rose\Bara_re\_analysis"
a=np.fromfile(os.path.join(AN,"_pz6606.raw"), dtype="<i2").astype(np.float64)
print("pz006606 解码长度 = %d 样本 (%.3f s)" % (len(a), len(a)/48000))
data_bytes=187264; d=data_bytes//2
def rms(x):
    return float(np.sqrt((x*x).mean())) if len(x) else -1
print("data 声明 = %d 样本 (%.3f s)" % (d, d/48000))
print("缓冲内部最后 50ms rms = %.0f" % rms(a[d-2400:d]))
print("缓冲末尾之后 10ms (若溢出=本录音的下一段) rms = %.0f" % rms(a[d:d+480]))
print("再往后 400ms 处的 10ms rms = %.0f" % rms(a[d+19200:d+19200+480]))
print("data 之后整段(%.3f s) rms = %.0f" % ((len(a)-d)/48000, rms(a[d:])))
