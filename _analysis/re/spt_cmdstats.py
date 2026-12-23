import sys, struct, collections, os

sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'

def load(name):
    raw = open(os.path.join(ROOT, 'spt', name), 'rb').read()
    return bytes(x ^ 0xFF for x in raw)

def parse(b, start=0x80):
    n = len(b) // 4
    D = struct.unpack_from('<%dI' % n, b, 0)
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
        out.append((ip, ln, D[ip+1], D[ip+2], D[ip+3], tuple(D[ip+4:ip+ln])))
        ip += ln
    return out

files = sorted(f for f in os.listdir(os.path.join(ROOT, 'spt')) if f.endswith('.spt'))
stats = collections.defaultdict(lambda: {'n': 0, 'lens': collections.Counter(), 'args': collections.Counter(), 'extras': collections.Counter()})
for f in files:
    b = load(f)
    for ip, ln, op, sub, arg, extra in parse(b):
        s = stats[(op, sub)]
        s['n'] += 1
        s['lens'][ln] += 1
        s['args'][arg] += 1
        for e in extra:
            s['extras'][e] += 1

for (op, sub), s in sorted(stats.items(), key=lambda kv: -kv[1]['n']):
    args = [a for a, c in s['args'].most_common(12)]
    in_range = sum(c for a, c in s['args'].items() if 1 <= a <= 30)
    print(f'{op:08X}/{sub:08X} n={s["n"]:6d} lens={dict(s["lens"])} arg1_range1-30={in_range} top_args={args}')
    if s['n'] > 20:
        # print any operand stats around 1..30
        rng = sorted(a for a in s['args'] if 1 <= a <= 30)
        if rng:
            print('   args 1..30:', [(a, s['args'][a]) for a in rng[:35]])
        ex = s['extras'].most_common(10)
        if ex:
            print('   extras top:', ex)
