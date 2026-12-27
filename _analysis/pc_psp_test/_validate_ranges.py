import sys,csv,re,os
sys.stdout.reconfigure(encoding='utf-8')
rows=list(csv.DictReader(open(r'_analysis/pc_psp_test/manifest.tsv',encoding='utf-8'),delimiter='\t')); bad=0; total=0
for r in rows:
    p=rf"_analysis/quiz9_all_obs/scenes/g{int(r['group_id']):02d}_s{int(r['scene_idx']):03d}.tsv"
    try: t=open(p,encoding='utf-8',errors='replace').read().splitlines()
    except OSError: continue
    ch=str(int(r['chapter'])); recs=[int(m.group(2)) for l in t for m in [re.search(r'chap=(\d+) rec=(\d+)',l)] if m and '\tREC2\t' in l and m.group(1)==ch]
    if not recs: continue
    total+=1; a,b=min(recs),max(recs); e1,e2=int(r['first_rec']),int(r['last_rec'])
    if not (a>=e1 and b<=e2):
        print('MISMATCH',r['group_id'],r['scene_idx'],r['title'],'exp',e1,e2,'old',a,b); bad+=1
print('total',total,'bad',bad)
