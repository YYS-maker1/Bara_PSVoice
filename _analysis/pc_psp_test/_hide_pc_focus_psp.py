import ctypes,time
u=ctypes.WinDLL('user32')
pc=0x3a12e0; psp=0xba10d8
u.ShowWindow(pc,0); time.sleep(0.3)
print('after hide pc fg',hex(u.GetForegroundWindow()))
u.ShowWindow(psp,9); u.SetForegroundWindow(psp); u.BringWindowToTop(psp); time.sleep(0.5)
print('fg',hex(u.GetForegroundWindow()))
