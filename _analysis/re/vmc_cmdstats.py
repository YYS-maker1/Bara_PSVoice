import sys, os, collections
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis')
import vmc_pairs as V

sys.stdout.reconfigure(encoding='utf-8')
stats = collections.defaultdict(lambda: {'n':0, 'a0':collections.Counter(), 'a1':collections.Counter(), 'lens':collections.Counter()})
for tag in V.TAGS:
    W, at, items, minptr, ins, exact = V.decode_stream(tag)
    for pos, op, args in ins:
        s = stats[op]
        s['n'] += 1
        s['lens'][len(args)] += 1
        if len(args)>0: s['a0'][args[0]] += 1
        if len(args)>1: s['a1'][args[1]] += 1
for op, s in sorted(stats.items()):
    print(f'op{op} n={s["n"]} args={dict(s["lens"])} a0top={s["a0"].most_common(12)} a1top={s["a1"].most_common(8)}')
