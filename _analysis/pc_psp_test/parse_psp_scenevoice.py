import sys
sys.stdout.reconfigure(encoding='utf-8')
t=open(r'_analysis/scenevoice_psp.txt',encoding='utf-8',errors='replace').read()
cur=None; groups={}
for line in t.splitlines():
    line=line.strip()
    if not line: continue
    if line.startswith('[') and line.endswith(']'):
        cur=line[1:-1]; groups[cur]=[]; continue
    if line.startswith('@sc') and cur:
        parts=line.split()
        if len(parts)>=3:
            groups[cur].append((parts[0],parts[1],parts[2]))
for name, sc in groups.items():
    print(name,len(sc),sc[:2])
print('--- 要＆誠司')
for i,(p,v,title) in enumerate(groups.get('要＆誠司',[]),1): print(i,p,v,title)
print('--- 要＆幹彦 title matches')
for i,(p,v,title) in enumerate(groups.get('要＆幹彦',[]),1):
    if '誠司' in title: print(i,p,v,title)
