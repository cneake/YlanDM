# -*- coding: utf-8 -*-
"""多轮冷启动统计：云音乐白板是否为间歇性、失败率与 WebEngine 子进程存活关系。
不改任何程序文件/配置/版本号，不带诊断启动参数，完全复现用户真实启动路径。
"""
import ctypes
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
ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 8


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
    im.save(r'G:/_从坏盘救回/_重建_1.3.15\构建链\%s.png' % tag)
    g.SelectObject(mdc, old); g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(hwnd, hdc)
    return len(cols), dom[1]


def tasklist_count(name):
    try:
        out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                                      text=True, encoding='gbk', errors='replace',
                                      timeout=8, creationflags=0x08000000)
        return len([l for l in out.splitlines() if '"%s"' % name in l])
    except Exception:
        return -1


def kill_all():
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    'Get-Process YlanDM,QtWebEngineProcess -ErrorAction SilentlyContinue | '
                    'ForEach-Object { $null=$_.CloseMainWindow() }; '
                    'Start-Sleep -Milliseconds 700; '
                    'Get-Process YlanDM,QtWebEngineProcess -ErrorAction SilentlyContinue | '
                    'Stop-Process -Force -ErrorAction SilentlyContinue'],
                   creationflags=0x08000000, timeout=20)
    for _ in range(20):
        if tasklist_count('YlanDM.exe') == 0 and tasklist_count('QtWebEngineProcess.exe') == 0:
            return True
        time.sleep(0.2)
    return False


def launch_clean():
    env = os.environ.copy()
    for k in list(env):
        if k.startswith('QTWEBENGINE') or k.startswith('QT_LOGGING') or k == 'QT_PLUGIN_PATH':
            del env[k]
    subprocess.Popen([EXE], cwd=os.path.dirname(EXE), env=env,
                     creationflags=0x08000000)
    for _ in range(60):
        time.sleep(0.3)
        m = find_window('亚蓝桌面管家')
        if m:
            return m[0][0]
    return None


def click_music(main_hwnd):
    r = wintypes.RECT()
    u.GetWindowRect(main_hwnd, ctypes.byref(r))
    cx, cy = 59, 45
    lp = (cy << 16) | (cx & 0xffff)
    u.SendMessageW(main_hwnd, 0x0201, 0x0001, lp)
    u.SendMessageW(main_hwnd, 0x0202, 0, lp)
    for _ in range(20):
        time.sleep(0.25)
        w = find_window('亚蓝云音乐')
        if w:
            return w[0][0]
    return None


def main():
    print('EXE:', EXE, 'ROUNDS:', ROUNDS, flush=True)
    results = []
    for i in range(1, ROUNDS + 1):
        t0 = time.strftime('%H:%M:%S')
        ok_kill = kill_all()
        main_hwnd = launch_clean()
        if not main_hwnd:
            print('R%02d %s LAUNCH_FAIL kill=%s' % (i, t0, ok_kill), flush=True)
            results.append(('LAUNCH_FAIL', -1, -1))
            continue
        music_hwnd = click_music(main_hwnd)
        if not music_hwnd:
            print('R%02d %s NO_MUSIC_WINDOW' % (i, t0), flush=True)
            results.append(('NO_WINDOW', -1, -1))
            continue
        time.sleep(2.2)
        distinct, dom = grab(music_hwnd, 'diag_round_%02d' % i)
        web = tasklist_count('QtWebEngineProcess.exe')
        status = 'OK' if distinct > 100 else 'BLANK'
        results.append((status, distinct, web))
        print('R%02d %s %-4s distinct=%-7d dom=%s web=%d' %
              (i, t0, status, distinct, dom, web), flush=True)
    ok = sum(1 for r in results if r[0] == 'OK')
    blank = sum(1 for r in results if r[0] == 'BLANK')
    print('=== SUMMARY: OK=%d BLANK=%d OTHER=%d / %d ===' %
          (ok, blank, ROUNDS - ok - blank, ROUNDS), flush=True)


if __name__ == '__main__':
    main()
