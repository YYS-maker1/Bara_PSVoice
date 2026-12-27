import os,struct
ROOT=r'D:\Cyc Rose\Bara_re'
def needed(root,mapf,recf,idxf):
    ids=set()
    for line in open(os.path.join(root,mapf),encoding='utf-8'):
        p=line.rstrip('\n').split('\t')
        if len(p)>=3 and p[2]=='1' and p[1]: ids.add(p[1])
    for line in open(os.path.join(root,recf),encoding='utf-8'):
        if line.startswith('#'): continue
        p=line.rstrip('\n').split('\t')
        if len(p)>=3 and p[2] and p[2]!='-': ids.add(p[2])
    idx={}
    for line in open(os.path.join(root,idxf),encoding='utf-8'):
        p=line.rstrip('\n').split('\t')
        if len(p)>=2 and p[0]: idx[p[0]]=int(p[1])
    return ids,idx,{idx[i] for i in ids if i in idx}
new_ids,new_idx,new_afs=needed(ROOT,'JPVoice.map','JPVoice.recvoice','JPVoice.idx')
old_ids,old_idx,old_afs=needed(os.path.join(ROOT,'发布','v1.3.11'),'JPVoice.map','JPVoice.recvoice','JPVoice.idx')
print('old ids/idx/afs',len(old_ids),len(old_idx),len(old_afs))
print('new ids/idx/afs',len(new_ids),len(new_idx),len(new_afs))
print('new_ids_not_old',len(new_ids-old_ids))
print('new_afs_not_old',len(new_afs-old_afs),sorted(new_afs-old_afs)[:20])
print('old_ids_not_new',len(old_ids-new_ids))
print('new_idx_missing_old',len(set(new_idx)-set(old_idx)))
new_missing_idx=sorted(new_ids-set(new_idx))
print('new_missing_in_idx',len(new_missing_idx),new_missing_idx[:30])
print('new_missing_oldsame',len(set(new_missing_idx)&(old_ids-set(old_idx))))
