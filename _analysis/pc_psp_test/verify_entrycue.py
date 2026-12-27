# -*- coding: utf-8 -*-
"""Verify the 2026-12-26 start-of-scene original-BGM leak fix.

The first PC BGM cue of 6:1 (ip=11388, original track9) is remapped to the
PSP entry track26.  During the real test the first dialogue line arrived after
the 1.5s stale timeout, so the DLL stale-passed the cue: the log proves the
retimed cue now plays track26 instead of the original track9.
"""
import csv
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = r'D:\Cyc Rose\Bara_re\_analysis\pc_psp_test'
ROOT = r'D:\Cyc Rose\Bara_re'
sys.path.insert(0, BASE)
from pc_bgm_parse import parse_raw

def read_tsv(p):
    return list(csv.DictReader(open(p, encoding='utf-8-sig'), delimiter='\t'))

def main():
    lines = []
    ok = True
    def check(cond, msg):
        nonlocal ok
        lines.append(('OK   ' if cond else 'FAIL ') + msg)
        if not cond:
            ok = False
    def note(msg):
        lines.append('NOTE ' + msg)

    src = read_tsv(os.path.join(ROOT, '_analysis', 'psp_bgm_entry_cue_remap.tsv'))
    runtime = read_tsv(os.path.join(ROOT, '_analysis', 'bgm_runtime_pc_remap.tsv'))
    check(len(src) == 45, 'entry-cue remap source rows=45 (got %d)' % len(src))
    check(len(runtime) == 46, 'runtime PC remap rows=46 (got %d)' % len(runtime))
    check(not any(r['chapter'] == '307' and r['pc_ip'] == '119520' for r in src),
          'PC-only-shared cue 307/119520 is excluded')
    smap = {(r['chapter'], r['pc_ip']): r for r in src}
    check(smap.get(('102', '11388'), {}).get('to_track') == '26',
          'entry cue 102/11388 -> 26 present')
    rmap = {(r['chapter'], r['pc_ip']): r for r in runtime}
    check(rmap.get(('102', '279504'), {}).get('to_track') == '27',
          'existing shared-branch remap 102/279504 -> 27 retained')

    cp = json.load(open(os.path.join(BASE, 'state', 'pc_checkpoint_entrycue_pc_test.json'),
                        encoding='utf-8'))
    meta = cp.get('done', {}).get('6:1')
    check(meta is not None, '6:1 real capture exists')
    raw = meta['raw_log'] if meta else ''
    if raw and os.path.exists(raw):
        text = open(raw, encoding='utf-8', errors='replace').read()
        bm = [ln for ln in text.splitlines() if '\tBGMCALL\t' in ln and 'ip=11388' in ln]
        check(len(bm) == 1 and 'remap=26' in bm[0],
              '6:1 first PC cue logged remap=26 (line: %s)' % (bm[:1]))
        check('\tBGMQ\t1\tstale pass' in text,
              '6:1 test reproduced the >1.5s stale-pass window')
        check('rec=0 want=26 cur=25 already' in text,
              'entry sync found track26 already playing (cur=25)')
        seq = parse_raw(raw)
        states = [e['state'] for e in seq]
        check(states and states[0] == 26,
              '6:1 actual PC state sequence starts at 26 (got %s)' % states)
        check(9 not in states[:1], '6:1 start does not expose original track9 (got %s)' % states)
        note('6:1 events: %s' % [(e['rec'], e['state'], e['source']) for e in seq])
    else:
        check(False, '6:1 raw log exists (%s)' % raw)

    # Ensure the new mapping file did not change a different source table.
    check(len(read_tsv(os.path.join(ROOT, '_analysis', 'psp_bgm_pc_remap.tsv'))) == 1,
          'manual remap source still has its one shared-branch row')

    lines.insert(0, 'Start-of-scene BGM leak fix verification 2026-12-26')
    lines.append('RESULT: ' + ('OK' if ok else 'FAIL'))
    out = os.path.join(BASE, 'verify_entrycue.txt')
    open(out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print('wrote', out)
    return 0 if ok else 1

if __name__ == '__main__':
    raise SystemExit(main())
