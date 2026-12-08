"""vmc_decode.py：.vmc 指令流解码器（定长参数表）
模型: 指令 = [op][op 专属数量的参数]
已定: 0/1/2/4 -> 0 参, 3/11/12/14/15 -> 1 参, 18/20 -> 3 参
"""
import struct, sys, re, json
from collections import Counter
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
VMCDIR = r"D:\Cyc Rose\Bara_re\_analysis\vmc"
IDREC = re.compile(rb'^[a-z][a-z0-9][0-9]{6}\x00\x00\x00\x00$')

ARITY = {0: 0, 1: 0, 2: 0, 3: 1, 4: 0, 5: 0, 6: 0, 7: 0, 8: 0, 9: 0, 10: 0,
         11: 1, 12: 1, 13: 1, 14: 1, 15: 1, 16: 1, 17: 0, 18: 3, 19: 0, 20: 3,
         21: 0, 22: 0, 23: 0, 24: 0, 25: 0, 26: 0, 27: 0, 28: 0, 29: 0, 30: 0, 31: 0}


def pool_start(B, code_end):
    for p in range(max(0, code_end-8192)//4, len(B)//4):
        p4 = p*4
        if B[p4] == 0: continue
        e = p4
        while e < len(B) and B[e] != 0 and e-p4 < 400: e += 1
        seg = B[p4:e]
        if len(seg) >= 12 and b"\x0d\x0a" in seg and sum(1 for c in seg if c >= 0x80) > len(seg)*0.3:
            return p4
    return None


def parse_pool(B, start):
    pos, items = start, []
    while pos + 4 <= len(B):
        if pos+12 <= len(B) and IDREC.match(B[pos:pos+12]):
            items.append(("ID", pos, B[pos:pos+8].decode())); pos += 12; continue
        if B[pos] == 0:
            n = 0
            while pos+n < len(B) and B[pos+n] == 0: n += 1
            pos += (n+3)//4*4; continue
        j, ok = pos, True
        while j < len(B) and B[j] != 0:
            c = B[j]
            if c == 0x0d and j+1 < len(B) and B[j+1] == 0x0a: j += 2; continue
            if c < 0x20 or c == 0x7f: ok = False; break
            j += 2 if (0x81 <= c <= 0x9f or 0xe0 <= c <= 0xfc) else 1
        if not ok or j == pos: pos += 4; continue
        items.append(("TXT", pos, B[pos:j].decode("cp932", "replace"))); pos += ((j-pos)+3)//4*4
    return items


def load(tag):
    B = open(rf"{VMCDIR}\{tag}.vmc.bin", "rb").read()
    WC = struct.unpack("<I", B[:4])[0]
    ps = pool_start(B, 4+WC*4)
    W = struct.unpack("<%dI" % ((ps-4)//4), B[4:ps])
    items = parse_pool(B, ps)
    at = {p: (k, v, i) for i, (k, p, v) in enumerate(items)}
    return W, at, items


def decode(W):
    """返回 (指令列表, 是否精确结束, 错误位置)"""
    ins, i, n = [], 0, len(W)
    while i < n:
        op = W[i]
        if op > 32:
            return ins, False, i
        a = ARITY[op]
        ins.append((i, op, list(W[i+1:i+1+a])))
        i += 1 + a
    return ins, i == n, None


if __name__ == "__main__":
    for tag in (sys.argv[1:] or ["0106"]):
        W, at, items = load(tag)
        ins, ok, err = decode(W)
        print(f"{tag}: N={len(W)} 指令={len(ins)} 精确结束={ok} err@{err}")
        print("  op 频次:", Counter(o for _, o, _ in ins).most_common())
        if not ok:
            print(f"  停下的位置 {err} 附近:", W[max(0,(err or 0)-6):(err or 0)+6])
