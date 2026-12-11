import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = r"D:\Cyc Rose\Bara_re\_jp\jpvoice.c"
s = open(p, encoding="utf-8", newline="").read()

old_start = s.find("/* 紧凑版：0xC0..0x13F 全部塞进一行")
old_end = s.find("static void DumpSndCfg(const char *tag)")
assert old_start > 0 and old_end > old_start, "anchor not found"

new = '''/* 紧凑版：0xC0..0x13F 每 8 个 dword 一行（QLEN=128，一行塞不下 32 个） */
static void DumpSndCfgLine(void)
{
    BYTE *base = (BYTE *)g_exe;
    void *cg, *snd;
    int off, cnt = 0;
    char m[96];

    if (!base) return;
    __try {
        cg = *(void **)(base + 0x1AE554);
        if (!cg) { QLog("CFGW", -1, "no cgame"); return; }
        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);
        if (!snd) { QLog("CFGW", -1, "no sndcfg"); return; }
        m[0] = 0;
        for (off = 0xC0; off < 0x140; off += 4) {
            char one[16];
            wsprintfA(one, "%s%X=%d", cnt ? "," : "", off,
                      (int)*(DWORD *)((BYTE *)snd + off));
            lstrcatA(m, one);
            cnt++;
            if (cnt == 8) {
                QLog("CFGW", off, m);
                m[0] = 0;
                cnt = 0;
            }
        }
        if (cnt) QLog("CFGW", off, m);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        QLog("CFGW", -2, "fault");
    }
}

'''

s = s[:old_start] + new + s[old_end:]
open(p, "w", encoding="utf-8", newline="").write(s)
print("replaced")
