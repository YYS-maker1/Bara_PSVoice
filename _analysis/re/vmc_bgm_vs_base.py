import sys, os, ast, collections
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis')
import vmc_pairs as V
sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
anchors = collections.defaultdict(set)
for line in open(os.path.join(ROOT, '_analysis', 'pc_bgm_anchors2.tsv'), encoding='utf-8'):
    if line.startswith('chapter'): continue
    p = line.rstrip('\n').split('\t')
    if len(p) < 7: continue
    try: ms = ast.literal_eval(p[6])
    except Exception: continue
    for pcno, psrec, psvid, pctext in ms:
        if psrec >= 0: anchors[p[0]].add(psrec)
for ch in sorted(anchors):
    W, at, items, minptr, ins, exact = V.decode_stream(ch)
    recs, _, _ = V.extract(ch)
    pos2idx = {pos: i for i,(pos,op,args) in enumerate(ins)}
    # record starts list
    all_rec = [(recs[i]['pos'], i) for i in range(len(recs))]
    def window_counts(start):
        idx = pos2idx.get(start)
        if idx is None: return collections.Counter()
        c = collections.Counter()
        for k in range(max(0, idx-300), idx):
            pos, op, args = ins[k]
            if op in (0,2,3,18,20): continue
            c[(op,args)] += 1
        return c
    bcount = collections.Counter(); avg_b = collections.Counter()
    for rec in anchors[ch]:
        if rec >= len(recs): continue
        c = window_counts(recs[rec]['pos'])
        bcount += c
        for k,v in c.items(): avg_b[k] += v/len(anchors[ch])
    basecount = collections.Counter(); nbase = 0
    for pos, rec in all_rec:
        c = window_counts(pos)
        basecount += c; nbase += 1
    print('===', ch, 'BGM recs', len(anchors[ch]), 'all recs', nbase)
    keys = set(bcount) | set(basecount)
    rows = []
    for k in keys:
        br = bcount[k]/max(1,len(anchors[ch]))
        rr = basecount[k]/max(1,nbase)
        if bcount[k] >= 2:
            rows.append((br/(rr+1e-9), bcount[k], rr, k))
    for ratio, bc, rr, (op,args) in sorted(rows, reverse=True)[:12]:
        print(f'  ratio={ratio:5.2f} b={bc:3d} avg={rr:5.2f} op={op} {args}')
