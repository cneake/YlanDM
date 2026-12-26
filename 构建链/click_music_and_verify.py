# -*- coding: utf-8 -*-
"""自动点击亚蓝工具栏第 3 个图标（亚蓝云音乐）并抓窗口像素验证渲染。"""
import ctypes
import os
import subprocess
import time
from ctypes import wintypes
from PIL import Image

u = ctypes.windll.user32
g = ctypes.windll.gdi32
cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

def find_window(sub):
    out = []
    def _cb(h, _l):
        n = u.GetWindowTextLengthW(h)
        if n > 0:
            b = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, b, n + 1)
            if sub in b.value and u.IsWindowVisible(h):
                out.append((h, b.value))
        return True
    u.EnumWindows(cb_t(_cb), 0)
    return out

def grab(hwnd, tag):
    r = wintypes.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    w, ht = r.right - r.left, r.bottom - r.top
    hdc = u.GetWindowDC(hwnd)
    mdc = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, ht)
    old = g.SelectObject(mdc, bmp)
    ok = u.PrintWindow(hwnd, mdc, 2)
    class BIH(ctypes.Structure):
        _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG),
                    ('biHeight', wintypes.LONG), ('biPlanes', wintypes.WORD),
                    ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
                    ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', wintypes.LONG),
                    ('biYPelsPerMeter', wintypes.LONG), ('biClrUsed', wintypes.DWORD),
                    ('biClrImportant', wintypes.DWORD)]
    bi = BIH(); bi.biSize = ctypes.sizeof(bi); bi.biWidth = w; bi.biHeight = -ht
    bi.biPlanes = 1; bi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * ht * 4)
    g.GetDIBits(mdc, bmp, 0, ht, buf, ctypes.byref(bi), 0)
    im = Image.frombuffer('RGB', (w, ht), buf, 'raw', 'BGRX', 0, 1)
    crop = im.crop((w // 8, ht // 8, w * 7 // 8, ht * 7 // 8))
    cols = crop.getcolors(maxcolors=200000) or []
    dom = max(cols, key=lambda x: x[0]) if cols else (0, None)
    p = r'G:/_从坏盘救回/_重建_1.3.15\构建链\%s.png' % tag
    im.save(p)
    g.SelectObject(mdc, old); g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(hwnd, hdc)
    print('GRAB %-22s ok=%s size=%s distinct=%d dominant=%sx%s -> %s'
          % (tag, ok, im.size, len(cols), dom[0], dom[1], p), flush=True)
    return len(cols), dom[1]

main = find_window('亚蓝桌面管家')
print('MAIN:', main)
assert main, 'main window not found'
hwnd = main[0][0]
r = wintypes.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
# 工具栏第 3 图标（亚蓝云音乐），窗口内坐标约 (59, 45)
cx, cy = 59, 45
print('CLIENT CLICK:', (cx, cy), 'SCREEN:', (r.left + cx, r.top + cy))

WM_LBUTTONDOWN, WM_LBUTTONUP, MK_LBUTTON = 0x0201, 0x0202, 0x0001
lparam = (cy << 16) | (cx & 0xffff)
u.SendMessageW(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lparam)
u.SendMessageW(hwnd, WM_LBUTTONUP, 0, lparam)
for _ in range(15):
    time.sleep(0.3)
    w = find_window('亚蓝云音乐')
    if w:
        break
print('AFTER SendMessage:', w)
if not w:
    u.SetForegroundWindow(hwnd)
    time.sleep(0.2)
    u.SetCursorPos(r.left + cx, r.top + cy)
    u.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
    time.sleep(0.05)
    u.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP
    for _ in range(20):
        time.sleep(0.3)
        w = find_window('亚蓝云音乐')
        if w:
            break
    print('AFTER mouse_event:', w)
assert w, 'music window did not open'
time.sleep(2.5)
grab(w[0][0], 'music_final_verify')
out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                               text=True, encoding='gbk', errors='replace')
print('WEBENGINE:', [l.strip() for l in out.splitlines() if 'QtWebEngineProcess.exe' in l])
