import sys, os
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis')
import vmc_pairs as V
sys.stdout.reconfigure(encoding='utf-8')
op_target = int(sys.argv[1])
arg0 = int(sys.argv[2]) if len(sys.argv) > 2 else None
arg1 = int(sys.argv[3]) if len(sys.argv) > 3 else None
maxn = int(sys.argv[4]) if len(sys.argv) > 4 else 20
shown = 0
for tag in V.TAGS:
    W, at, items, minptr, ins, exact = V.decode_stream(tag)
    for j, (pos, op, args) in enumerate(ins):
        if op != op_target:
            continue
        if arg0 is not None and (len(args) < 1 or args[0] != arg0):
            continue
        if arg1 is not None and (len(args) < 2 or args[1] != arg1):
            continue
        shown += 1
        if shown > maxn:
            break
        print(f'=== {tag} #{j} pos={pos} op={op} args={args}')
        for k in range(max(0,j-4), min(len(ins), j+5)):
            p2,o2,a2 = ins[k]
            mark = '>>' if k == j else '  '
            # nearest text via op3 pointer
            s = ''
            if o2 == 3 and a2:
                b = 4*a2[0] + 8
                if b in at:
                    s = repr(at[b][1][:60])
            print(f' {mark} pos={p2} op={o2} args={a2} {s}')
    if shown > maxn:
        break
print('shown', min(shown, maxn))
