# -*- coding: utf-8 -*-
"""Aggregate the full 482-scene quiz10 comparison into a markdown report.

Reads the two comparison summaries produced from the final all_pc_quiz10 run:
  reports/voice_summary_all_pc_quiz10_quiz10.tsv  (primary, quiz10 expected)
  reports/voice_summary_all_pc_quiz10_quiz9.tsv   (historical quiz9 expected)
and writes:
  _analysis/pc_psp_test/报告_quiz10全量验证.md
  _analysis/pc_psp_test/voice_residual_all_pc_quiz10.tsv
  _analysis/pc_psp_test/voice_residual_all_pc_quiz10_quiz9.tsv
"""
import argparse
import collections
import csv
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
BASE = os.path.join(ROOT, '_analysis', 'pc_psp_test')
REPORTS = os.path.join(BASE, 'reports')
MANIFEST = os.path.join(BASE, 'manifest.tsv')
RUN = 'all_pc_quiz10'
SUM10 = os.path.join(REPORTS, 'voice_summary_%s_quiz10.tsv' % RUN)
SUM9 = os.path.join(REPORTS, 'voice_summary_%s_quiz9.tsv' % RUN)
OUT_MD = os.path.join(BASE, '报告_quiz10全量验证.md')
RES10 = os.path.join(BASE, 'voice_residual_%s.tsv' % RUN)
RES9 = os.path.join(BASE, 'voice_residual_%s_quiz9.tsv' % RUN)
FIELDS9 = ['group_id', 'group_name', 'scene_idx', 'scene_title', 'ps_has',
           'expected_rows', 'expected_voiced', 'ok', 'ok_native', 'mismatch',
           'no_rec', 'expected_blank', 'extra_patch_rec', 'seq_equal',
           'seq_status', 'seq_missing', 'seq_extra', 'seq_replace_exp',
           'seq_ops']
FIELDS10 = ['group_id', 'group_name', 'scene_idx', 'scene_title', 'ps_has',
            'expected_rows', 'expected_voiced', 'ok', 'ok_native', 'mismatch',
            'no_rec', 'expected_blank', 'native_rows', 'native_ok',
            'native_silent', 'native_patch_violation', 'unexpected_patch',
            'extra_patch_rec', 'seq_equal', 'seq_status', 'seq_missing',
            'seq_extra', 'seq_replace_exp', 'seq_ops']


def load(path):
    if not os.path.exists(path):
        return []
    return list(csv.DictReader(open(path, encoding='utf-8'), delimiter='\t'))


def gi(r, k, d=0):
    try:
        return int(r.get(k, d) or 0)
    except (TypeError, ValueError):
        return d


def manifest_map():
    out = {}
    for r in csv.DictReader(open(MANIFEST, encoding='utf-8'), delimiter='\t'):
        out[(r['group_id'], r['scene_idx'])] = r
    return out


def enrich(rows, man, kind):
    out = []
    for r in rows:
        d = dict(r)
        m = man.get((r['group_id'], r['scene_idx']), {})
        d['ps_has'] = m.get('ps_has', '?')
        if 'expected_rows' not in d:
            d['expected_rows'] = d.get('quiz9_rows', '0')
        if 'expected_rows' not in d and 'quiz9_rows' in d:
            d['expected_rows'] = d['quiz9_rows']
        out.append(d)
    return out


def agg(rows, split=None):
    c = collections.Counter()
    for r in rows:
        if split is not None and r.get('ps_has') != split:
            continue
        c['scenes'] += 1
        for k in ('expected_rows', 'expected_voiced', 'ok', 'ok_native',
                  'mismatch', 'no_rec', 'expected_blank', 'native_rows',
                  'native_ok', 'native_silent', 'native_patch_violation',
                  'unexpected_patch', 'extra_patch_rec', 'seq_equal',
                  'seq_missing', 'seq_extra', 'seq_replace_exp'):
            c[k] += gi(r, k)
        if r.get('seq_status') not in ('no_quiz9', 'no_expected'):
            c['comparable'] += 1
        if gi(r, 'native_patch_violation'):
            c['native_violation_scenes'] += 1
    return c


def residual(rows, fields):
    out = []
    for r in rows:
        if gi(r, 'seq_equal') and not gi(r, 'native_patch_violation'):
            continue
        out.append({k: r.get(k, '') for k in fields})
    return out


def write_tsv(path, fields, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter='\t',
                           lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, '') for k in fields})


def table(rows, split=None):
    s = '| 组 | 场数 | 可比 | seq_equal | target | ok | 缺/多/replace | native / 违规 |\n'
    s += '|---|---:|---:|---:|---:|---:|---|---:|\n'
    for gid in sorted({r['group_id'] for r in rows}, key=int):
        gr = [r for r in rows if r['group_id'] == gid]
        a = agg(gr, split)
        name = gr[0].get('group_name', '')
        seq = '%d/%d' % (a['seq_equal'], a['comparable'])
        tgt = '%d' % a['expected_voiced']
        okv = '%d/%d' % (a['ok'] + a['ok_native'], a['expected_voiced'])
        miss = '%d/%d/%d' % (a['seq_missing'], a['seq_extra'],
                             a['seq_replace_exp'])
        nat = '%d/%d' % (a['native_rows'], a['native_patch_violation'])
        s += '| %s %s | %d | %d | %s | %s | %s | %s | %s |\n' % (
            gid, name, a['scenes'], a['comparable'], seq, tgt, okv, miss, nat)
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--status', default='')
    a = ap.parse_args()
    man = manifest_map()
    r10 = enrich(load(SUM10), man, 10)
    r9 = enrich(load(SUM9), man, 9)
    status = a.status.strip()
    if not status:
        if len(r10) >= 482:
            status = 'COMPLETE'
        else:
            status = 'IN PROGRESS (%d/482 scenes)' % len(r10)
    a10 = agg(r10)
    a9 = agg(r9)
    a10ps = agg(r10, '1')
    a10pc = agg(r10, '0')
    a9ps = agg(r9, '1')
    a9pc = agg(r9, '0')
    res10 = residual(r10, FIELDS10)
    res9 = residual(r9, FIELDS9)
    write_tsv(RES10, FIELDS10, res10)
    write_tsv(RES9, FIELDS9, res9)

    lines = []
    lines.append('# quiz10 全量 482 场语音对比验证\n')
    lines.append('运行：`%s`；状态：**%s**\n' % (RUN, status))
    lines.append('对比脚本：`compare_voice_quiz10.py`（quiz10 主对比）与 '
                 '`compare_voice.py`（quiz9 历史基线）。\n')
    lines.append('期望表：`quiz10_expected_voice.tsv`（482 场 / 63,867 行 / '
                 '10,801 目标 / 10,524 native）。\n')
    lines.append('\n## 1. 总量\n')
    lines.append('| 指标 | quiz10 期望（主） | quiz9 基线（历史） |\n')
    lines.append('|---|---:|---:|\n')
    for label, key in [
        ('场数', 'scenes'), ('可比场次', 'comparable'),
        ('seq_equal 场次', 'seq_equal'), ('expected_voiced', 'expected_voiced'),
        ('ok+ok_native', None), ('mismatch', 'mismatch'), ('no_rec', 'no_rec'),
        ('原生行', 'native_rows'), ('原生 AV-PLAY 违规', 'native_patch_violation'),
        ('missing', 'seq_missing'), ('extra', 'seq_extra'),
        ('replace_exp', 'seq_replace_exp'), ('extra_patch_rec', 'extra_patch_rec'),
    ]:
        if key is None:
            v10 = a10['ok'] + a10['ok_native']
            v9 = a9['ok'] + a9['ok_native']
        else:
            v10, v9 = a10[key], a9[key]
        lines.append('| %s | %d | %d |\n' % (label, v10, v9))
    lines.append('\nPSP 对应 / PC-only 拆分：\n')
    lines.append('| 类别 | 场数 | 可比 | seq_equal | target | native/违规 |\n')
    lines.append('|---|---:|---:|---:|---:|---:|\n')
    for label, a in [('PSP 对应', a10ps), ('PC-only', a10pc)]:
        lines.append('| quiz10 %s | %d | %d | %d | %d/%d | %d/%d |\n' % (
            label, a['scenes'], a['comparable'], a['seq_equal'],
            a['ok'] + a['ok_native'], a['expected_voiced'],
            a['native_rows'], a['native_patch_violation']))
    for label, a in [('PSP 对应', a9ps), ('PC-only', a9pc)]:
        lines.append('| quiz9 %s | %d | %d | %d | %d/%d | - |\n' % (
            label, a['scenes'], a['comparable'], a['seq_equal'],
            a['ok'] + a['ok_native'], a['expected_voiced']))
    lines.append('\n## 2. quiz10 分组\n')
    lines.append(table(r10))
    if r9:
        lines.append('\n## 3. quiz9 历史基线分组（仅供对照；native 行按新策略不再补音）\n')
        lines.append(table(r9))
    lines.append('\n## 4. 残余\n')
    lines.append('- quiz10 非 seq_equal 或 native 违规场次：**%d** 场；'
                 '明细 `voice_residual_all_pc_quiz10.tsv`。\n' % len(res10))
    lines.append('- quiz9 非 seq_equal 场次：**%d** 场；'
                 '明细 `voice_residual_all_pc_quiz10_quiz9.tsv`。\n' % len(res9))
    if res10:
        lines.append('\nquiz10 残余场次（前 40）：\n')
        lines.append('| 组:场 | 标题 | target | native 违规 | seq_status | ops |\n')
        lines.append('|---|---|---:|---:|---|---|\n')
        for r in res10[:40]:
            ops = (r.get('seq_ops') or '').replace('|', '/')[:240]
            lines.append('| %s:%s | %s | %s/%s | %s | %s | %s |\n' % (
                r['group_id'], r['scene_idx'], r.get('scene_title', ''),
                int(r.get('ok', 0)) + int(r.get('ok_native', 0)),
                r.get('expected_voiced', ''), r.get('native_patch_violation', ''),
                r.get('seq_status', ''), ops))
    lines.append('\n## 5. 说明\n')
    lines.append('- quiz10 期望表包含全部 482 场的 PC 行（native 行也计入 expected_blank）；'
                 'quiz10 主对比中 native 行不计入 target，并单独统计 AV-PLAY 违规。\n')
    lines.append('- quiz9 基线是旧 PS2/quiz9 目标；新原生策略下，原本 native 的行按设计'
                 '不再播放，因此 quiz9 的 seq_equal 会天然低于旧基线，不能用它判断新策略错误。\n')
    lines.append('- `mismatch` / `extra_patch_rec` 是按场景 `rec` 对齐的逐行统计；同一句台词在'
                 '不同分支可能落在不同的 `rec`。此时即使该分支实际播放的是正确的 PSP voice，'
                 '也会在旧分支的期望行上出现 mismatch / extra_patch_rec。真正按听感比较的是'
                 ' `seq_missing` / `seq_extra` / `seq_replace_exp` 与实际 `AV-PLAY` 语音序列。\n')
    lines.append('- `native_ok` / `native_silent` 都表示该 native 行没有 AV-PLAY；只有 '
                 '`native_patch_violation` 才是违反原生策略。\n')
    lines.append('- 预填覆盖审计（`_analysis/quiz10/coverage_summary.tsv`）：活动写真目标 '
                 '10,801；可经 recvoice 播放 10,736，`recvoice` 冲突写 `-` 52（32 '
                 'rec_conflict / 12 native_key / 8 x_shared），无 PC rec 13；'
                 '另有 9 个 mixed rec 键同时有目标分支与留空分支。详见 '
                 '`报告_quiz10语音与原生策略.md`。\n')
    lines.append('- 全量运行最终以 `all_pc_quiz10` 原始日志、`voice_detail_*` 和本报告为准。\n')
    with open(OUT_MD, 'w', encoding='utf-8', newline='\n') as f:
        f.write(''.join(lines))
    print('wrote', OUT_MD)
    print('status', status, 'scenes', len(r10), 'quiz10_seq_equal', a10['seq_equal'],
          'comparable', a10['comparable'], 'native_violation', a10['native_patch_violation'])
    print('residual', len(res10), 'quiz9_residual', len(res9))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
