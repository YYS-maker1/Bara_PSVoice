import os
ROOT=r'D:\Cyc Rose\Bara_re'
def read(root):
    ids=set()
    for line in open(os.path.join(root,'JPVoice.map'),encoding='utf-8'):
        p=line.rstrip('\n').split('\t')
        if len(p)>=3 and p[2]=='1' and p[1]: ids.add(p[1])
    for line in open(os.path.join(root,'JPVoice.recvoice'),encoding='utf-8'):
        if line.startswith('#'): continue
        p=line.rstrip('\n').split('\t')
        if len(p)>=3 and p[2] and p[2]!='-': ids.add(p[2])
    idx={}
    for line in open(os.path.join(root,'JPVoice.idx'),encoding='utf-8'):
        p=line.rstrip('\n').split('\t')
        if len(p)>=2 and p[0]: idx[p[0]]=int(p[1])
    return ids,idx
old_ids,old_idx=read(os.path.join(ROOT,'发布','v1.3.11'))
new_ids,idx=read(ROOT)
for vid in sorted(new_ids-old_ids):
    e=idx.get(vid)
    src=os.path.join(ROOT,'_analysis','ps2_voices','%05d.ogg'%e) if e else None
    print(vid,'entry',e,'source',bool(src and os.path.exists(src)))
