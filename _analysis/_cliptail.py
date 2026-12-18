import os, array, math
AN = r"D:\Cyc Rose\Bara_re\_analysis"
def rd(p):
    a=array.array("h")
    with open(p,"rb") as f: a.frombytes(f.read())
    return a
# data 长度（WAV 头声明，引擎按它分配缓冲）
for name, data_bytes in (("6607", 1066368), ("6606", 187264), ("1239", 301440), ("12250", 15744)):
    p = os.path.join(AN, "_pz%s.raw" % name)
    if not os.path.exists(p):
        print(name, "skip"); continue
    a = rd(p)
    ns_data = data_bytes // 2
    tail = a[max(0, ns_data-2400):ns_data]
    rms = math.sqrt(sum(v*v for v in tail)/len(tail)) if tail else 0
    last = -1
    for i in range(len(tail)-1, -1, -1):
        if abs(tail[i]) > 200: last = (len(tail)-1-i)/48.0; break
    print("pz%s  data=%.3fs 实数长度=%.3fs  缓冲末尾50ms: rms=%.0f 最后有声样本距末尾=%.0fms"
          % (name, data_bytes/96000.0, len(a)/48000.0, rms, last))
