import sys

p = sys.argv[1] if len(sys.argv) > 1 else "JPVoice.ini"
raw = open(p, "rb").read()
lines = raw.split(b"\n")
out = []
hit = 0
for l in lines:
    if l.startswith(b"voicedir="):
        out.append(b"voicedir=\r")
        hit += 1
    else:
        out.append(l)
assert hit == 1, "voicedir 行数=%d" % hit
open(p, "wb").write(b"\n".join(out))
print("voicedir cleared")
