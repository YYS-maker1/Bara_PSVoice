import ctypes,ctypes.wintypes as wt,time,sys
u=ctypes.WinDLL('user32')
h=0xba10d8
r=wt.RECT(); u.GetWindowRect(h,ctypes.byref(r)); print('rect',r.left,r.top,r.right,r.bottom)
x=r.left+300; y=r.top+12
u.SetCursorPos(x,y); time.sleep(0.1)
u.mouse_event(0x0002,0,0,0,0); time.sleep(0.1); u.mouse_event(0x0004,0,0,0,0); time.sleep(1.0)
print('fg',hex(u.GetForegroundWindow()))
