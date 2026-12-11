/* txtptr_test.c - offline proof for step 1 of the "script record number" work.
 *
 * The game is not needed.  This program exercises the real JPShim.dll TextOutA
 * hook: it lays out a fake script buffer of three cp932 lines and paints every
 * glyph with its own TextOutA(dc, x, y, buf + offset, 2) call - exactly what
 * the engine does - then checks the TXTPTR records JPVoice.dll wrote for them.
 *
 *   TxtPtrTest.exe
 *
 * What it proves (all four must hold):
 *   1. JPShim.dll exports JpShim_TextPtr
 *   2. JPVoice.dll found it (log: TEXT-PTR 1) and logged one TXTPTR per LINE
 *   3. every logged pointer lies inside the fake script buffer
 *   4. the first pointer of each line is that line's exact offset and the
 *      offsets grow - i.e. the pointer can stand in for the record position
 *
 * Report goes to txtptr_test.txt next to the exe, pass/fail to stdout.
 */
#include <windows.h>
#include <stdio.h>

#define LINES 3
#define GLYPHS 6
#define GLEN 12                     /* 6 double byte katakana */

static unsigned char g_script[256];
static int g_off[LINES];

static int GlyphBytes(const unsigned char *p)
{
    unsigned c = *p;
    if ((c >= 0x81 && c <= 0x9F) || (c >= 0xE0 && c <= 0xFC)) return 2;
    return 1;
}

static void BuildScript(void)
{
    static const char *l1 = "\x83\x41\x83\x43\x83\x45\x83\x47\x83\x49\x83\x4A";
    static const char *l2 = "\x83\x4B\x83\x4C\x83\x4D\x83\x4E\x83\x50\x83\x51";
    static const char *l3 = "\x83\x52\x83\x53\x83\x54\x83\x55\x83\x56\x83\x57";
    const char *src[LINES];
    int i;

    src[0] = l1; src[1] = l2; src[2] = l3;
    memset(g_script, 0, sizeof(g_script));
    for (i = 0; i < LINES; i++) {
        g_off[i] = i * GLEN;
        memcpy(g_script + g_off[i], src[i], GLEN);
    }
}

static int ParseHexAfter(const char *s, const char *tag, unsigned *out)
{
    const char *p = strstr(s, tag);
    if (!p) return 0;
    p += lstrlenA(tag);
    *out = (unsigned)strtoul(p, NULL, 16);
    return 1;
}

int main(void)
{
    char self[MAX_PATH], dir[MAX_PATH], probe[MAX_PATH], dll[MAX_PATH], ini[MAX_PATH];
    char *p;
    HDC hdc;
    HBITMAP bmp;
    HGDIOBJ oldbmp, oldfont;
    HFONT font;
    int i, k, ok = 1, nLine = 0, nTxt = 0, nPtrOk = 0, textPtr = -1;
    unsigned ptr[64];
    HMODULE shim, voice;
    FILE *f;

    /* --- probe directory: fresh copies of both DLLs + a private ini ----- */
    if (!GetModuleFileNameA(NULL, self, MAX_PATH)) return 2;
    lstrcpynA(dir, self, MAX_PATH);
    p = dir;
    while (*p) p++;
    while (p > dir && p[-1] != '\\') p--;
    *p = 0;

    if (!GetTempPathA(MAX_PATH, probe)) return 2;
    lstrcatA(probe, "jpv_txtptr_probe");
    CreateDirectoryA(probe, NULL);

    wsprintfA(dll, "%s\\JPVoice.dll", dir);
    wsprintfA(ini, "%s\\JPVoice.dll", probe);
    if (!CopyFileA(dll, ini, FALSE)) {
        printf("cannot copy JPVoice.dll from %s (err=%lu)\n", dir, GetLastError());
        return 3;
    }
    wsprintfA(dll, "%s\\JPShim.dll", dir);
    wsprintfA(ini, "%s\\JPShim.dll", probe);
    if (!CopyFileA(dll, ini, FALSE)) {
        printf("cannot copy JPShim.dll from %s (err=%lu)\n", dir, GetLastError());
        return 3;
    }
    /* 只在测试里发声？不：这里连匹配都不要，只让把每行怎么画的记下来 */
    wsprintfA(ini, "%s\\JPVoice.ini", probe);
    f = fopen(ini, "wb");
    if (!f) { printf("cannot write %s\n", ini); return 3; }
    fputs("[voice]\r\nautovoice=0\r\nverbose=1\r\nhooks=0\r\nnative=0\r\n"
          "glyphs=0\r\nblprobe=0\r\n", f);
    fclose(f);

    /* --- load the real modules (JPShim first: it patches this exe) ------ */
    wsprintfA(dll, "%s\\JPShim.dll", probe);
    shim = LoadLibraryA(dll);
    if (!shim) { printf("LoadLibrary(%s) failed err=%lu\n", dll, GetLastError()); return 4; }
    wsprintfA(dll, "%s\\JPVoice.dll", probe);
    voice = LoadLibraryA(dll);
    if (!voice) { printf("LoadLibrary(%s) failed err=%lu\n", dll, GetLastError()); return 4; }
    printf("export JpShim_TextPtr = %p\n", (void *)GetProcAddress(shim, "JpShim_TextPtr"));

    /* --- paint the fake script ----------------------------------------- */
    BuildScript();
    printf("script buffer        = %08X (3 lines of %d bytes)\n",
           (unsigned)(DWORD_PTR)g_script, GLEN);

    hdc = CreateCompatibleDC(NULL);
    bmp = CreateCompatibleBitmap(hdc, 480, 200);
    oldbmp = SelectObject(hdc, bmp);
    font = CreateFontA(-22, 0, 0, 0, FW_NORMAL, 0, 0, 0, SHIFTJIS_CHARSET,
                       0, 0, 0, 0, "MS Gothic");
    oldfont = SelectObject(hdc, font);
    SetTextColor(hdc, RGB(255, 255, 255));
    SetBkMode(hdc, TRANSPARENT);

    for (i = 0; i < LINES; i++) {
        const unsigned char *b = g_script + g_off[i];
        int x = 0, off = 0;
        for (k = 0; k < GLYPHS; k++) {
            int nb = GlyphBytes(b + off);
            TextOutA(hdc, x, 30 + i * 26, (LPCSTR)(b + off), nb);
            off += nb;
            x += 22;
        }
    }
    Sleep(400);                       /* let the worker flush the glyph frame */

    SelectObject(hdc, oldfont);
    SelectObject(hdc, oldbmp);
    DeleteObject(font);
    DeleteObject(bmp);
    DeleteDC(hdc);

    /* --- read back what JPVoice logged --------------------------------- */
    {
        char logPath[MAX_PATH];
        static char buf[262144];
        DWORD got = 0;
        HANDLE h;
        char *ln, *nx;

        GetTempPathA(MAX_PATH, logPath);
        lstrcatA(logPath, "JPVoice.log");
        h = CreateFileA(logPath, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                        NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
        if (h == INVALID_HANDLE_VALUE) { printf("no log at %s\n", logPath); return 5; }
        ReadFile(h, buf, (DWORD)sizeof(buf) - 1, &got, NULL);
        CloseHandle(h);
        buf[got] = 0;

        for (ln = buf; ln && *ln; ln = nx) {
            nx = ln;
            while (*nx && *nx != '\n') nx++;
            if (*nx) { *nx = 0; nx++; }
            if (!*ln) continue;
            if (strstr(ln, "\tTEXT-PTR\t")) {
                /* ms <TAB> TEXT-PTR <TAB> arg <TAB> message */
                if (strstr(ln, "JpShim_TextPtr ok")) textPtr = 1;
                else if (textPtr < 0) textPtr = 0;
            }
            if (strstr(ln, "\tLINE\t")) nLine++;
            if (strstr(ln, "\tTXTPTR\t") && nTxt < 64) {
                unsigned v = 0;
                if (ParseHexAfter(ln, " p=", &v)) ptr[nTxt++] = v;
            }
        }
    }

    /* --- verdict ------------------------------------------------------- */
    if (!GetProcAddress(shim, "JpShim_TextPtr")) { ok = 0; }
    if (textPtr != 1) ok = 0;
    if (nLine != LINES || nTxt != LINES) ok = 0;

    for (i = 0; i < nTxt && i < LINES; i++) {
        DWORD_PTR base = (DWORD_PTR)g_script;
        if (ptr[i] >= base && ptr[i] < base + sizeof(g_script)) nPtrOk++;
        if (ptr[i] != base + (DWORD_PTR)g_off[i]) ok = 0;
    }
    if (nPtrOk != nTxt) ok = 0;

    wsprintfA(self, "%s\\txtptr_test.txt", dir);
    f = fopen(self, "wb");
    if (f) {
        fprintf(f, "PASS=%d\n", ok);
        fprintf(f, "script=%08X\n", (unsigned)(DWORD_PTR)g_script);
        fprintf(f, "lines=%d txtptr=%d inside=%d\n", nLine, nTxt, nPtrOk);
        for (i = 0; i < nTxt; i++)
            fprintf(f, "p[%d]=%08X expect=%08X delta_from_prev=%d\n",
                    i, ptr[i], (unsigned)((DWORD_PTR)g_script + (DWORD_PTR)g_off[i]),
                    i ? (int)(ptr[i] - ptr[i - 1]) : 0);
        fclose(f);
    }

    printf("LINE=%d TXTPTR=%d inside=%d TEXT-PTR=%d -> %s\n",
           nLine, nTxt, nPtrOk, textPtr, ok ? "PASS" : "FAIL");
    for (i = 0; i < nTxt; i++)
        printf("  p[%d]=%08X  expect=%08X  delta=%d\n",
               i, ptr[i], (unsigned)((DWORD_PTR)g_script + (DWORD_PTR)g_off[i]),
               i ? (int)(ptr[i] - ptr[i - 1]) : 0);
    return ok ? 0 : 1;
}
