# -*- coding: utf-8 -*-
"""只读抓证：亚蓝云音乐窗口白板时，采集 WebEngine 渲染进程 / 窗口 / 本地服务状态。

用法：点开云音乐出现白板后，运行 `python probe_music_blank.py`。不改动任何文件或进程。
"""
import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes

u = ctypes.windll.user32
k = ctypes.windll.kernel32


def windows():
    cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    out = []

    def _cb(h, _l):
        n = u.GetWindowTextLengthW(h)
        if n > 0:
            buf = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, buf, n + 1)
            r = wintypes.RECT()
            u.GetWindowRect(h, ctypes.byref(r))
            pid = wintypes.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(pid))
            out.append((buf.value, pid.value, u.IsWindowVisible(h),
                        (r.left, r.top, r.right - r.left, r.bottom - r.top)))
        return True

    u.EnumWindows(cb_t(_cb), 0)
    return out


def tasklist():
    try:
        return subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                                       text=True, encoding='gbk', errors='replace',
                                       creationflags=0x08000000)
    except Exception as e:
        return 'ERR ' + str(e)


def main():
    print('=== TIME ===', time.strftime('%Y-%m-%d %H:%M:%S'))
    print('=== TARGET WINDOWS ===')
    for title, pid, vis, rect in windows():
        if any(s in title for s in ('亚蓝', '云音乐')):
            print(' ', repr(title), 'pid=', pid, 'visible=', vis, 'rect=', rect)
    print('=== PROCESS CHECK ===')
    tl = tasklist()
    for key in ('YlanDM.exe', 'QtWebEngineProcess.exe'):
        hits = [l.strip() for l in tl.splitlines() if '"%s"' % key in l]
        print(' ', key, 'count=', len(hits))
        for h in hits[:8]:
            print('    ', h)
    print('=== CMD LINES (WMI) ===')
    try:
        ps = subprocess.check_output(
            ['powershell', '-NoProfile', '-Command',
             "Get-CimInstance Win32_Process -Filter \"Name='QtWebEngineProcess.exe'\" "
             "| Select-Object ProcessId,ParentProcessId,CommandLine | Format-List"],
            text=True, encoding='utf-8', errors='replace', timeout=15,
            creationflags=0x08000000)
        print(ps[:2000])
    except Exception as e:
        print('  WMI ERR:', e)
    print('=== LISTEN PORTS ===')
    try:
        net = subprocess.check_output(['netstat', '-ano'],
                                      text=True, encoding='gbk', errors='replace',
                                      creationflags=0x08000000)
        yl = [l.strip() for l in net.splitlines() if 'LISTENING' in l
              and any((' %s$' % pid) in l for pid in _ylan_pids(tl))]
        print('\n'.join('  ' + x for x in yl[:10]))
        for l in yl[:3]:
            port = l.split('127.0.0.1:')[1].split()[0]
            try:
                import urllib.request
                r = urllib.request.urlopen('http://127.0.0.1:' + port + '/', timeout=3)
                body = r.read()
                print('  HTTP', port, 'status=', r.status, 'len=', len(body))
            except Exception as e:
                print('  HTTP', port, 'ERR', e)
    except Exception as e:
        print('  NETSTAT ERR:', e)
    print('=== DIAGNOSTICS ===')
    diag = os.path.join(os.environ['LOCALAPPDATA'], '..', '..', 'YlanDM_app', '_yal')
    for p in [os.path.join(os.path.expanduser('~'), 'YlanDM_app', '_yal', 'diagnostics'),
              os.path.join(os.path.expanduser('~'), 'YlanDM_app', '_yal', 'crash.log')]:
        if os.path.isdir(p):
            fs = sorted(os.listdir(p), key=lambda x: os.path.getmtime(os.path.join(p, x)))
            print(' ', p, 'files=', len(fs))
            for fn in fs[-3:]:
                f = os.path.join(p, fn)
                print('   ', fn, os.path.getsize(f))
                for line in open(f, encoding='utf-8', errors='replace').read().splitlines()[-5:]:
                    print('      ', line[:260])
        elif os.path.isfile(p):
            print(' ', p, os.path.getsize(p), time.ctime(os.path.getmtime(p)))


def _ylan_pids(tl):
    pids = []
    for l in tl.splitlines():
        if '"YlanDM.exe"' in l:
            parts = [x.strip('"') for x in l.split('","')]
            if len(parts) >= 2:
                try:
                    pids.append(parts[1])
                except ValueError:
                    pass
    return pids


if __name__ == '__main__':
    main()
