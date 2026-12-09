import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
p = r"D:\Cyc Rose\Bara_re\_jp\jpvoice.c"
s = open(p, encoding="utf-8", newline="").read()


def sub(a, b):
    global s
    if a not in s:
        print("MISS:", a[:60])
        return
    s = s.replace(a, b, 1)


# 1) 开关 + 自动轮询的一行式 dump
sub(
    "static int  g_vcprobe = 0;",
    "static int  g_vcprobe = 0;\n"
    "/* 1 = 每 2 秒把声音设置对象打一行出来（找字段用；平时关） */\n"
    "static int  g_cfgWatch = 0;",
)

sub(
    'else if (TrimCmp(key, "vcprobe"))    g_vcprobe = (int)strtol(val, NULL, 0);',
    'else if (TrimCmp(key, "vcprobe"))    g_vcprobe = (int)strtol(val, NULL, 0);\n'
    '    else if (TrimCmp(key, "cfgwatch"))   g_cfgWatch = (int)strtol(val, NULL, 0);',
)

# 2) 一行式 dump 函数（放在 DumpSndCfg 后面）
sub(
    "static void DumpSndCfg(const char *tag)",
    "/* 紧凑版：0xC0..0x13F 全部塞进一行，方便两次采样直接 diff */\n"
    "static void DumpSndCfgLine(void)\n"
    "{\n"
    "    BYTE *base = (BYTE *)g_exe;\n"
    "    void *cg, *snd;\n"
    "    char m[640];\n"
    "    int off, n = 0;\n"
    "\n"
    "    if (!base) return;\n"
    "    __try {\n"
    "        cg = *(void **)(base + 0x1AE554);\n"
    "        if (!cg) { QLog(\"CFGW\", -1, \"no cgame\"); return; }\n"
    "        snd = *(void **)((BYTE *)cg + OFF_SNDCFG);\n"
    "        if (!snd) { QLog(\"CFGW\", -1, \"no sndcfg\"); return; }\n"
    "        m[0] = 0;\n"
    "        for (off = 0xC0; off < 0x140; off += 4) {\n"
    "            char one[16];\n"
    "            wsprintfA(one, \"%s%X=%d\", n ? \",\" : \"\", off,\n"
    "                      (int)*(DWORD *)((BYTE *)snd + off));\n"
    "            lstrcatA(m, one);\n"
    "            n++;\n"
    "            if (lstrlenA(m) > 560) break;\n"
    "        }\n"
    "        QLog(\"CFGW\", off, m);\n"
    "    } __except (EXCEPTION_EXECUTE_HANDLER) {\n"
    "        QLog(\"CFGW\", -2, \"fault\");\n"
    "    }\n"
    "}\n"
    "\n"
    "static void DumpSndCfg(const char *tag)",
)

# 3) Worker 里每 2 秒采样
sub(
    "        if (now4 && !was4) { DumpSndCfg(\"CFGDMP\"); QLog(\"CFGDMP\", -3, \"done (F6)\"); }",
    "        if (now4 && !was4) { DumpSndCfg(\"CFGDMP\"); QLog(\"CFGDMP\", -3, \"done (F6)\"); }\n"
    "        if (g_cfgWatch) {\n"
    "            static DWORD tW;\n"
    "            DWORD nw = GetTickCount();\n"
    "            if (!tW || nw - tW >= 2000) { tW = nw; DumpSndCfgLine(); }\n"
    "        }",
)

open(p, "w", encoding="utf-8", newline="").write(s)
print("done")
