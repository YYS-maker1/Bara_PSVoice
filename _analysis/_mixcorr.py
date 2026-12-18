import os, array, math
T = os.environ["TEMP"]
MIX = os.path.join(T, "JPVoice.mix")
AN = r"D:\Cyc Rose\Bara_re\_analysis"

files = [
 ("238156_s2_o176400_n176400.raw", 237156),
 ("239156_s2_o0_n176400.raw",      238156),
 ("240156_s2_o176400_n176400.raw", 239156),
 ("241156_s2_o0_n176400.raw",      240156),
 ("242156_s2_o176400_n176400.raw", 241156),
 ("243156_s2_o0_n176400.raw",      242156),
 ("244156_s2_o176400_n176400.raw", 243156),
]
mix = []
for fn, t0 in files:
    a = array.array("h")
    with open(os.path.join(MIX, fn), "rb") as f:
        a.frombytes(f.read())
    mix.extend(a[0::2])
BASE = 237156
SR = 44100
HOP = 441                      # 10ms
def env(x, sr):
    n = len(x)//HOP
    out = []
    for i in range(n):
        seg = x[i*HOP:(i+1)*HOP]
        out.append(math.sqrt(sum(v*v for v in seg)/HOP))
    return out
def mono48(p):
    a = array.array("h")
    with open(p, "rb") as f:
        a.frombytes(f.read())
    return a
def dec_env(a, step=480):     # 48000*10ms
    n = len(a)//step
    out = []
    for i in range(n):
        seg = a[i*step:(i+1)*step]
        out.append(math.sqrt(sum(v*v for v in seg)/step))
    return out
def best_lag(mixenv, ref, lo, hi, maxlag=12):
    best = (-2, 0)
    for lag in range(-maxlag, maxlag+1):
        s = lo+lag
        if s < 0 or s+len(ref) > len(mixenv): continue
        a = mixenv[s:s+len(ref)]
        # 归一化互相关（去均值）
        ma = sum(a)/len(a); mb = sum(ref)/len(ref)
        num = sum((x-ma)*(y-mb) for x,y in zip(a,ref))
        da = math.sqrt(sum((x-ma)**2 for x in a)); db = math.sqrt(sum((y-mb)**2 for y in ref))
        c = num/(da*db) if da>0 and db>0 else 0
        if c > best[0]: best = (c, lag)
    return best

mixenv = env(mix, SR)
print("mix env points=%d  covers %d..%d ms" % (len(mixenv), BASE, BASE+len(mixenv)*10))

c606 = dec_env(mono48(os.path.join(AN, "_pz6606.raw")))
c607 = dec_env(mono48(os.path.join(AN, "_pz6607.raw")))
print("clip364 env=%d (%.2fs)  clip365 env=%d (%.2fs)" % (len(c606), len(c606)/100.0, len(c607), len(c607)/100.0))

# 阳性对照：364 从 238812 开始播 → 混合流的对应位置应该是 (238812-BASE)/10
lo606 = (238812-BASE)//10
seed = c606[:190]     # 前 1.9s
c, lag = best_lag(mixenv, seed, lo606, lo606)
print("control clip364 @%dms  corr=%.3f lag=%dms" % (lo606*10+BASE, c, lag*10))
# 同一段 clip364 放到"不该出现"的位置做反例
c2, lag2 = best_lag(mixenv, seed, (241500-BASE)//10, (241500-BASE)//10)
print("control clip364 @241500ms corr=%.3f lag=%dms" % (c2, lag2*10))

# 检验：364 结束于 240763；若 365 还在响，混合流 240763 起应是 365 的第 3310ms 起
off = 3310//10
seg = c607[off:off+330]     # 3.3s
c3, lag3 = best_lag(mixenv, seg, (240780-BASE)//10, (240780-BASE)//10)
print("TEST clip365(offset3310ms) @240780ms corr=%.3f lag=%dms" % (c3, lag3*10))
# 反例：同一段 clip365 放到 237156（那时还没播）
c4, lag4 = best_lag(mixenv, seg, 0, 0)
print("ctrl clip365(offset3310ms) @237156ms corr=%.3f lag=%dms" % (c4, lag4*10))
# 另一段检验：2 秒后（此时 365 若还响，应在第 5.3s 附近）
off2 = 5300//10
seg2 = c607[off2:off2+100]
c5, lag5 = best_lag(mixenv, seg2, (242800-BASE)//10, (242800-BASE)//10)
print("TEST clip365(offset5300ms) @242800ms corr=%.3f lag=%dms" % (c5, lag5*10))
