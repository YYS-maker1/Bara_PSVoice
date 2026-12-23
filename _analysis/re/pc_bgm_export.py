import sys, os, ast, csv
sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
src = os.path.join(ROOT, '_analysis', 'pc_bgm_anchors2.tsv')
events = open(os.path.join(ROOT, '_analysis', 'pc_bgm_events.tsv'), 'w', encoding='utf-8', newline='\n')
matches = open(os.path.join(ROOT, '_analysis', 'pc_bgm_ps2_matches.tsv'), 'w', encoding='utf-8', newline='\n')
events.write('chapter\tic\ttrack\tfade\targc\tnext_msg_idx\tnext_text\n')
matches.write('chapter\tic\ttrack\tpc_no\tps_rec\tps_vid\tpc_text\n')
n=0; m=0
for line in open(src, encoding='utf-8'):
    if line.startswith('chapter'): continue
    p = line.rstrip('\n').split('\t')
    if len(p) < 7: continue
    ch, ic, idx, track, fade, text, mrepr = p[:7]
    try:
        trackv = int(track)
        if trackv == 0xFFFFFFFF: trackv = -1
        elif trackv == 0xFFFFFFFE: trackv = -2
    except Exception:
        trackv = track
    events.write(f'{ch}\t{ic}\t{trackv}\t{fade}\t{1 if fade=="None" else 2}\t{idx}\t{text}\n')
    n += 1
    try: ms = ast.literal_eval(mrepr)
    except Exception: ms = []
    for pcno, psrec, psvid, pctext in ms:
        matches.write(f'{ch}\t{ic}\t{trackv}\t{pcno}\t{psrec}\t{psvid}\t{pctext.replace(chr(9)," ")}\n')
        m += 1
events.close(); matches.close()
print('events', n, 'matches', m)
