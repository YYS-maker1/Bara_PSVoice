"""_diffwatch.py —— 盯内存：把 snd 对象 + CGame 前若干字节里"变化"的 4 字节立刻打出来。

用途：让用户点一下界面上的某个开关，看它到底写在哪 —— 只报"稀疏变化"的偏移
（每帧都在跳的计数器会被自动过滤掉）。

用法:
    python _analysis/re/_diffwatch.py [秒数=180] [snd字节=0x2000] [cg字节=0x4000]
"""
import ctypes
import struct
import sys
import time

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
_argv = sys.argv
sys.argv = ["_chvol"]
import _chvol as C                                          # noqa: E402
sys.argv = _argv

secs = int(sys.argv[1]) if len(sys.argv) > 1 else 180
S1 = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x2000
S2 = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0x4000


def rdblock(h, addr, n):
    buf = ctypes.create_string_buffer(n)
    got = ctypes.c_size_t()
    C.k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got))
    return buf.raw[:n]


def main():
    pid = C.find_pid()
    if not pid:
        print("找不到 Bara_re.exe")
        return 1
    h = C.k32.OpenProcess(C.PROCESS_QUERY_INFORMATION | C.PROCESS_VM_READ, False, pid)
    base = C.module_base(h)
    cg = C.rd(h, base + 0x1AE554)
    snd = C.rd(h, cg + 0x364)
    print("cg=%08X snd=%08X  扫描 %d 秒" % (cg, snd, secs), flush=True)

    blocks = [("snd", snd, S1, rdblock(h, snd, S1)),
              ("cg", cg, S2, rdblock(h, cg, S2))]
    counts = {}
    t0 = time.time()
    last_note = 0.0
    while time.time() - t0 < secs:
        now = time.time() - t0
        for i, (name, addr, size, prev) in enumerate(blocks):
            cur = rdblock(h, addr, size)
            if cur == prev:
                continue
            changed = [(off, struct.unpack_from("<I", prev, off)[0],
                        struct.unpack_from("<I", cur, off)[0])
                       for off in range(0, size, 4)
                       if prev[off:off + 4] != cur[off:off + 4]]
            blocks[i] = (name, addr, size, cur)
            for (off, o, n) in changed:
                k = (name, off)
                counts[k] = counts.get(k, 0) + 1
                if counts[k] <= 4:          # 前几次就报；之后当作"一直在跳"静音
                    print("%7.1fs  %s+0x%03X  %d -> %d   (第%d次)"
                          % (now, name, off, o, n, counts[k]), flush=True)
        if now - last_note > 30:
            last_note = now
            print("%7.1fs  ...还在盯" % now, flush=True)
        time.sleep(0.12)
    print("结束", flush=True)
    C.k32.CloseHandle(h)
    return 0


sys.exit(main())
