import os
ids=set()
for l in open('JPVoice.map',encoding='utf-8'):
    p=l.rstrip('\n').split('\t')
    if len(p)>=3 and p[2]=='1' and p[1]: ids.add(p[1])
for l in open('JPVoice.recvoice',encoding='utf-8'):
    if l.startswith('#'): continue
    p=l.rstrip('\n').split('\t')
    if len(p)>=3 and p[2] and p[2]!='-': ids.add(p[2])
old=set()
for l in open(r'发布\v1.3.11\JPVoice.map',encoding='utf-8'):
    p=l.rstrip('\n').split('\t')
    if len(p)>=3 and p[2]=='1' and p[1]: old.add(p[1])
for l in open(r'发布\v1.3.11\JPVoice.recvoice',encoding='utf-8'):
    if l.startswith('#'): continue
    p=l.rstrip('\n').split('\t')
    if len(p)>=3 and p[2] and p[2]!='-': old.add(p[2])
new=sorted(ids-old)
chara={}
for l in open('JPVoice.chara',encoding='utf-8'):
    if l.startswith('#') or not l.strip(): continue
    p=l.rstrip('\n').split('\t'); chara[p[0]]=(p[1] if len(p)>1 else '',p[2] if len(p)>2 else '')
print('new',len(new),'missing_chara',sum(1 for v in new if v not in chara))
for v in new:
    print(v, chara.get(v,'MISSING'))
