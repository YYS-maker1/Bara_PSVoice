# -*- coding: utf-8 -*-
"""Verify the 2026-12-26 PS/PSP BGM track-index correction for all inject rows.

PS2/PSP BGM play commands store the CGame BGM field index (0-based).  The
PC/audio track numbering is 1-based, so every mode=0 inject track must be
source_track + 1.  This verifies:
  * all mode=0 rows in the runtime inject table shifted by +1 vs the original raw table;
  * the two real PC recaptures 7:11 and 10:19 show the shifted inject tracks;
  * PSP audio target coverage (213/218 rows; five residual content differences).
"""
import csv, json, os, re, sys, collections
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

    # raw baseline table: backup made right after the entry-sync work and before
    # any injection track shifts.  (Still contains raw 0-based field indexes.)
    raw = read_tsv(os.path.join(ROOT, '_analysis', 'backup_bgm_entry_sync_20261225_221107',
                                '_analysis__bgm_runtime_inject.tsv'))
    cur = read_tsv(os.path.join(ROOT, '_analysis', 'bgm_runtime_inject.tsv'))
    rawmap = {(r['chapter'], r['rec'], r['ps_cmd_pos']): r for r in raw}
    psp_sync = read_tsv(os.path.join(ROOT, '_analysis', 'psp_bgm_prologue_sync.tsv'))
    psp_keys = {(str(int(r['chapter'])), int(r['rec']), r['mode']): r
                for r in psp_sync}
    bad = []
    n0 = 0
    n_psp_sync = 0
    for r in cur:
        k = (r['chapter'], r['rec'], r['ps_cmd_pos'])
        b = rawmap.get(k)
        pk = (r['chapter'], int(r['rec']), r['mode'])
        if pk in psp_keys:
            n_psp_sync += 1
            if r['track'] != psp_keys[pk]['track']:
                bad.append((k, 'psp_sync', r['track']))
            continue
        if b is None:
            bad.append((k, 'missing raw'))
            continue
        if r['mode'] == '0':
            n0 += 1
            if int(r['track']) != int(b['track']) + 1:
                bad.append((k, b['track'], r['track']))
        elif r['mode'] == '2':
            if r['track'] != b['track']:
                bad.append((k, b['track'], r['track']))
    check(n0 == 225, 'runtime inject mode=0 rows=225 (got %d)' % n0)
    check(n_psp_sync == 3, 'PSP-audio prologue sync rows=3 (got %d)' % n_psp_sync)
    check(not bad,
          'all 225 mode=0 inject tracks are raw source track +1; stops unchanged; '
          'PSP-audio prologue rows match source (%d bad)' % len(bad))
    for b in bad[:20]:
        lines.append('  bad ' + str(b))

    # actual PC recaptures
    cp = json.load(open(os.path.join(BASE, 'state', 'pc_checkpoint_injectfix_pc_test.json'),
                        encoding='utf-8'))
    check(len(cp.get('done', {})) == 2 and not cp.get('failed'),
          'injectfix_pc_test has 2 done scenes and no failures')
    for key, want in [('7:11', [9, 11, 6]), ('10:19', [9, 24, 4, 24, 9])]:
        meta = cp['done'].get(key)
        check(meta is not None, 'capture exists for %s' % key)
        if not meta:
            continue
        p = meta['raw_log']
        seq = parse_raw(p)
        play = []
        for e in seq:
            if e['state'] > 0 and (not play or play[-1] != e['state']):
                play.append(e['state'])
        if key == '7:11':
            check(play == want, '7:11 actual play sequence = 9,11,6 (got %s)' % play)
            note('7:11 PSP = 9,11,6; raw inject tracks 11 and 6 are the shifted values.')
        else:
            # 10:19 has a stale original PC cue (track10) before the first inject;
            # parse the BGMINJ lines directly because parse_raw's same-state
            # collapse can attribute the final identical state to the stale cue.
            inj_tracks = []
            for ln in open(p, encoding='utf-8', errors='replace'):
                if '\tBGMINJ\t' not in ln:
                    continue
                mt = re.search(r'mode=(\d+)\s+track=(\d+)', ln)
                if mt and mt.group(1) == '0' and int(mt.group(2)) > 0:
                    inj_tracks.append(int(mt.group(2)))
            check(inj_tracks == [24, 4, 24, 9],
                  '10:19 inject lines tracks = 24,4,24,9 (got %s)' % inj_tracks)
            note('10:19 actual play has extra original PC cue track10 at rec814 '
                 '(BGMQ-stale); PSP sequence is 9,24,4,24,9. Inject tracks are correct; '
                 'this is the already-known mid-scene stale PC-cue leak, not an inject-row track error.')

    # PSP audio coverage audit for all play inject rows with matched scenes.
    rep = read_tsv(os.path.join(BASE, 'reports', 'bgm_detail_all_groups.tsv'))
    by_tag = {f"g{int(r['group']):02d}_s{int(r['scene']):03d}": r for r in rep}
    total = absent = 0
    absent_rows = []
    for r in cur:
        m = re.search(r'events=([^;]+)', r.get('note', ''))
        tags = [t.strip() for t in m.group(1).split(',')] if m else []
        scenes = [by_tag[t] for t in tags if t in by_tag]
        if not scenes or r['mode'] != '0' or int(r['track']) <= 0:
            continue
        total += 1
        seqs = [s['psp_play_seq'].split(',') if s['psp_play_seq'] else [] for s in scenes]
        if not any(r['track'] in seq for seq in seqs):
            absent += 1
            absent_rows.append((r['chapter'], r['rec'], r['track'], r['note']))
    check(total == 218, 'matched-scene play inject rows=218 (got %d)' % total)
    check(absent == 5, 'PSP target-only-missing rows=5 (got %d)' % absent)
    for a in absent_rows:
        lines.append('  residual ' + str(a))
    note('5 residuals: 2 are short n=1 PSP cues (9:5/12:11; raw summaries contain them), '
         '3 are content differences (2:31/3:42 extra track23, 2:34 extra3/missing17).')

    lines.insert(0, 'Inject track-index correction verification 2026-12-26')
    lines.append('RESULT: ' + ('OK' if ok else 'FAIL'))
    out = os.path.join(BASE, 'verify_injectsync.txt')
    open(out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print('wrote', out)
    return 0 if ok else 1

if __name__ == '__main__':
    raise SystemExit(main())
