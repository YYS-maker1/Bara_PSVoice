import sys, os, glob
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re\spt"
tot_db = 0
tot_bytes = 0
jp_count = 0
for p in glob.glob(os.path.join(ROOT,"*.spt")):
    b = open(p,"rb").read()
    tot_bytes += len(b)
    # 统计 cp932 双字节（首字节 0x81-0x9F / 0xE0-0xFC）
    i=0; n=0; jp=0
    while i < len(b):
        c=b[i]
        if 0x81<=c<=0x9F or 0xE0<=c<=0xFC:
            if i+1<len(b):
                n+=1; jp+=1; i+=2; continue
        i+=1
    tot_db += n; jp_count += jp
print(f".spt 总字节 {tot_bytes:,}，双字节字符 {tot_db:,} 个")
lines_est = tot_db / 30
print(f"若平均每条台词 30 字 → 约 {lines_est:,.0f} 条台词")
print(f"voiceflag.tbl 标注有语音的行数 = 7250")
print(f"→ 估算配音覆盖率 ≈ {7250/lines_est*100:.0f}%")
