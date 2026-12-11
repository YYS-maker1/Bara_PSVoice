import sys, os, re, glob, collections

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\Cyc Rose\Bara_re'

# 1) 收集语音包里所有 ID
vtb_ids = collections.Counter()
for p in glob.glob(os.path.join(ROOT, 'cdvaw', '*.vtb')):
    b = open(p, 'rb').read()
    for i in range(0, len(b) - 11, 12):
        nm = b[i:i + 8]
        if re.fullmatch(rb'[a-z]{2}\d{6}', nm):
            vtb_ids[nm.decode()] += 1
print('语音包内 ID 总数:', len(vtb_ids))
print('按前缀:', dict(collections.Counter(k[:2] for k in vtb_ids)))

# 2) 在所有数据文件里扫 2 字母+6 数字 的 ID
id_pat = re.compile(rb'[a-z]{2}\d{6}')
per_file = {}
all_found = collections.Counter()
for dirpath, dirs, files in os.walk(ROOT):
    if '_analysis' in dirpath or '_jp' in dirpath or '_dist' in dirpath or '.git' in dirpath:
        continue
    for f in files:
        ext = os.path.splitext(f)[1].lower()
        if ext in ('.exe', '.dll', '.vpk', '.vtb', '.pdf', '.zip', '.dmp', '.ogg', '.wav'):
            continue
        p = os.path.join(dirpath, f)
        try:
            if os.path.getsize(p) > 40 * 1024 * 1024:
                continue
            data = open(p, 'rb').read()
        except Exception:
            continue
        hits = [m.group().decode() for m in id_pat.finditer(data)]
        if hits:
            per_file[os.path.relpath(p, ROOT)] = hits
            all_found.update(hits)

print()
print('=== 含 ID 的文件 ===')
for k, v in sorted(per_file.items(), key=lambda x: -len(x[1]))[:15]:
    print(f'  {k:<32} {len(v):>6} 次, 去重 {len(set(v))}')

print()
print('所有出现过的 ID（去重）:', len(all_found))
print('按前缀:', dict(collections.Counter(k[:2] for k in all_found)))
missing = [k for k in all_found if k not in vtb_ids]
print('引用了但语音包里不存在:', len(missing))
if missing:
    print('  例:', sorted(missing)[:25])
