"""vmc_solve2.py：在全部 .vmc 上穷举少量 op 的参数个数，取「精确解析到末尾」的解"""
import itertools, sys, os
import vmc_decode as V
from collections import Counter
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = {0: 0, 1: 0, 2: 0, 3: 1, 4: 0, 6: 0, 14: 1, 15: 1, 18: 3, 19: 0, 20: 3}
FREE = [11, 12, 13, 16]
tags = [f[:-8] for f in sorted(os.listdir(V.VMCDIR)) if f.endswith(".vmc.bin") and len(f) == 12]
tags += ["op", "ed"]
print("文件:", tags)

data = {}
for t in tags:
    try:
        W, at, items = V.load(t)
        data[t] = W
    except Exception as e:
        print("skip", t, e)
print("载入", len(data), "个")

def parse(W, arity):
    i, n, ins = 0, len(W), []
    while i < n:
        op = W[i]
        if op > 32: return None, i
        a = arity.get(op)
        if a is None: return None, i
        ins.append((i, op, tuple(W[i+1:i+1+a])))
        i += 1 + a
    return ins, None

good = []
for combo in itertools.product(range(4), repeat=len(FREE)):
    ar = dict(BASE); ar.update(dict(zip(FREE, combo)))
    okfiles = 0
    bad = None
    for t, W in data.items():
        ins, err = parse(W, ar)
        if ins is None:
            bad = (t, err); break
        okfiles += 1
    if bad is None:
        good.append((combo, okfiles))
    elif okfiles >= len(data) - 2:
        pass
print(f"\n完全解析全部 {len(data)} 个文件的组合: {len(good)}")
for combo, n in good:
    print("   ", dict(zip(FREE, combo)), "->", n, "files")

if not good:
    # 退一步：允许 1~2 个文件失败，看最接近的
    best = []
    for combo in itertools.product(range(4), repeat=len(FREE)):
        ar = dict(BASE); ar.update(dict(zip(FREE, combo)))
        cnt = sum(1 for W in data.values() if parse(W, ar)[0] is not None)
        best.append((cnt, combo))
    best.sort(reverse=True)
    print("\n最接近的组合:")
    for cnt, combo in best[:6]:
        print(f"    {dict(zip(FREE, combo))} -> {cnt}/{len(data)}")
