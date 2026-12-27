import ctypes,ctypes.wintypes as wt,sys
u=ctypes.WinDLL('user32')
h=u.GetForegroundWindow(); print('fg',hex(h))
p=wt.DWORD(); u.GetWindowThreadProcessId(h,ctypes.byref(p)); print('pid',p.value)
tb=ctypes.create_unicode_buffer(256); u.GetWindowTextW(h,tb,256); print('title',tb.value)
cls=ctypes.create_unicode_buffer(256); u.GetClassNameW(h,cls,256); print('class',cls.value)
