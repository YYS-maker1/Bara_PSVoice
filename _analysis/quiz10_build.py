# -*- coding: utf-8 -*-
r"""quiz10_build.py — rebuild the voice quiz against the real PSP VMC.

The old quiz9 PS side came from the PS2 scripts.  Its PC-to-PS2 line mapping is
often useful, but the voice IDs are PS2 IDs.  quiz10 keeps the observed PC-side
lines and:

  * builds the PS side from `_analysis/psp_pairs.tsv` (PSP VMC display lines and
    PSP voice IDs);
  * keeps PC lines that already had a voice in the PC release / real PC run as
    native (no patch voice);
  * maps the confirmed quiz9 PC->PS2 answers onto the corresponding PSP lines by
    text/order and writes the PSP voice ID;
  * fills any remaining non-native voiced candidates from a fresh PC->PSP
    context alignment;
  * writes `_analysis/quiz10/*.html`, `prefill.tsv`, and prefilled
    `_answer/quiz10/scene10_*.tsv` (same columns as quiz9).

The HTML page is the review UI; the answer TSV is also directly usable by
`build_recvoice_quiz10.py`.
"""
import argparse
import collections
import csv
import difflib
import json
import os
import re
import sys
import unicodedata

sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
A = os.path.join(ROOT, '_analysis')
Q9 = os.path.join(A, 'quiz9')
Q10 = os.path.join(A, 'quiz10')
ANS9 = os.path.join(ROOT, '_answer', 'quiz9')
ANS10 = os.path.join(ROOT, '_answer', 'quiz10')
PSP_PAIRS = os.path.join(A, 'psp_pairs.tsv')
SCENE_LINES = os.path.join(A, 'quiz9_all_obs', 'scene_lines.tsv')
VOICE_DETAIL = os.path.join(A, 'pc_psp_test', 'reports',
                            'voice_detail_all_pc_test.tsv')
OLD_EXPECTED = os.path.join(A, 'pc_psp_test', 'quiz9_expected_voice.tsv')
MANIFEST = os.path.join(A, 'pc_psp_test', 'manifest.tsv')
RES = re.compile(r'^(bg|ta|sc|ev|se|m2/|jy|ju|ka)')


def norm_text(s):
    s = unicodedata.normalize('NFKC', s or '')
    s = s.replace('\r', '').replace('\n', '').replace('\u3000', ' ')
    return re.sub(r'\s+', '', s)


def load_html(lb):
    p = os.path.join(Q9, lb + '.html')
    s = open(p, encoding='utf-8').read()
    m = re.search(r'const DATA\s*=\s*', s)
    d, end = json.JSONDecoder().raw_decode(s[m.end():])
    return d, s, m, end


def psp_ps_lines(ch, qb):
    out = []
    for r in csv.DictReader(open(PSP_PAIRS, encoding='utf-8'), delimiter='\t'):
        if r['file'] != ch:
            continue
        raw = (r['text'] or '').replace('\\n', '\n').strip()
        if not raw or RES.match(raw):
            continue
        sp, body, kind = qb.ps_info(raw)
        if not body:
            continue
        out.append({'rec': int(r['rec']),
                    'vid': (r['voice_id'] or '').strip(),
                    'spk': sp, 'text': body, 'kind': kind,
                    'n': len(out) + 1})
    return out


def voiced_list(ps):
    return [x for x in ps if x.get('vid')]


def align_ps2_psp(ps2, psp):
    """Return ps2_line_n -> psp_line_n for voiced lines.

    SequenceMatcher handles the order and repeated texts; the PS2/PSP scripts
    have almost identical voiced-line sequences.  Most lines are exact
    normalized-text matches, but the PSP script occasionally rewrites a line
    (e.g. 僕 -> ぼく, ヤツ -> 奴, or one shortened phrase).  For the remaining
    lines, the PSP voice id is authoritative: a matching voice id means the
    same recorded audio.  The same-voice fallback recovers those old hits
    without guessing a different voice; if text and voice id both fail, the
    line stays unmapped.
    """
    a = voiced_list(ps2)
    b = voiced_list(psp)
    sm = difflib.SequenceMatcher(None, [norm_text(x['text']) for x in a],
                                 [norm_text(x['text']) for x in b],
                                 autojunk=False)
    out = {}
    for i, j, n in sm.get_matching_blocks():
        for k in range(n):
            out[a[i + k]['n']] = b[j + k]['n']
    by_vid = {}
    for j, x in enumerate(b):
        by_vid.setdefault(x['vid'], []).append((j, x))
    for ia, x in enumerate(a):
        if x['n'] in out:
            continue
        cands = by_vid.get(x['vid'], [])
        if not cands:
            continue
        # The same voice id is the same recorded line.  When the PSP has
        # several occurrences of that voice, prefer the text variant closest
        # to the PS2 line; the index difference only breaks exact ties.
        tx = norm_text(x['text'])

        def score(jc):
            j, c = jc
            r = difflib.SequenceMatcher(None, tx, norm_text(c['text'])).ratio()
            expect = (j / max(1, len(b)) - ia / max(1, len(a)))
            return (r, -abs(expect))

        best = max(cands, key=score)
        out[x['n']] = best[1]['n']
    return out


def read_answers(label):
    p = os.path.join(ANS9, 'scene9_%s.tsv' % label)
    out = {}
    if not os.path.exists(p):
        return out
    for r in csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'):
        try:
            no = int(r['pc_no'])
        except (KeyError, TypeError, ValueError):
            continue
        out[no] = r
    return out


def native_keys(qb):
    """(chapter,rec) keys with a PC-native voice from the real runs."""
    keys = set()
    # actual native voices recorded in the 482-scene run
    if os.path.exists(VOICE_DETAIL):
        for r in csv.DictReader(open(VOICE_DETAIL, encoding='utf-8-sig'),
                                delimiter='\t'):
            if not (r.get('actual_native') or '').strip():
                continue
            try:
                keys.add((int(r['chapter']), int(r['rec'])))
            except (KeyError, TypeError, ValueError):
                pass
    # static observed PC voice ids in the full scene-line ledger
    if os.path.exists(SCENE_LINES):
        for r in csv.DictReader(open(SCENE_LINES, encoding='utf-8'),
                                delimiter='\t'):
            if not ((r.get('pc_vid') or '').strip() or
                    (r.get('avdry_vid') or '').strip()):
                continue
            try:
                keys.add((int(r['chap']), int(r['rec'])))
            except (KeyError, TypeError, ValueError):
                pass
    return keys


def actual_native_by_pc():
    out = {}
    if not os.path.exists(VOICE_DETAIL):
        return out
    for r in csv.DictReader(open(VOICE_DETAIL, encoding='utf-8-sig'),
                            delimiter='\t'):
        if not (r.get('actual_native') or '').strip():
            continue
        try:
            ch = int(r['chapter'])
            no = int(r['pc_no'])
        except (KeyError, TypeError, ValueError):
            continue
        out.setdefault((ch, no), (r['actual_native'] or '').strip())
    return out


def scene_for_no(scenes, no):
    for s in scenes:
        try:
            a = int(s.get('pc_at'))
            b = int(s.get('pc_end'))
        except (TypeError, ValueError):
            continue
        if a <= no < b:
            return (s.get('title') or '', s.get('pair') or '')
    return ('', '')


def load_ps_present():
    """(chapter label, 1-based pc_no) -> this PC scene exists on PSP.

    The old expected sheet supplies the stable group/scene join; the manifest
    supplies ps_has.  This is used only to avoid borrowing a PSP line for a
    PC-only scene in the exact-unique fallback.
    """
    man = {}
    for r in csv.DictReader(open(MANIFEST, encoding='utf-8'), delimiter='\t'):
        man[(r['group_id'], r['scene_idx'])] = (r.get('ps_has') or '') == '1'
    out = {}
    if os.path.exists(OLD_EXPECTED):
        for r in csv.DictReader(open(OLD_EXPECTED, encoding='utf-8'),
                                delimiter='\t'):
            try:
                no = int(r['pc_no'])
            except (KeyError, TypeError, ValueError):
                continue
            g = (r.get('group_id') or '', r.get('scene_idx') or '')
            if g in man:
                out[(r.get('chapter') or '', no)] = man[g]
    return out


def build_chapter(lb, qb, q9, nat_pc, write=True, ps_present=None):
    d, html, m, data_end = load_html(lb)
    if ps_present is None:
        ps_present = load_ps_present()
    pc = [dict(x) for x in d['pc']]
    ps2 = d['ps']
    psp = psp_ps_lines(lb, qb)
    if not psp:
        print('skip no PSP lines', lb)
        return None
    # mark native from actual PC run + old native flags
    ch_int = 1000 if lb == 'op' else int(lb)
    for p in pc:
        no = int(p['no'])
        actual = nat_pc.get((ch_int, no + 1), '')
        if actual:
            p['native'] = True
            p['nvid'] = actual
            p['state'] = 'native'
            p['mapped'] = False
        elif p.get('native'):
            p['state'] = 'native'
            p['mapped'] = False
    ps2_to_psp = align_ps2_psp(ps2, psp)
    # fresh PC->PSP prefill (all PC lines; native/mapped flags already set)
    meta = [{'rec': '', 'chap': 0, 'kind': p.get('kind', 'nar')} for p in pc]
    pre_auto, stat, why = q9.build_pre(psp, pc, meta, lb)
    # keep only targets that are voiced in PSP
    by_n = {x['n']: x for x in psp}
    pre = {k: v for k, v in pre_auto.items()
           if v and by_n.get(int(v[0]), {}).get('vid')}
    # overlay confirmed quiz9 answers (PC -> PS2 -> PSP)
    ans = read_answers(lb)
    old_hit = old_miss = 0
    for no, a in ans.items():
        if not (a.get('ps_num') or '').strip():
            continue
        if no < 1 or no > len(pc):
            continue
        p = pc[no - 1]
        if p.get('native'):
            continue
        # quiz9 sometimes contained answer rows for narration.  The PSP voice
        # lines are spoken lines, so a narration row is never a valid target.
        if p.get('kind') not in ('line', 'psych'):
            continue
        try:
            psn2 = int(a['ps_num'])
        except (KeyError, TypeError, ValueError):
            continue
        psn = ps2_to_psp.get(psn2)
        if psn and by_n.get(psn, {}).get('vid'):
            pre[str(no - 1)] = [psn, 1.0]
            old_hit += 1
        else:
            old_miss += 1
    # drop any native target
    for p in pc:
        if p.get('native'):
            pre.pop(str(int(p['no'])), None)
    # quiz9's hand-written 0102 table stores PS2 line numbers and also covers
    # narration/natively-voiced lines.  A narration line is never a PSP voice
    # target, so a manual target must not leak into quiz10 that way.
    for p in pc:
        if p.get('kind') not in ('line', 'psych'):
            pre.pop(str(int(p['no'])), None)
    # Exact-unique PSP fallback.  The old quiz9 matcher was deliberately
    # conservative: a line with unique text but weak surrounding anchors was
    # left blank.  For the PSP release we can fill those when the whole line
    # text is unique among PC lines and among voiced PSP lines in the chapter,
    # and the PC scene has a PSP counterpart.  This is much stricter than the
    # normal context matcher and does not touch duplicate/short lines.
    pc_text_count = collections.Counter(norm_text(p.get('text', '')) for p in pc)
    psp_voiced = voiced_list(psp)
    psp_text_count = collections.Counter(norm_text(s['text']) for s in psp_voiced)
    psp_by_text = collections.defaultdict(list)
    for s in psp_voiced:
        psp_by_text[norm_text(s['text'])].append(s)
    used_ps = {int(v[0]) for v in pre.values() if v}
    exact_unique = 0
    for p in pc:
        if p.get('native') or p.get('kind') not in ('line', 'psych'):
            continue
        key = str(int(p['no']))
        if key in pre:
            continue
        k = norm_text(p.get('text', ''))
        if not k:
            continue
        if pc_text_count.get(k) != 1 or psp_text_count.get(k) != 1:
            continue
        if not ps_present.get((lb, int(p['no']) + 1), False):
            continue
        s = psp_by_text[k][0]
        if int(s['n']) in used_ps:
            continue
        pre[key] = [s['n'], 0.95]
        used_ps.add(int(s['n']))
        exact_unique += 1
    stat['exact_unique'] = exact_unique
    # scene ranges for answers/HTML
    scenes = d.get('scenes') or []
    if scenes:
        scenes = [dict(x) for x in scenes]
        scenes[0]['ps_end'] = len(psp)
        scenes[0]['ps_at'] = 0
        scenes[0]['ps_title'] = 'PSP VMC'
    if not write:
        return {'lb': lb, 'pc': len(pc), 'ps': len(psp),
                'ps_voiced': len(voiced_list(psp)),
                'native': sum(1 for p in pc if p.get('native')),
                'mapped': sum(1 for p in pc if p.get('mapped')),
                'pre': len(pre), 'old_hit': old_hit,
                'old_miss': old_miss, 'stat': dict(stat)}
    # HTML DATA
    nd = dict(d)
    nd['ps'] = psp
    nd['pc'] = pc
    nd['pre'] = pre
    nd['scenes'] = scenes
    nd['quiz'] = 'quiz10'
    os.makedirs(Q10, exist_ok=True)
    js = json.dumps(nd, ensure_ascii=False)
    s = html[:m.end()] + js + html[m.end() + data_end:]
    s = s.replace('const KEY = "quiz9:" + DATA.chapter;',
                  'const KEY = "quiz10:" + DATA.chapter;')
    s = s.replace('a.download = "scene9_" + DATA.chapter + ".tsv";',
                  'a.download = "scene10_" + DATA.chapter + ".tsv";')
    s = s.replace('quiz9', 'quiz10').replace('quiz6', 'PSP-VMC')
    open(os.path.join(Q10, lb + '.html'), 'w', encoding='utf-8',
         newline='\n').write(s)
    # prefill report / answers
    os.makedirs(ANS10, exist_ok=True)
    ans_path = os.path.join(ANS10, 'scene10_%s.tsv' % lb)
    with open(ans_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('chapter\tscene\tpair\tpc_no\tpc_text\tps_num\tps_rec\t'
                'ps_vid\tps_text\tscore\tspeaker\n')
        for p in pc:
            if not p.get('mapped'):
                continue
            no = int(p['no'])
            scene, pair = scene_for_no(scenes, no)
            v = pre.get(str(no))
            if v:
                ps = by_n.get(int(v[0]), {})
                ps_num = str(ps.get('n', ''))
                ps_rec = str(ps.get('rec', ''))
                ps_vid = ps.get('vid', '')
                ps_text = ps.get('text', '')
                score = '%.2f' % float(v[1])
            else:
                ps_num = ps_rec = ps_vid = ps_text = ''
                score = ''
            row = [lb, scene, pair, str(no + 1), p.get('text', ''),
                   ps_num, ps_rec, ps_vid, ps_text, score, p.get('spk', '')]
            f.write('\t'.join(x.replace('\t', ' ').replace('\n', ' ')
                              for x in row) + '\n')
    # prefill.tsv for audit and for recvoice builder
    rec_by_no = {}
    try:
        chk = 1000 if lb == 'op' else int(lb)
        for r in csv.DictReader(open(SCENE_LINES, encoding='utf-8'),
                                delimiter='\t'):
            try:
                if int(r['chap']) != chk:
                    continue
                rec_by_no[int(r['pc_no'])] = r['rec']
            except (KeyError, TypeError, ValueError):
                pass
    except OSError:
        pass
    with open(os.path.join(Q10, 'prefill_%s.tsv' % lb), 'w', encoding='utf-8',
              newline='\n') as f:
        f.write('chapter\tscene\tpair\tpc_no\trec\tkind\tspeaker\ttext\t'
                'native\tactual_native\tps_num\tps_rec\tps_vid\tps_text\t'
                'score\tsource\n')
        for p in pc:
            no = int(p['no'])
            scene, pair = scene_for_no(scenes, no)
            v = pre.get(str(no))
            if p.get('native'):
                src = 'native'
            elif v:
                src = 'psp'
            elif p.get('mapped'):
                src = 'blank'
            else:
                src = 'nonline'
            ps = by_n.get(int(v[0]), {}) if v else {}
            actual = nat_pc.get((ch_int, no + 1), '')
            row = [lb, scene, pair, str(no + 1),
                   rec_by_no.get(no + 1, ''), p.get('kind', ''),
                   p.get('spk', ''), p.get('text', ''), '1' if p.get('native') else '0',
                   actual, str(ps.get('n', '')), str(ps.get('rec', '')),
                   ps.get('vid', ''), ps.get('text', ''),
                   ('%.2f' % float(v[1])) if v else '', src]
            f.write('\t'.join(x.replace('\t', ' ').replace('\n', ' ')
                              for x in row) + '\n')
    return {'lb': lb, 'pc': len(pc), 'ps': len(psp),
            'ps_voiced': len(voiced_list(psp)),
            'native': sum(1 for p in pc if p.get('native')),
            'mapped': sum(1 for p in pc if p.get('mapped')),
            'pre': len(pre), 'old_hit': old_hit,
            'old_miss': old_miss, 'stat': dict(stat)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--only', nargs='*')
    a = ap.parse_args()
    sys.path.insert(0, A)
    import quiz9_build as q9
    import quiz_build as qb
    nat_pc = actual_native_by_pc()
    ps_present = load_ps_present()
    labels = ['op'] + ['%04d' % x for x in (102, 103, 104, 105, 106, 107,
                                            304, 305, 306, 307, 405, 406, 407,
                                            506, 507, 607)]
    if a.only:
        labels = [x for x in labels if x in set(a.only)]
    rows = []
    for lb in labels:
        r = build_chapter(lb, qb, q9, nat_pc, write=not a.dry,
                          ps_present=ps_present)
        if not r:
            continue
        rows.append(r)
        print('%-5s pc=%4d ps=%4d voiced=%4d native=%4d mapped=%4d pre=%4d '
              'old_hit=%4d old_miss=%4d' % (
                  r['lb'], r['pc'], r['ps'], r['ps_voiced'], r['native'],
                  r['mapped'], r['pre'], r['old_hit'], r['old_miss']))
    if not a.dry:
        # manifest + a small index
        os.makedirs(Q10, exist_ok=True)
        # The recvoice/map builders consume one combined audit file.  Rebuild it
        # from the per-chapter files so it cannot silently keep an older build.
        if not a.only:
            combined = os.path.join(Q10, 'prefill.tsv')
            with open(combined, 'w', encoding='utf-8', newline='\n') as f:
                f.write('chapter\tscene\tpair\tpc_no\trec\tkind\tspeaker\ttext\t'
                        'native\tactual_native\tps_num\tps_rec\tps_vid\tps_text\t'
                        'score\tsource\n')
                for lb in labels:
                    p = os.path.join(Q10, 'prefill_%s.tsv' % lb)
                    if not os.path.exists(p):
                        continue
                    with open(p, encoding='utf-8') as g:
                        next(g, None)
                        f.write(g.read())
        with open(os.path.join(Q10, 'manifest.tsv'), 'w', encoding='utf-8',
                  newline='\n') as f:
            f.write('chapter\tpc\tps\tps_voiced\tnative\tmapped\tpre\t'
                    'old_hit\told_miss\n')
            for r in rows:
                f.write('%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n' % (
                    r['lb'], r['pc'], r['ps'], r['ps_voiced'], r['native'],
                    r['mapped'], r['pre'], r['old_hit'], r['old_miss']))
        # native keys file for recvoice builder
        nk = native_keys(qb)
        with open(os.path.join(Q10, 'native_keys.tsv'), 'w', encoding='utf-8',
                  newline='\n') as f:
            f.write('chapter\trec\n')
            for ch, rec in sorted(nk):
                f.write('%d\t%d\n' % (ch, rec))
        # index page
        body = '\n'.join(
            '<tr><td><a href="%s.html">%s</a></td><td>%d</td><td>%d</td>'
            '<td>%d</td><td>%d</td><td>%d</td><td>%d</td></tr>' % (
                r['lb'], r['lb'], r['pc'], r['ps'], r['ps_voiced'],
                r['native'], r['mapped'], r['pre']) for r in rows)
        h = ('<!doctype html><html lang="zh"><head><meta charset="utf-8">'
             '<title>问卷 quiz10（PSP VMC 预填）</title>'
             '<style>body{font:14px/1.7 system-ui,"Microsoft YaHei",sans-serif;'
             'margin:24px;background:#f5f7fa}table{border-collapse:collapse;'
             'background:#fff}th,td{border:1px solid #dde3ea;padding:6px 10px}'
             'th{background:#f0f3f7}a{color:#2563eb}small{color:#666}'
             '.note{background:#fff8e1;border:1px solid #f0d78c;padding:8px 12px;'
             'border-radius:6px}</style></head><body>'
             '<h1 style="font-size:17px">问卷 quiz10（PSP VMC 预填）</h1>'
             '<p class="note">PS 侧来自 <code>psp_pairs.tsv</code>（PSP VMC 实际台词和 voice id）；'
             'PC 侧是实机观测台词。已有 PC 原声的行标为 native（不填、不覆盖）；'
             '其余行预填 PSP voice id。导出文件名 <code>scene10_&lt;章&gt;.tsv</code>。</p>'
             '<table><thead><tr><th>章</th><th>PC 行</th><th>PS 行</th><th>PS 有声</th>'
             '<th>PC 原生</th><th>待填</th><th>已预填</th></tr></thead><tbody>'
             '%s</tbody></table></body></html>') % body
        open(os.path.join(Q10, 'index.html'), 'w', encoding='utf-8',
             newline='\n').write(h)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
