import os, sys, subprocess, tempfile, wave
sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
VG = os.path.join(ROOT, '_analysis', 'tools', 'vgm', 'vgmstream-cli.exe')
OUT = os.path.join(ROOT, '_analysis', 'tmp_bgm_pc')
os.makedirs(OUT, exist_ok=True)
for i in range(1, 31):
    dst = os.path.join(OUT, f'{i:02d}.wav')
    if os.path.exists(dst) and os.path.getsize(dst) > 10000:
        continue
    raw = open(os.path.join(ROOT, 'wgq', f'{i:02d}.wgq'), 'rb').read()
    tmp = os.path.join(tempfile.gettempdir(), f'pcbgm{i:02d}.ogg')
    open(tmp, 'wb').write(raw[64:])
    r = subprocess.run([VG, '-o', dst, tmp], capture_output=True, text=True, errors='replace')
    os.remove(tmp)
    print(i, 'ok' if r.returncode == 0 else 'FAIL', os.path.getsize(dst) if os.path.exists(dst) else 0)
