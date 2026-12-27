# -*- coding: utf-8 -*-
"""Generate the all-scenes Markdown report from the merged TSVs."""
import argparse
import collections
import csv
import os
import time

BASE = os.path.dirname(__file__)
REP = os.path.join(BASE, 'reports')


def read_tsv(path):
    if not os.path.exists(path):
        return []
    return list(csv.DictReader(open(path, encoding='utf-8'), delimiter='\t'))


def cell(v, maxlen=0):
    s = str(v if v is not None else '')
    if maxlen and len(s) > maxlen:
        s = s[:maxlen - 1] + '…'
    # a literal pipe would break the Markdown table
    return s.replace('|', '/')


def num(v):
    try:
        return int(float(v))
    except Exception:
        return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pc-run', default='all_pc_test')
    ap.add_argument('--psp-run', default='all_psp_test')
    ap.add_argument('--bgm-detail', default=os.path.join(REP, 'bgm_detail_all_groups.tsv'))
    ap.add_argument('--voice-summary', default=os.path.join(REP, 'voice_summary_all_pc_test.tsv'))
    ap.add_argument('--out', default=os.path.join(BASE, '报告_全量.md'))
    args = ap.parse_args()
    bgm = read_tsv(args.bgm_detail)
    voice = read_tsv(args.voice_summary)
    psmap = {}
    for r in read_tsv(os.path.join(BASE, 'manifest.tsv')):
        psmap[(r.get('group_id'), r.get('scene_idx'))] = r.get('ps_has')
    lines = ['# PC/PSP 全量活动写真场景 BGM/语音对比报告', '',
             '生成时间：%s' % time.strftime('%Y-%m-%d %H:%M:%S'), '']

    lines += ['## 范围与口径', '',
              '- PC 活动写真场景共 482 场，其中 331 场在 PSP 有对应；151 场 PC-only 不做 PSP 对比。',
              '- BGM：PC 为当前补丁（`newbgm=1`）实际运行日志；PSP 为 PPSSPP 实机录音，按 PC 单 loop BGM 模板识别。',
              '- 语音：PC 实际 `AV-PLAY` 的 voice id 顺序与 quiz9 最终答案的 `ps_vid` 顺序对比。',
              '- 不测试 PS2/PCSX2。', '']

    lines += ['## 总览', '']
    if bgm:
        bc = collections.Counter(r['status'] for r in bgm)
        orig_ok = sum(1 for r in bgm if r.get('orig_seq_ok') == 'True')
        lines += ['- **BGM**：%d 场 PS 对应场景。当前补丁 PC vs PSP：`ok` %d，`entry_mismatch` %d，'
                  '`seq_mismatch` %d，`unknown_psp` %d，`missing_psp` %d。' %
                  (len(bgm), bc['ok'], bc['entry_mismatch'], bc['seq_mismatch'],
                   bc['unknown_psp'], bc['missing_psp'])]
        lines += ['  - 诊断：PC 原脚本 `BGMCALL` 曲目序列（忽略 stop）与 PSP 音轨一致 **%d/%d** 场。' %
                  (orig_ok, len(bgm))]
    else:
        lines += ['- **BGM**：尚无合并明细（等待 PSP 全量/对比）。']
    has_quiz = bool(voice and 'quiz9_rows' in voice[0])
    if voice:
        comparable = [r for r in voice if (not has_quiz) or num(r.get('quiz9_rows')) > 0]
        noq = len(voice) - len(comparable)
        ve = sum(1 for r in comparable if r.get('seq_equal') == '1')
        ex = sum(num(r.get('expected_voiced')) for r in voice)
        an = sum(num(r.get('act_seq_n')) for r in voice)
        ok = sum(num(r.get('ok')) for r in voice)
        ok_native = sum(num(r.get('ok_native')) for r in voice)
        mis = sum(num(r.get('mismatch')) for r in voice)
        no_rec = sum(num(r.get('no_rec')) for r in voice)
        extra = sum(num(r.get('extra_patch_rec')) for r in voice)
        lines += ['- **语音**：%d 场 PC 场景；其中可对比 %d 场（quiz9 有对应行），另有 %d 场 quiz9 无行；'
                  '期望有音 %d 条，实际 `AV-PLAY` %d 条；按 voice id 顺序 **%d/%d 场完全一致**。' %
                  (len(voice), len(comparable), noq, ex, an, ve, len(comparable))]
        lines += ['  - 按 REC2 rec 统计：ok %d、ok_native %d、mismatch %d、no_rec %d、额外补丁 rec %d；'
                  '该口径会被重复文本/跨场景错配误导，权威结果看 `seq_*`。' %
                  (ok, ok_native, mis, no_rec, extra)]
        lines += ['  - 可对比场序列差异合计：缺失 %d 条、额外 %d 条、replace 期望 %d 条；'
                  '单场 `seq_equal` 对“只缺 1 条”也判不完全一致。' % (
                      sum(num(r.get('seq_missing')) for r in comparable),
                      sum(num(r.get('seq_extra')) for r in comparable),
                      sum(num(r.get('seq_replace_exp')) for r in comparable))]
    else:
        lines += ['- **语音**：尚无汇总（等待全量 PC/对比）。']
    lines += ['', '## 分组汇总', '',
              '| PC组 | PC场数 | BGM PS场 | BGM ok | entry | seq | unknown | missing | 原cue匹配 | 语音可对比 | 语音一致 | 语音无quiz9 |',
              '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    bg = collections.defaultdict(lambda: collections.Counter())
    for r in bgm:
        g = num(r['group'])
        c = bg[g]
        c['n'] += 1
        c[r['status']] += 1
        if r.get('orig_seq_ok') == 'True':
            c['orig'] += 1
    vg = collections.defaultdict(lambda: collections.Counter())
    for r in voice:
        g = num(r['group_id'])
        c = vg[g]
        c['n'] += 1
        if has_quiz and num(r.get('quiz9_rows')) == 0:
            c['noq'] += 1
        else:
            c['cmp'] += 1
        if r.get('seq_equal') == '1':
            c['eq'] += 1
    pc_total = collections.defaultdict(int)
    for r in voice:
        pc_total[num(r['group_id'])] += 1
    for g in range(1, 17):
        c = bg[g]
        v = vg[g]
        lines.append('| %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d |' % (
            g, pc_total[g], c['n'], c['ok'], c['entry_mismatch'], c['seq_mismatch'],
            c['unknown_psp'], c['missing_psp'], c['orig'], v['cmp'], v['eq'], v['noq']))

    if voice and psmap:
        def vstats(rows):
            comp = [r for r in rows if (not has_quiz) or num(r.get('quiz9_rows')) > 0]
            return (len(rows), len(comp),
                    sum(1 for r in comp if r.get('seq_equal') == '1'),
                    sum(num(r.get('expected_voiced')) for r in rows),
                    sum(num(r.get('act_seq_n')) for r in rows),
                    sum(num(r.get('seq_missing')) for r in rows),
                    sum(num(r.get('seq_extra')) for r in rows),
                    sum(num(r.get('seq_replace_exp')) for r in rows),
                    len(rows) - len(comp))
        psrows = [r for r in voice if psmap.get((r.get('group_id'), r.get('scene_idx'))) == '1']
        pcrows = [r for r in voice if psmap.get((r.get('group_id'), r.get('scene_idx'))) == '0']
        lines += ['', '## 语音：PS对应 / PC-only', '',
                  '| 范围 | 场数 | quiz9可对比 | voice顺序一致 | 期望有音 | 实际AV-PLAY | 缺 | 多 | replace期望 | quiz9无行 |',
                  '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for label, rows in (('全部', voice), ('PS对应（331 BGM基准）', psrows),
                            ('PC-only（无PSP BGM基准）', pcrows)):
            st = vstats(rows)
            lines.append('| %s | %d | %d | %d | %d | %d | %d | %d | %d | %d |' % (
                label, st[0], st[1], st[2], st[3], st[4], st[5], st[6], st[7], st[8]))

    lines += ['', '## BGM 全量明细（PS 对应场）', '']
    if bgm:
        lines += ['| PC场 | 标题 | PC当前实际 | PC原脚本BGMCALL | PSP实机 track@相对秒 | 判定 | 原cue一致 |',
                  '|---|---|---|---|---|---|---|']
        for r in bgm:
            lines.append('| %s:%s | %s | %s | %s | %s | %s | %s |' % (
                cell(r.get('group')), cell(r.get('scene')), cell(r.get('title'), 40),
                cell(r.get('pc_full'), 200), cell(r.get('pc_orig_full'), 160),
                cell(r.get('psp_runs'), 240), cell(r.get('status')), cell(r.get('orig_seq_ok'))))
    else:
        lines += ['（无 BGM 明细）']

    lines += ['', '## 语音不完全一致的场景', '']
    if voice:
        diff = [r for r in voice
                if r.get('seq_equal') != '1' and r.get('seq_status') != 'no_quiz9']
        noquiz = [r for r in voice if r.get('seq_status') == 'no_quiz9']
        lines += ['共 %d/%d 场（另有 %d 场 quiz9 无对应行，不参与判定）；下表按 `seq_status`、缺口数排序。'
                  '完整逐行差异见 `voice_detail_%s.tsv`。' %
                  (len(diff), len(voice), len(noquiz), args.pc_run), '',
                  '| PC场 | PS对应 | 标题 | 期望条数 | 实际条数 | seq状态 | 缺 | 多 | replace期望 | 差异（截断） |',
                  '|---|---|---|---:|---:|---|---:|---:|---:|---|']
        diff.sort(key=lambda r: (num(r.get('seq_missing')) + num(r.get('seq_extra')),
                                 r.get('seq_status', '')), reverse=True)
        for r in diff:
            ops = (r.get('seq_ops') or '').replace(' || ', '; ').replace('|', '/')
            psflag = psmap.get((r.get('group_id'), r.get('scene_idx')))
            lines.append('| %s:%s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
                cell(r.get('group_id')), cell(r.get('scene_idx')),
                'Y' if psflag == '1' else ('N' if psflag == '0' else '?'),
                cell(r.get('scene_title'), 40),
                cell(r.get('expected_voiced')), cell(r.get('act_seq_n')),
                cell(r.get('seq_status')), cell(r.get('seq_missing')),
                cell(r.get('seq_extra')), cell(r.get('seq_replace_exp')), cell(ops, 300)))
        if noquiz:
            keys = ', '.join('%s:%s' % (r.get('group_id'), r.get('scene_idx')) for r in noquiz)
            lines += ['', 'quiz9 无对应行的场景：' + keys]
    else:
        lines += ['（无语音汇总）']

    lines += ['', '## 重点发现', '']
    lines += ['1. **BGM 入口同步覆盖**：0102 已确认 `bgm_runtime_entry.tsv` 的 PS2 入口同步经常把原本接近 PSP 的 PC 原曲'
              '改成 25 等错误曲目；全量需结合上表逐场复核。',
              '2. **chapter 0407（抱月＆憲実，PC group13）重复文本语音回退**：这些场景原版 PC 本来有原生语音；'
              '补丁对大量重复的 `「…………」` 行把 REC2 回退到 `chap=407 rec=0 vid=nz150001`，'
              '并伴随 `NATSTOP-PREV` 停原声、`AV-PLAY nz150001`。quiz9 期望的是不同的 PS voice id，'
              '因此 group13 的 `seq_equal` 显著偏低。详细核对见交接文档 6.3 节。',
              '3. **原生语音层**：0102 的活动写真语音全部是补丁 `AV-PLAY`；但并非所有组都如此（至少 group13 有原版 '
              '`PC`/`PV` 语音）。本报告语音一致率只比较 `AV-PLAY` 与 quiz9 的 PS voice id，不把原版语音 id 当作期望 id。']
    try:
        ps_comp = [r for r in voice
                   if psmap.get((r.get('group_id'), r.get('scene_idx'))) == '1'
                   and r.get('seq_status') != 'no_quiz9']
        if ps_comp:
            lines += ['4. **PS 对应语音**：%d/%d 场 voice 序列完全一致；缺 %d、多 %d、replace 期望 %d 条。'
                      '较多问题集中在 group1–5、13–16，详见上表与 `voice_detail_all_pc_test.tsv`。' % (
                          sum(1 for r in ps_comp if r.get('seq_equal') == '1'), len(ps_comp),
                          sum(num(r.get('seq_missing')) for r in ps_comp),
                          sum(num(r.get('seq_extra')) for r in ps_comp),
                          sum(num(r.get('seq_replace_exp')) for r in ps_comp))]
    except Exception:
        pass
    try:
        g13 = [r for r in voice if num(r.get('group_id')) == 13]
        if g13:
            lines += ['  - group13 小计：期望有音 %d 条、实际 AV-PLAY %d 条、场次 seq_equal %d/%d。' % (
                sum(num(r.get('expected_voiced')) for r in g13),
                sum(num(r.get('act_seq_n')) for r in g13),
                sum(1 for r in g13 if r.get('seq_equal') == '1'), len(g13))]
    except Exception:
        pass

    lines += ['', '## 局限', '',
              '- PSP 侧的停止/静音没有独立判定；短于 5 秒的曲目可能漏识别；`unknown_psp` 表示没有 confident 音轨。',
              '- 语音一致按 quiz9 `ps_vid` 顺序 vs 实际 `AV-PLAY` voice id 顺序；逐行差异见明细 TSV。',
              '- 原版 `PC`/`PV` 原生语音没有并入 `actual_seq`；重复文本导致的 REC2 错配仍会出现在逐行明细中。',
              '- BGM/语音逐行明细 TSV 是权威数据；本报告的表格仅作概览（长字段有截断）。', '',
              '## 文件', '',
              '- BGM 合并明细：`%s`' % args.bgm_detail,
              '- 语音汇总：`%s`' % args.voice_summary,
              '- 语音明细：`%s`' % os.path.join(REP, 'voice_detail_%s.tsv' % args.pc_run),
              '- PSP 音轨汇总：`runs/all_psp_test/analysis/psp_bgm_sequences.tsv`',
              '- PSP 每组音轨时间线：`runs/all_psp_test/analysis/`',
              '- 交接文档：`_analysis/PC_PSP全部场景测试_交接.md`']
    with open(args.out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print('wrote', args.out, 'bgm rows', len(bgm), 'voice rows', len(voice))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
