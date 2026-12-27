"""Extract BGM commands from PS2/PSP .vmc scripts.

PS2/PSP VMC command format (verified in PCSX2 at 0x6340 and 0x89aa):

    op18(1, 3, 2)   # system command #2 = BGM (handler table index 2 -> 0x33330007)
    op0
    op3(argc)       # number of BGM arguments (always 3 in PS2/PSP)
    op0
    op3(arg0)       # 0
    op0
    op3(arg1)       # mode: 0=play, 1=fade, 2=stop
    op0
    op3(arg2)       # engine BGM field index (0-based; actual track = arg2+1; stop 0)
    op0             # execute
    ...

The high-level CGame command is 0x33330007 (the same ID as the PC BGM command).
Runtime: [0,0,24] sets CGame BGM field to 24 (actual track 25); [0,2,0] sets it to -1.
The generator adds 1 when converting a play command to the PC/audio 1-based track id.

Usage:
    py vmc_bgm_extract.py [--psp] [--out FILE]
Output:
    _analysis/ps2_bgm_events.tsv (and _analysis/psp_bgm_events.tsv with --psp)

Only the BGM command is extracted here; PC-story alignment is a separate step.
"""
import csv
import os
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"D:\Cyc Rose\Bara_re"
AN = os.path.join(ROOT, "_analysis")
VMCDIR = os.path.join(AN, "vmc")
PSPDIR = os.path.join(AN, "psp", "vmc")

sys.path.insert(0, AN)
import vmc_decode as D  # noqa: E402
import vmc_pairs as V  # noqa: E402


def psp_words(path):
    """Load a PSP .vmc (same [WORDCOUNT][words][pool] layout)."""
    b = open(path, "rb").read()
    wc = struct.unpack("<I", b[:4])[0]
    ps = D.pool_start(b, 4 + wc * 4)
    if ps is None:
        raise ValueError("pool start not found")
    w = struct.unpack("<%dI" % ((ps - 4) // 4), b[4:ps])
    return w


def decode_words(w):
    ins = []
    i, n = 0, len(w)
    while i < n:
        op = w[i]
        a = V.ARITY.get(op)
        if a is None:
            return ins, False
        ins.append((i, op, tuple(w[i + 1:i + 1 + a])))
        i += 1 + a
    return ins, i == n


def extract_bgm(ins):
    """Return [(cmd_pos, exec_pos, argc, args_tuple), ...]."""
    out = []
    n = len(ins)
    for i, (pos, op, a) in enumerate(ins):
        if not (op == 18 and len(a) == 3 and a[1] == 3 and a[2] == 2):
            continue
        j = i + 1
        if j >= n or ins[j][1] != 0:
            continue
        j += 1
        if j >= n or ins[j][1] != 3:
            continue
        argc = ins[j][2][0]
        j += 1
        if argc < 0 or argc > 16:
            continue
        argv = []
        ok = True
        for _ in range(argc):
            if j >= n or ins[j][1] != 0:
                ok = False
                break
            j += 1
            if j >= n or ins[j][1] != 3:
                ok = False
                break
            argv.append(ins[j][2][0])
            j += 1
        if not ok:
            continue
        # After the last argument j points at the final op0 (execute marker).
        exec_pos = ins[j][0] if j < n and ins[j][1] == 0 else -1
        out.append((pos, exec_pos, argc, tuple(argv)))
    return out


def load_context(ch):
    """Load scene rows for a PS2 chapter, ordered by VMC position.

    Returns list of (vmc_pos, ps_rec, pc_no, ps_vid, pc_text, ps_text).
    """
    rec_pos = {}
    for line in open(os.path.join(AN, "vmc_pairs.tsv"), encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 7 and p[0] == ch:
            rec_pos[int(p[1])] = int(p[2])
    path = os.path.join(ROOT, "_answer", "scene_%s.tsv" % ch)
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            try:
                ps_rec = int(r["ps_rec"] or -1)
                pc_no = int(r["pc_no"] or 0)
            except ValueError:
                continue
            if ps_rec < 0:
                continue
            pos = rec_pos.get(ps_rec)
            if pos is None:
                continue
            rows.append((pos, ps_rec, pc_no, r.get("ps_vid") or "",
                         r.get("pc_text") or "", r.get("ps_text") or ""))
    rows.sort()
    return rows


def dialogue_text(tag):
    """For chapters without scene TSV (op, 0109), return a record-position list
    of (pos, rec, voice_id, text) with non-resource dialogue text."""
    try:
        recs, _, _ = V.extract(tag)
    except Exception:
        return []
    out = []
    res = ("bg", "ta", "sc", "ev", "se", "m2/", "jy", "ju", "ka")
    for r in sorted(recs, key=lambda x: x["pos"]):
        tx = r.get("txt") or ""
        t = tx.replace("\r", "").replace("\n", "").strip()
        if len(t) < 2:
            continue
        if t.startswith(res) and len(t) < 30:
            continue
        if "「" not in t and "『" not in t and len(t) < 4:
            continue
        out.append((r["pos"], r.get("no"), r.get("id") or "", tx))
    return out


def clean(s, limit=240):
    s = (s or "").replace("\t", " ").replace("\r", " ").replace("\n", " ")
    s = " ".join(s.split())
    return s[:limit]


def dump_source(source, tags, out_path, use_context=True):
    header = ["chapter", "source", "cmd_pos", "exec_pos", "argc", "mode",
              "track", "arg0", "arg1", "arg2", "next_ps_rec", "next_pc_no",
              "next_ps_vid", "next_pc_text", "next_ps_text"]
    w = csv.writer(open(out_path, "w", encoding="utf-8", newline="\n"),
                   delimiter="\t", lineterminator="\n")
    w.writerow(header)
    total = new = 0
    for tag in tags:
        if source == "ps2":
            try:
                dec = V.decode_stream(tag)
                ins, exact = dec[4], dec[5]
            except Exception as e:
                print("skip", source, tag, e)
                continue
        else:
            path = os.path.join(PSPDIR, tag + ".vmc")
            if not os.path.exists(path):
                continue
            try:
                ins, exact = decode_words(psp_words(path))
            except Exception as e:
                print("skip", source, tag, e)
                continue
        bgms = extract_bgm(ins)
        if not bgms:
            continue
        ctx = load_context(tag) if (use_context and source == "ps2") else []
        dlg = dialogue_text(tag) if (use_context and not ctx) else []
        for cmd_pos, exec_pos, argc, argv in bgms:
            args = list(argv) + [0] * (3 - len(argv))
            mode = args[1] if len(args) > 1 else -1
            track = args[2] if len(args) > 2 else -1
            next_row = None
            if ctx:
                next_row = next((r for r in ctx if r[0] > cmd_pos), None)
            elif dlg:
                d = next((r for r in dlg if r[0] > cmd_pos), None)
                if d:
                    next_row = (d[0], d[1], "", d[2], "", d[3])
            if next_row:
                _, ps_rec, pc_no, ps_vid, pc_text, ps_text = next_row
            else:
                ps_rec = pc_no = ps_vid = pc_text = ps_text = ""
            w.writerow([tag, source, cmd_pos, exec_pos, argc, mode, track,
                        args[0], args[1], args[2], ps_rec, pc_no, ps_vid,
                        clean(pc_text), clean(ps_text)])
            total += 1
            if 20 <= track <= 30:
                new += 1
    print(f"{source}: {total} BGM commands, new tracks(20-30): {new}, "
          f"exact={exact if 'exact' in locals() else '?'} -> {out_path}")
    return total, new


def main():
    psp = "--psp" in sys.argv
    out = None
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    tags = sorted(f[:-8] for f in os.listdir(VMCDIR)
                  if f.endswith(".vmc.bin"))
    # Keep the story scripts (chapters + prologue).  The system files have no
    # BGM commands and some (ed/date/kumi) do not decode as full streams.
    story = [t for t in tags if t == "op" or t.isdigit()]
    ps2_out = out or os.path.join(AN, "ps2_bgm_events.tsv")
    dump_source("ps2", story, ps2_out)
    if psp:
        psp_tags = [t for t in story
                    if os.path.exists(os.path.join(PSPDIR, t + ".vmc"))]
        psp_out = os.path.join(AN, "psp_bgm_events.tsv")
        dump_source("psp", psp_tags, psp_out)


if __name__ == "__main__":
    main()
