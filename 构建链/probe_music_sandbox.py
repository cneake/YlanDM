# -*- coding: utf-8 -*-
"""无重启验证：临时挂起 sandbox-center 2.5s，观察云音乐 WebEngine renderer 是否出现。

finally 中必定 NtResumeProcess，不杀进程、不改文件、不动亚蓝主窗。
"""
import ctypes
import subprocess
import time
from ctypes import wintypes

k = ctypes.windll.kernel32
n = ctypes.windll.ntdll
PROCESS_SUSPEND_RESUME = 0x0800
k.OpenProcess.restype = wintypes.HANDLE
k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k.CloseHandle.argtypes = [wintypes.HANDLE]
n.NtSuspendProcess.argtypes = [wintypes.HANDLE]
n.NtResumeProcess.argtypes = [wintypes.HANDLE]

PS = ("Get-CimInstance Win32_Process -Filter \"Name='QtWebEngineProcess.exe'\" "
      "| ForEach-Object { if ($_.CommandLine -match '--type=(\\S+)') { $Matches[1] } "
      "else { 'BROWSER' } }")


def webengine_types():
    """先用 tasklist 计数（轻量、不依赖 WMI），renderer 出现时数量会 >1。"""
    try:
        out = subprocess.check_output(
            ['tasklist', '/FO', 'CSV', '/NH'],
            text=True, encoding='gbk', errors='replace', timeout=4,
            creationflags=0x08000000)
        rows = [l for l in out.splitlines() if '"QtWebEngineProcess.exe"' in l]
        return ['COUNT=%d' % len(rows)]
    except Exception as e:
        return ['ERR:' + type(e).__name__]


def sample(sec):
    res = []
    t0 = time.time()
    while time.time() - t0 < sec:
        res.append(webengine_types())
        time.sleep(0.15)
    return res


def find_sandbox_center():
    out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                                  text=True, encoding='gbk', errors='replace',
                                  creationflags=0x08000000)
    pids = []
    for line in out.splitlines():
        parts = [x.strip('"') for x in line.split('","')]
        if len(parts) >= 2 and parts[0].lower() == 'sandbox-center.exe':
            try:
                pids.append(int(parts[1]))
            except ValueError:
                pass
    return pids


def summarize(label, samples):
    counts = [int(t.split('=')[1]) for s in samples for t in s
              if t.startswith('COUNT=')]
    print('%s: samples=%d max_count=%s min_count=%s values=%s' %
          (label, len(samples), max(counts) if counts else '?',
           min(counts) if counts else '?', counts))
    for i, s in enumerate(samples):
        print('   [%d] %s' % (i, s))


def main():
    pids = find_sandbox_center()
    print('SANDBOX-CENTER PIDs:', pids)
    print('=== BASELINE (2s) ===')
    summarize('BASE', sample(2.0))
    handles = []
    for pid in pids:
        h = k.OpenProcess(PROCESS_SUSPEND_RESUME, False, pid)
        if h:
            rc = n.NtSuspendProcess(h)
            print('SUSPEND pid=%d rc=%s' % (pid, rc))
            if rc == 0:
                handles.append(h)
            else:
                k.CloseHandle(h)
    try:
        print('=== WHILE SUSPENDED (2.5s) ===')
        summarize('SUSP', sample(2.5))
    finally:
        for h in handles:
            rc = n.NtResumeProcess(h)
            print('RESUME rc=%s' % rc)
            k.CloseHandle(h)
        time.sleep(0.3)
    print('=== AFTER RESUME (2s) ===')
    summarize('AFTER', sample(2.0))


if __name__ == '__main__':
    main()
