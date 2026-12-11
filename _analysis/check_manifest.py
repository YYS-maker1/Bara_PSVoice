import sys, csv, collections, os
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
rows=list(csv.DictReader(open("ps2_voices.tsv",encoding="utf-8"),delimiter="\t"))
print("清单条目:", len(rows))
ch=collections.Counter(int(r["channels"]) for r in rows)
rate=collections.Counter(int(r["rate"]) for r in rows)
sec=[float(r["seconds"]) for r in rows]
print("声道分布:", dict(ch))
print("采样率分布:", dict(rate))
print(f"时长: 总计 {sum(sec)/3600:.2f} 小时, 中位 {sorted(sec)[len(sec)//2]:.2f}s, 最短 {min(sec):.2f}s, 最长 {max(sec):.2f}s")
big=[r for r in rows if float(r["seconds"])>60]
print("超过 60 秒的条目数:", len(big), " (多半是 BGM/歌曲, 不是台词)")
voice=[r for r in rows if float(r["seconds"])<=60 and int(r["channels"])==1]
print("疑似台词条目(单声道&<=60s):", len(voice))
d="ps2_voices"
files=os.listdir(d)
print("OGG 文件数:", len(files), "总大小: %.1f MB" % (sum(os.path.getsize(os.path.join(d,f)) for f in files)/1048576))
