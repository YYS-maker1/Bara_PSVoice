import sys, os, collections
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis')
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis\re')
import vmc_pairs as V
from spt_parse import load, parse
sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
# PC BGM counts by chapter
pc = {}
for f in sorted(x for x in os.listdir(ROOT+'/spt') if x[:4].isdigit() and x.endswith('.spt')):
    ins = parse(load(f))
    n = sum(1 for ip,ln,op,sub,arg,extra in ins if (op,sub)==(0x66660007,0x33330007))
    pc[f[:4]] = n
print('PC BGM counts:', pc)
# VMC op counts by file for ops with args
for tag in V.TAGS:
    if not tag[:4].isdigit(): continue
    W, at, items, minptr, ins, exact = V.decode_stream(tag)
    c = collections.Counter(op for pos,op,args in ins)
    print(f'{tag}: total={len(ins)} op3={c[3]} op11={c[11]} op12={c[12]} op15={c[15]} op16={c[16]} op18={c[18]} op20={c[20]} | PCBGM={pc.get(tag[:4])}')
