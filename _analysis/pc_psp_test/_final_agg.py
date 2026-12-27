import csv
for tag in ['quiz10','quiz9']:
    p=r'_analysis\pc_psp_test\reports\voice_summary_all_pc_quiz10_%s.tsv'%tag
    rows=list(csv.DictReader(open(p,encoding='utf-8'),delimiter='\t'))
    def s(k,rr=rows): return sum(int(r.get(k) or 0) for r in rr)
    print(tag,'scenes',len(rows),'target',s('expected_voiced'),'ok',s('ok')+s('ok_native'),'mismatch',s('mismatch'),'no_rec',s('no_rec'),'extra_patch_rec',s('extra_patch_rec'),'native',s('native_rows'),'native_viol',s('native_patch_violation'),'seq_equal',s('seq_equal'),'seq_miss',s('seq_missing'),'seq_extra',s('seq_extra'),'seq_replace',s('seq_replace_exp'))
    g16=[r for r in rows if r['group_id']=='16']
    def g(k): return sum(int(r.get(k) or 0) for r in g16)
    print(' group16 scenes',len(g16),'target',g('expected_voiced'),'ok',g('ok')+g('ok_native'),'mismatch',g('mismatch'),'no_rec',g('no_rec'),'extra_patch_rec',g('extra_patch_rec'),'native',g('native_rows'),'viol',g('native_patch_violation'),'seq_equal',g('seq_equal'),'seq_miss',g('seq_missing'),'seq_extra',g('seq_extra'),'seq_replace',g('seq_replace_exp'))
