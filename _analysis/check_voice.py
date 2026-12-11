import sys, os, struct, re, glob, collections

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\Cyc Rose\Bara_re'
read = lambda p: open(p, 'rb').read()
sj = lambda b: b.decode('cp932', 'replace')

def parse_vtb(path):
    b = read(path)
    out = {}
    for i in range(0, len(b) - 11, 12):
        nm = b[i:i + 8].rstrip(b'\x00').decode('cp932', 'replace')
        off = struct.unpack('<I', b[i + 8:i + 12])[0]
        if nm:
            out[nm] = off
    return out

packs = {os.path.basename(p)[:-4]: parse_vtb(p)
         for p in sorted(glob.glob(os.path.join(ROOT, 'cdvaw', '*.vtb')))}

print('===== 角色语音包 =====')
for k, v in packs.items():
    print(f'  {k}: {len(v)} 条')
print('  合计:', sum(len(v) for v in packs.values()))

txt = sj(read(os.path.join(ROOT, 'nya', 'scenevoice.xtx')))
lines = [l.strip('\r') for l in txt.split('\n')]

pat = re.compile(r'^@sc(\S+)\s+(!?)([A-Za-z]{2})(\d{6})\s*(.*)$')
total = dummy = real = bad = 0
missing = collections.Counter()
missing_examples = collections.defaultdict(list)
groups = collections.Counter()
cur_group = '(none)'
for ln in lines:
    if not ln.strip():
        continue
    if ln.startswith('[') and ln.endswith(']'):
        cur_group = ln[1:-1]
        continue
    m = pat.match(ln)
    if not m:
        continue
    total += 1
    groups[cur_group] += 1
    bang, cp, num, rest = m.group(2), m.group(3).lower(), m.group(4), m.group(5)
    vid = cp + num
    if bang == '!':
        dummy += 1
        continue
    real += 1
    if cp not in packs:
        bad += 1
        missing[f'pack:{cp}'] += 1
        if len(missing_examples[f'pack:{cp}']) < 5:
            missing_examples[f'pack:{cp}'].append(vid)
    elif vid not in packs[cp]:
        bad += 1
        missing['id'] += 1
        if len(missing_examples['id']) < 12:
            missing_examples['id'].append(vid)

print()
print('===== scenevoice.xtx 统计 =====')
print(f'  可解析条目      : {total}')
print(f'  带 ! 的占位(无语音): {dummy}')
print(f'  真实语音引用    : {real}')
print(f'  引用但缺数据    : {bad}')
if missing:
    print('  缺失明细:', dict(missing))
    for k, v in missing_examples.items():
        print(f'    {k} 例: {v}')
print()
print('===== 分组（每组的条目数） =====')
for k, v in groups.most_common():
    print(f'  {k}: {v}')

print()
print('===== vaw 目录 vs systemse.xtx =====')
sysnames = set()
for ln in sj(read(os.path.join(ROOT, 'nya', 'systemse.xtx'))).split('\n'):
    if ',' in ln:
        n = ln.split(',')[0].strip()
        if n:
            sysnames.add(n)
files_se = {f[:-4].lower() for f in os.listdir(os.path.join(ROOT, 'vaw', 'se')) if f.lower().endswith('.vaw')}
files_sys = {f[:-4].lower() for f in os.listdir(os.path.join(ROOT, 'vaw', 'sys')) if f.lower().endswith('.vaw')}
print('systemse.xtx 引用数:', len(sysnames))
print('vaw\\se 文件数:', len(files_se), ' vaw\\sys 文件数:', len(files_sys))
low = {n.lower() for n in sysnames}
print('其中在 se 中找到:', len(low & files_se))
print('其中在 sys 中找到:', len(low & files_sys))
print('两处都找不到的:', sorted(low - files_se - files_sys)[:20])
print()
print('vaw\\sys 文件名sample:', sorted(files_sys)[:20])
