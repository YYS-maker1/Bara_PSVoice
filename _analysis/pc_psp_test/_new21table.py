import os
ROOT=r'D:\Cyc Rose\Bara_re'
# new voice ids
def read_ids(root):
    ids=set()
    for l in open(os.path.join(root,'JPVoice.map'),encoding='utf-8'):
        p=l.rstrip('\n').split('\t')
        if len(p)>=3 and p[2]=='1' and p[1]: ids.add(p[1])
    for l in open(os.path.join(root,'JPVoice.recvoice'),encoding='utf-8'):
        if l.startswith('#'): continue
        p=l.rstrip('\n').split('\t')
        if len(p)>=3 and p[2] and p[2]!='-': ids.add(p[2])
    return ids
new=read_ids(ROOT)-read_ids(os.path.join(ROOT,'发布','v1.3.11'))
idx={}
for l in open(os.path.join(ROOT,'JPVoice.idx'),encoding='utf-8'):
    p=l.rstrip('\n').split('\t')
    if len(p)>=2 and p[0]: idx[p[0]]=int(p[1])
import json
rep=json.load(open(os.path.join(ROOT,'_dist','quiz10_voicepack','install_report.json'),encoding='utf-8'))
ogg=set(rep['ogg_missing']); flac=set(rep['flac_missing'])
for v in sorted(new):
    e=idx.get(v); rid='pz%06d'%e
    print('%s\t%s\t%s\t%s'%(v,rid,'Ogg' if rid in ogg else '-', 'FLAC' if rid in flac else '-'))
