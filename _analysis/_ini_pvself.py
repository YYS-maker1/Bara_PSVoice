"""往 JPVoice.ini（GBK）里补一行 pvself=1（幂等）。"""
import io
import sys

p = sys.argv[1] if len(sys.argv) > 1 else "JPVoice.ini"
raw = open(p, "rb").read()
lines = raw.split(b"\r\n")

if any(l.startswith(b"pvself=") for l in lines):
    print("already there")
    sys.exit(0)

# 插在 native= 那一行后面，附一行 GBK 注释
out = []
for l in lines:
    out.append(l)
    if l.startswith(b"native="):
        out.append("; pvself=1（默认）：引擎要求播 pz*（履历里的音符按钮）时，改成我们自己 waveOut 播"
                   .encode("gbk"))
        out.append(b"pvself=1")

open(p, "wb").write(b"\r\n".join(out))
print("pvself=1 added")
