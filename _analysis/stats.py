import sys, os, re, glob, struct, collections
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
tot = collections.Counter()
small = collections.Counter()
ogg_ok = collections.Counter()
ogg_bad = collections.Counter()
durs = []
for vt in sorted(glob.glob(os.path.join(ROOT,"cdvaw","*.vtb"))):
    ch = os.path.basename(vt)[:-4]
    t = open(vt,"rb").read(); d = open(os.path.join(ROOT,"cdvaw",ch+".vpk"),"rb").read()
    recs=[(t[i:i+8].decode("latin1"), struct.unpack("<I",t[i+8:i+12])[0])
          for i in range(0,len(t)-11,12) if re.fullmatch(rb"[a-z]{2}\d{6}", t[i:i+8])]
    recs.sort(key=lambda x:x[1])
    for k,(nm,off) in enumerate(recs):
        pos=0x40+off
        nxt=0x40+recs[k+1][1] if k+1<len(recs) else len(d)
        gap=nxt-pos
        tot[ch]+=1
        if gap < 2000: small[ch]+=1
        blob=d[pos:pos+min(gap,512)]
        if b"OggS" in blob[:200]: ogg_ok[ch]+=1
        else: ogg_bad[ch]+=1
        di=d.find(b"data",pos,pos+64)
        if di>0 and di+8<len(d):
            sz=struct.unpack("<I",d[di+4:di+8])[0]
            durs.append(sz/44100.0)
print(f'{"包":<4}{"条数":>6}{"<2000字节":>10}{"OGG头":>8}{"非OGG":>8}')
for ch in sorted(tot):
    print(f'{ch:<4}{tot[ch]:>6}{small[ch]:>10}{ogg_ok[ch]:>8}{ogg_bad[ch]:>8}')
print(f'合计：{sum(tot.values())} 条, 其中疑似空/极短 {sum(small.values())} 条')
durs.sort()
if durs:
    print(f'按 WAV data 字段估算时长: 最短 {durs[0]:.2f}s, 中位 {durs[len(durs)//2]:.2f}s, 最长 {durs[-1]:.2f}s, 总 {sum(durs)/3600:.2f} 小时')
