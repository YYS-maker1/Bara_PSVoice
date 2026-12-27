# -*- coding: utf-8 -*-
"""PC activity-photo scene runner for the PC/PSP BGM+voice comparison.

This reuses the proven navigation from quiz9_all_obs/observe_driver.py but keeps
its own checkpoint and raw per-scene logs.  Every synthetic mouse click goes
through the pause flag (common.PAUSE_FILE); a global Ctrl+Alt+P listener can be
started with control.py.

The PC output is a raw JPVoice.log slice per scene plus a filtered BGM/voice
events TSV.  The runner never edits the quiz9 observation files.
"""
import argparse
import csv
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import common as C

OBSERVE = os.path.join(C.AN, "quiz9_all_obs", "observe_driver.py")
LOG_KINDS = {
    "BGMINJ", "BGMENTRY", "BGMQ", "BGMCALL", "BGMOFF",
    "CHAP", "CHAP-STATE", "REC2", "REC2B", "RECNEXT",
    "AV-PLAY", "AV-OFF", "AV-DRY", "AV-PENDING", "NATIVE-PLAY",
    "PC", "PC-EMPTY", "PV", "P2", "PZPLAY", "WAVPLAY", "WAVSTOP",
    "SELFWAIT", "NATSTOP-PREV", "SELFPVOL", "PZVOLCHARA",
    "LINE", "CMPTXT", "NOMAP", "TXTPTR",
}


def load_observe():
    src = open(OBSERVE, encoding="utf-8").read().rsplit("main()", 1)[0]
    ns = {"__name__": "pc_runner_observe"}
    exec(compile(src, OBSERVE, "exec"), ns)
    return ns


def parse_bool(s):
    return s.strip().lower() in ("1", "true", "yes", "on")


def prepare_ini_for_test(log):
    """Ensure the five test switches are 1 and keep the file read-only.

    Called only when the game is not running (after a reboot, the runner can
    relaunch StartJP.exe itself).  The file attribute prevents the title
    screen from writing verbose back to 0 during startup.
    """
    path = os.path.join(C.ROOT, "JPVoice.ini")
    try:
        with open(path, "r", encoding="utf-8", newline="") as f:
            txt = f.read()
    except OSError as e:
        log("!! cannot read JPVoice.ini: %s" % e)
        return False
    try:
        ctypes.windll.kernel32.SetFileAttributesW(path, 0x80)  # normal
    except Exception:
        pass
    changed = False
    for key in ("verbose", "bgm", "bgmdebug", "newbgm", "newvoice"):
        pat = re.compile(r"(?m)^" + key + r"=.*$")
        if pat.search(txt):
            new = pat.sub(key + "=1", txt, count=1)
        else:
            new = txt + ("\n" if txt and not txt.endswith("\n") else "") + key + "=1\n"
        if new != txt:
            txt = new
            changed = True
    try:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(txt)
        ctypes.windll.kernel32.SetFileAttributesW(path, 0x80 | 0x1)  # read-only
        log("prepared JPVoice.ini for test (verbose/bgm/bgmdebug/newbgm/newvoice=1, read-only)")
        return True
    except OSError as e:
        log("!! cannot write JPVoice.ini: %s" % e)
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="0102_pc")
    ap.add_argument("--groups", default="6", help="comma-separated quiz9 group ids")
    ap.add_argument("--scenes", default="", help="optional comma-separated scene indices")
    ap.add_argument("--max-scenes", type=int, default=0)
    ap.add_argument("--interval-ms", type=int, default=180)
    ap.add_argument("--max-clicks", type=int, default=1800)
    ap.add_argument("--allow-config-mismatch", action="store_true")
    ap.add_argument("--no-launch", action="store_true",
                    help="do not launch StartJP.exe automatically if the game is not running")
    args = ap.parse_args()

    C.ensure_dirs()
    run_dir = os.path.join(C.RUNS_DIR, args.run)
    os.makedirs(run_dir, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    session_log = os.path.join(run_dir, "session_%s.log" % ts)
    cp_path = os.path.join(C.STATE_DIR, "pc_checkpoint_%s.json" % args.run)

    def log(msg):
        C.log(msg, session_log)

    # ---- refuse to test with logging/BGM/voice disabled --------------------
    def game_running():
        try:
            out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Bara_re.exe", "/NH"],
                                 capture_output=True, text=True, errors="replace").stdout
            return "Bara_re.exe" in out
        except Exception:
            return False

    vals = C.read_ini_values(os.path.join(C.ROOT, "JPVoice.ini"))
    log("JPVoice.ini values: %s" % vals)
    bad = [k for k in ("verbose", "bgm", "bgmdebug", "newbgm", "newvoice")
           if vals.get(k) != "1"]
    if bad and not args.allow_config_mismatch:
        if not args.no_launch and not game_running():
            log("INI not test-ready and game is not running; preparing INI and launching")
            prepare_ini_for_test(log)
            vals = C.read_ini_values(os.path.join(C.ROOT, "JPVoice.ini"))
            log("JPVoice.ini values after prepare: %s" % vals)
            bad = [k for k in ("verbose", "bgm", "bgmdebug", "newbgm", "newvoice")
                   if vals.get(k) != "1"]
        if bad:
            log("ABORT: INI keys not 1: %s (set verbose=1,bgm=1,bgmdebug=1,newbgm=1,newvoice=1 and restart via StartJP.exe)" % bad)
            return 2

    ns = load_observe()
    data = json.load(open(C.SCENES_JSON, encoding="utf-8"))
    geom = data["geom"]
    ns["KNOWN_HEADERS"][:] = [g["header_sig"] for g in data["groups"] if g.get("header_sig")]

    def head_same_relaxed(a, b):
        # The original head_same required <=4 binary differences.  Real lists
        # can differ by more when a name is anti-aliased/scaled: group5 needed
        # 6 cells, group16 needed 10 cells (gray only 2.27 / 2.46 vs the next
        # closest group at ~5.4+ gray).  The gray score remains the reliable
        # discriminator, so relax the binary near-threshold count.
        if not a or not b or len(a) != len(b):
            return False
        gray = sum(abs(x - y) for x, y in zip(a, b)) / float(len(a))
        bz = sum(1 for x, y in zip(a, b) if (x >= 90) != (y >= 90))
        return gray <= 3.0 and bz <= 12

    ns["head_same"] = head_same_relaxed
    groups = [g for g in data["groups"] if str(g["gid"]) in {x.strip() for x in args.groups.split(",") if x.strip()}]
    if not groups:
        log("no matching groups: %s" % args.groups)
        return 2
    wanted_scenes = None
    if args.scenes.strip():
        wanted_scenes = {int(x) for x in args.scenes.split(",") if x.strip()}

    # Expected rec range per scene (for catching a wrong tile / misclick before
    # marking a scene done).  Prefer manifest first/last; fall back to the old
    # quiz9 observation slice when the ledger has no rec (some scenes do).
    expected_ranges = {}
    try:
        for mr in csv.DictReader(open(C.MANIFEST, encoding="utf-8"), delimiter="\t"):
            key = (int(mr["group_id"]), int(mr["scene_idx"]))
            emin = int(mr["first_rec"]) if str(mr.get("first_rec", "")).strip().isdigit() else None
            emax = int(mr["last_rec"]) if str(mr.get("last_rec", "")).strip().isdigit() else None
            if emin is None or emax is None:
                old = os.path.join(C.AN, "quiz9_all_obs", "scenes",
                                   "g%02d_s%03d.tsv" % (key[0], key[1]))
                recs_old = []
                try:
                    for ln in open(old, encoding="utf-8", errors="replace"):
                        if "\tREC2\t" not in ln:
                            continue
                        m = re.search(r"chap=\d+ rec=(\d+)", ln)
                        if m:
                            recs_old.append(int(m.group(1)))
                except OSError:
                    pass
                if recs_old:
                    emin, emax = min(recs_old), max(recs_old)
            expected_ranges[key] = (emin, emax)
    except OSError:
        pass

    # Expected displayed text per scene (from the old full PC observation).  REC2
    # is produced by the patch's text matcher and can pick a duplicate line from
    # another scene (e.g. scene17's first line "ただいま帰りました" was matched
    # to rec209 in scene4).  Scene identity is therefore validated by the text
    # actually shown, with REC2 range only as a secondary/diagnostic signal.
    expected_texts = {}
    try:
        pair_to_gid = {g["name"]: g["gid"] for g in data["groups"]}
        with open(os.path.join(C.AN, "quiz9_all_obs", "scene_lines.tsv"), encoding="utf-8") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                gid = pair_to_gid.get(r.get("pair", ""))
                if gid is None:
                    continue
                try:
                    sidx = int(r.get("scene_idx", ""))
                except (TypeError, ValueError):
                    continue
                expected_texts.setdefault((gid, sidx), []).append(r.get("text", "") or "")
    except OSError:
        pass

    def norm_text(s):
        return re.sub(r"[\s\u3000「」『』]", "", s or "")

    # Text that appears in the event-list UI (scene titles/notes/group names).
    # CMPTXT is used as a fallback for very short lines that never emit LINE;
    # these labels must not count as displayed dialogue during validation.
    menu_titles = set()
    for g in data.get("groups", []):
        for k in ("name", "list_title", "row_name", "col_name"):
            menu_titles.add(norm_text(g.get(k, "")))
        for s in g.get("scenes", []):
            menu_titles.add(norm_text(s.get("title", "")))
            menu_titles.add(norm_text(s.get("note", "")))
    menu_titles.discard("")

    def display_lines(text):
        out = []
        for ln in text.splitlines():
            p = ln.split("\t")
            if len(p) >= 4 and p[1] in ("LINE", "CMPTXT"):
                t = p[3]
                if p[1] == "CMPTXT" and norm_text(t) in menu_titles:
                    continue
                if t and (not out or out[-1] != t):
                    out.append(t)
        return out

    def validate_scene_text(raw, expected):
        exp = [norm_text(x) for x in expected if x]
        exp = [x for x in exp if x]
        disp = [norm_text(x) for x in display_lines(raw)]
        disp = [x for x in disp if x]
        if not exp:
            return None, {}
        joined_d = "".join(disp)
        joined_e = "".join(exp)
        first_ok = any(d in joined_e for d in disp[:15])
        matched = sum(1 for e in exp if e in joined_d)
        coverage = matched / max(1, len(exp))
        # First-line detection can be disturbed by a transition/leftover frame
        # (or by CMPTXT list labels).  If almost the whole expected script was
        # displayed, the scene identity is still certain.
        ok = (first_ok and (coverage >= 0.35 or len(exp) <= 2)) or coverage >= 0.8
        return ok, {"first_text_ok": first_ok, "matched": matched,
                    "expected_n": len(exp), "display_n": len(disp),
                    "coverage": round(coverage, 3)}

    cp = C.load_json(cp_path, {"run": args.run, "done": {}, "sessions": []})
    cp.setdefault("done", {})
    cp.setdefault("sessions", [])
    cp["sessions"].append({"session": ts, "started": C.now(), "groups": args.groups,
                           "scene_filter": args.scenes, "pid": os.getpid()})
    C.atomic_json(cp_path, cp)

    log("PC runner start run=%s session=%s groups=%s" % (args.run, ts, args.groups))

    # Find game window (the game must already be running via StartJP.exe).
    hwnd = 0
    deadline = time.time() + 30
    while time.time() < deadline:
        pid = ns["find_pid"]()
        if pid:
            hwnd, cw, chh = ns["main_window"](pid)
            if hwnd:
                break
        time.sleep(1)
    if not hwnd and not args.no_launch:
        prepare_ini_for_test(log)
        try:
            log("launching StartJP.exe")
            subprocess.Popen([os.path.join(C.ROOT, "StartJP.exe")], cwd=C.ROOT)
        except Exception as e:
            log("!! StartJP launch failed: %s" % e)
        deadline = time.time() + 45
        while time.time() < deadline:
            pid = ns["find_pid"]()
            if pid:
                hwnd, cw, chh = ns["main_window"](pid)
                if hwnd:
                    break
            time.sleep(1)
    if not hwnd:
        log("ABORT: Bara_re window not found; launch with StartJP.exe first")
        return 2
    log("window hwnd=%s client=%sx%s" % (hex(hwnd), cw, chh))

    paused_announced = {"v": False}

    def wait_pause():
        if C.is_paused():
            if not paused_announced["v"]:
                log("PAUSED (input frozen)")
                paused_announced["v"] = True
            while C.is_paused():
                time.sleep(0.2)
            log("RESUMED")
            paused_announced["v"] = False

    orig_click = ns["click"]
    orig_focus = ns["focus"]
    u32 = ctypes.WinDLL("user32")
    k32 = ctypes.WinDLL("kernel32")

    def bring_fg(h):
        """Reliably activate the game even when Chrome/another window is in front."""
        u32.ShowWindow(h, 9)
        u32.BringWindowToTop(h)
        if u32.GetForegroundWindow() == h:
            return True
        fg = u32.GetForegroundWindow()
        tfg = u32.GetWindowThreadProcessId(fg, 0)
        tme = k32.GetCurrentThreadId()
        u32.AttachThreadInput(tme, tfg, True)
        u32.keybd_event(0x12, 0, 0, 0)
        try:
            u32.SetForegroundWindow(h)
            u32.SetFocus(h)
        except Exception:
            pass
        u32.keybd_event(0x12, 0, 2, 0)
        u32.AttachThreadInput(tme, tfg, False)
        time.sleep(0.15)
        return u32.GetForegroundWindow() == h

    def safe_click(h, x, y, hold_ms=None, right=False):
        wait_pause()
        if u32.GetForegroundWindow() != h:
            bring_fg(h)
            time.sleep(0.1)
        if hold_ms is None:
            return orig_click(h, x, y, right=right)
        return orig_click(h, x, y, hold_ms, right=right)

    def safe_focus(h):
        wait_pause()
        return bring_fg(h)

    ns["click"] = safe_click
    ns["focus"] = safe_focus
    try:
        safe_focus(hwnd)
    except Exception:
        pass

    # Save the raw log as it exists at the start of this session; the game
    # overwrites it on each launch, so this gives us a stable backup.
    if os.path.exists(C.JP_LOG):
        try:
            shutil.copyfile(C.JP_LOG, os.path.join(run_dir, "raw_before_%s.log" % ts))
        except OSError:
            pass

    def log_from(off):
        """Read JP log from off to current end; return (new_off, text)."""
        try:
            size = os.path.getsize(C.JP_LOG)
        except OSError:
            return off, ""
        if size < off:
            off = 0
        with open(C.JP_LOG, "rb") as f:
            f.seek(off)
            blob = f.read()
        return off + len(blob), blob.decode("utf-8", "replace")

    def has_rec2(text):
        # CHAP alone is not enough (it precedes the first displayed line and
        # clicking too early during a transition causes wild navigation).
        # A scene's first lines can fail the patch's text matcher and produce
        # no REC2 at all (e.g. group4 追跡), but the hook still logs LINE for
        # every displayed line.  Use LINE as an entry signal too.
        return ("\tREC2\t" in text or "\tREC2B\t" in text or
                "\tLINE\t" in text)

    def read_slice(off0, off1):
        try:
            if off1 <= off0:
                return ""
            with open(C.JP_LOG, "rb") as f:
                f.seek(off0)
                return f.read(off1 - off0).decode("utf-8", "replace")
        except OSError:
            return ""

    def slice_recs(off0, off1):
        recs = []
        for ln in read_slice(off0, off1).splitlines():
            if "\tREC2\t" not in ln:
                continue
            m = re.search(r"chap=\d+ rec=(\d+)", ln)
            if m:
                recs.append(int(m.group(1)))
        return recs

    def save_scene_slice(key, off0, off1, meta):
        try:
            if off1 <= off0:
                raw = ""
            else:
                with open(C.JP_LOG, "rb") as f:
                    f.seek(off0)
                    raw = f.read(off1 - off0).decode("utf-8", "replace")
        except OSError as e:
            meta["raw_error"] = str(e)
            raw = ""
        raw_path = os.path.join(run_dir, key + ".raw.log")
        with open(raw_path + ".tmp", "w", encoding="utf-8") as f:
            f.write(raw)
        os.replace(raw_path + ".tmp", raw_path)
        ev_path = os.path.join(run_dir, key + ".events.tsv")
        with open(ev_path + ".tmp", "w", encoding="utf-8", newline="") as f:
            f.write("t\tkind\tpayload\n")
            for ln in raw.splitlines():
                p = ln.split("\t")
                if len(p) < 3 or not p[0].isdigit():
                    continue
                if p[1] in LOG_KINDS:
                    payload = p[3].replace("\t", " ") if len(p) > 3 else ""
                    f.write("%s\t%s\t%s\n" % (p[0], p[1], payload))
        os.replace(ev_path + ".tmp", ev_path)
        meta["raw_log"] = raw_path
        meta["events"] = ev_path

    def save_raw_screen(name):
        try:
            w, h, raw = ns["grab"](hwnd)
            with open(os.path.join(run_dir, name), "wb") as f:
                f.write(("%d %d\n" % (w, h)).encode() + raw)
        except Exception:
            pass

    started = time.time()
    consecutive_fail = 0
    ran = 0

    try:
        for g in groups:
            gid = g["gid"]
            for s in sorted(g["scenes"], key=lambda x: x["idx"]):
                idx = s["idx"]
                if wanted_scenes is not None and idx not in wanted_scenes:
                    continue
                key = "%d:%d" % (gid, idx)
                if key in cp["done"]:
                    continue
                if args.max_scenes and ran >= args.max_scenes:
                    log("max-scenes reached")
                    return 0
                wait_pause()
                ok, _sig = ns["ensure_group_list"](hwnd, g, log)
                if not ok:
                    consecutive_fail += 1
                    cp.setdefault("failed", {})[key] = {"why": "ensure_group_list", "when": C.now()}
                    C.atomic_json(cp_path, cp)
                    save_raw_screen("fail_%s.png.raw" % key.replace(":", "_"))
                    log("!! couldn't enter group %d list (fail %d)" % (gid, consecutive_fail))
                    if consecutive_fail >= 3:
                        log("MANUAL: 3 consecutive group failures; stopping")
                        return 1
                    continue
                page = (idx - 1) // geom["list"]["per_page"] + 1
                slot = (idx - 1) % geom["list"]["per_page"]
                got = False
                off0 = os.path.getsize(C.JP_LOG) if os.path.exists(C.JP_LOG) else 0
                for attempt in (1, 2):
                    if ns["screen_kind"](ns["grab"](hwnd)) != "list":
                        ns["ensure_group_list"](hwnd, g, log)
                    ns["set_page"](hwnd, geom, page)
                    cx, cy = ns["slot_center"](geom, slot)
                    off0 = os.path.getsize(C.JP_LOG) if os.path.exists(C.JP_LOG) else 0
                    safe_click(hwnd, cx, cy)
                    t0 = time.time()
                    while time.time() - t0 < 15.0:
                        off, text = log_from(off0)
                        if has_rec2(text):
                            got = True
                            break
                        if ns["screen_kind"](ns["grab"](hwnd)) != "list":
                            # screen may be on a transition; wait a bit for REC2
                            pass
                        time.sleep(0.25)
                    if got:
                        break
                    log("!! tile click failed: group %d scene %d page %d slot %d attempt %d" %
                        (gid, idx, page, slot + 1, attempt))
                if not got:
                    consecutive_fail += 1
                    cp.setdefault("failed", {})[key] = {"why": "tile_not_entered", "when": C.now()}
                    C.atomic_json(cp_path, cp)
                    save_raw_screen("fail_%s.png.raw" % key.replace(":", "_"))
                    if consecutive_fail >= 3:
                        log("MANUAL: 3 consecutive scene-entry failures; stopping")
                        return 1
                    continue
                emin, emax = expected_ranges.get((gid, idx), (None, None))
                entry_end = os.path.getsize(C.JP_LOG) if os.path.exists(C.JP_LOG) else off0
                entry_recs = slice_recs(off0, entry_end)
                if entry_recs and emin is not None and emax is not None:
                    first_rec = entry_recs[0]
                    if first_rec < emin - 3 or first_rec > emax + 3:
                        # Not fatal: REC2 comes from text matching and duplicate
                        # lines can resolve to another scene's rec.  Final
                        # validation uses the actually displayed text.
                        log("note: entry REC2 first rec %d outside expected %s..%s; "
                            "will validate by displayed text" % (first_rec, emin, emax))
                consecutive_fail = 0
                clicks = 0
                end_kind = "story"
                while clicks < args.max_clicks:
                    wait_pause()
                    safe_click(hwnd, 180, 500, 100)
                    clicks += 1
                    time.sleep(args.interval_ms / 1000.0)
                    k = ns["screen_kind"](ns["grab"](hwnd))
                    if k != "story":
                        k2 = ns["kind_stable"](hwnd)
                        if k2 in ("list", "title", "furoku"):
                            end_kind = k2
                            break
                    if clicks % 200 == 0:
                        log("... group %d scene %d clicks=%d" % (gid, idx, clicks))
                if end_kind not in ("list", "title", "furoku"):
                    consecutive_fail += 1
                    cp.setdefault("failed", {})[key] = {"why": "scene_did_not_end", "clicks": clicks, "when": C.now()}
                    C.atomic_json(cp_path, cp)
                    save_raw_screen("fail_%s.png.raw" % key.replace(":", "_"))
                    log("!! scene %s did not return to list after %d clicks" % (key, clicks))
                    if consecutive_fail >= 3:
                        log("MANUAL: 3 consecutive scene failures; stopping")
                        return 1
                    continue
                time.sleep(0.4)
                off1 = os.path.getsize(C.JP_LOG) if os.path.exists(C.JP_LOG) else off0
                recs_seen = slice_recs(off0, off1)
                raw_slice = read_slice(off0, off1)
                exp_text = expected_texts.get((gid, idx), [])
                tx_ok, tx_stats = validate_scene_text(raw_slice, exp_text)
                in_range = []
                out_range = []
                rec_ok = bool(recs_seen)
                if emin is not None and emax is not None and recs_seen:
                    in_range = [r for r in recs_seen if emin - 3 <= r <= emax + 3]
                    out_range = [r for r in recs_seen if not (emin - 3 <= r <= emax + 3)]
                    rec_ok = (emin - 3 <= recs_seen[0] <= emax + 3 and
                              len(in_range) >= max(1, int(0.8 * len(recs_seen))))
                # Primary identity check: displayed text.  REC2 is a text-matcher
                # hint and legitimately maps duplicate lines to another scene's rec.
                valid = bool(tx_ok) if tx_ok is not None else rec_ok
                if tx_ok is not None and rec_ok and not valid:
                    # Text extraction can fail if hook formats change; accept when
                    # the REC2 range is strongly consistent, recording the anomaly.
                    log("note: text validation failed but REC2 range matched for %s; accepting" % key)
                    valid = True
                if not valid:
                    lo = min(recs_seen) if recs_seen else None
                    hi = max(recs_seen) if recs_seen else None
                    log("!! INVALID capture: group %d scene %d page %d slot %d: expected rec %s..%s, "
                        "got %s..%s (%d recs); text=%s" %
                        (gid, idx, page, slot + 1, emin, emax, lo, hi, len(recs_seen), tx_stats))
                    save_scene_slice("REJECT_%s_%s" % (key.replace(":", "_"), ts), off0, off1, {})
                    save_raw_screen("invalid_%s.png.raw" % key.replace(":", "_"))
                    cp.setdefault("failed", {})[key] = {
                        "why": "invalid_scene_text", "expected": [emin, emax],
                        "got": [lo, hi], "n": len(recs_seen), "text": tx_stats, "when": C.now()}
                    C.atomic_json(cp_path, cp)
                    log("normalizing to grid after invalid scene; rerun to retry")
                    ns["goto_grid"](hwnd, log)
                    return 1
                meta = {
                    "key": key, "group": gid, "group_name": g["name"], "scene": idx,
                    "title": s["title"], "note": s.get("note", ""),
                    "clicks": clicks, "end_kind": end_kind,
                    "in_range_n": len(in_range), "out_of_range_recs": out_range[:20],
                    "rec_ok": rec_ok, "text": tx_stats,
                    "off0": off0, "off1": off1, "session": ts,
                    "started": C.now(), "done_at": C.now(),
                }
                save_scene_slice(key.replace(":", "_"), off0, off1, meta)
                meta["bytes"] = off1 - off0
                with open(os.path.join(run_dir, key.replace(":", "_") + ".meta.json"), "w", encoding="utf-8") as f:
                    json.dump(meta, f, ensure_ascii=False, indent=1)
                cp["done"][key] = meta
                cp.get("failed", {}).pop(key, None)
                C.atomic_json(cp_path, cp)
                ran += 1
                log("DONE %s %s clicks=%d bytes=%d" % (key, s["title"], clicks, off1 - off0))
        log("run complete: %d scene(s) this session, total done=%d" % (ran, len(cp["done"])))
        return 0
    except KeyboardInterrupt:
        log("KeyboardInterrupt")
        return 130
    finally:
        try:
            if os.path.exists(C.JP_LOG):
                shutil.copyfile(C.JP_LOG, os.path.join(run_dir, "raw_after_%s.log" % ts))
        except OSError:
            pass
        cp["sessions"][-1]["finished"] = C.now()
        cp["sessions"][-1]["seconds"] = int(time.time() - started)
        C.atomic_json(cp_path, cp)


if __name__ == "__main__":
    raise SystemExit(main())
