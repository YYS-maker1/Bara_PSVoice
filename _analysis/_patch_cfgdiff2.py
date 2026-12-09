import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = r"D:\Cyc Rose\Bara_re\_jp\jpvoice.c"
s = open(p, encoding="utf-8", newline="").read()

anchor = "/* 紧凑版：0xC0..0x13F 每 8 个 dword 一行"
idx = s.find(anchor)
assert idx > 0, "anchor not found"

decl = r'''/* 只报告和上一次采样相比变了的 dword：CGame 前 0x800 字节 + 声音配置对象前 0x200。
   用来回答：界面上点一下，到底改了哪块内存。 */
#define CFG_MAIN_BYTES 0x800
#define CFG_SND_BYTES  0x200
static DWORD g_cfgMainSnap[CFG_MAIN_BYTES / 4];
static DWORD g_cfgSndSnap[CFG_SND_BYTES / 4];
static int   g_cfgSnapOk;

static void CfgDiffSample(void)
{
    BYTE *base = (BYTE *)g_exe;
    void *cg, *snd = NULL;
    int i;
    char m[96], oldw[24];

    if (!base) return;
    __try {
        cg = *(void **)(base + 0x1AE554);
        if (!cg) return;
        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);
        for (i = 0; i < CFG_MAIN_BYTES / 4; i++) {
            DWORD v = *(DWORD *)((BYTE *)cg + i * 4);
            if (g_cfgSnapOk && v != g_cfgMainSnap[i]) {
                wsprintfA(oldw, "%d", (int)g_cfgMainSnap[i]);
                wsprintfA(m, "MAIN+0x%03X  %s -> %d", i * 4, oldw, (int)v);
                QLog("CFGDIFF", i * 4, m);
            }
            g_cfgMainSnap[i] = v;
        }
        if (snd) {
            for (i = 0; i < CFG_SND_BYTES / 4; i++) {
                DWORD v = *(DWORD *)((BYTE *)snd + i * 4);
                if (g_cfgSnapOk && v != g_cfgSndSnap[i]) {
                    wsprintfA(oldw, "%d", (int)g_cfgSndSnap[i]);
                    wsprintfA(m, "SND+0x%03X  %s -> %d", i * 4, oldw, (int)v);
                    QLog("CFGDIFF", 0x1000 + i * 4, m);
                }
                g_cfgSndSnap[i] = v;
            }
        }
        g_cfgSnapOk = 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        QLog("CFGDIFF", -1, "fault");
    }
}

'''

s = s[:idx] + decl + s[idx:]

# Worker 里换成 CFGDIFF 采样（1 秒一次）
old = "            if (!tW || nw - tW >= 2000) { tW = nw; DumpSndCfgLine(); }"
new = "            if (!tW || nw - tW >= 1000) { tW = nw; CfgDiffSample(); }"
if old not in s:
    print("MISS worker")
else:
    s = s.replace(old, new, 1)

open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
