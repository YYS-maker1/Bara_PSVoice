import io, re, os
log=os.path.join(os.environ["TEMP"],"JPVoice.log")
raw=open(log,"rb").read()
txt=raw.decode("utf-8","replace")
lines=txt.splitlines()
a4=None; out=[]
for ln in lines:
    m=re.search(r"\tCOMPOSE\t.*a4=(-?\d+)", ln)
    if m: a4=int(m.group(1)); cur=a4; rec=None; continue
    m=re.search(r"\tREC2B\t(\d+)\t", ln)
    if m and a4 is not None: rec=int(m.group(1)); out.append((a4, rec, None)); a4=None; continue
    m=re.search(r"\tCMPTXT\t-?\d*\t(.*)$", ln)
    if m and out and out[-1][2] is None and a4 is None:
        out[-1]=(out[-1][0], out[-1][1], m.group(1))
for a4,rec,t in out[-14:]:
    print("a4=%4d  client_y=%4d  rec=%s  %s" % (a4, a4+11, rec, (t or "")[:40]))
