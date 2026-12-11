import collections, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p=r"D:\Cyc Rose\Bara_re\nya\scenevoice.xtx"
blocks=[]; cur=None
for l in open(p,encoding="cp932",errors="replace"):
    s=l.strip()
    if not s: continue
    if s.startswith("[") and s.endswith("]"):
        cur=[s[1:-1],[]]; blocks.append(cur); continue
    if s.startswith("@sc") and cur: cur[1].append(s)
print("原始段数", len(blocks))
merged=collections.OrderedDict()
for name,rows in blocks:
    merged.setdefault(name,[]).extend(rows)
for name,rows in merged.items():
    uniq=list(dict.fromkeys(rows))
    print("  %-12s 原 %3d -> 去重 %3d %s" % (name, len(rows), len(uniq),
          "（上下重复）" if len(uniq)*2==len(rows) else ""))
