/* jvtest.c - offline checker for JPVoice.dll's text matcher.
 *
 * Loads the DLL (which also runs its normal init: hooks are a no-op in this
 * process because none of the game's byte signatures match) and feeds a text
 * file of on-screen lines through the exported self test.  Nothing is played;
 * every decision lands in %TEMP%\JPVoice.log as SELF / AV-* records.
 *
 *   jvtest.exe <lines.txt> [play]
 *   jvtest.exe -c <chapter> <lines.txt> [play]
 *
 * -c tells the matcher which chapter the lines belong to, the same way the
 * game does when it opens spt\NNNN.spt.
 */
#include <windows.h>
#include <stdio.h>

typedef int (__cdecl *SELFTEST)(const char *path, int play);
typedef void (__cdecl *SETCHAPTER)(int chapter);

int main(int argc, char **argv)
{
    HMODULE dll;
    SELFTEST fn;
    SETCHAPTER setch;
    int n, play = 0, chapter = 0, i;
    char path[MAX_PATH];

    if (argc < 2) {
        printf("usage: jvtest.exe [-c chapter] <lines.txt> [play]\n");
        return 2;
    }
    for (i = 1; i < argc; i++) {
        if (argv[i][0] == '-' && (argv[i][1] == 'c' || argv[i][1] == 'C')) {
            if (i + 1 < argc) chapter = atoi(argv[++i]);
        } else if (argv[i][0] == 'p') {
            play = 1;
        } else {
            lstrcpynA(path, argv[i], MAX_PATH);
        }
    }

    dll = LoadLibraryA("JPVoice.dll");
    if (!dll) {
        printf("LoadLibrary(JPVoice.dll) failed: %lu\n", GetLastError());
        return 3;
    }
    fn = (SELFTEST)GetProcAddress(dll, "JpVoice_SelfTest");
    if (!fn) {
        printf("JpVoice_SelfTest not found\n");
        return 4;
    }
    setch = (SETCHAPTER)GetProcAddress(dll, "JpVoice_SetChapter");
    if (chapter > 0 && setch) setch(chapter);

    n = fn(path, play);
    printf("self test fed %d lines%s%s (see %%TEMP%%\\JPVoice.log)\n",
           n, chapter > 0 ? ", chapter set" : "",
           play ? ", playing the mapped voices" : "");
    FreeLibrary(dll);
    return 0;
}
