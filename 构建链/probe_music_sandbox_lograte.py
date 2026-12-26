# -*- coding: utf-8 -*-
"""受控挂起 sandbox-center 1.5 秒并立即恢复，用 Chromium 崩溃日志增长率作无 WMI 依赖的 A/B 验证。"""
import ctypes
import os
import subprocess
import time

LOG = r'C:\Users\Administrator\AppData\Local\Temp\qtweb_stdio.log'
MARK = 'Network service crashed, restarting service.'

def crash_lines():
    if not os.path.isfile(LOG):
        return 0
    # 只读尾部加速：文件约几百 KB
    with open(LOG, 'rb') as f:
        return f.read().count(MARK.encode('ascii'))

def sandbox_pids():
    out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                                  text=True, encoding='gbk', errors='replace')
    return [int(l.split('","')[1]) for l in out.splitlines()
            if '"sandbox-center.exe"' in l]

NT_STATUS_SUCCESS = 0
ntdll = ctypes.windll.ntdll
k32 = ctypes.windll.kernel32
k32.OpenProcess.restype = ctypes.c_void_p
k32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
ntdll.NtSuspendProcess.argtypes = [ctypes.c_void_p]
ntdll.NtResumeProcess.argtypes = [ctypes.c_void_p]

def suspend(pid):
    h = k32.OpenProcess(0x1F0FFF, False, pid)
    if not h:
        raise OSError('OpenProcess failed err=%d' % k32.GetLastError())
    st = ntdll.NtSuspendProcess(h)
    k32.CloseHandle(h)
    return st

def resume(pid):
    h = k32.OpenProcess(0x1F0FFF, False, pid)
    if not h:
        raise OSError('OpenProcess failed err=%d' % k32.GetLastError())
    try:
        return ntdll.NtResumeProcess(h)
    finally:
        k32.CloseHandle(h)

pids = sandbox_pids()
print('sandbox-center PIDs:', pids)
assert pids, 'sandbox-center not running'

def rate(label, secs=2.0):
    a = crash_lines(); t0 = time.time()
    time.sleep(secs)
    b = crash_lines(); dt = time.time() - t0
    print('%-14s +%d crashes in %.2fs (%.1f/s)' % (label, b - a, dt, (b - a) / dt), flush=True)
    return b - a

rate('BASELINE')
for pid in pids:
    print('SUSPEND pid=%d ...' % pid, flush=True)
    st = suspend(pid)
    print('  NtSuspendProcess status=0x%x' % (st & 0xffffffff), flush=True)
    try:
        rate('SUSPENDED', 1.5)
    finally:
        print('RESUME pid=%d status=0x%x' % (pid, resume(pid) & 0xffffffff), flush=True)
rate('AFTER_RESUME')
