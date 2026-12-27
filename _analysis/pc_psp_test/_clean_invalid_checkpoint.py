import sys,os,shutil,json
sys.stdout.reconfigure(encoding='utf-8'); sys.path.insert(0,r'_analysis/pc_psp_test')
import common as C
cp_path=os.path.join(C.STATE_DIR,'pc_checkpoint_0102_pc_test.json')
cp=C.load_json(cp_path,{'done':{},'sessions':[]})
rej=os.path.join(C.BASE,'rejects','0102_pc_badrun_20261224_163043'); os.makedirs(rej,exist_ok=True)
for i in range(4,9):
 k=f'6:{i}'
 cp.get('done',{}).pop(k,None)
 for ext in ['raw.log','events.tsv','meta.json']:
  src=os.path.join(C.RUNS_DIR,'0102_pc_test',f'6_{i}.{ext}')
  if os.path.exists(src):
   shutil.move(src,os.path.join(rej,f'6_{i}.{ext}'))
# mark unfinished session
for s in cp.get('sessions',[]):
 if s.get('session')=='20261224_163043' and not s.get('finished'):
  s['finished']=C.now(); s['note']='killed after invalid captures 6:4..6:8'
C.atomic_json(cp_path,cp)
print('done',list(cp['done'].keys()))
print('sessions',[(s['session'],s.get('finished'),s.get('note')) for s in cp['sessions']])
