import csv,os
ROOT=r'D:\Cyc Rose\Bara_re'
# get new ids relative to v1.3.11
def ids_from(root):
    ids=set()
    for line in open(os.path.join(root,'JPVoice.map'),encoding='utf-8'):
        p=line.rstrip('\n').split('\t')
        if len(p)>=3 and p[2]=='1' and p[1]: ids.add(p[1])
    for line in open(os.path.join(root,'JPVoice.recvoice'),encoding='utf-8'):
        if line.startswith('#'): continue
        p=line.rstrip('\n').split('\t')
        if len(p)>=3 and p[2] and p[2]!='-': ids.add(p[2])
    return ids
new=sorted(ids_from(ROOT)-ids_from(os.path.join(ROOT,'发布','v1.3.11')))
print('new voice ids',len(new))
rows=list(csv.DictReader(open(os.path.join(ROOT,'_analysis','quiz10','prefill.tsv'),encoding='utf-8'),delimiter='\t'))
for vid in new:
    hits=[r for r in rows if (r.get('ps_vid') or '')==vid]
    print(vid,'prefill_rows',len(hits),'scenes',sorted({r.get('scene','') for r in hits})[:3],'pc',[(r.get('chapter'),r.get('pc_no')) for r in hits[:3]])
