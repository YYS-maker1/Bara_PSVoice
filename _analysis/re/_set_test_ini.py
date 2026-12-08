import io, re

p = r"D:\Cyc Rose\Bara_re-native\JPVoice.ini"
t = io.open(p, encoding="utf-8").read()
want = {"hooks": "1", "probe": "1", "subst": "0", "verbose": "1", "id": "pz000001"}
for k, v in want.items():
    if re.search(r"(?m)^\s*%s\s*=" % k, t):
        t = re.sub(r"(?m)^\s*%s\s*=.*$" % k, "%s=%s" % (k, v), t)
    else:
        t = t.rstrip() + "\r\n%s=%s\r\n" % (k, v)
io.open(p, "w", encoding="utf-8", newline="\r\n").write(t)
for line in t.splitlines():
    if re.match(r"^\s*(hooks|probe|subst|id|verbose)\s*=", line):
        print(line)
