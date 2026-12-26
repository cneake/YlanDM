import ctypes
from ctypes import wintypes as wt
u = ctypes.windll.user32
u.IsWindowVisible.argtypes = [wt.HWND]; u.IsWindowVisible.restype = wt.BOOL
u.GetWindowTextLengthW.argtypes = [wt.HWND]; u.GetWindowTextLengthW.restype = ctypes.c_int
u.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]; u.GetWindowTextW.restype = ctypes.c_int
u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]; u.GetWindowThreadProcessId.restype = wt.DWORD
print('DBG APIs bound')
cnt = [0]; errs = [0]
@ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
def cb(hwnd, lp):
    cnt[0] += 1
    try:
        vis = u.IsWindowVisible(hwnd)
        n = u.GetWindowTextLengthW(hwnd)
        if vis and n >= 2:
            buf = ctypes.create_unicode_buffer(n+1)
            u.GetWindowTextW(hwnd, buf, n+1)
            print('WIN', buf.value[:30])
    except Exception as e:
        errs[0] += 1
        if errs[0] <= 2: print('CBERR', type(e).__name__, str(e))
    return True
u.EnumWindows(cb, 0)
print('DBG total', cnt[0], 'errs', errs[0])
