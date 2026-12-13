import wave, struct, math
w = wave.open(r"D:\Cyc Rose\Bara_re\_analysis\ps2_voices\12229.ogg", 'rb')
d = w.readframes(w.getnframes()); w.close()
s = struct.unpack('<%dh' % (len(d)//2), d)
n = len(s)
# 每 100ms 的 rms
print("12229 n=", n, "dur=", round(n/48000,3))
for i in range(0, n, 4800):
    t = s[i:i+4800]
    if not t: break
    r = math.sqrt(sum(x*x for x in t)/len(t))
    print("  [%6.3f..%6.3f] rms=%7.1f" % (i/48000, (i+4800)/48000, r))
