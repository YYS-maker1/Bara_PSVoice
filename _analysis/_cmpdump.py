import os, array
AN=r"D:\Cyc Rose\Bara_re\_analysis"; MIX=os.path.join(os.environ["TEMP"],"JPVoice.mix")
def rd(p):
    a=array.array("h")
    with open(p,"rb") as f: a.frombytes(f.read())
    return a
for tag, clip, dump in (("6608","_pz6608.raw","pz_85703_n737920.raw"),
                        ("12232","_pz12232.raw","pz_88391_n114304.raw")):
    c=rd(os.path.join(AN,clip)); d=rd(os.path.join(MIX,dump))
    n=min(len(c),len(d))
    diff=[i for i in range(n) if c[i]!=d[i]]
    print("pz%s  解码=%d 样本  缓冲=%d 样本  前%d 个里不同=%d" % (tag, len(c), len(d), n, len(diff)))
    if diff:
        print("   第一处不同 @%d (%.1f ms)，之后还有 %d 处；最后一处 @%d (%.1f ms)"
              % (diff[0], diff[0]/48.0, len(diff)-1, diff[-1], diff[-1]/48.0))
    else:
        print("   —— 逐字节完全一致")
