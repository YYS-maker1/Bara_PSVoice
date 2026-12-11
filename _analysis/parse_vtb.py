import sys, os, struct, re, glob, collections

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\Cyc Rose\Bara_re'

def parse_vtb(path):
    b = open(path, 'rb').read()
    out = []
    for i in range(0, len(b) - 11, 12):
        name = b[i:i + 8]
        off = struct.unpack('<I', b[i + 8:i + 12])[0]
        nm = name.rstrip(b'\x00').decode('cp932', 'replace')
        if nm:
            out.append((nm, off))
    return out

print('===== .vtb 解析 =====')
all_ids = {}
for p in sorted(glob.glob(os.path.join(ROOT, 'cdvaw', '*.vtb'))):
    ch = os.path.basename(p)[:-4]
    rec = parse_vtb(p)
    all_ids[ch] = rec
    print(f'{ch}: {len(rec)} 条   首条={rec[0] if rec else None}   末条={rec[-1] if rec else None}')

print()
print('===== .vpk 头部 64 字节后偏移映射验证 (sh) =====')
vp = open(os.path.join(ROOT, 'cdvaw', 'sh.vpk'), 'rb').read()
recs = all_ids['sh']
for nm, off in recs[:6]:
    for base_name, base in (('0x40+off', 0x40 + off), ('off', off)):
        sig = vp[base:base + 4]
        if sig in (b'RIFF', b'OggS'):
            print(f'  {nm} off={off:#x}  base={base_name}  sig={sig!r}  OK')
            break
    else:
        print(f'  {nm} off={off:#x}  sig@0x40+off={vp[0x40+off:0x44+off]!r}  sig@off={vp[off:off+4]!r}')

print()
print('===== 每个包的数据范围 =====')
for ch, recs in all_ids.items():
    p = os.path.join(ROOT, 'cdvaw', ch + '.vpk')
    size = os.path.getsize(p)
    offs = [o for _, o in recs]
    print(f'{ch}: vpk={size:>10,}  off_min={min(offs):>10,}  off_max={max(offs):>10,}  '
          f'0x40+max={0x40 + max(offs):>10,}  <size? {0x40 + max(offs) < size}')
