import sys, re

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DIS = r'D:\Cyc Rose\Bara_re\_analysis\disasm.txt'
pat = re.compile(r'^\s*([0-9A-F]{8}):\s+(\S.*)$')
ins = []
for ln in open(DIS, encoding='utf-8', errors='replace'):
    m = pat.match(ln.rstrip('\r\n'))
    if m:
        ins.append((int(m.group(1), 16), m.group(2).strip()))

def show(a, b, label):
    print(f'\n===== {label} =====')
    for addr, txt in ins:
        if a <= addr < b:
            print(f'{addr:08X}  {txt}')

show(0x430B40, 0x430E20, 'D: 语音分发 / Error LoadVoice')
show(0x4297E0, 0x429920, 'E: 另一处分发')
