# -*- coding: utf-8 -*-
"""Parse a PC scene raw JPVoice.log slice into actual BGM state changes.

Recognises:
  * BGMCALL ... queued=1 -> push a queued PC BGM command (a0 is the track id;
    an optional remap=N means the DLL will actually apply track N)
  * BGMQ ... stale pass / pass -> queued command was applied unchanged
  * BGMQ ... policy=... queued=1 -> queued command was consumed/dropped
  * BGMENTRY ... want=N ... apply -> set track N (0=stop)
  * BGMINJ ... mode=... track=... -> mode 2 stops, otherwise play track
The parser returns stable states per rec, collapsing multiple events at the
same rec to the last one (a stop immediately followed by a play is just a play).
"""
import re


def parse_raw(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    events = []
    queue = []
    last_rec = None
    first_rec = None

    def add(rec, action, track, source, detail):
        events.append({"rec": rec, "action": action, "track": track,
                       "source": source, "detail": detail})

    for li, ln in enumerate(lines):
        p = ln.split("\t")
        if len(p) < 2:
            continue
        # raw lines are: time \t KIND \t level \t payload
        t = p[0]
        kind = p[1]
        payload = p[3] if len(p) >= 4 else ""
        if kind == "REC2":
            m = re.search(r"rec=(\d+)", payload)
            if m:
                last_rec = int(m.group(1))
                if first_rec is None:
                    first_rec = last_rec
        elif kind == "BGMCALL":
            m = re.search(r"a0=(-?\d+)", payload)
            mq = re.search(r"queued=(\d+)", payload)
            mr = re.search(r"remap=(\d+)", payload)
            if m:
                a0 = int(m.group(1))
                # The remap table changes the queued argv before replaying it.
                if mr and int(mr.group(1)) > 0:
                    a0 = int(mr.group(1))
                if mq and mq.group(1) == "1":
                    queue.append((a0, li))
                else:
                    # bypassed the queue: the engine saw it directly
                    add(last_rec, "play" if a0 > 0 else "stop",
                        a0 if a0 > 0 else 0, "BGMCALL", payload)
        elif kind == "BGMQ":
            if "stale pass" in payload or payload.strip() == "pass":
                if queue:
                    a0, _ = queue.pop(0)
                    add(last_rec, "play" if a0 > 0 else "stop",
                        a0 if a0 > 0 else 0, "BGMQ-stale", payload)
            else:
                mq = re.search(r"queued=(\d+)", payload)
                ma = re.search(r"applied=(\d+)", payload)
                md = re.search(r"dropped=(\d+)", payload)
                if mq:
                    nq = int(mq.group(1))
                    na = int(ma.group(1)) if ma else 0
                    # Consume queued commands.  Applied commands are reported in
                    # FIFO order; the remaining ones were dropped/suppressed.
                    for k in range(nq):
                        if not queue:
                            break
                        a0, _ = queue.pop(0)
                        if k < na:
                            add(last_rec, "play" if a0 > 0 else "stop",
                                a0 if a0 > 0 else 0, "BGMQ-applied", payload)
        elif kind == "BGMENTRY":
            m = re.search(r"want=(-?\d+)", payload)
            if m:
                want = int(m.group(1))
                add(last_rec, "play" if want > 0 else "stop",
                    want if want > 0 else 0, "BGMENTRY", payload)
        elif kind == "BGMINJ":
            mm = re.search(r"mode=(\d+)", payload)
            mt = re.search(r"track=(\d+)", payload)
            if mm and mt:
                mode = int(mm.group(1))
                track = int(mt.group(1))
                if mode == 2 or track == 0:
                    add(last_rec, "stop", 0, "BGMINJ", payload)
                else:
                    add(last_rec, "play", track, "BGMINJ", payload)
    if first_rec is not None:
        for e in events:
            if e["rec"] is None:
                e["rec"] = first_rec
    # collapse same-rec events: keep the last action
    out = []
    for e in events:
        if out and out[-1]["rec"] == e["rec"]:
            out[-1] = e
        else:
            out.append(e)
    # collapse consecutive identical states
    seq = []
    for e in out:
        state = e["track"] if e["action"] == "play" else 0
        if seq and seq[-1]["state"] == state:
            seq[-1]["rec"] = e["rec"]
            seq[-1]["detail"] += " | " + e["detail"]
        else:
            seq.append({"rec": e["rec"], "state": state, "action": e["action"],
                        "source": e["source"], "detail": e["detail"]})
    return seq


def parse_orig(path):
    """BGM calls as the PC script would issue them with newbgm=0.

    This is the raw BGMCALL stream (a0=track, -1=stop), ignoring the runtime
    policy tables.  It is a diagnostic for deciding whether the PS2-derived
    entry overlay or the PC original cue better matches PSP behaviour.
    """
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    out = []
    first_rec = None
    last_rec = None
    for ln in lines:
        p = ln.split("\t")
        if len(p) < 2:
            continue
        kind = p[1]
        payload = p[3] if len(p) >= 4 else ""
        if kind == "REC2":
            m = re.search(r"rec=(\d+)", payload)
            if m:
                last_rec = int(m.group(1))
                if first_rec is None:
                    first_rec = last_rec
        elif kind == "BGMCALL":
            m = re.search(r"a0=(-?\d+)", payload)
            if not m:
                continue
            a0 = int(m.group(1))
            state = a0 if a0 > 0 else 0
            if out and out[-1]["state"] == state:
                continue
            out.append({"rec": last_rec, "state": state})
    if first_rec is not None:
        for e in out:
            if e["rec"] is None:
                e["rec"] = first_rec
    return out


if __name__ == "__main__":
    import sys, glob, os
    sys.stdout.reconfigure(encoding="utf-8")
    for path in sys.argv[1:] or sorted(glob.glob(os.path.join(
            os.path.dirname(__file__), "runs", "0102_pc_test", "6_*.raw.log")),
            key=lambda x: int(re.search(r"6_(\d+)", x).group(1))):
        sc = re.search(r"6_(\d+)", path).group(1)
        seq = parse_raw(path)
        print("scene", sc, [(e["rec"], e["state"]) for e in seq])
