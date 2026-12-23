import sys, os, ast, collections
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis')
import vmc_pairs as V
sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
# parse anchors2 matches
anchors = collections.defaultdict(list)
for line in open(os.path.join(ROOT, '_analysis', 'pc_bgm_anchors2.tsv'), encoding='utf-8'):
    if line.startswith('chapter'): continue
    p = line.rstrip('\n').split('\t')
    if len(p) < 7: continue
    ch = p[0]
    try: ms = ast.literal_eval(p[6])
    except Exception: continue
    track = p[3]
    for pcno, psrec, psvid, pctext in ms:
        if psrec >= 0:
            anchors[ch].append((psrec, track, pctext))
print({k:len(v) for k,v in anchors.items()})
# collect ops in 300-word window before matched records
for ch, items in sorted(anchors.items()):
    W, at, items2, minptr, ins, exact = V.decode_stream(ch)
    recs, _, _ = V.extract(ch)
    # map pos -> instruction index
    pos2idx = {pos: i for i,(pos,op,args) in enumerate(ins)}
    stats = collections.Counter()
    for psrec, track, pctext in items:
        if psrec >= len(recs): continue
        start = recs[psrec]['pos']
        idx = pos2idx.get(start)
        if idx is None: continue
        # scan previous 300 instructions for non-basic ops
        for k in range(max(0, idx-300), idx):
            pos, op, args = ins[k]
            if op in (0,2,3,18,20): continue
            stats[(op, args)] += 1
    print('===', ch, 'matched', len(items), 'window ops:')
    for (op,args), c in stats.most_common(20):
        print(f'  {op} {args} x{c}')
