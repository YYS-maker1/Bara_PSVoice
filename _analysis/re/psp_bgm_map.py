import sys, os, struct, subprocess, re
sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
PSP = os.path.join(ROOT, '_analysis', 'psp_voices')
AFS = os.path.join(ROOT, '_analysis', 'psp', 'afs02.afs')
PC = os.path.join(ROOT, '_analysis', 'tmp_bgm_pc')
VG = os.path.join(ROOT, '_analysis', 'tools', 'vgm', 'vgmstream-cli.exe')
# titles
titles = []
for line in open(os.path.join(ROOT, 'spt', 'bgmlist.xtx'), 'rb').read().decode('cp932').splitlines():
    if line.strip():
        parts = line.split(',', 1)
        titles.append(parts[1])
# large entries sorted
large = []
for f in os.listdir(PSP):
    p = os.path.join(PSP, f)
    if f.endswith('.wav') and os.path.getsize(p) > 5*1024*1024:
        large.append(f[:-4])
large.sort()
b = open(AFS, 'rb').read()
n = struct.unpack_from('<I', b, 4)[0]
tab = b[8:8+n*8]

def pc_dur(track):
    raw = open(os.path.join(ROOT, 'wgq', f'{track:02d}.wgq'), 'rb').read()
    tmp = os.path.join(os.environ['TEMP'], 'pcbgm_info.ogg')
    open(tmp, 'wb').write(raw[64:])
    r = subprocess.run([VG, '-i', tmp], capture_output=True, text=True, errors='replace')
    os.remove(tmp)
    m = re.search(r'stream total samples: (\d+) \(([\d:.]+) seconds\)', r.stdout + r.stderr)
    return (int(m.group(1)), m.group(2)) if m else (0, '')

out = open(os.path.join(ROOT, '_analysis', 'psp_bgm_map.tsv'), 'w', encoding='utf-8', newline='\n')
out.write('track\ttitle\tpsp_afs_entry\tpsp_adx_loop_frames\tpsp_adx_loop_seconds\tpc_wgq_frames\tpc_wgq_seconds\n')
for i, entry in enumerate(large, 1):
    off, size = struct.unpack_from('<II', tab, int(entry)*8)
    data = b[off:off+size]
    loop_frames = struct.unpack_from('>I', data, 0x0c)[0]
    loop_sec = loop_frames / 44100.0
    pcf, pcs = pc_dur(i)
    out.write(f'{i}\t{titles[i-1]}\t{entry}\t{loop_frames}\t{loop_sec:.3f}\t{pcf}\t{pcs}\n')
out.close()
print('wrote map')
