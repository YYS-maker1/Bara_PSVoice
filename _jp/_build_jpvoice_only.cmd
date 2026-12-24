@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars32.bat" >nul 2>&1
cd /d "%~dp0"
rc /nologo /fo out\jpvoice.res jpvoice.rc
if errorlevel 1 exit /b 1
cl /nologo /O2 /MT /W0 /utf-8 /D_CRT_SECURE_NO_WARNINGS /c dr_flac_impl.c /Fo:out\dr_flac.obj
if errorlevel 1 exit /b 1
cl /nologo /O2 /MT /W3 /utf-8 /LD jpvoice.c out\stb_vorbis.obj out\dr_flac.obj out\jpvoice.res /link /OUT:"out\JPVoice.dll" /MACHINE:X86 /RELEASE kernel32.lib user32.lib gdi32.lib winmm.lib
exit /b %errorlevel%
