import os, sys, numpy as np
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis\re')
from bgm_chroma import load_feat, PC, PSP
sys.stdout.reconfigure(encoding='utf-8')
pcs = {i: load_feat(f'{i:02d}', 'pc') for i in range(1, 31)}
psps = {}
for f in os.listdir(PSP):
    if f.endswith('.wav') and os.path.getsize(os.path.join(PSP, f)) > 5*1024*1024:
        psps[f[:-4]] = load_feat(f[:-4], 'psp')
# global average chroma (normalized)
pavg = {i: x.mean(axis=0) for i,x in pcs.items()}
savg = {n: x.mean(axis=0) for n,x in psps.items()}
def cos(a,b):
    return float(np.dot(a,b)/(np.linalg.norm(a)*np.linalg.norm(b)+1e-9))
print('PSP average chroma similarity, top PC matches:')
for n in sorted(savg):
    sc = sorted(((cos(savg[n], pavg[i]), i) for i in range(1,31)), reverse=True)
    print(n, [(round(s,3), i) for s,i in sc[:4]])
