# -*- coding: utf-8 -*-
"""临时止住 WorkBuddy sandbox-center 引起的「箭头+漏斗」光标高频闪烁。

做法：用 SetSystemCursor 把系统 OCR_APPSTARTING(32650) 图标换成标准箭头，
不动任何进程、不写注册表、不需常驻；重启或执行 restore 即恢复系统默认。
保留系统 OCR_WAIT(32514 纯沙漏) 不变，真正的长时间等待提示仍在。

用法：
  python fix_cursor_appstarting.py status
  python fix_cursor_appstarting.py apply
  python fix_cursor_appstarting.py restore
"""
import ctypes, sys, hashlib
from ctypes import wintypes

u = ctypes.windll.user32
g = ctypes.windll.gdi32

OCR_ARROW = 32512
OCR_APPSTARTING = 32650
SPI_SETCURSORS = 0x0057
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDCHANGE = 0x02

u.LoadCursorW.restype = wintypes.HICON
u.LoadCursorW.argtypes = [wintypes.HINSTANCE, ctypes.c_wchar_p]
u.CopyIcon.restype = wintypes.HICON
u.CopyIcon.argtypes = [wintypes.HICON]
u.SetSystemCursor.argtypes = [wintypes.HICON, wintypes.DWORD]
u.GetDC.restype = wintypes.HDC
u.GetDC.argtypes = [wintypes.HWND]
u.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
g.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT,
                        wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
g.DeleteObject.argtypes = [wintypes.HGDIOBJ]


class II(ctypes.Structure):
    _fields_ = [('fIcon', wintypes.BOOL), ('xHotspot', wintypes.DWORD),
                ('yHotspot', wintypes.DWORD), ('hbmMask', wintypes.HBITMAP),
                ('hbmColor', wintypes.HBITMAP)]


class BIH(ctypes.Structure):
    _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG),
                ('biHeight', wintypes.LONG), ('biPlanes', wintypes.WORD),
                ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
                ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', wintypes.LONG),
                ('biYPelsPerMeter', wintypes.LONG), ('biClrUsed', wintypes.DWORD),
                ('biClrImportant', wintypes.DWORD)]


def mask_md5(hicon):
    info = II()
    if not u.GetIconInfo(hicon, ctypes.byref(info)):
        return None
    hdc = u.GetDC(0)
    try:
        b = BIH()
        b.biSize = 40
        g.GetDIBits(hdc, info.hbmMask, 0, 0, None, ctypes.byref(b), 0)
        w, h = abs(b.biWidth), abs(b.biHeight)
        row = ((b.biWidth + 31) // 32) * 4
        buf = ctypes.create_string_buffer(row * h)
        g.GetDIBits(hdc, info.hbmMask, 0, h, buf, ctypes.byref(b), 0)
        return hashlib.md5(buf.raw).hexdigest()[:16]
    finally:
        u.ReleaseDC(0, hdc)
        g.DeleteObject(info.hbmMask)
        if info.hbmColor:
            g.DeleteObject(info.hbmColor)


def status():
    ha = u.LoadCursorW(0, ctypes.c_wchar_p(OCR_ARROW))
    hb = u.LoadCursorW(0, ctypes.c_wchar_p(OCR_APPSTARTING))
    ma, mb = mask_md5(ha), mask_md5(hb)
    print('ARROW mask        =', ma)
    print('APPSTARTING mask  =', mb)
    print('STATE             =', 'FIXED (arrow)' if ma == mb else 'ORIGINAL (hourglass)')
    return ma == mb


def apply():
    if status():
        print('ALREADY FIXED')
        return
    ha = u.LoadCursorW(0, ctypes.c_wchar_p(OCR_ARROW))
    copy = u.CopyIcon(ha)
    if not copy:
        raise RuntimeError('CopyIcon failed')
    ok = u.SetSystemCursor(copy, OCR_APPSTARTING)
    print('SetSystemCursor   =', ok)
    status()


def restore():
    u.SystemParametersInfoW(SPI_SETCURSORS, 0, 0, SPIF_UPDATEINIFILE | SPIF_SENDCHANGE)
    print('RESTORED system cursors')
    status()


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    {'status': status, 'apply': apply, 'restore': restore}[cmd]()
