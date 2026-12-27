# -*- coding: utf-8 -*-
"""Verify the 2026-12-25 rain (0304/631) inject fix: 23 (自鳴琴) -> 24 (おもいわずらい)."""
import csv
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = r'D:\Cyc Rose\Bara_re\_analysis\pc_psp_test'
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

    # PSP ground truth: 7:15 main run is track24, not 23.
    ps = json.load(open(os.path.join(BASE, 'runs', 'all_psp_test', 'analysis',
                                     '7_15_summary.json'), encoding='utf-8'))
    runs = ps['runs']
    tracks = [r['track'] for r in runs]
    main24 = next((r for r in runs if r['track'] == 24), None)
    check(main24 is not None, 'PSP 7:15 has a track24 run')
    check(23 not in tracks, 'PSP 7:15 has no confident track23 run (got %s)' % tracks)
    check(main24 is not None and main24['n'] >= 100 and main24['avg_score'] >= 0.7,
          'PSP track24 is the dominant run (n=%s avg=%s)' %
          (main24 and main24['n'], main24 and main24['avg_score']))
    check(9 in tracks, 'PSP 7:15 entry track9 present')
    note('PSP 7:15 detected runs: %s; the 2s track29 at the end is the post-scene list tail.' % tracks)
    bmap = {r['track']: r for r in read_tsv(os.path.join(BASE, '..', 'psp_bgm_map.tsv'))}
    check(bmap.get('24', {}).get('title') == 'おもいわずらい',
          'PSP track24 title = おもいわずらい')
    check(bmap.get('23', {}).get('title') == '自鳴琴', 'PSP track23 title = 自鳴琴')

    # PC capture with the rebuilt runtime inject table.
    p = os.path.join(BASE, 'runs', 'rainfix_pc_test', '7_15.raw.log')
    seq = parse_raw(p)
    got = [(e['rec'], e['state']) for e in seq]
    check(got == [(590, 9), (603, 0), (631, 24), (942, 0)],
          'PC 7:15 events are entry9 -> stop603 -> track24@631 -> stop942 (got %s)' % got)
    play = [s for _, s in got if s > 0]
    check(play == [9, 24], 'PC 7:15 play sequence = 9,24 (got %s)' % play)
    note('PSP scene portion = 9,24; the short 29 at 337s is the list BGM tail and is not injected.')

    # Tables.
    inj = read_tsv(os.path.join(BASE, '..', 'bgm_runtime_inject.tsv'))
    row = [r for r in inj if r['chapter'] == '0304' and r['rec'] == '631'
           and r['ps_cmd_pos'] == '7109']
    check(len(row) == 1 and row[0]['track'] == '24', 'runtime inject 0304/631/7109 = track24')
    src = read_tsv(os.path.join(BASE, '..', 'psp_bgm_inject_sync.tsv'))
    srow = [r for r in src if r['chapter'] == '0304' and r['rec'] == '631']
    check(len(srow) == 1 and srow[0]['track'] == '24', 'source inject override 0304/631 = track24')

    # Live CGame field evidence captured while the scene was playing.
    ev = os.path.join(BASE, 'reports', 'rainfix_bgmfield_evidence.txt')
    if os.path.exists(ev):
        s = open(ev, encoding='utf-8', errors='replace').read()
        check('track=24' in s and 'bgm_field=23' in s,
              'live CGame+0x6DB4=23 -> track24 evidence present')
    else:
        note('live CGame field evidence file not present (raw BGMINJ track24 still checked).')

    note('Related 7:16 (雨 光伸退学後) still lacks its branch-aligned stop/track24 cues; '
         'it is a separate line-alignment issue, not the 23->24 track-number bug fixed here.')

    lines.insert(0, 'Rain BGM inject fix verification 2026-12-25')
    lines.append('RESULT: ' + ('OK' if ok else 'FAIL'))
    out = os.path.join(BASE, 'verify_rainfix.txt')
    open(out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print('wrote', out)
    return 0 if ok else 1

if __name__ == '__main__':
    raise SystemExit(main())
