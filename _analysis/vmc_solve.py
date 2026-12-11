import sys, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
B = open(r"D:\Cyc Rose\Bara_re\_analysis\vmc\0106.vmc.bin", "rb").read()
words = struct.unpack("<I", B[:4])[0]
W = struct.unpack("<%dI" % words, B[4:4+words*4])
N = len(W)

OPS = set(v for v in W if v < 64)
print("可能 opcode:", sorted(OPS))

sols = []
budget = [2_000_000]
nodes = [0]

def solve(i, argc, path):
    nodes[0] += 1
    if nodes[0] > budget[0]:
        raise RuntimeError("budget")
    if i == N:
        sols.append(dict(argc)); return
    if i > N:
        return
    op = W[i]
    if op not in OPS:
        return
    if op in argc:
        k = argc[op]
        if i + 1 + k <= N:
            solve(i + 1 + k, argc, path)
        return
    for k in range(0, 5):
        if i + 1 + k > N:
            break
        argc[op] = k
        solve(i + 1 + k, argc, path)
        del argc[op]
        if len(sols) >= 3:
            return

try:
    solve(0, {}, [])
except RuntimeError as e:
    print("中止:", e)
print("找到解:", len(sols), " 节点:", nodes[0])
for s in sols:
    print("  argc 表:", dict(sorted(s.items())))
    # 质量评估
    i = 0; c3 = collections.Counter()
    while i < N:
        op = W[i]; k = s[op]
        if op == 3 and k >= 1:
            c3[W[i+1] < 2461] += 1
        i += 1 + k
    print("     op3 参数<2461 占比: %.1f%% (%d/%d)" % (100.0*c3[True]/max(1, c3[True]+c3[False]), c3[True], c3[True]+c3[False]))
