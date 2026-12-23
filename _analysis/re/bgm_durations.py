import os, sys, struct, subprocess, tempfile, wave

sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
VG = os.path.join(ROOT, '_analysis', 'tools', 'vgm', 'vgmstream-cli.exe')
TMP = tempfile.mkdtemp(prefix='bgmdur_')

def pc_duration(path):
    raw = open(path, 'rb').read()
    ogg = raw[64:]
    p = os.path.join(TMP, 'x.ogg')
    open(p, 'wb').write(ogg)
    r = subprocess.run([VG, '-i', p], capture_output=True, text=True, encoding='utf-8', errors='replace')
    for line in (r.stdout + r.stderr).splitlines():
        if 'play duration:' in line or 'stream total samples:' in line:
            return line.strip()
    return 'ERR ' + (r.stdout + r.stderr).strip().splitlines()[-1]

def wav_duration(path):
    with wave.open(path, 'rb') as w:
        n = w.getnframes()
        rate = w.getframerate()
        ch = w.getnchannels()
        return n / rate, rate, ch, n

print('PC wgq:')
for i in range(1, 31):
    p = os.path.join(ROOT, 'wgq', f'{i:02d}.wgq')
    d = pc_duration(p)
    print(f'{i:02d} {os.path.getsize(p):8d} {d}')

print('\nPSP large wav:')
files = []
for f in os.listdir(os.path.join(ROOT, '_analysis', 'psp_voices')):
    p = os.path.join(ROOT, '_analysis', 'psp_voices', f)
    if os.path.getsize(p) > 5 * 1024 * 1024:
        dur, rate, ch, n = wav_duration(p)
        files.append((dur, f, rate, ch, n))
for dur, f, rate, ch, n in sorted(files):
    print(f'{f} {dur:9.3f}s {rate}Hz ch{ch} frames={n}')
