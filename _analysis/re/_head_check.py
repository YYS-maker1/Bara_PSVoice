import wave, struct, math
for f in [r"D:\Cyc Rose\Bara_re\_analysis\ps2_voices\06606.ogg",
          r"D:\Cyc Rose\Bara_re\_analysis\ps2_voices\12229.ogg",
          r"D:\Cyc Rose\Bara_re\_analysis\ps2_voices\12231.ogg"]:
    w = wave.open(f, 'rb'); d = w.readframes(w.getnframes()); w.close()
    s = struct.unpack('<%dh' % (len(d)//2), d)
    n = len(s)
    def rms(a, b):
        t = s[a:b]
        return math.sqrt(sum(x*x for x in t)/len(t)) if t else -1
    print(f.split('\\')[-1], "n=", n)
    print("  head[0:480]=", round(rms(0,480),1), "  [480:960]=", round(rms(480,960),1),
          "  mid=", round(rms(n//2, n//2+480),1),
          "  tail[last50ms]=", round(rms(n-2400,n),1))
