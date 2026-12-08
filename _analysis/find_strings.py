import sys, struct, os

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
EXE = r'D:\Cyc Rose\Bara_re\Bara_re.exe'
b = open(EXE, 'rb').read()

e_lfanew = struct.unpack('<I', b[0x3C:0x40])[0]
nsec = struct.unpack('<H', b[e_lfanew + 6:e_lfanew + 8])[0]
optsz = struct.unpack('<H', b[e_lfanew + 20:e_lfanew + 22])[0]
opt = e_lfanew + 24
image_base = struct.unpack('<I', b[opt + 28:opt + 32])[0]
secs = []
so = opt + optsz
for i in range(nsec):
    o = so + 40 * i
    name = b[o:o + 8].rstrip(b'\x00').decode('latin1')
    vsize, vaddr, rawsize, rawptr = struct.unpack('<IIII', b[o + 8:o + 24])
    secs.append((name, vaddr, vsize, rawptr, rawsize))

print('ImageBase =', hex(image_base))
for s in secs:
    print(f'  {s[0]:<8} VA={s[1]:#010x} VSize={s[2]:#x} RawPtr={s[3]:#x} RawSize={s[4]:#x}')

def rva_to_off(rva):
    for name, va, vs, rp, rs in secs:
        if va <= rva < va + max(vs, rs):
            return rp + (rva - va)
    return None

def off_to_rva(off):
    for name, va, vs, rp, rs in secs:
        if rp <= off < rp + rs:
            return va + (off - rp)
    return None

targets = [b'cdvaw\\%s.vtb', b'vaw\\%s.vaw', b'vaw\\%s\\%s.vaw', b'%s\\%s.vpk',
           b'Error LoadVoice', b'Load : PlayVoice', b'PlayVoice', b'LoadVoice',
           b'scenevoice', b'loadVoiceErrorPrintFlag', b'playLoadVoiceFlag',
           b'nya\\scenevoice.xtx', b'iospack.nya', b'.vtb', b'.vpk']

print('\n===== 字符串位置 =====')
found = {}
for t in targets:
    idx = b.find(t)
    hits = []
    while idx != -1 and len(hits) < 3:
        rva = off_to_rva(idx)
        if rva is not None:
            hits.append((hex(image_base + rva), hex(idx)))
        idx = b.find(t, idx + 1)
    found[t] = hits
    print(f'  {t!r:<28} -> {hits}')

# 保存 VA 列表供后续 grep disasm 用
with open(r'D:\Cyc Rose\Bara_re\_analysis\str_vas.txt', 'w', encoding='utf-8') as f:
    for t, hits in found.items():
        for va, off in hits:
            f.write(f'{va}\t{t!r}\n')
print('\nVA 列表已写入 str_vas.txt')
