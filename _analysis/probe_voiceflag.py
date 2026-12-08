import sys, os, re, glob, struct, collections

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\Cyc Rose\Bara_re'
p = os.path.join(ROOT, 'spt', 'voiceflag.tbl')
b = open(p, 'rb').read()
print('voiceflag.tbl size =', len(b), hex(len(b)))
print('前 128 字节 hex:')
for o in range(0, 128, 16):
    print(f'  {o:04X}  {b[o:o+16].hex(" ")}  {"".join(chr(c) if 32<=c<127 else "." for c in b[o:o+16])}')

print()
# 试探结构：12 字节记录？
for rec in (8, 9, 10, 12, 13, 16):
    if len(b) % rec == 0:
        print(f'  size % {rec} == 0')

# 假定 12 字节 = 8 字节 ID + 4 字节 flag（同 .vtb）
rec = 12
n = len(b) // rec
ids = []
odd = 0
for i in range(n):
    nm = b[i*rec:(i+1)*rec-4]
    val = struct.unpack('<I', b[i*rec+8:(i+1)*rec])[0]
    if re.fullmatch(rb'[a-z]{2}\d{6}', nm):
        ids.append((nm.decode(), val))
    else:
        odd += 1
print(f'\n按 12 字节切分: 共 {n} 条, 其中合法 ID {len(ids)} 条, 异常 {odd} 条')
print('前 10 条:', ids[:10])
print('flag 取值分布:', dict(collections.Counter(v for _, v in ids).most_common(10)))
