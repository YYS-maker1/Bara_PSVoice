import os, sys, shutil
sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
path = os.path.join(ROOT, 'nya', 'listenbgmlist.xtx')
backup_dir = os.path.join(ROOT, '_analysis', 'backup_bgm')
os.makedirs(backup_dir, exist_ok=True)
backup = os.path.join(backup_dir, 'listenbgmlist.xtx.orig')
if not os.path.exists(backup):
    shutil.copy2(path, backup)

# exact titles from bgmlist.xtx (1-based)
titles = {}
for line in open(os.path.join(ROOT, 'spt', 'bgmlist.xtx'), 'rb').read().decode('cp932').splitlines():
    if not line.strip():
        continue
    no, title = line.split(',', 1)
    titles[int(no)] = title

# durations (minutes, seconds), one loop: values from PSP ADX loop / PC wgq
durations = {
    20: (2, 22),
    21: (1, 16),
    22: (0, 58),
    23: (1, 15),
    24: (1, 53),
    25: (1, 19),
    26: (1, 27),
    27: (1, 1),
    28: (0, 54),
    29: (2, 9),
    30: (2, 37),
}

raw = open(path, 'rb').read()
text = raw.decode('cp932')
existing = set()
for line in text.splitlines():
    parts = line.split(',')
    if len(parts) >= 2:
        existing.add(parts[1])
to_add = [i for i in range(20, 31) if f'{i:02d}' not in existing]
if not to_add:
    print('already contains tracks 20-30')
    sys.exit(0)

lines = []
for no in to_add:
    m, s = durations[no]
    lines.append(f'{titles[no]},{no:02d},{m},{s:02d},@,@,@,@')
# original has no trailing newline; append one CRLF before the new block, no trailing newline
new = raw + b'\r\n' + '\r\n'.join(lines).encode('cp932')
open(path, 'wb').write(new)
print('appended', len(to_add), 'tracks; bytes', len(raw), '->', len(new))
for line in lines:
    print(line)
