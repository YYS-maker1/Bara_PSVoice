import sys, os, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
def names(d):
    p=os.path.join(ROOT,"vaw",d)
    return {f[:-4].lower(): f for f in os.listdir(p) if f.lower().endswith(".vaw")}
se, sysd = names("se"), names("sys")
txt = open(os.path.join(ROOT,"nya","systemse.xtx"),"rb").read().decode("cp932","replace")
rows=[]
for ln in txt.split("\n"):
    ln=ln.strip("\r")
    if not ln or "," not in ln: continue
    parts=ln.split(",")
    nm=parts[0].strip()
    desc=parts[1].strip() if len(parts)>1 else ""
    if nm: rows.append((nm,desc))
missing=[(n,d) for n,d in rows if n.lower() not in se and n.lower() not in sysd]
print(f"systemse.xtx 共 {len(rows)} 条，缺失 {len(missing)} 条：")
for n,d in missing:
    print(f"   {n:<10} {d}")
print()
print("vaw\\sys 全部文件:", sorted(sysd))
