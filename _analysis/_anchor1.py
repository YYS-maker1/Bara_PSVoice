import os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
A=r"D:\Cyc Rose\Bara_re\_analysis"
want={"nr120105","az040010","ho050009","az120122","26030001"}
for fn in ("vmc_pairs.tsv","psp_pairs.tsv"):
    p=os.path.join(A,fn)
    hits=[]
    for line in open(p,encoding="utf-8"):
        q=line.rstrip("\n").split("\t")
        if len(q)>=5 and q[0]!="file":
            vid=q[4] if len(q)>=7 else q[3]
            if vid in want:
                rec=q[1]; ch=q[0]
                text=(q[6] if len(q)>=7 else q[4])[:40]
                hits.append((vid,ch,rec,text))
    print("== %s 命中 %d ==" % (fn,len(hits)))
    for h in hits[:8]: print("   %-9s 章%s rec%s  %s" % h)
