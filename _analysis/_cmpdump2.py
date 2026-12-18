import os, array, math
AN=r"D:\Cyc Rose\Bara_re\_analysis"; MIX=os.path.join(os.environ["TEMP"],"JPVoice.mix")
def rd(p):
    a=array.array("h")
    with open(p,"rb") as f: a.frombytes(f.read())
    return a
for tag, clip, dump in (("6608","_pz6608.raw","pz_85703_n737920.raw"),
                        ("12232","_pz12232.raw","pz_88391_n114304.raw"),
                        ("6608","_pz6608.raw","pz_86032_t300_n737920.raw")):
    c=rd(os.path.join(AN,clip)); d=rd(os.path.join(MIX,dump))
    n=min(len(c),len(d))
    num=sum(c[i]*d[i] for i in range(n)); den=sum(c[i]*c[i] for i in range(n))
    k=num/den if den else 0
    err=math.sqrt(sum((d[i]-k*c[i])**2 for i in range(n))/n)
    sig=math.sqrt(sum(d[i]*d[i] for i in range(n))/n)
    cc=num/math.sqrt(den*sum(d[i]*d[i] for i in range(n))) if den else 0
    print("%-24s n=%d  增益=%.4f (=%.2f dB)  相关=%.5f  残差rms=%.1f  信号rms=%.1f"
          % (dump, n, k, 20*math.log10(abs(k)) if k else 0, cc, err, sig))
