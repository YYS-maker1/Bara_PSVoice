# -*- coding: utf-8 -*-
"""PSP (PPSSPP) activity-photo BGM capture driver.

The driver:
  * resumes from a JSON checkpoint;
  * reaches the activity-photo matrix (from boot/title/list/scene as needed);
  * selects the PSP group + page + slot from psp_manifest.tsv;
  * starts FFmpeg-free PPSSPP audio recording (menu command 40167) before
    entering the scene;
  * advances the scene with Circle and detects the return to the event list
    from screenshots (menu references in refs/);
  * stops recording and stores the per-scene wav + metadata + screenshots;
  * checks the global PAUSE file before every synthetic mouse/keyboard action.

Run with the bundled Python (Pillow+numpy):
  C:\\Users\\Cecil\\.dsh\\...\\python.exe _analysis\\pc_psp_test\\psp_driver.py --run 0102_psp_test --groups 6
"""
import argparse
import csv
import ctypes
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import common as C
import psp_win as W
import psp_audio as A
from psp_screens import Screens

PPSSPP_EXE = r"C:\Program Files\PPSSPP\PPSSPPWindows64.exe"
ISO = r"E:\bara psp ps2\baraPSP.ISO"
PSP_MANIFEST = os.path.join(C.BASE, "psp_manifest.tsv")


def load_targets(groups_filter):
    rows = []
    with open(PSP_MANIFEST, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if str(r.get("ps_has", "")).strip() != "1":
                continue
            gid = int(r["group_id"])
            if groups_filter and gid not in groups_filter:
                continue
            rows.append(r)
    return rows


class Driver:
    def __init__(self, args):
        self.args = args
        self.run_dir = os.path.join(C.RUNS_DIR, args.run)
        os.makedirs(self.run_dir, exist_ok=True)
        self.audio_dir = os.path.join(self.run_dir, "audio")
        os.makedirs(self.audio_dir, exist_ok=True)
        self.ts = time.strftime("%Y%m%d_%H%M%S")
        self.session_log = os.path.join(self.run_dir, "session_%s.log" % self.ts)
        self.cp_path = os.path.join(C.STATE_DIR, "psp_checkpoint_%s.json" % args.run)
        self.cp = C.load_json(self.cp_path, {"run": args.run, "done": {}, "sessions": []})
        self.cp.setdefault("done", {})
        self.cp.setdefault("sessions", [])
        self.screens = Screens()
        self.inp = None
        self.hwnd = None
        self.current_group = None
        self.furoku_ready = False
        self.matrix_pos = (1, 1)
        self.paused_announced = False

    def log(self, msg):
        C.log(msg, self.session_log)

    def pause(self):
        if C.is_paused():
            if not self.paused_announced:
                self.log("PAUSED (input frozen)")
                self.paused_announced = True
            while C.is_paused():
                time.sleep(0.2)
            self.log("RESUMED")
            self.paused_announced = False

    def find_window(self):
        h = W.find_window()
        if h:
            self.hwnd = h
            self.inp = W.Input(h, pause=self.pause, log=self.log)
        return h

    def launch(self):
        # close any existing PPSSPP
        h = W.find_window()
        if h:
            import ctypes
            pid = ctypes.c_ulong()
            ctypes.windll.user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
            self.log("closing existing PPSSPP pid=%s" % pid.value)
            subprocess.run(["taskkill", "/F", "/PID", str(pid.value)],
                           capture_output=True, text=True)
            time.sleep(2.0)
        self.log("launching PPSSPP %s" % PPSSPP_EXE)
        self.furoku_ready = False
        self.current_group = None
        self.matrix_pos = (1, 1)
        subprocess.Popen([PPSSPP_EXE, ISO], cwd=os.path.dirname(PPSSPP_EXE))
        t0 = time.time()
        while time.time() - t0 < 40:
            if self.find_window():
                self.log("PPSSPP window hwnd=%s" % hex(self.hwnd))
                self.resize_client(1440, 810)
                return True
            time.sleep(0.5)
        self.log("!! PPSSPP window did not appear")
        return False

    def resize_client(self, want_w=1440, want_h=810):
        """Keep the PPSSPP client at the 16:9 size used for reference captures."""
        try:
            x0, y0, x1, y1 = W.window_rect(self.hwnd)
            cx, cy, cw, ch = W.client_rect(self.hwnd)
            if (cw, ch) == (want_w, want_h):
                return True
            ow = (x1 - x0) + (want_w - cw)
            oh = (y1 - y0) + (want_h - ch)
            new_x, new_y = 140, 120
            ctypes.WinDLL("user32").MoveWindow(self.hwnd, new_x, new_y, ow, oh, True)
            time.sleep(0.8)
            nx, ny, nw, nh = W.client_rect(self.hwnd)
            self.log("resized PPSSPP client %dx%d -> %dx%d" % (cw, ch, nw, nh))
            return (nw, nh) == (want_w, want_h)
        except Exception as e:
            self.log("!! resize_client failed: %s" % e)
            return False

    def ensure_window(self):
        if self.find_window():
            return True
        return self.launch()

    def grab(self, path=None):
        """Capture PPSSPP client area.  Focus is refocused if another window is in front."""
        self.pause()
        if not W.is_foreground(self.hwnd):
            W.focus(self.hwnd, self.pause, self.log)
        return W.capture_client(self.hwnd, path)

    def kind(self, img=None):
        if img is None:
            img = self.grab()
        k, sc = self.screens.kind(img)
        return k, sc

    def press(self, name, wait=0.0):
        return self.inp.key(name, after=wait)

    def wait_kind(self, pred, timeout=8.0, poll=0.25, desc=""):
        t0 = time.time()
        last = None
        while time.time() - t0 < timeout:
            try:
                k, sc = self.kind()
            except Exception as e:
                self.log("capture error: %s" % e)
                time.sleep(poll)
                continue
            last = k
            if pred(k):
                return k
            time.sleep(poll)
        self.log("wait_kind timeout (%s), last=%s" % (desc, last))
        return last

    # ------------------------------------------------------------ boot / menus
    def reach_matrix(self, max_seconds=180, boot_mode=False):
        """From any state, get to the activity-photo pairing matrix."""
        t0 = time.time()
        scene_presses = 0
        while time.time() - t0 < max_seconds:
            self.pause()
            k, sc = self.kind()
            if k == "matrix":
                self.log("at matrix")
                return True
            if k == "notice":
                self.log("boot: notice -> circle")
                self.press("circle", 1.5)
            elif k == "opening":
                self.log("boot: opening movie -> start")
                self.press("start", 1.5)
            elif k == "title":
                self.log("boot: title -> start")
                self.press("start", 1.0)
            elif k == "title_menu":
                # Fresh boot: the top item (最初から始める) is selected.
                self.log("boot: title menu -> 付録")
                for _ in range(3):
                    self.press("down", 0.10)
                self.press("circle", 2.0)
            elif k == "furoku":
                if not self.furoku_ready:
                    # First entry after a fresh boot: cursor is at the top-left
                    # butterfly.  Down+Right = 活動写真.  Do NOT normalise with
                    # Up/Left here: this menu wraps, not clamps.
                    self.log("boot: furoku -> 活動写真")
                    self.press("down", 0.10)
                    self.press("right", 0.10)
                    self.furoku_ready = True
                else:
                    self.log("furoku: cursor should still be on 活動写真")
                self.matrix_pos = (1, 1)
                self.press("circle", 2.2)
            elif k == "group_list":
                self.log("at group list, back to matrix")
                self.press("cross", 1.5)
            else:
                # unrecognised screen: during a fresh boot this is the opening
                # movie/fade (Start skips it); mid-run it is usually a scene
                # (Circle advances it).
                if boot_mode:
                    self.press("start", 0.8)
                else:
                    if scene_presses >= 800:
                        self.log("!! too many scene advances in reach_matrix; restarting")
                        self.launch()
                        return self.reach_matrix(max_seconds=max_seconds, boot_mode=True)
                    self.press("circle", 0.35)
                scene_presses += 1
        self.log("!! reach_matrix failed")
        return False

    def reset_matrix_to_topleft(self):
        """Matrix cursor wraps in both axes, so re-enter it from 付録 to reset.

        In this PSP game, entering 活動写真 from 付録 always puts the rose at
        row 1 col 1.  The 付録 cursor must be on 活動写真 (maintained by
        furoku_ready).  Returns True when a fresh matrix screen is reached.
        """
        self.press("cross", 1.2)
        k = self.wait_kind(lambda x: x == "furoku", timeout=4.0, desc="furoku")
        if k != "furoku":
            self.log("!! reset_matrix: expected furoku, got %s" % k)
            return False
        if not self.furoku_ready:
            self.press("down", 0.10)
            self.press("right", 0.10)
            self.furoku_ready = True
        self.press("circle", 2.0)
        k = self.wait_kind(lambda x: x == "matrix", timeout=6.0, desc="matrix")
        if k != "matrix":
            self.log("!! reset_matrix: did not re-enter matrix (got %s)" % k)
            return False
        return True

    def select_matrix_group(self, row, col):
        self.log("select matrix group row=%d col=%d (cursor %s)" %
                 (row, col, self.matrix_pos))
        # The PSP matrix wraps in both axes.  Track our own cursor position and
        # move downward/rightward with modular deltas; no clamping assumptions.
        cr, cc = self.matrix_pos
        down_n = (row - cr) % 8
        right_n = (col - cc) % 6
        for _ in range(down_n):
            self.press("down", 0.10)
        for _ in range(right_n):
            self.press("right", 0.10)
        self.press("circle", 1.0)
        k = self.wait_kind(lambda x: x == "group_list", timeout=8.0, desc="group list")
        if k != "group_list":
            self.log("!! failed to enter group row=%d col=%d (kind=%s)" % (row, col, k))
            return False
        self.matrix_pos = (row, col)
        return True

    def ensure_group(self, group_name, row, col):
        if self.current_group == group_name:
            k, _ = self.kind()
            if k == "group_list":
                return True
        if not self.reach_matrix():
            return False
        if not self.select_matrix_group(row, col):
            return False
        self.current_group = group_name
        self.log("entered group list: %s" % group_name)
        return True

    # ------------------------------------------------------------ list / scene
    def reset_group_list(self):
        """Within the same PSP group, Cross->matrix->Circle resets the list to
        page 1, slot 0.  (The list cursor wraps, so key-count normalisation is
        not reliable; re-entry resets it deterministically.)"""
        self.press("cross", 1.2)
        k = self.wait_kind(lambda x: x == "matrix", timeout=4.0, desc="matrix")
        if k != "matrix":
            self.log("!! reset_list: expected matrix after Cross, got %s" % k)
            return False
        self.press("circle", 1.5)
        k = self.wait_kind(lambda x: x == "group_list", timeout=6.0, desc="group list")
        if k != "group_list":
            self.log("!! reset_list: did not re-enter group list (got %s)" % k)
            return False
        return True

    def goto_page_slot(self, page, slot):
        if not self.reset_group_list():
            return False
        # Re-entering a group resets the cursor to slot 0 but *remembers the
        # page number* (verified: a page-2 exit re-entered on page 2).  L
        # clamps at page 1 (unlike the cursor, which wraps).
        for _ in range(10):
            self.press("L", 0.06)
        for _ in range(max(0, page - 1)):
            self.press("R", 0.10)
        row = slot // 4
        col = slot % 4
        for _ in range(row):
            self.press("down", 0.08)
        for _ in range(col):
            self.press("right", 0.08)
        return True

    def advance_scene_to_list(self, max_inputs, entry_wait=4.0):
        """Wait for the entry BGM, then press circle until a menu screen appears."""
        if entry_wait:
            # polling screenshots while waiting also proves the emulator is alive
            t0 = time.time()
            while time.time() - t0 < entry_wait:
                self.pause()
                time.sleep(0.2)
        presses = 0
        last_kind = "scene"
        while presses < max_inputs:
            self.pause()
            # One press, then poll for a menu for ~0.9s without issuing another
            # input.  This avoids double-advancing into the next scene when the
            # last line returns to the event list.
            self.press("circle", 0.0)
            presses += 1
            returned = None
            t0 = time.time()
            while time.time() - t0 < 0.95:
                self.pause()
                time.sleep(0.16)
                try:
                    k, _ = self.kind()
                except Exception:
                    k = "scene"
                last_kind = k
                if k != "scene":
                    # confirm with a second frame
                    time.sleep(0.18)
                    k2, _ = self.kind()
                    if k2 == k:
                        returned = k
                        break
            if returned:
                return presses, returned
            if presses % 100 == 0:
                self.log("... advancing scene, presses=%d" % presses)
        return presses, last_kind

    def save_png(self, img, name):
        p = os.path.join(self.run_dir, name)
        img.save(p)
        return p

    def run_scene(self, row, target):
        key = "%s:%s" % (target["group_id"], target["scene_idx"])
        psp_key = "%s:%s" % (target["psp_group"], target["psp_scene_idx"])
        title = target.get("title_full") or target.get("title") or ""
        page = int(target.get("psp_page") or 1)
        slot = int(target.get("psp_slot") or 0)
        self.log("scene %s -> PSP %s page=%d slot=%d title=%s" %
                 (key, psp_key, page, slot, title))
        if self.current_group != target["psp_group"]:
            ok = self.ensure_group(target["psp_group"],
                                   int(target.get("psp_matrix_row") or 0),
                                   int(target.get("psp_matrix_col") or 0))
            if not ok:
                return False
        for attempt in (1, 2):
            # make sure we are on the group list (a previous failure may have
            # returned to the matrix or another screen)
            k, _ = self.kind()
            if k != "group_list":
                if k == "matrix":
                    if not self.select_matrix_group(int(target.get("psp_matrix_row") or 0),
                                                    int(target.get("psp_matrix_col") or 0)):
                        continue
                else:
                    if not self.reach_matrix():
                        continue
                    if not self.select_matrix_group(int(target.get("psp_matrix_row") or 0),
                                                    int(target.get("psp_matrix_col") or 0)):
                        continue
            if not self.goto_page_slot(page, slot):
                self.log("!! failed to position list cursor for %s attempt %d" % (key, attempt))
                continue
            list_img = self.save_png(self.grab(), "list_%s_%s.png" % (key.replace(":", "_"), self.ts))
            try:
                wav, wall_start = A.start(self.inp, self.log)
            except Exception as e:
                self.log("!! audio start failed: %s" % e)
                return False
            self.press("circle", 0.0)
            enter_wall = time.time()
            k = self.wait_kind(lambda x: x == "scene", timeout=6.0, desc="scene entry")
            if k != "scene":
                self.log("!! scene did not start (kind=%s) attempt %d" % (k, attempt))
                try:
                    A.stop(self.inp, self.log, wav)
                except Exception:
                    pass
                # back to matrix/list for another try
                if k == "group_list":
                    continue
                return False
            entry_img = self.save_png(self.grab(), "entry_%s_%s.png" %
                                      (key.replace(":", "_"), self.ts))
            presses, end_kind = self.advance_scene_to_list(self.args.max_inputs,
                                                           entry_wait=self.args.entry_wait)
            end_img = self.save_png(self.grab(), "end_%s_%s.png" %
                                    (key.replace(":", "_"), self.ts))
            try:
                astat = A.stop(self.inp, self.log, wav)
            except Exception as e:
                self.log("!! audio stop failed: %s" % e)
                astat = {"path": wav, "bytes": 0}
            audio_copy = None
            original_deleted = False
            if not self.args.no_copy_audio:
                try:
                    base = os.path.basename(wav)
                    dst = os.path.join(self.audio_dir, base)
                    shutil.copy2(wav, dst)
                    if os.path.getsize(wav) == os.path.getsize(dst):
                        audio_copy = dst
                        # The run-directory copy is authoritative and lives on
                        # D:; drop the original PPSSPP recording on C: so the
                        # 331-scene run does not fill the system/OneDrive disk.
                        try:
                            os.remove(wav)
                            original_deleted = True
                        except OSError as e:
                            self.log("!! could not delete original audio: %s" % e)
                    else:
                        self.log("!! audio copy size mismatch; keeping original %s" % wav)
                except Exception as e:
                    self.log("!! audio copy failed: %s" % e)
            ok = end_kind in ("group_list", "matrix", "title", "title_menu", "furoku")
            if end_kind == "matrix":
                self.current_group = None
            elif end_kind != "group_list":
                self.current_group = None
            meta = {
                "key": key, "psp_key": psp_key, "group_id": target["group_id"],
                "scene_idx": target["scene_idx"], "title": title,
                "psp_group": target["psp_group"],
                "psp_scene_idx": target["psp_scene_idx"],
                "psp_page": page, "psp_slot": slot,
                "presses": presses, "end_kind": end_kind,
                "audio": audio_copy or wav, "audio_original": wav,
                "audio_original_deleted": original_deleted,
                "audio_copy": audio_copy,
                "audio_bytes": astat.get("bytes", 0),
                "audio_start_wall": wall_start, "enter_wall": enter_wall,
                "enter_offset": round(enter_wall - wall_start, 3),
                "entry_screenshot": entry_img, "end_screenshot": end_img,
                "list_screenshot": list_img,
                "session": self.ts, "done_at": C.now(),
            }
            with open(os.path.join(self.run_dir,
                                   "psp_%s_%s.meta.json" % (key.replace(":", "_"), self.ts)),
                      "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=1)
            if not ok:
                self.log("!! scene %s ended on unexpected screen %s" % (key, end_kind))
                self.cp.setdefault("failed", {})[key] = {
                    "why": "unexpected_end", "end_kind": end_kind,
                    "meta": meta, "when": C.now()}
                C.atomic_json(self.cp_path, self.cp)
                return False
            self.cp["done"][key] = meta
            self.cp.setdefault("failed", {}).pop(key, None)
            C.atomic_json(self.cp_path, self.cp)
            self.log("DONE %s %s presses=%d end=%s audio=%s" %
                     (key, title, presses, end_kind, os.path.basename(wav)))
            return True
        self.log("!! scene %s failed after attempts" % key)
        self.cp.setdefault("failed", {})[key] = {"why": "entry_failed", "when": C.now()}
        C.atomic_json(self.cp_path, self.cp)
        return False

    def main(self):
        targets = load_targets(self.args.groups_set)
        if self.args.scenes.strip():
            wanted = {int(x) for x in self.args.scenes.split(",") if x.strip().isdigit()}
            targets = [t for t in targets if int(t["scene_idx"]) in wanted]
        if not targets:
            self.log("no targets")
            return 2
        # group by psp group, preserving manifest order of first appearance
        psp_groups = []
        for t in targets:
            if t["psp_group"] not in psp_groups:
                psp_groups.append(t["psp_group"])
        self.cp["sessions"].append({"session": self.ts, "started": C.now(),
                                    "run": self.args.run,
                                    "groups": self.args.groups,
                                    "targets": len(targets), "pid": os.getpid()})
        C.atomic_json(self.cp_path, self.cp)
        self.log("PSP runner start run=%s session=%s targets=%d psp_groups=%s" %
                 (self.args.run, self.ts, len(targets), psp_groups))
        if self.args.use_current:
            if not self.ensure_window():
                return 2
            self.resize_client(1440, 810)
        else:
            if not self.launch():
                return 2
            time.sleep(1.0)
        if not self.reach_matrix(boot_mode=not self.args.use_current):
            return 1
        ran = 0
        for pg in psp_groups:
            gt = [t for t in targets if t["psp_group"] == pg]
            # order by psp scene idx for predictable page/slot traversal
            gt.sort(key=lambda t: int(t["psp_scene_idx"]))
            # enter this group once
            first = gt[0]
            if not self.ensure_group(pg, int(first.get("psp_matrix_row") or 0),
                                     int(first.get("psp_matrix_col") or 0)):
                self.log("!! could not enter PSP group %s" % pg)
                return 1
            for t in gt:
                key = "%s:%s" % (t["group_id"], t["scene_idx"])
                if key in self.cp["done"]:
                    continue
                if self.args.max_scenes and ran >= self.args.max_scenes:
                    self.log("max-scenes reached")
                    return 0
                self.pause()
                ok = self.run_scene(int(t.get("group_id") or 0), t)
                if not ok:
                    self.log("!! scene %s failed; stopping for manual check" % key)
                    return 1
                ran += 1
        self.log("run complete: %d scene(s) this session, total done=%d" %
                 (ran, len(self.cp["done"])))
        return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="0102_psp_test")
    ap.add_argument("--groups", default="6")
    ap.add_argument("--scenes", default="")
    ap.add_argument("--max-scenes", type=int, default=0)
    ap.add_argument("--max-inputs", type=int, default=2500)
    ap.add_argument("--entry-wait", type=float, default=4.0)
    ap.add_argument("--no-copy-audio", action="store_true")
    ap.add_argument("--use-current", action="store_true",
                    help="use the already-running PPSSPP instead of relaunching it")
    args = ap.parse_args()
    args.groups_set = {int(x) for x in args.groups.split(",") if x.strip().isdigit()}
    d = Driver(args)
    try:
        rc = d.main()
    except KeyboardInterrupt:
        d.log("KeyboardInterrupt")
        rc = 130
    except Exception as e:
        import traceback
        d.log("EXCEPTION: %s\n%s" % (e, traceback.format_exc()))
        rc = 1
    finally:
        d.cp["sessions"][-1]["finished"] = C.now()
        C.atomic_json(d.cp_path, d.cp)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
