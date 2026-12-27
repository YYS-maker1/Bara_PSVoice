import io,os,struct,soundfile as sf
ROOT=r'D:\Cyc Rose\Bara_re'
def read_vtb(p):
    d=open(p,'rb').read(); out=[]
    for i in range(len(d)//12):
        rid=d[i*12:i*12+8].rstrip(b'\0').decode('latin1'); out.append((rid,struct.unpack_from('<I',d,i*12+8)[0]))
    return out
def entries(vpk,vtb):
    recs=read_vtb(vtb); total=os.path.getsize(vpk); by=sorted(recs,key=lambda x:x[1]); out={}
    for i,(rid,off) in enumerate(by):
        end=by[i+1][1] if i+1<len(by) else total-0x40
        out[rid]=(off,end-off)
    return out
new=['pz002698','pz004089','pz004157','pz005157','pz005176','pz005458','pz009297','pz009355','pz009573','pz009837','pz009852','pz011541','pz011579','pz012026','pz012046','pz013544','pz013555','pz013564','pz013586','pz013626','pz013669']
for tag,vpk,vtb in [('ogg','cdvaw\\pz.vpk','cdvaw\\pz.vtb'),('flac','cdvaw\\pzflac.vpk','cdvaw\\pzflac.vtb')]:
    v=entries(os.path.join(ROOT,vpk),os.path.join(ROOT,vtb)); bad=[]; frames=0
    with open(os.path.join(ROOT,vpk),'rb') as f:
        for rid in new:
            off,ln=v[rid]; f.seek(0x40+off); blob=f.read(ln)
            try:
                x,sr=sf.read(io.BytesIO(blob[44:]),dtype='int16',always_2d=False)
                frames += len(x)
                if len(x)==0: bad.append((rid,'empty'))
            except Exception as e:
                bad.append((rid,str(e)[:80]))
    print(tag,'new entries',len(new),'decoded_frames',frames,'bad',bad[:5])
