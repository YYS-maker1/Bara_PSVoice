import csv,collections
rows=list(csv.DictReader(open(r'_analysis\pc_psp_test\reports\voice_summary_all_pc_quiz10_partial.tsv',encoding='utf-8'),delimiter='\t'))
for gid in sorted({r['group_id'] for r in rows}, key=int)+['ALL']:
    rr=[r for r in rows if gid=='ALL' or r['group_id']==gid]
    def s(k): return sum(int(r.get(k) or 0) for r in rr)
    print(gid,'scenes',len(rr),'target',s('expected_voiced'),'ok',s('ok')+s('ok_native'),'mismatch',s('mismatch'),'no_rec',s('no_rec'),'extra_patch_rec',s('extra_patch_rec'),'native',s('native_rows'),'viol',s('native_patch_violation'),'seq_equal',s('seq_equal'),'seq_miss',s('seq_missing'),'seq_extra',s('seq_extra'),'seq_replace',s('seq_replace_exp'))
