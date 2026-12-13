"""把 JPVoice.ini 里的 vstop= 改成 -1（跟随游戏里的「音声を続ける」），并在上面补一行 GBK 注释。"""
import sys

p = sys.argv[1] if len(sys.argv) > 1 else "JPVoice.ini"
raw = open(p, "rb").read()
lines = raw.split(b"\r\n")

if any(l.startswith(b"vstop=-1") for l in lines):
    print("already vstop=-1")
    sys.exit(0)

out = []
hit = 0
for l in lines:
    if l.startswith(b"vstop="):
        out.append("; vstop=-1：跟随游戏里的「音声を続ける」（○=这句没播完也接着放，×=到下一句就停）"
                   .encode("gbk"))
        out.append(b"vstop=-1")
        hit += 1
    else:
        out.append(l)
assert hit == 1, "vstop 行数=%d" % hit
open(p, "wb").write(b"\r\n".join(out))
print("vstop=-1 写好")
