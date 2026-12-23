import sys, struct, collections, os

sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'

def load(name):
    raw = open(os.path.join(ROOT, 'spt', name), 'rb').read()
    return bytes(x ^ 0xFF for x in raw)

def parse(b, start=0x80):
    n = len(b) // 4
    D = list(struct.unpack_from('<%dI' % n, b, 0))
    ip = start // 4
    out = []
    seen = set()
    while 0 <= ip < n:
        if ip in seen:
            break
        seen.add(ip)
        ln = D[ip]
        if ln < 3 or ip + ln > n:
            break
        out.append((ip * 4, ln, D[ip+1], D[ip+2], D[ip+3], D[ip+4:ip+ln]))
        ip += ln
    return out

if __name__ == '__main__':
    files = sorted(f for f in os.listdir(os.path.join(ROOT, 'spt')) if f.endswith('.spt'))
    total = 0
    pair_count = collections.Counter()
    for f in files:
        b = load(f)
        ins = parse(b)
        total += len(ins)
        print(f'{f}: {len(ins)} insns, end=0x{ins[-1][0]+ins[-1][1]*4:x}' if ins else f'{f}: 0')
        for off, ln, op, sub, arg, extra in ins:
            pair_count[(op, sub)] += 1
    print('total', total, 'pairs', len(pair_count))
    for (op, sub), c in pair_count.most_common(60):
        print(f'{op:08X} {sub:08X} {c}')

