# -*- coding: utf-8 -*-
import csv
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = r'D:\Cyc Rose\Bara_re\_analysis\pc_psp_test'
man = {}
for r in csv.DictReader(open(os.path.join(BASE, 'manifest.tsv'), encoding='utf-8'), delimiter='\t'):
    if r['group_id'] == '6':
        man[int(r['scene_idx'])] = (int(r['first_rec']), int(r['last_rec']))
for sc in [int(x) for x in sys.argv[1:]] or [1, 9, 12, 17, 18, 20]:
    p = os.path.join(BASE, 'runs', '0102_pc_test', '6_%d.events.tsv' % sc)
    cur = None
    rows = []
    for r in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'):
        if r['kind'] in ('REC2', 'REC2B'):
            m = re.search(r'chap=\d+ rec=(\d+)', r['payload'])
            if m:
                cur = int(m.group(1))
                rows.append(['REC2', cur, r['payload']])
        elif r['kind'] == 'AV-PLAY':
            rows.append(['AV', cur, r['payload']])
        elif r['kind'] == 'LINE':
            rows.append(['LINE', cur, r['payload'][:60]])
    lo, hi = man.get(sc, (None, None))
    print('=== scene', sc, 'expected', lo, hi)
    seen = set()
    for kind, rec, payload in rows:
        if kind == 'REC2' and (rec not in seen):
            seen.add(rec)
            out = '  <<OUT' if (lo is not None and not (lo - 3 <= rec <= hi + 3)) else ''
            print(' REC2', rec, payload[:80], out)
        elif kind == 'AV':
            print('   AV', rec, payload[:80])
