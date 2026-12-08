/* ------------------------------------------------------------------ */
/* probe: DirectSound is what the engine actually plays through        */
/* ------------------------------------------------------------------ */

typedef HRESULT (WINAPI *PFN_DSC8)(const GUID *, void **, void *);
typedef HRESULT (__stdcall *PFN_CSB)(void *, const void *, void **, void *);
typedef HRESULT (__stdcall *PFN_PLAY)(void *, DWORD, DWORD, DWORD);
typedef HRESULT (__stdcall *PFN_STOP)(void *);
typedef HRESULT (__stdcall *PFN_SETPOS)(void *, DWORD);
typedef HRESULT (__stdcall *PFN_SETLONG)(void *, LONG);
typedef HRESULT (__stdcall *PFN_LOCK)(void *, DWORD, DWORD, void **, DWORD *, void **, DWORD *, DWORD);

static PFN_DSC8 g_realDSC8;
static PFN_CSB  g_realCSB;
static void    *g_vt[8];
static void    *g_orig[8][32];
static int      g_vtN;

static void ProbeStack(const char *kind, int arg)
{
    void *fr[20];
    char buf[400];
    int len = 0, k = 0, i;
    USHORT n;

    if (!g_probe || !g_bt || g_probeN >= 800) return;
    n = g_bt(2, 20, fr, NULL);
    buf[0] = 0;
    g_probeN++;
    for (i = 0; i < (int)n && len < 330; i++) {
        DWORD_PTR a = (DWORD_PTR)fr[i];
        DWORD_PTR rva = a - (DWORD_PTR)g_exe;
        if (a > (DWORD_PTR)g_exe && rva < 0x180000) {
            len += wsprintfA(buf + len, "%X ", (unsigned)rva);
            k++;
        }
    }
    if (k) QLog(kind, arg, buf);
}

/* the wrappers are shared by every buffer vtable we patched, so the original
 * entry has to be looked up by the object's own vtable pointer */
static void *OrigOf(void *self, int slot)
{
    void **vt;
    int i;

    if (!self) return NULL;
    vt = *(void ***)self;
    for (i = 0; i < g_vtN && i < 8; i++)
        if (g_vt[i] == (void *)vt) return g_orig[i][slot];
    return NULL;
}

static HRESULT __stdcall ProbePlay(void *self, DWORD a, DWORD b, DWORD c)
{
    PFN_PLAY f = (PFN_PLAY)OrigOf(self, 12);
    ProbeStack("DSPLAY", (int)a);
    if (!f) return (HRESULT)0x80004005L;
    return f(self, a, b, c);
}

static HRESULT __stdcall ProbeStop(void *self)
{
    PFN_STOP f = (PFN_STOP)OrigOf(self, 18);
    ProbeStack("DSSTOP", 0);
    if (!f) return (HRESULT)0x80004005L;
    return f(self);
}

static HRESULT __stdcall ProbeSetPos(void *self, DWORD p)
{
    PFN_SETPOS f = (PFN_SETPOS)OrigOf(self, 13);
    ProbeStack("DSPOS", (int)p);
    if (!f) return (HRESULT)0x80004005L;
    return f(self, p);
}

static HRESULT __stdcall ProbeSetVol(void *self, LONG v)
{
    PFN_SETLONG f = (PFN_SETLONG)OrigOf(self, 15);
    ProbeStack("DSVOL", (int)v);
    if (!f) return (HRESULT)0x80004005L;
    return f(self, v);
}

static HRESULT __stdcall ProbeLockM(void *self, DWORD o, DWORD n, void **p1, DWORD *l1,
                                    void **p2, DWORD *l2, DWORD fl)
{
    PFN_LOCK f = (PFN_LOCK)OrigOf(self, 11);
    ProbeStack("DSLOCK", (int)n);
    if (!f) return (HRESULT)0x80004005L;
    return f(self, o, n, p1, l1, p2, l2, fl);
}

static void PatchBufferVtable(void *buf)
{
    void **vt;
    DWORD old;
    int i, k;
    static const int slots[5] = { 11, 12, 13, 15, 18 };
    void *repl[5];
    char msg[96];

    if (!buf) return;
    vt = *(void ***)buf;
    if (!vt || !vt[12]) return;
    for (i = 0; i < g_vtN && i < 8; i++)
        if (g_vt[i] == (void *)vt) return;              /* already patched */
    if (g_vtN >= 8) return;

    repl[0] = (void *)ProbeLockM;
    repl[1] = (void *)ProbePlay;
    repl[2] = (void *)ProbeSetPos;
    repl[3] = (void *)ProbeSetVol;
    repl[4] = (void *)ProbeStop;

    if (!VirtualProtect(vt, 32 * sizeof(void *), PAGE_READWRITE, &old)) return;
    g_vt[g_vtN] = (void *)vt;
    for (k = 0; k < 5; k++) {
        g_orig[g_vtN][slots[k]] = vt[slots[k]];
        vt[slots[k]] = repl[k];
    }
    VirtualProtect(vt, 32 * sizeof(void *), old, &old);
    g_vtN++;

    wsprintfA(msg, "vtable %p slots Lock/Play/SetPos/SetVol/Stop", (void *)vt);
    QLog("PROBE", 2, msg);
}

static HRESULT __stdcall ProbeCSB(void *self, const void *desc, void **buf, void *outer)
{
    HRESULT hr;
    PFN_CSB f = g_realCSB;

    if (!f) return (HRESULT)0x80004005L;
    hr = f(self, desc, buf, outer);
    if (SUCCEEDED(hr) && buf && *buf) {
        const DWORD *d = (const DWORD *)desc;           /* dwSize,dwFlags,dwBufferBytes,dwReserved */
        const WORD *fmt = (const WORD *)*(const void **)((const BYTE *)desc + 16);
        char msg[128];
        if (fmt)
            wsprintfA(msg, "bytes=%u flags=%X tag=%u ch=%u rate=%u bits=%u",
                      (unsigned)d[2], (unsigned)d[1],
                      (unsigned)fmt[0], (unsigned)fmt[1], (unsigned)fmt[2], (unsigned)fmt[7]);
        else
            wsprintfA(msg, "bytes=%u flags=%X fmt=null", (unsigned)d[2], (unsigned)d[1]);
        QLog("DSBUF", (int)(INT_PTR)*buf, msg);
        PatchBufferVtable(*buf);
    }
    return hr;
}

static void PatchDsVtable(void *ds)
{
    void **vt;
    DWORD old;

    if (!ds) return;
    vt = *(void ***)ds;
    if (!vt || !vt[3]) return;
    if (vt[3] == (void *)ProbeCSB) return;
    if (!VirtualProtect(&vt[3], sizeof(void *), PAGE_READWRITE, &old)) return;
    g_realCSB = (PFN_CSB)vt[3];
    vt[3] = (void *)ProbeCSB;
    VirtualProtect(&vt[3], sizeof(void *), old, &old);
    QLog("PROBE", 3, "IDirectSound::CreateSoundBuffer");
}

static HRESULT WINAPI ProbeDSC8(const GUID *guid, void **ds, void *outer)
{
    HRESULT hr = g_realDSC8(guid, ds, outer);
    if (SUCCEEDED(hr) && ds && *ds) PatchDsVtable(*ds);
    return hr;
}

static void InstallDsProbe(void)
{
    BYTE *base = (BYTE *)g_exe;
    IMAGE_DOS_HEADER *dos;
    IMAGE_NT_HEADERS *nt;
    IMAGE_IMPORT_DESCRIPTOR *imp;

    if (!g_probe || !base) return;
    dos = (IMAGE_DOS_HEADER *)base;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return;
    nt = (IMAGE_NT_HEADERS *)(base + dos->e_lfanew);

    imp = (IMAGE_IMPORT_DESCRIPTOR *)(base +
        nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress);
    while (imp->Name) {
        const char *mod = (const char *)(base + imp->Name);
        if (lstrcmpiA(mod, "DSOUND.dll") == 0) {
            IMAGE_THUNK_DATA *ft = (IMAGE_THUNK_DATA *)(base + imp->FirstThunk);
            IMAGE_THUNK_DATA *on = imp->OriginalFirstThunk ?
                (IMAGE_THUNK_DATA *)(base + imp->OriginalFirstThunk) : NULL;
            for (; ft->u1.Function; ft++, on = on ? on + 1 : NULL) {
                DWORD old;
                /* DSOUND.dll ordinal 11 == DirectSoundCreate8 */
                if (!on || !(on->u1.Ordinal & IMAGE_ORDINAL_FLAG)) continue;
                if ((on->u1.Ordinal & 0xFFFF) != 11) continue;
                g_realDSC8 = (PFN_DSC8)ft->u1.Function;
                if (!g_realDSC8) break;
                if (VirtualProtect(ft, sizeof(*ft), PAGE_READWRITE, &old)) {
                    ft->u1.Function = (ULONG_PTR)ProbeDSC8;
                    VirtualProtect(ft, sizeof(*ft), old, &old);
                    QLog("PROBE", 4, "DirectSoundCreate8");
                }
                break;
            }
        }
        imp++;
    }
}

