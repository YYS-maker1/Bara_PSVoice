import os, array, math
d = os.path.join(os.environ["TEMP"], "JPVoice.mix")
files = [
 ("238156", "238156_s2_o176400_n176400.raw", 237156),
 ("239156", "239156_s2_o0_n176400.raw",      238156),
 ("240156", "240156_s2_o176400_n176400.raw", 239156),
 ("241156", "241156_s2_o0_n176400.raw",      240156),
 ("242156", "242156_s2_o176400_n176400.raw", 241156),
 ("243156", "243156_s2_o0_n176400.raw",      242156),
 ("244156", "244156_s2_o176400_n176400.raw", 243156),
]
print("click365=237453  click364=238812  clip365=11108ms  clip364=1951ms  clip364_end≈240763")
for tag, fn, t0 in files:
    p = os.path.join(d, fn)
    a = array.array("h")
    with open(p, "rb") as f:
        a.frombytes(f.read())
    left = a[0::2]
    n = len(left)
    print("=== %s  covers %d..%d ms  (%d samples)" % (tag, t0, t0+1000, n))
    out = []
    for i in range(0, n, 4410):           # 100ms
        seg = left[i:i+4410]
        rms = math.sqrt(sum(v*v for v in seg)/len(seg)) if seg else 0
        out.append(int(rms))
    print("  rms/100ms:", " ".join("%d" % v for v in out))
