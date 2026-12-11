import sys, re, collections, statistics
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
rows = [r for r in open(r"D:\Cyc Rose\Bara_re\_analysis\vmc_pool.tsv", encoding="utf-8").read().splitlines()
        if not r.startswith("#") and not r.startswith("file")]
per = collections.defaultdict(list)
for r in rows:
    f, kind, pos, val = r.split("\t")
    per[f].append((kind, val))

def num(v):
    m = re.match(r'^(..)(\d\d)(\d{4})$', v)
    return int(m.group(3)) if m else None

report = []
for F in sorted(per):
    it = per[F]
    groups = []; texts = []; ids = []; mode = None
    for kind, val in it:
        if kind == "TXT":
            if mode == "ID":
                if ids:
                    groups.append((texts, ids)); texts, ids = [], []
                mode = "TXT"
            texts.append(val)
        else:
            mode = "ID"; ids.append(val)
    if ids:
        groups.append((texts, ids))
    ratios = []
    detail = []
    for texts, ids in groups:
        nums = [num(v) for v in ids]
        if any(n is None for n in nums) or len(nums) < 2:
            continue
        if nums != sorted(nums):
            continue          # 只看簇内严格升序的
        span = nums[-1] - nums[0]
        ntxt = len(texts)
        if span == 0 or ntxt == 0:
            continue
        detail.append((span, len(nums), ntxt))
        ratios.append(span / ntxt)
    if ratios:
        report.append((F, len(detail), statistics.median(ratios)))
print(f"{'file':<8}{'严格升序簇':>10}{'span/文本数 中位':>18}")
for F, n, m in report:
    print(f"{F:<8}{n:>10}{m:>18.2f}")
print("\n=== 0106 明细（span, ID数, 文本数, span/文本）===")
for d in detail:
    pass
