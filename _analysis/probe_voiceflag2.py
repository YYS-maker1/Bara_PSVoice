import sys, os, re, glob, struct, collections

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\Cyc Rose\Bara_re'
b = open(os.path.join(ROOT, 'spt', 'voiceflag.tbl'), 'rb').read()
cnt = struct.unpack('<I', b[16:20])[0]
print('header magic =', b[:16], ' count =', cnt, ' calc =', (len(b) - 32) // 16)

recs = []
for i in range(cnt):
    o = 32 + i * 16
    nm = b[o:o + 8].decode('latin1')
    f1, f2 = struct.unpack('<II', b[o + 8:o + 16])
    recs.append((nm, f1, f2))

print('记录示例:')
for r in recs[:6]:
    print('   ', r)

print()
print('字段1 取值分布:', dict(collections.Counter(r[1] for r in recs).most_common(8)))
print('字段2 取值分布(前10):', dict(collections.Counter(r[2] for r in recs).most_common(10)))
print('字段2 最大/最小:', max(r[2] for r in recs), min(r[2] for r in recs))

# 每个前缀的条目数
print()
print('按前缀:', dict(collections.Counter(r[0][:2] for r in recs)))

# 与语音包对比
packs = {}
for p in glob.glob(os.path.join(ROOT, 'cdvaw', '*.vtb')):
    ch = os.path.basename(p)[:-4]
    t = open(p, 'rb').read()
    packs[ch] = set(t[i:i + 8].decode('latin1') for i in range(0, len(t) - 11, 12)
                    if re.fullmatch(rb'[a-z]{2}\d{6}', t[i:i + 8]))

print()
print('===== voiceflag.tbl vs 语音包 =====')
for ch in sorted(packs):
    in_tbl = {r[0] for r in recs if r[0][:2] == ch}
    print(f'  {ch}: 表内 {len(in_tbl):>4} 条, 包内 {len(packs[ch]):>4} 条, '
          f'表有包无 {len(in_tbl - packs[ch]):>3}, 包有表无 {len(packs[ch] - in_tbl):>4}')
all_ids = {r[0] for r in recs}
all_pack = set().union(*packs.values())
print(f'  合计: 表内 {len(all_ids)}, 包内 {len(all_pack)}, 表有包无 {len(all_ids - all_pack)}')
miss = sorted(all_ids - all_pack)
print('  表有包无的清单(前 40):', miss[:40])
