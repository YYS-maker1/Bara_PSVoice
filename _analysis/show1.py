import sys, re

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DIS = r'D:\Cyc Rose\Bara_re\_analysis\disasm.txt'

lines = []
pat = re.compile(r'^\s*([0-9A-F]{8}):\s+(\S.*)$')
for ln in open(DIS, encoding='utf-8', errors='replace'):
    m = pat.match(ln.rstrip('\r\n'))
    if m:
        lines.append((int(m.group(1), 16), m.group(2).strip()))
print('parsed instructions:', len(lines), file=sys.stderr)

def show(start, end, label):
    print(f'\n===== {label}  [{start:#010x} - {end:#010x}] =====')
    for addr, txt in lines:
        if start <= addr < end:
            print(f'{addr:08X}  {txt}')

show(0x4FF620, 0x4FF7A0, 'A: 语音包加载入口')
show(0x4FF7A0, 0x4FF9A0, 'B: 路径拼装 vaw/vtb')
show(0x4FF9A0, 0x4FFB80, 'C: vpk 读取')
