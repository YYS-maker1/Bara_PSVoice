import sys, os
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis')
import vmc_pairs as V
sys.stdout.reconfigure(encoding='utf-8')
tag = sys.argv[1]
rec = int(sys.argv[2])
recs, exact, info = V.extract(tag)
# recs from extract(tag) are current; find record index
if rec >= len(recs):
    print('rec out of range', len(recs)); sys.exit()
start = recs[rec]['pos']
W, at, items, minptr, ins, ex = V.decode_stream(tag)
# find instruction index with pos == start
idx = next((i for i,(pos,op,args) in enumerate(ins) if pos == start), None)
print('tag',tag,'rec',rec,'start pos',start,'idx',idx,'text',recs[rec]['txt'],'id',recs[rec]['id'])
if idx is None: sys.exit()
for k in range(max(0, idx-120), min(len(ins), idx+80)):
    pos, op, args = ins[k]
    mark = '>>' if pos == start else '  '
    s = ''
    if op == 3 and args:
        b = 4*args[0]+8
        if b in at: s = repr(at[b][1][:80])
    print(f'{mark} pos={pos} op={op} args={args} {s}')
