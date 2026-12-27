# -*- coding: utf-8 -*-
"""Shared constants/helpers for the PC/PSP scene comparison harness."""
import json
import os
import time
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"D:\Cyc Rose\Bara_re"
AN = os.path.join(ROOT, "_analysis")
BASE = os.path.join(AN, "pc_psp_test")
STATE_DIR = os.path.join(BASE, "state")
RUNS_DIR = os.path.join(BASE, "runs")
PAUSE_FILE = os.path.join(BASE, "PAUSED")
CONTROL_LOG = os.path.join(BASE, "control.log")
MANIFEST = os.path.join(BASE, "manifest.tsv")
VOICE_TABLE = os.path.join(BASE, "quiz9_expected_voice.tsv")
SCENES_JSON = os.path.join(AN, "quiz9_all_obs", "scene_list.json")
QUIZ9_DIR = os.path.join(ROOT, "_answer", "quiz9")
JP_LOG = os.path.join(os.environ.get("TEMP", r"C:\Windows\Temp"), "JPVoice.log")


def ensure_dirs():
    os.makedirs(STATE_DIR, exist_ok=True)
    os.makedirs(RUNS_DIR, exist_ok=True)


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def is_paused():
    return os.path.exists(PAUSE_FILE)


def wait_if_paused(on_pause=None, on_resume=None, poll=0.2):
    """Block while the user's pause flag exists; never send input while paused."""
    if not is_paused():
        return False
    if on_pause:
        on_pause()
    while is_paused():
        time.sleep(poll)
    if on_resume:
        on_resume()
    return True


def log(msg, path=None, echo=True):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    if echo:
        print(line, flush=True)
    if path:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
                f.flush()
        except OSError:
            pass
    return line


def atomic_json(path, obj):
    tmp = path + ".tmp"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {} if default is None else default


def read_ini_values(path):
    vals = {}
    try:
        for ln in open(path, encoding="utf-8", errors="replace"):
            ln = ln.strip()
            if not ln or ln.startswith(";") or ln.startswith("#") or "=" not in ln:
                continue
            k, v = ln.split("=", 1)
            if k.strip() in ("verbose", "bgm", "bgmdebug", "newbgm", "newvoice"):
                vals[k.strip()] = v.strip()
    except OSError:
        pass
    return vals
