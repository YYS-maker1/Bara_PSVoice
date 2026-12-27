import ctypes,ctypes.wintypes as wt,sys,time
sys.stdout.reconfigure(encoding='utf-8'); u=ctypes.WinDLL('user32',use_last_error=True)
EnumProc=ctypes.WINFUNCTYPE(ctypes.c_bool,wt.HWND,wt.LPARAM)
# minimize PC game
pc=[]
def cb(h,l):
    c=ctypes.create_unicode_buffer(256); u.GetClassNameW(h,c,256)
    if c.value=='Baranokinibaranohanasaku_reclass': pc.append(h)
    return True
u.EnumWindows(EnumProc(cb),0)
for h in pc:
    u.ShowWindow(h,6)
# PPSSPP window
pid=32916; psp=[]
def cb2(h,l):
    p=wt.DWORD(); u.GetWindowThreadProcessId(h,ctypes.byref(p))
    if p.value==pid and u.IsWindowVisible(h):
        tb=ctypes.create_unicode_buffer(256); u.GetWindowTextW(h,tb,256)
        if 'PPSSPP' in tb.value: psp.append(h)
    return True
u.EnumWindows(EnumProc(cb2),0)
print('pc', [hex(h) for h in pc], 'psp', [hex(h) for h in psp])
if psp:
    h=psp[0]; u.ShowWindow(h,9); u.SetWindowPos(h,0,60,60,1000,600,0x0040); u.BringWindowToTop(h); u.SetForegroundWindow(h); time.sleep(0.5)
    print('fg',hex(u.GetForegroundWindow()))
