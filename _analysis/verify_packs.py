import sys, os, re, glob, struct, collections

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\Cyc Rose\Bara_re'

report = []
for vt in sorted(glob.glob(os.path.join(ROOT, 'cdvaw', '*.vtb'))):
    ch = os.path.basename(vt)[:-4]
    vp = os.path.join(ROOT, 'cdvaw', ch + '.vpk')
    t = open(vt, 'rb').read()
    d = open(vp, 'rb').read()
    recs = []
    for i in range(0, len(t) - 11, 12):
        nm = t[i:i + 8]
        off = struct.unpack('<I', t[i + 8:i + 12])[0]
        if re.fullmatch(rb'[a-z]{2}\d{6}', nm):
            recs.append((nm.decode(), off))
    recs.sort(key=lambda x: x[1])

    bad_hdr = bad_size = ok = 0
    examples = []
    for idx, (nm, off) in enumerate(recs):
        pos = 0x40 + off
        nxt = 0x40 + recs[idx + 1][1] if idx + 1 < len(recs) else len(d)
        gap = nxt - pos
        if pos + 12 > len(d):
            bad_hdr += 1
            continue
        riff, rsize = d[pos:pos + 4], struct.unpack('<I', d[pos + 4:pos + 8])[0]
        if riff != b'RIFF':
            bad_hdr += 1
            if len(examples) < 3:
                examples.append((nm, hex(off), 'no RIFF', d[pos:pos + 4]))
            continue
        # 找 data chunk
        dpay = d[pos:pos + min(gap, 4096)]
        di = dpay.find(b'data')
        if di < 0:
            bad_hdr += 1
            if len(examples) < 3:
                examples.append((nm, hex(off), 'no data chunk', dpay[:16]))
            continue
        dsize = struct.unpack('<I', dpay[di + 4:di + 8])[0]
        need = di + 8 + dsize          # data chunk 结束位置
        if need > gap + 8:             # gap 是到下一条的距离
            bad_size += 1
            if len(examples) < 5:
                examples.append((nm, hex(off), f'须 {need} 字节, 实际只有 {gap}', f'riff={rsize}'))
        else:
            ok += 1

    report.append((ch, len(recs), ok, bad_hdr, bad_size, examples))

print(f'{"包":<4}{"条数":>6}{"正常":>7}{"头部坏":>7}{"被截断":>7}')
tot = [0, 0, 0, 0]
for ch, n, ok, bh, bs, ex in report:
    print(f'{ch:<4}{n:>6}{ok:>7}{bh:>7}{bs:>7}')
    tot[0] += n; tot[1] += ok; tot[2] += bh; tot[3] += bs
print(f'{"合计":<4}{tot[0]:>6}{tot[1]:>7}{tot[2]:>7}{tot[3]:>7}')
print()
for ch, n, ok, bh, bs, ex in report:
    if ex:
        print(f'[{ch}] 异常样例:')
        for e in ex:
            print('   ', e)
