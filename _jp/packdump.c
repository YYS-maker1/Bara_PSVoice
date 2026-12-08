/* packdump.c - dump decoded voices.pak entries as WAV, for offline checks.
 *
 *   packdump.exe <entry> [entry...]        -> %TEMP%\pak_<entry>.wav
 *   packdump.exe -f <list.txt>             -> one entry per line
 */
#include <windows.h>
#include <stdio.h>

typedef int (__cdecl *DUMPENTRY)(int entry, const char *wavPath);

int main(int argc, char **argv)
{
    HMODULE dll;
    DUMPENTRY fn;
    char tmp[MAX_PATH], path[MAX_PATH];
    int i, ok = 0;

    dll = LoadLibraryA("JPVoice.dll");
    if (!dll) { printf("LoadLibrary failed: %lu\n", GetLastError()); return 3; }
    fn = (DUMPENTRY)GetProcAddress(dll, "JpVoice_DumpPakEntry");
    if (!fn) { printf("JpVoice_DumpPakEntry not found\n"); return 4; }

    GetTempPathA(MAX_PATH, tmp);

    for (i = 1; i < argc; i++) {
        int entry = atoi(argv[i]);
        int n;
        wsprintfA(path, "%spak_%05d.wav", tmp, entry);
        n = fn(entry, path);
        printf("entry %5d -> %s  (%d samples)\n", entry, n > 0 ? path : "FAIL", n);
        if (n > 0) ok++;
    }
    FreeLibrary(dll);
    return ok ? 0 : 1;
}
