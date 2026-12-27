# -*- coding: utf-8 -*-
"""PPSSPP audio recording control (menu command 40167) with file accounting."""
import glob
import os
import time

AUDIO_DIR = r"C:\Users\Cecil\OneDrive\文档\PPSSPP\PSP\AUDIO"
WAV_GLOB = "ULJM05802_*.wav"


def wavs():
    return sorted(glob.glob(os.path.join(AUDIO_DIR, WAV_GLOB)), key=os.path.getmtime)


def newest():
    fs = wavs()
    return fs[-1] if fs else None


def _size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def active(settle=0.6):
    """Heuristic: recording is active if the newest wav is growing."""
    p = newest()
    if not p:
        return False
    s0 = _size(p)
    time.sleep(settle)
    s1 = _size(p)
    return s1 > s0


def ensure_off(inp, log, wait=2.0):
    """Stop recording if the newest file is still being written."""
    if not active():
        return False
    log("audio: recording appears active; toggling off")
    inp.audio_toggle()
    t0 = time.time()
    while time.time() - t0 < wait:
        time.sleep(0.3)
        if not active(0.4):
            log("audio: recording stopped")
            return True
    log("!! audio: recording still active after toggle off")
    return True


def start(inp, log, timeout=5.0):
    """Toggle recording on and return (new_wav_path, wall_start_time)."""
    ensure_off(inp, log)
    before = set(wavs())
    t0 = time.time()
    if not inp.audio_toggle():
        raise RuntimeError("failed to post audio toggle")
    p = None
    while time.time() - t0 < timeout:
        time.sleep(0.15)
        new = [x for x in wavs() if x not in before]
        if new:
            p = new[-1]
            break
    if not p:
        raise RuntimeError("audio recording did not create a new wav")
    # wait until the header has been written and the first data is flowing
    t1 = time.time()
    while time.time() - t1 < 2.0:
        if _size(p) > 0:
            break
        time.sleep(0.1)
    log("audio: started %s (%d bytes)" % (os.path.basename(p), _size(p)))
    return p, t0


def stop(inp, log, path, timeout=6.0):
    """Toggle recording off, wait for the file to stop growing, return stats."""
    t0 = time.time()
    inp.audio_toggle()
    last = _size(path)
    stable = 0
    while time.time() - t0 < timeout:
        time.sleep(0.25)
        cur = _size(path)
        if cur == last:
            stable += 1
            if stable >= 2:
                break
        else:
            stable = 0
            last = cur
    size = _size(path)
    log("audio: stopped %s size=%d bytes (%.1fs wall since toggle)" %
        (os.path.basename(path), size, time.time() - t0))
    return {"path": path, "bytes": size, "stopped": time.time()}
