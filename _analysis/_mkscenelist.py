import collections, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
t=open(r"D:\Cyc Rose\Bara_re\nya\scenevoice.xtx",encoding="cp932",errors="replace").read()
secs=collections.OrderedDict(); sec=None
for l in t.splitlines():
    s=l.strip()
    if not s: continue
    if s.startswith("[") and s.endswith("]"):
        sec=s[1:-1]; secs[sec]=[]; continue
    if s.startswith("@sc") and sec:
        body=s[3:]
        parts=body.split()
        sid=parts[0] if parts else ""
        vid=parts[1] if len(parts)>1 else ""
        title=parts[2] if len(parts)>2 else ""
        note=" ".join(parts[3:]) if len(parts)>3 else ""
        secs[sec].append((sid,vid,title,note))
out=[]
out.append("# 活动写真场景清单（PC 版 `nya\\scenevoice.xtx`）\n")
out.append("共 %d 组人物配对、%d 条场景记录。\n" % (len(secs), sum(len(v) for v in secs.values())))
for k,v in secs.items():
    out.append("\n## %s（%d）\n" % (k, len(v)))
    out.append("| # | 场景标识 | 语音ID | 标题 | 备注 |")
    out.append("|---|---|---|---|---|")
    for i,(sid,vid,title,note) in enumerate(v,1):
        out.append("| %d | %s | %s | %s | %s |" % (i, sid, vid, title, note))
open(r"_analysis\scene_list_pc.md","w",encoding="utf-8",newline="\n").write("\n".join(out)+"\n")
print("写出 _analysis\\scene_list_pc.md，%d 组" % len(secs))
for k in list(secs)[:2]:
    print("\n[%s] 示例：" % k)
    for sid,vid,title,note in secs[k][:5]:
        print("   %-14s %-10s %-12s %s" % (sid, vid, title, note))
