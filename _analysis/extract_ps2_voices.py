"""把 PS2 AFS02 里的 15204 条语音全部导出为 OGG，并生成清单。"""
import sys, os, struct, subprocess, time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r"D:\Cyc Rose\Bara_re\_analysis"
AFS = r"E:\bara psp ps2\PS2\baranoki\AFS02.AFS"
OUT = os.path.join(ROOT, "ps2_voices")
TMP = os.path.join(ROOT, "tmp_adx")
VG = os.path.join(ROOT, "tools", "vgm", "vgmstream-cli.exe")

os.makedirs(OUT, exist_ok=True)
os.makedirs(TMP, exist_ok=True)

f = open(AFS, 'rb')
f.read(4)
n = struct.unpack('<I', f.read(4))[0]
tbl = f.read(n * 8)
ent = [struct.unpack('<II', tbl[i * 8:i * 8 + 8]) for i in range(n)]
print(f"entries={n}", flush=True)

manifest = open(os.path.join(ROOT, "ps2_voices.tsv"), 'w', encoding='utf-8')
manifest.write("index\trate\tchannels\tsamples\tseconds\toffset\tsize\togg\n")

start = time.time()
ok = fail = 0
for i in range(n):
    off, size = ent[i]
    f.seek(off)
    data = f.read(size)
    if len(data) < 64:
        fail += 1
        continue
    try:
        magic = struct.unpack('>H', data[0:2])[0]
        ch = data[7]
        rate = struct.unpack('>I', data[8:12])[0]
        nsamp = struct.unpack('>I', data[12:16])[0]
    except Exception:
        fail += 1
        continue

    tmp = os.path.join(TMP, "e.adx")
    with open(tmp, "wb") as w:
        w.write(data)
    ogg = os.path.join(OUT, f"{i:05d}.ogg")
    r = subprocess.run([VG, "-o", ogg, tmp], capture_output=True)
    if r.returncode == 0 and os.path.exists(ogg) and os.path.getsize(ogg) > 200:
        manifest.write(f"{i}\t{rate}\t{ch}\t{nsamp}\t{nsamp/rate:.3f}\t{off}\t{size}\t{os.path.basename(ogg)}\n")
        ok += 1
    else:
        fail += 1
        if os.path.exists(ogg):
            os.remove(ogg)

    if i % 500 == 0:
        el = time.time() - start
        print(f"[{i}/{n}] ok={ok} fail={fail}  {el:.0f}s elapsed, 预计剩余 {el/max(i+1,1)*(n-i-1):.0f}s", flush=True)

manifest.close()
f.close()
try:
    os.remove(os.path.join(TMP, "e.adx"))
    os.rmdir(TMP)
except Exception:
    pass
print(f"DONE ok={ok} fail={fail} total={time.time()-start:.0f}s", flush=True)
