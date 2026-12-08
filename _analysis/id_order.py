import sys, re, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
rows = [r for r in open(r"D:\Cyc Rose\Bara_re\_analysis\vmc_pool.tsv", encoding="utf-8").read().splitlines()
        if not r.startswith("#") and not r.startswith("file")]
per = collections.defaultdict(list)
for r in rows:
    f, kind, pos, val = r.split("\t")
    per[f].append((kind, int(pos), val))

for f in sorted(per):
    it = per[f]
    nums = []
    for kind, pos, val in it:
        if kind == "ID":
            m = re.match(r'^(..)(\d\d)(\d{4})$', val)
            if m:
                nums.append((m.group(1), int(m.group(3)), int(pos)))
    if len(nums) < 50:
        continue
    asc = sum(1 for i in range(len(nums)-1) if nums[i+1][1] > nums[i][1])
    # 簇内升序
    cl = []
    cur = [nums[0]]
    for i in range(1, len(nums)):
        if nums[i][2] - nums[i-1][2] == 12:
            cur.append(nums[i])
        else:
            cl.append(cur); cur = [nums[i]]
    cl.append(cur)
    inasc = 0; tot = 0
    for c in cl:
        for i in range(len(c)-1):
            tot += 1
            inasc += c[i+1][1] > c[i][1]
    # 每个数字在前缀内出现次数
    print(f"{f}: ID {len(nums)}, 全局升序 {100*asc/(len(nums)-1):.1f}%, "
          f"簇内升序 {100*inasc/max(1,tot):.1f}%, 簇数 {len(cl)}, 平均簇长 {len(nums)/len(cl):.1f}")
