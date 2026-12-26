# -*- coding: utf-8 -*-
"""云音乐一键自检：自动点开云音乐、采样窗口像素与 WebEngine 子进程，给出人话结论。
只读检测，不改程序/配置/版本号；若尚未打开云音乐会自动点一次工具栏图标。
用法：python G:/_从坏盘救回/_重建_1.3.15/构建链/check_music_health.py
"""
import ctypes
import hashlib
import os
import subprocess
import sys
import time
from ctypes import wintypes
from PIL import Image

u = ctypes.windll.user32
g = ctypes.windll.gdi32
cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
EXE = r'C:\Users\Administrator\YlanDM_app\YlanDM.exe'
SHOT = r'G:/_从坏盘救回/_重建_1.3.15\构建链\music_health_check.png'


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


def grab(hwnd):
    r = wintypes.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    w, ht = r.right - r.left, r.bottom - r.top
    hdc = u.GetWindowDC(hwnd)
    mdc = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, ht)
    old = g.SelectObject(mdc, bmp)
    u.PrintWindow(hwnd, mdc, 2)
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
    im.save(SHOT)
    g.SelectObject(mdc, old); g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(hwnd, hdc)
    return len(cols), dom[1]


def proc_count(name):
    out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                                  text=True, encoding='gbk', errors='replace')
    return len([l for l in out.splitlines() if '"%s"' % name in l])


def main():
    print('EXE md5 =', hashlib.md5(open(EXE, 'rb').read()).hexdigest())
    print('YlanDM 进程数 =', proc_count('YlanDM.exe'),
          '| QtWebEngineProcess 进程数 =', proc_count('QtWebEngineProcess.exe'),
          '| sandbox-center 进程数 =', proc_count('sandbox-center.exe'))
    m = find_window('亚蓝桌面管家')
    if not m:
        print('结论：亚蓝主窗未运行，请先启动亚蓝桌面管家。')
        return 2
    w = find_window('亚蓝云音乐')
    if not w:
        hwnd = m[0][0]
        r = wintypes.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
        cx, cy = 59, 45
        lp = (cy << 16) | (cx & 0xffff)
        u.SendMessageW(hwnd, 0x0201, 0x0001, lp)
        u.SendMessageW(hwnd, 0x0202, 0, lp)
        for _ in range(20):
            time.sleep(0.25)
            w = find_window('亚蓝云音乐')
            if w:
                break
    if not w:
        print('结论：点击云音乐后未出现窗口，请检查主窗是否被遮挡或最小化。')
        return 3
    time.sleep(2.2)
    distinct, dom = grab(w[0][0])
    web = proc_count('QtWebEngineProcess.exe')
    print('云音乐窗口像素：颜色数 = %d，主色 = %s，截图 = %s' % (distinct, dom, SHOT))
    if distinct > 100:
        print('结论：正常（页面已渲染）。')
        return 0
    print('结论：白板（仅 %s 纯色，颜色数 %d，WebEngine 子进程 %d 个）。' % (dom, distinct, web))
    print('建议：先重启亚蓝桌面管家（16/16 冷启动验证正常）；若反复白板，记录时间并复核外部环境。')
    return 1


if __name__ == '__main__':
    sys.exit(main())
