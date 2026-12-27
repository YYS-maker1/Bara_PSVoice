# -*- coding: utf-8 -*-
"""Verify the 2026-12-25 PSP-derived BGM entry sync fix.

Scope of this verification:
  * table audit of all 331 PSP-matched scenes against the runtime entry table;
  * 11 real PC scenes captured with the rebuilt DLL, covering each mechanism;
  * source/runtime table, DLL hash, startup-log and backup-containment checks.
"""
import csv
import hashlib
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')
BASE = r'D:\Cyc Rose\Bara_re\_analysis\pc_psp_test'
ROOT = r'D:\Cyc Rose\Bara_re'
AN = os.path.join(ROOT, '_analysis')
REP = os.path.join(BASE, 'reports')
BACKUP = os.path.join(AN, 'backup_bgm_entry_sync_20261225_221107')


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

    # --- inputs -----------------------------------------------------------
    base = read_tsv(os.path.join(REP, 'bgm_detail_all_groups_before_entryfix.tsv'))
    psp = {f"g{int(r['group']):02d}_s{int(r['scene']):03d}": r for r in base}
    ent = read_tsv(os.path.join(AN, 'bgm_runtime_entry.tsv'))
    backup_ent = read_tsv(os.path.join(BACKUP, '_analysis__bgm_runtime_entry.tsv'))
    special_rows = read_tsv(os.path.join(AN, 'psp_bgm_entry_sync.tsv'))

    # --- 1. table audit ---------------------------------------------------
    missing = []
    wrong = []
    for r in base:
        psp_entry = r['psp_entry'].strip()
        if not psp_entry:
            continue
        tag = f"g{int(r['group']):02d}_s{int(r['scene']):03d}"
        rows = [e for e in ent if tag in e['event_tags'].split(',')]
        if len(rows) != 1:
            missing.append((r['group'], r['scene'], 'entry_rows=%d' % len(rows)))
            continue
        e = rows[0]
        if e['action'] == 'SYNC_PS':
            if int(e['desired_track']) != int(psp_entry):
                wrong.append((r['group'], r['scene'], psp_entry, e['desired_track']))
        elif e['action'] == 'SKIP_PC_ENTRY':
            # The three shared-entry rows were checked by actual PC capture
            # (6:32/6:37 and 10:7/10:16/10:8/10:15).  Do not guess here.
            pass
        elif e['action'] == 'CONFLICT':
            # 0102/161 also covers PC-only 6:21; 6:3 is correct via the PC cue.
            pass
        else:
            wrong.append((r['group'], r['scene'], psp_entry, e['action']))
    check(not missing, 'every PSP-matched scene maps to exactly one runtime entry row (%d bad)' % len(missing))
    check(not wrong, 'every SYNC_PS entry matches the measured PSP entry (%d bad)' % len(wrong))
    if wrong:
        for w in wrong[:30]:
            lines.append('  wrong ' + str(w))
    cert = [r for r in base if r['psp_entry'].strip()]
    check(len(cert) == 330, 'certifiable PSP entries=330 (got %d)' % len(cert))
    note('331 matched scenes; 330 have a confident PSP entry; 6:11 is unknown_psp.')

    # --- 2. source/runtime table shape -----------------------------------
    check(len(special_rows) == 255, 'psp_bgm_entry_sync rows=255 (got %d)' % len(special_rows))
    from collections import Counter
    ac = Counter(r['action'] for r in special_rows)
    check(ac['SYNC_PS'] == 252 and ac['SKIP_PC_ENTRY'] == 3,
          'override actions: %s' % dict(ac))
    check(len(ent) == 345, 'runtime entry rows=345 (got %d)' % len(ent))
    check(sum(1 for r in ent if r['action'] == 'SKIP_PC_ENTRY') == 3,
          'runtime entry SKIP_PC_ENTRY=3')
    check(sum(1 for r in ent if r['confidence'] == 'psp_audio_measured') == 255,
          'runtime entry rows with psp_audio_measured=255')

    # Rows not named by the override (PC-only + 0102/161 + 6:11) must be
    # byte-for-byte identical to the pre-fix table.
    ovkeys = {(str(int(r['chapter'])), int(r['entry_rec'])) for r in special_rows}
    bmap = {(r['chapter'], r['rec']): r for r in backup_ent}
    untouched = [r for r in ent if (str(int(r['chapter'])), int(r['rec'])) not in ovkeys]
    changed_untouched = [r for r in untouched
                         if bmap.get((r['chapter'], r['rec'])) != r]
    check(not changed_untouched,
          '90 rows outside the PSP override are unchanged (changed=%d)' % len(changed_untouched))

    # override table: all historical event rows must be unchanged.  The only
    # additions are the four PSP-audio early prologue suppressions.
    b_ov = read_tsv(os.path.join(BACKUP, '_analysis__bgm_runtime_override.tsv'))
    n_ov = read_tsv(os.path.join(AN, 'bgm_runtime_override.tsv'))
    bm = {(r['chapter'], r['pc_ip']): r for r in b_ov}
    nm = {(r['chapter'], r['pc_ip']): r for r in n_ov}
    changed_ov = [k for k, v in bm.items() if nm.get(k) != v]
    added_ov = {k: nm[k] for k in nm if k not in bm}
    want_added = {('1000', '2136'), ('1000', '6612'),
                  ('1000', '7732'), ('1000', '8204')}
    check(not changed_ov and set(added_ov) == want_added and
          all(v['action'] == 'SUPPRESS_PC' for v in added_ov.values()),
          'bgm_runtime_override.tsv: 1001 old rows unchanged + 4 early '
          'prologue SUPPRESS_PC rows')

    # inject override and remap table
    inj = read_tsv(os.path.join(AN, 'bgm_runtime_inject.tsv'))
    inj_hit = [r for r in inj if r['chapter'] == '0507' and r['rec'] == '1177'
               and r['ps_cmd_pos'] == '14195']
    check(len(inj_hit) == 1 and inj_hit[0]['track'] == '6',
          'runtime inject 0507/1177/14195 track=6')
    b_inj = read_tsv(os.path.join(BACKUP, '_analysis__bgm_runtime_inject.tsv'))
    bmap = {(r['chapter'], r['rec'], r['ps_cmd_pos']): r for r in b_inj}
    psp_sync = read_tsv(os.path.join(AN, 'psp_bgm_prologue_sync.tsv'))
    psp_keys = {(str(int(r['chapter'])), int(r['rec']), r['mode']): r
                for r in psp_sync}
    bad_shift = []
    n_mode0 = 0
    n_psp_sync = 0
    for r in inj:
        k = (r['chapter'], r['rec'], r['ps_cmd_pos'])
        b = bmap.get(k)
        pk = (r['chapter'], int(r['rec']), r['mode'])
        if pk in psp_keys:
            # Early prologue cues measured from PSP audio; these are additions
            # (not raw PS field indexes) and are verified against their source.
            n_psp_sync += 1
            if r['track'] != psp_keys[pk]['track']:
                bad_shift.append((k, 'psp_sync', r['track']))
            continue
        if r['mode'] == '0':
            n_mode0 += 1
            if b is None or int(r['track']) != int(b['track']) + 1:
                bad_shift.append((k, None if b is None else b['track'], r['track']))
        elif r['mode'] == '2':
            if b is None or r['track'] != b['track']:
                bad_shift.append((k, None if b is None else b['track'], r['track']))
    check(n_mode0 == 225, 'runtime inject mode0 rows=225 (got %d)' % n_mode0)
    check(n_psp_sync == 3, 'PSP-audio prologue sync rows=3 (got %d)' % n_psp_sync)
    check(not bad_shift,
          'all mode0 play inject tracks = raw PS field +1, stops unchanged; '
          'PSP-audio prologue rows match their source (%d bad)' % len(bad_shift))
    sync_tracks = {(int(r['rec']), r['mode']): r['track'] for r in psp_sync}
    check(sync_tracks.get((4, '0')) == '1' and sync_tracks.get((11, '2')) == '0'
          and sync_tracks.get((13, '0')) == '9',
          'prologue sync has rec4 track1, rec11 stop, rec13 track9')
    rain_inj = [r for r in inj if r['chapter'] == '0304' and r['rec'] == '631'
                and r['ps_cmd_pos'] == '7109']
    check(len(rain_inj) == 1 and rain_inj[0]['track'] == '24',
          'runtime inject 0304/631/7109 track=24')
    remap = read_tsv(os.path.join(AN, 'bgm_runtime_pc_remap.tsv'))
    check(len(remap) == 46, 'runtime PC remap rows=46 (got %d)' % len(remap))
    rmap = {(r['chapter'], r['pc_ip']): r for r in remap}
    check(rmap.get(('102', '279504'), {}).get('to_track') == '27',
          'runtime PC remap 0102/279504 -> 27')
    check(rmap.get(('102', '11388'), {}).get('to_track') == '26',
          'runtime PC remap 0102/11388 -> 26 (scene 6:1 entry cue)')

    # --- 3. real PC verification scenes -----------------------------------
    av_path = os.path.join(REP, 'bgm_entry_fix_actual_verification.tsv')
    if os.path.exists(av_path):
        av = read_tsv(av_path)
        want_keys = {'1:1', '1:2', '6:10', '6:32', '6:36', '6:37',
                     '10:7', '10:8', '10:15', '10:16', '15:19'}
        check(len(av) == 11 and {r['key'] for r in av} == want_keys,
              'actual verification table has the 11 expected scenes (%d rows)' % len(av))
        bad = [r for r in av if r['entry_ok'] != 'True']
        check(not bad, 'all 11 actual scenes have entry_ok=True (%d bad)' % len(bad))
        for r in av:
            if r['entry_ok'] != 'True':
                lines.append('  bad ' + str(r))
        seq_ok = sum(1 for r in av if r['pc_play_after'] == r['psp_play'])
        note('of the 11 verified scenes, %d also have an equal whole-scene play sequence; '
             'entry-only verification does not require sequence equality.' % seq_ok)
    else:
        check(False, 'missing actual verification table: %s' % av_path)

    # --- 4. DLL and startup evidence -------------------------------------
    def sha(p):
        return hashlib.sha256(open(p, 'rb').read()).hexdigest().upper()
    root_dll = os.path.join(ROOT, 'JPVoice.dll')
    out_dll = os.path.join(ROOT, '_jp', 'out', 'JPVoice.dll')
    check(os.path.exists(root_dll) and os.path.exists(out_dll) and
          sha(root_dll) == sha(out_dll),
          'root JPVoice.dll == _jp/out/JPVoice.dll (sha256 %s)' %
          (sha(root_dll) if os.path.exists(root_dll) else 'MISSING'))
    ev = os.path.join(REP, 'bgmfix_startup_evidence.txt')
    if os.path.exists(ev):
        s = open(ev, encoding='utf-8', errors='replace').read()
        check('remap=46' in s and 'entry=345' in s,
              'startup evidence shows remap=46 and entry=345')
    else:
        check(False, 'missing startup evidence: %s' % ev)

    # --- 5. scope / not-yet-done -----------------------------------------
    new_detail = os.path.join(REP, 'bgm_detail_bgmfix_pc_test.tsv')
    if os.path.exists(new_detail):
        nd = read_tsv(new_detail)
        check(len(nd) == 331, 'full bgmfix detail rows=331')
        note('full 331 PC recapture detail present; rerun make_report_all.py to refresh main report.')
    else:
        note('full 331 PC recapture detail is not present; this verification uses the '
             'table audit + 11 real scenes, and the main report BGM table remains the pre-fix baseline.')

    lines.insert(0, 'BGM entry-sync fix verification ' + time.strftime('%Y-%m-%d %H:%M:%S'))
    all_ok = ok
    if all_ok:
        lines.append('RESULT: OK (table audit + 11 real PC scenes; full 331 recapture pending)')
    else:
        lines.append('RESULT: FAIL (table audit + real scenes)')
    out = os.path.join(BASE, 'verify_bgmfix.txt')
    open(out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print('wrote', out)
    return 0 if all_ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
