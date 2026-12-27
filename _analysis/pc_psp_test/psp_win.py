# -*- coding: utf-8 -*-
"""Low-level PPSSPP window helpers: DPI-aware client capture, focus, keys, mouse.

All input helpers call common.wait_if_paused() (through the caller's hook) if a
pause callback is provided.  The driver passes its own pause wrapper so every
synthetic mouse/keyboard action respects Ctrl+Alt+P.
"""
import ctypes
import ctypes.wintypes as wt
import time
import os

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

u = ctypes.WinDLL("user32")
u.keybd_event.argtypes = [ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_uint, ctypes.c_void_p]
u.mouse_event.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
u.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
u.PostMessageW.restype = ctypes.c_int

WM_COMMAND = 0x0111
AUDIO_RECORD_CMD = 40167

VK = {
    "circle": 0x58,   # PSP circle = X
    "cross": 0x5A,    # PSP cross = Z
    "square": 0x41,   # A
    "triangle": 0x53, # S
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "L": 0x51, "R": 0x57, "start": 0x20,
    "shift": 0x10, "ctrl": 0x11, "esc": 0x1B,
}


def find_windows():
    """Return visible top-level windows whose class starts with PPSSPP."""
    out = []
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, lparam):
        try:
            buf = ctypes.create_unicode_buffer(256)
            u.GetClassNameW(hwnd, buf, 256)
            if buf.value.startswith("PPSSPP"):
                tbuf = ctypes.create_unicode_buffer(512)
                u.GetWindowTextW(hwnd, tbuf, 512)
                if u.IsWindowVisible(hwnd):
                    out.append((hwnd, buf.value, tbuf.value))
        except Exception:
            pass
        return True
    u.EnumWindows(EnumProc(cb), 0)
    return out


def set_english_layout(hwnd):
    """Switch the PPSSPP window/thread to the US keyboard layout.

    This removes the Chinese IME from the input path for that window (the game
    never needs text composition).  No synthetic key/mouse events are sent.
    """
    try:
        tid = u.GetWindowThreadProcessId(hwnd, 0)
        u.LoadKeyboardLayoutW.restype = wt.HANDLE
        hkl = u.LoadKeyboardLayoutW("00000409", 1)  # KLF_ACTIVATE
        if not hkl:
            return False
        u.PostMessageW(hwnd, 0x0050, 0, hkl)  # WM_INPUTLANGCHANGEREQUEST
        time.sleep(0.35)
        return u.GetKeyboardLayout(tid) == hkl
    except Exception:
        return False


def disable_ime(hwnd):
    """Best-effort: detach the IME context from the game window so key tests are not
    disrupted by Chinese IME candidate windows.  No synthetic input is generated."""
    try:
        imm = ctypes.WinDLL("imm32")
        imm.ImmAssociateContext(hwnd, None)
        return True
    except Exception:
        return False


def find_window():
    ws = find_windows()
    if not ws:
        return None
    # Prefer the game window title over a debugger dialog.
    for h, cls, title in ws:
        if "PPSSPP" in title.upper():
            return h
    return ws[0][0]


def client_rect(hwnd):
    rc = wt.RECT()
    if not u.GetClientRect(hwnd, ctypes.byref(rc)):
        raise OSError("GetClientRect failed")
    pt = wt.POINT(0, 0)
    u.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y, rc.right, rc.bottom


def window_rect(hwnd):
    rc = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(rc))
    return rc.left, rc.top, rc.right, rc.bottom


def is_foreground(hwnd):
    return u.GetForegroundWindow() == hwnd


def focus(hwnd, pause=None, log=None, click_title=True):
    """Bring PPSSPP to foreground; fall back to a real title-bar click."""
    if pause:
        pause()
    u.ShowWindow(hwnd, 9)  # SW_RESTORE
    try:
        u.SwitchToThisWindow(hwnd, True)
    except Exception:
        pass
    u.BringWindowToTop(hwnd)
    u.SetForegroundWindow(hwnd)
    time.sleep(0.4)
    if is_foreground(hwnd):
        return True
    if click_title:
        x = window_rect(hwnd)
        tx, ty = x[0] + 300, x[1] + 12
        if pause:
            pause()
        u.SetCursorPos(tx, ty)
        time.sleep(0.08)
        u.mouse_event(0x0002, 0, 0, 0, 0)
        time.sleep(0.08)
        u.mouse_event(0x0004, 0, 0, 0, 0)
        time.sleep(0.5)
    ok = is_foreground(hwnd)
    if log:
        log("focus hwnd=%s ok=%s fg=%s" % (hex(hwnd), ok, hex(u.GetForegroundWindow())))
    return ok


def capture_client(hwnd, path=None):
    """Grab the PPSSPP client area; returns a PIL RGB image."""
    from PIL import ImageGrab
    x, y, w, h = client_rect(hwnd)
    im = ImageGrab.grab(bbox=(x, y, x + w, y + h))
    if path:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        im.save(path)
    return im


class Input:
    def __init__(self, hwnd, pause=None, log=None, focus_retries=3):
        self.hwnd = hwnd
        self.pause = pause or (lambda: None)
        self.log = log or (lambda m: None)
        self.focus_retries = focus_retries
        self.english_layout = set_english_layout(hwnd)

    def ensure_fg(self):
        if is_foreground(self.hwnd):
            return True
        for _ in range(self.focus_retries):
            if focus(self.hwnd, self.pause, self.log):
                return True
            time.sleep(0.5)
        self.log("!! PPSSPP is not foreground after focus attempts")
        return False

    def key(self, name, hold=0.07, after=0.0, check_focus=True):
        self.pause()
        if check_focus and not self.ensure_fg():
            self.pause()
            if not self.ensure_fg():
                return False
        vk = VK[name] if isinstance(name, str) else int(name)
        self.pause()
        u.keybd_event(vk, 0, 0, 0)
        time.sleep(hold)
        u.keybd_event(vk, 0, 2, 0)
        if after:
            time.sleep(after)
        return True

    def dismiss_ime(self):
        self.pause()
        if not self.ensure_fg():
            return False
        self.pause()
        u.keybd_event(0x10, 0, 0, 0)
        time.sleep(0.02)
        u.keybd_event(0x10, 0, 2, 0)
        time.sleep(0.05)
        return True

    def click(self, x, y):
        self.pause()
        if not self.ensure_fg():
            return False
        self.pause()
        u.SetCursorPos(int(x), int(y))
        time.sleep(0.05)
        u.mouse_event(0x0002, 0, 0, 0, 0)
        time.sleep(0.06)
        u.mouse_event(0x0004, 0, 0, 0, 0)
        time.sleep(0.3)
        return True

    def audio_toggle(self):
        """Post PPSSPP's Audio/Record toggle command; returns True if posted."""
        self.pause()
        if not is_foreground(self.hwnd):
            self.ensure_fg()
        self.pause()
        r = u.PostMessageW(self.hwnd, WM_COMMAND, AUDIO_RECORD_CMD, 0)
        return bool(r)

    def click_titlebar(self):
        self.pause()
        wr = window_rect(self.hwnd)
        return self.click(wr[0] + 300, wr[1] + 12)
