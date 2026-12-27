import os,struct
ROOT=r'D:\Cyc Rose\Bara_re'
ids=set()
for line in open(os.path.join(ROOT,'JPVoice.map'),encoding='utf-8'):
    p=line.rstrip('\n').split('\t')
    if len(p)>=3 and p[2]=='1' and p[1]: ids.add(p[1])
for line in open(os.path.join(ROOT,'JPVoice.recvoice'),encoding='utf-8'):
    if line.startswith('#'): continue
    p=line.rstrip('\n').split('\t')
    if len(p)>=3 and p[2] and p[2]!='-': ids.add(p[2])
idx={}
for line in open(os.path.join(ROOT,'JPVoice.idx'),encoding='utf-8'):
    p=line.rstrip('\n').split('\t')
    if len(p)>=2 and p[0]:
        idx[p[0]]=int(p[1])
missing_idx=sorted(ids-set(idx))
entries=sorted({idx[i] for i in ids if i in idx})
def vtb(path):
    b=open(path,'rb').read(); out={}
    for off in range(0,len(b),12):
        rec=b[off:off+12]
        if len(rec)<12: break
        name=rec[:8].split(b'\0')[0].decode('ascii','ignore')
        out[name]=struct.unpack('<I',rec[8:12])[0]
    return out
for name,path in [('ogg','cdvaw\\pz.vtb'),('flac','cdvaw\\pzflac.vtb')]:
    v=vtb(os.path.join(ROOT,path))
    want={'pz%06d'%e for e in entries}
    print(name,'vtb entries',len(v),'need_entries',len(entries),'missing',len(want-set(v)))
    if want-set(v): print(' sample',sorted(want-set(v))[:10])
print('needed_vids',len(ids),'idx_vids',len(idx),'missing_in_idx',len(missing_idx))
print('sample_missing_idx',missing_idx[:20])
print('needed_afs_entries',len(entries))
