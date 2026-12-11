import collections, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p=r"D:\Cyc Rose\Bara_re\_answer\scene_match.tsv"
rows=[l.rstrip("\n").split("\t") for l in open(p,encoding="utf-8")]
print("首行:", rows[0])
rows=rows[1:]
print("数据行:", len(rows))
# 列: pair pc_index pc_title pc_id ps_index ps_title
byp=collections.defaultdict(lambda: {"n":0,"filled":0,"zero":0,"blank":0,"dup":0})
dupdetail=collections.defaultdict(list)
oos=[]
for r in rows:
    if len(r)<6: continue
    pair, idx, pct, pcid, psi, pst = r[0], r[1], r[2], r[3], r[4], r[5]
    d=byp[pair]; d["n"]+=1
    v=psi.strip()
    if v=="": d["blank"]+=1
    elif v=="0": d["zero"]+=1
    else:
        try: n=int(v)
        except: oos.append((pair,idx,v,"非数字")); continue
        d["filled"]+=1
        dupdetail[(pair,n)].append(int(idx))
print("\n每页统计：")
tot=collections.Counter()
for pair,d in byp.items():
    dups=sum(1 for (pp,n),lst in dupdetail.items() if pp==pair and len(lst)>1)
    print("  %-12s PC %3d  填 %3d  0 %3d  空 %3d  重复号 %d" % (pair,d["n"],d["filled"],d["zero"],d["blank"],dups))
    tot["n"]+=d["n"]; tot["filled"]+=d["filled"]; tot["zero"]+=d["zero"]; tot["blank"]+=d["blank"]
print("\n合计: PC 行 %d, 填了 %d, 填0 %d, 空 %d" % (tot["n"],tot["filled"],tot["zero"],tot["blank"]))
print("\n重复使用的 PS 编号（同一页里被两行以上指向）：")
for (pair,n),lst in dupdetail.items():
    if len(lst)>1: print("   %s  PS#%d <- PC 行 %s" % (pair,n,lst))
if oos: print("\n异常值:", oos[:10])
