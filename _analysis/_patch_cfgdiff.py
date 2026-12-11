import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = r"D:\Cyc Rose\Bara_re\_jp\jpvoice.c"
s = open(p, encoding="utf-8", newline="").read()


def sub(a, b):
    global s
    if a not in s:
        print("MISS:", a[:70])
        return
    s = s.replace(a, b, 1)


# 用"只报变化"的整片 diff 取代原来的定时整片 dump
sub(
    "/* 紧凑版：0xC0..0x13F 每 8 个 dword 一行（QLEN=128，一行塞不下 32 个） */",
    "/* 只报告"和上一次采样相比变了"的 dword：CGame 前 0x800 字节 + 声音配置对象前 0x200。\n"
    "   用来回答"界面上点一下，到底改了哪块内存"。 */\n"
    "#define CFG_MAIN_BYTES 0x800\n"
    "#define CFG_SND_BYTES  0x200\n"
    "static DWORD g_cfgMainSnap[CFG_MAIN_BYTES / 4];\n"
    "static DWORD g_cfgSndSnap[CFG_SND_BYTES / 4];\n"
    "static int   g_cfgSnapOk;\n"
    "\n"
    "static void CfgDiffSample(void)\n"
    "{\n"
    "    BYTE *base = (BYTE *)g_exe;\n"
    "    void *cg, *snd = NULL;\n"
    "    int i, n;\n"
    "    char m[96];\n"
    "\n"
    "    if (!base) return;\n"
    "    __try {\n"
    "        cg = *(void **)(base + 0x1AE554);\n"
    "        if (!cg) return;\n"
    "        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);\n"
    "        for (i = 0; i < CFG_MAIN_BYTES / 4; i++) {\n"
    "            DWORD v = *(DWORD *)((BYTE *)cg + i * 4);\n"
    "            if (g_cfgSnapOk && v != g_cfgMainSnap[i]) {\n"
    "                char oldw[24];\n"
    "                wsprintfA(oldw, \"%d\", (int)g_cfgMainSnap[i]);\n"
    "                wsprintfA(m, \"MAIN+0x%03X  %s -> %d\", i * 4, oldw, (int)v);\n"
    "                QLog(\"CFGDIFF\", i * 4, m);\n"
    "            }\n"
    "            g_cfgMainSnap[i] = v;\n"
    "        }\n"
    "        if (snd) {\n"
    "            for (i = 0; i < CFG_SND_BYTES / 4; i++) {\n"
    "                DWORD v = *(DWORD *)((BYTE *)snd + i * 4);\n"
    "                if (g_cfgSnapOk && v != g_cfgSndSnap[i]) {\n"
    "                    char oldw[24];\n"
    "                    wsprintfA(oldw, \"%d\", (int)g_cfgSndSnap[i]);\n"
    "                    wsprintfA(m, \"SND+0x%03X  %s -> %d\", i * 4, oldw, (int)v);\n"
    "                    QLog(\"CFGDIFF\", 0x1000 + i * 4, m);\n"
    "                }\n"
    "                g_cfgSndSnap[i] = v;\n"
    "            }\n"
    "        }\n"
    "        g_cfgSnapOk = 1;\n"
    "        n = 0;\n"
    "        (void)n;\n"
    "    } __except (EXCEPTION_EXECUTE_HANDLER) {\n"
    "        QLog(\"CFGDIFF\", -1, \"fault\");\n"
    "    }\n"
    "}\n"
    "\n"
    "/* 紧凑版：0xC0..0x13F 每 8 个 dword 一行（QLEN=128，一行塞不下 32 个） */",
)

# Worker 里换成 CFGDIFF 采样（1 秒一次，更跟得上手动操作）
sub(
    "            if (!tW || nw - tW >= 2000) { tW = nw; DumpSndCfgLine(); }",
    "            if (!tW || nw - tW >= 1000) { tW = nw; CfgDiffSample(); }",
)

open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
