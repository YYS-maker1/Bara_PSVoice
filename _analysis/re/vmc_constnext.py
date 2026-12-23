import sys, os, collections
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis')
import vmc_pairs as V
sys.stdout.reconfigure(encoding='utf-8')
nxt = collections.defaultdict(collections.Counter)
prev = collections.defaultdict(collections.Counter)
total = collections.Counter()
for tag in V.TAGS:
    W, at, items, minptr, ins, exact = V.decode_stream(tag)
    for j, (pos, op, args) in enumerate(ins):
        if op == 3 and args:
            a = args[0]
            if 1 <= a <= 30:
                total[a] += 1
                if j+1 < len(ins):
                    nxt[a][ins[j+1][1]] += 1
                if j > 0:
                    prev[a][ins[j-1][1]] += 1
print('op3 constant 1..30: next-op distribution')
for a in sorted(total):
    print(f'{a:2d} n={total[a]:4d} next={dict(nxt[a].most_common(6))} prev={dict(prev[a].most_common(4))}')
