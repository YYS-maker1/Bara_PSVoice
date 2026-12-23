import sys, os, collections
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis\re')
from spt_parse import load, parse
sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
BGM = (0x66660007, 0x33330007)
MSG = (0x66660007, 0x3333001B)
all_tracks = collections.Counter()
per_file = collections.OrderedDict()
for f in sorted(x for x in os.listdir(os.path.join(ROOT, 'spt')) if x.endswith('.spt')):
    b = load(f)
    ins = parse(b)
    ev = []
    for j, (ip, ln, op, sub, arg, extra) in enumerate(ins):
        if (op, sub) != BGM:
            continue
        # arg is argument count; actual arguments are in extra
        argv = list(extra[:arg])
        ev.append((ip * 4, argv, j))
        if argv:
            all_tracks[argv[0]] += 1
    if ev:
        per_file[f] = ev
        tr = collections.Counter(a[1][0] for a in ev if a[1])
        print(f'{f}: {len(ev)} BGM commands, tracks={dict(sorted(tr.items()))}')
print('All track values:', dict(sorted(all_tracks.items())))
print('Total BGM commands:', sum(len(v) for v in per_file.values()))
