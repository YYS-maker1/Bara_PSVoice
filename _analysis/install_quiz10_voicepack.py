# -*- coding: utf-8 -*-
"""Install quiz10 voice-pack additions without rebuilding existing entries.

The quiz10 map/recvoice use voice ids that the current Ogg/FLAC packs do not
all contain.  This script stages (and optionally installs) new packages that
keep every existing entry byte-for-byte and add only the missing entries, sorted
by pz id.  It reads JPVoice.map / JPVoice.recvoice / JPVoice.idx to decide what
is needed, using the same encoder parameters as mkpzvpk.py / mkpzflac.py.

Usage (staging is safe while the game is running):
    python _analysis/install_quiz10_voicepack.py
    python _analysis/install_quiz10_voicepack.py --install   # game must be closed

Use a Python that has numpy + soundfile (this checkout used the system Python
3.13; the bundled DSH Python lacks soundfile).
"""
import argparse
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mkpzvpk as OGG
import mkpzflac as FLAC

ROOT = OGG.ROOT
CDVAW = os.path.join(ROOT, "cdvaw")
STAGE_DEFAULT = os.path.join(ROOT, "_dist", "quiz10_voicepack")
MARK = OGG.MARKER
RATE = 48000
TAIL_MS = 200
PAD_TO_MS = 0
GAIN_DB = -5.3


def log(*a):
    print(*a, flush=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_vtb(path):
    data = open(path, "rb").read()
    if len(data) % 12:
        raise ValueError("vtb size not multiple of 12: %s" % path)
    recs = []
    for i in range(0, len(data), 12):
        rid = data[i:i + 8].rstrip(b"\x00").decode("latin1")
        off = struct.unpack_from("<I", data, i + 8)[0]
        recs.append((rid, off))
    return recs


def old_entry_map(vpk, vtb):
    recs = read_vtb(vtb)
    total = os.path.getsize(vpk)
    by_off = sorted(recs, key=lambda x: x[1])
    out = {}
    for i, (rid, off) in enumerate(by_off):
        end = by_off[i + 1][1] if i + 1 < len(by_off) else total - len(MARK)
        if off < 0 or end < off:
            raise ValueError("bad offset for %s" % rid)
        out[rid] = (off, end - off)
    return out


def encode_missing_ogg(missing, tmpdir):
    os.makedirs(tmpdir, exist_ok=True)
    out = {}
    for n, e in enumerate(missing):
        vid = "pz%06d" % e
        r = OGG._encode_one((n, vid, e, RATE, tmpdir, TAIL_MS, PAD_TO_MS, GAIN_DB))
        if r is None:
            raise SystemExit("missing Ogg source for AFS entry %d (%s)" % (e, vid))
        _idx, _vid, path, size, _srcb, dur = r
        blob = open(path, "rb").read()
        dsz = struct.unpack_from("<I", blob, 40)[0]
        g = OGG.last_noneos_granule(blob[44:])
        samples = dsz // 2
        if g > 0 and samples > g:
            log("  !! %s data %.3fs > granule %.3fs" % (
                vid, samples / RATE, g / RATE))
        out[vid] = path
        log("  Ogg + %s  source %.2fs  data %.3fs  %d KB" % (
            vid, dur, samples / RATE, len(blob) // 1024))
    return out


def encode_missing_flac(missing, tmpdir):
    os.makedirs(tmpdir, exist_ok=True)
    out = {}
    for n, e in enumerate(missing):
        r = FLAC.work((n, e, tmpdir))
        if r is None:
            raise SystemExit("missing FLAC source for AFS entry %d" % e)
        _idx, _vid, path, size, frames, fsz = r
        blob = open(path, "rb").read()
        if blob[:4] != b"RIFF" or blob[8:12] != b"WAVE":
            raise SystemExit("bad FLAC wrapper for entry %d" % e)
        dsz = struct.unpack_from("<I", blob, 40)[0]
        # mkpzflac writes the *true* sample count in the WAV data field and
        # appends TAIL_MS of silence to the FLAC stream.
        tail = int(RATE * TAIL_MS / 1000)
        if dsz // 2 + tail != frames:
            log("  !! FLAC entry %d header samples %d + tail %d != encoded %d" % (
                e, dsz // 2, tail, frames))
        out["pz%06d" % e] = path
        log("  FLAC + pz%06d  %d samples  %d KB" % (e, frames, len(blob) // 1024))
    return out


def compare_entries(old_vpk, old_map, new_vpk, new_records):
    """Byte-compare every pre-existing entry between old and new packages."""
    new_pos = {rid: off for rid, off in new_records}
    bad = 0
    with open(old_vpk, "rb") as a, open(new_vpk, "rb") as b:
        for rid, (off, ln) in old_map.items():
            a.seek(len(MARK) + off)
            b.seek(len(MARK) + new_pos[rid])
            left = ln
            while left:
                n = min(left, 1024 * 1024)
                x = a.read(n)
                y = b.read(n)
                if x != y:
                    bad += 1
                    break
                left -= n
    return bad


def build_pack(kind, old_vpk, old_vtb, missing, new_paths, stage, tmp_root):
    tag = "pz" if kind == "ogg" else "pzflac"
    stage_vpk = os.path.join(stage, tag + ".vpk")
    stage_vtb = os.path.join(stage, tag + ".vtb")
    old_map = old_entry_map(old_vpk, old_vtb)
    new_ids = set(new_paths)
    all_ids = sorted(set(old_map) | new_ids)
    records = []
    pos = 0
    with open(old_vpk, "rb") as src, open(stage_vpk, "wb") as dst:
        src.seek(0)
        dst.write(src.read(len(MARK)))
        for rid in all_ids:
            if rid in old_map:
                off, ln = old_map[rid]
                src.seek(len(MARK) + off)
                blob = src.read(ln)
                if len(blob) != ln:
                    raise SystemExit("short read %s from %s" % (rid, old_vpk))
            else:
                blob = open(new_paths[rid], "rb").read()
            dst.write(blob)
            records.append((rid, pos))
            pos += len(blob)
    if pos + len(MARK) != os.path.getsize(stage_vpk):
        raise SystemExit("size check failed for %s" % stage_vpk)
    ids = [r for r, _ in records]
    offs = [o for _, o in records]
    if ids != sorted(ids) or offs != sorted(offs):
        raise SystemExit("order check failed for %s" % tag)
    with open(stage_vtb, "wb") as f:
        for rid, off in records:
            f.write(rid.encode("ascii")[:8].ljust(8, b"\x00") + struct.pack("<I", off))
    bad = compare_entries(old_vpk, old_map, stage_vpk, records)
    if bad:
        raise SystemExit("%d old entries changed in %s" % (bad, tag))
    log("  %s: old %d + new %d = %d entries; old entries byte-identical" % (
        tag, len(old_map), len(new_ids), len(records)))
    return {
        "tag": tag,
        "old_vpk": old_vpk, "old_vtb": old_vtb,
        "stage_vpk": stage_vpk, "stage_vtb": stage_vtb,
        "old_entries": len(old_map),
        "added_entries": sorted(new_ids, key=lambda s: int(s[2:])),
        "new_entries": len(records),
        "old_vpk_sha256": sha256(old_vpk),
        "old_vtb_sha256": sha256(old_vtb),
        "new_vpk_sha256": sha256(stage_vpk),
        "new_vtb_sha256": sha256(stage_vtb),
        "old_size": os.path.getsize(old_vpk),
        "new_size": os.path.getsize(stage_vpk),
    }


def game_running():
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq Bara_re.exe"],
            stderr=subprocess.DEVNULL, text=True, errors="ignore")
        return "Bara_re.exe" in out
    except Exception:
        return False


def install(stage, report):
    if game_running():
        raise SystemExit("Bara_re.exe is running; close the game before --install")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for item in report["packs"]:
        for suffix in (".vpk", ".vtb"):
            src = os.path.join(CDVAW, item["tag"] + suffix)
            bak = src + ".bak-quiz10-" + stamp
            shutil.copy2(src, bak)
            log("backup", bak)
    for item in report["packs"]:
        for suffix in (".vpk", ".vtb"):
            dst = os.path.join(CDVAW, item["tag"] + suffix)
            src = item["stage_vpk"] if suffix == ".vpk" else item["stage_vtb"]
            shutil.copy2(src, dst)
            log("installed", dst)
    return stamp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default=STAGE_DEFAULT)
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--label", default="quiz10")
    args = ap.parse_args()
    os.makedirs(args.stage, exist_ok=True)
    needed = OGG.needed_entries()
    log("needed AFS entries (map play=1 plus recvoice, via idx):", len(needed))

    old_ogg = os.path.join(CDVAW, "pz.vpk")
    old_ogg_t = os.path.join(CDVAW, "pz.vtb")
    old_flac = os.path.join(CDVAW, "pzflac.vpk")
    old_flac_t = os.path.join(CDVAW, "pzflac.vtb")
    ogg_have = set(old_entry_map(old_ogg, old_ogg_t))
    flac_have = set(old_entry_map(old_flac, old_flac_t))
    want = {"pz%06d" % e for e in needed}
    ogg_miss = sorted(want - ogg_have, key=lambda s: int(s[2:]))
    flac_miss = sorted(want - flac_have, key=lambda s: int(s[2:]))
    log("Ogg missing:", len(ogg_miss), ogg_miss)
    log("FLAC missing:", len(flac_miss), flac_miss)
    if not ogg_miss and not flac_miss:
        report = {"label": args.label, "needed": len(needed),
                  "ogg_missing": [], "flac_missing": [], "packs": []}
    else:
        tmp = os.path.join(args.stage, "_tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp, exist_ok=True)
        new_ogg = encode_missing_ogg([int(s[2:]) for s in ogg_miss],
                                     os.path.join(tmp, "ogg"))
        new_flac = encode_missing_flac([int(s[2:]) for s in flac_miss],
                                       os.path.join(tmp, "flac"))
        packs = []
        if ogg_miss:
            packs.append(build_pack("ogg", old_ogg, old_ogg_t, ogg_miss,
                                    new_ogg, args.stage, tmp))
        if flac_miss:
            packs.append(build_pack("flac", old_flac, old_flac_t, flac_miss,
                                    new_flac, args.stage, tmp))
        report = {
            "label": args.label,
            "needed": len(needed),
            "ogg_missing": ogg_miss,
            "flac_missing": flac_miss,
            "packs": packs,
        }
        # verify the staged packages contain every needed entry
        for item in packs:
            have = set(old_entry_map(item["stage_vpk"], item["stage_vtb"]))
            miss = want - have
            if miss:
                raise SystemExit("staged %s still missing %d entries: %s" % (
                    item["tag"], len(miss), sorted(miss)[:10]))
            log("  %s coverage OK: %d/%d needed entries" % (
                item["tag"], len(want), len(want)))
        shutil.rmtree(tmp, ignore_errors=True)

    if args.install:
        stamp = install(args.stage, report)
        report["installed_at"] = stamp
    report["dll_sha256"] = sha256(os.path.join(ROOT, "JPVoice.dll"))
    report["map_sha256"] = sha256(os.path.join(ROOT, "JPVoice.map"))
    report["recvoice_sha256"] = sha256(os.path.join(ROOT, "JPVoice.recvoice"))
    report["idx_sha256"] = sha256(os.path.join(ROOT, "JPVoice.idx"))
    rp = os.path.join(args.stage, "install_report.json")
    with open(rp, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    log("report", rp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
