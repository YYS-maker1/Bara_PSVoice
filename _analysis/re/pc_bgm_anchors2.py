import sys, os, csv, glob, re, struct
sys.path.insert(0, r'D:\Cyc Rose\Bara_re\_analysis\re')
from spt_parse import load, parse
sys.stdout.reconfigure(encoding='utf-8')
ROOT = r'D:\Cyc Rose\Bara_re'
BGM = (0x66660007, 0x33330007)
MSG = (0x66660007, 0x3333001B)
DROP = set("\u2026\u2015\u2014\u2010\uff0d \t\r\n\u3000")
NAME = re.compile(r"^[\u3040-\u30ff\u4e00-\u9fff]{1,6}\r?\n")

def norm(s):
    return ''.join(c for c in s if c not in DROP)

def load_texts(ch):
    b = load(ch + '.spt')
    D = list(struct.unpack_from('<%dI' % (len(b)//4), b, 0))
    tbl = D[5]
    def one(k):
        if k < 0: return ''
        off = D[tbl+k]*4
        if off < 0 or off >= len(b): return ''
        raw = b[off:off+600]
        e = raw.find(b'\0')
        if e >= 0: raw = raw[:e]
        return raw.decode('cp932', 'replace')
    return b, tbl, one

# load scene tsv rows by chapter
scene = {}
for f in glob.glob(os.path.join(ROOT, '_answer', 'scene_*.tsv')):
    ch = os.path.basename(f)[6:10]
    rows = []
    with open(f, encoding='utf-8', errors='replace') as fh:
        r = csv.DictReader(fh, delimiter='\t')
        for row in r:
            try:
                pcno = int(row['pc_no'] or 0); psrec = int(row['ps_rec'] or -1)
            except Exception:
                continue
            rows.append((pcno, psrec, row.get('pc_vid') or '', row.get('pc_text') or '', row.get('ps_vid') or ''))
    scene[ch] = rows

def match_scene(ch, text):
    nt = norm(NAME.sub('', text))
    # also strip leading ascii/cp932 prefix before first quote
    q = nt.find('「')
    cand = [nt]
    if q >= 0: cand.append(nt[q:])
    out = []
    for pcno, psrec, vid, pctext, psvid in scene.get(ch, []):
        npc = norm(pctext)
        if not npc: continue
        for c in cand:
            if npc and (npc == c or npc in c or c in npc):
                if min(len(npc), len(c)) >= 4:
                    out.append((pcno, psrec, psvid, pctext))
                    break
    # prefer unique psrec; dedupe
    seen = set(); uniq = []
    for x in out:
        if x[1] not in seen:
            seen.add(x[1]); uniq.append(x)
    return uniq

out = open(os.path.join(ROOT, '_analysis', 'pc_bgm_anchors2.tsv'), 'w', encoding='utf-8', newline='\n')
out.write('chapter\tic\tmsg_idx\ttrack\tfade\ttext\tmatches\n')
for f in sorted(x for x in os.listdir(os.path.join(ROOT, 'spt')) if x.endswith('.spt') and x[:4].isdigit()):
    ch = f[:4]
    b, tbl, one = load_texts(ch)
    ins = parse(b)
    msgs = [(j, ip, extra[0]) for j, (ip, ln, op, sub, arg, extra) in enumerate(ins)
            if (op, sub) == MSG and extra and extra[0] not in (0xFFFFFFFF,)]
    for j, (ip, ln, op, sub, arg, extra) in enumerate(ins):
        if (op, sub) != BGM: continue
        argv = list(extra[:arg])
        track = argv[0] if argv else None
        fade = argv[1] if len(argv) > 1 else None
        nxt = [(mj, mip, pcno) for mj, mip, pcno in msgs if mj > j]
        if nxt:
            idx = nxt[0][2]
        else:
            prev = [(mj, mip, pcno) for mj, mip, pcno in msgs if mj < j]
            idx = prev[-1][2] if prev else None
        text = one(idx) if idx is not None else ''
        ms = match_scene(ch, text)
        out.write(f'{ch}\t{ip*4}\t{idx}\t{track}\t{fade}\t{text.replace(chr(9)," ").replace(chr(13)," ").replace(chr(10)," ")}\t{ms}\n')
out.close()
print('done')
