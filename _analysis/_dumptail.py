import numpy as np, os, io, glob
AN=r"D:\Cyc Rose\Bara_re\_analysis"; MIX=os.path.join(os.environ["TEMP"],"JPVoice.mix")
files=sorted(glob.glob(os.path.join(MIX,"pz_*_n77696.raw")))
out=io.open(os.path.join(AN,"_dumptail.txt"),"w",encoding="utf-8")
out.write("77696 缓冲的 dump:\n")
for p in files:
    b=np.fromfile(p,dtype="<i2").astype(np.float64)
    tail=b[-2400:]
    out.write("  %s 尾50ms rms=%.0f  500ms处rms=%.0f\n" % (os.path.basename(p), float(np.sqrt((tail**2).mean())), float(np.sqrt((b[24000:26400]**2).mean()))))
out.close(); print("ok")
