import sys, os, io, numpy as np
sys.path.insert(0, r"D:\Cyc Rose\Bara_re\_analysis")
import mkpzvpk as M
out=io.open(r"D:\Cyc Rose\Bara_re\_analysis\_gain.txt","w",encoding="utf-8")
AN=r"D:\Cyc Rose\Bara_re\_analysis"
for e,raw in ((6603,"_pz6603.raw"),(6606,"_pz6606.raw"),(6607,"_pz6607.raw")):
    src=os.path.join(M.VOICES,"%05d.ogg"%e)
    x,rin=M.read_wav(src)
    y=M.resample_fft(x,rin,48000) if rin!=48000 else x
    packed=np.fromfile(os.path.join(AN,raw),dtype="<i2").astype(np.float64)
    n=min(len(y),len(packed))
    a=y[:n].astype(np.float64); b=packed[:n]
    r=float(np.sqrt((b**2).mean())/max(1e-9,np.sqrt((a**2).mean())))
    out.write("entry %d: 源 rms=%.0f  包内 rms=%.0f  比值=%.3f (%.2f dB)\n"
              % (e, float(np.sqrt((a**2).mean())), float(np.sqrt((b**2).mean())), r, 20*np.log10(r) if r>0 else 0))
out.close(); print("ok")
