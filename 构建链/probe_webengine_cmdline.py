# -*- coding: utf-8 -*-
"""只读：用 PEB 直接读 QtWebEngineProcess.exe 的真实命令行（WMI 读到 0 长度时作交叉验证）"""
import ctypes
import ctypes.wintypes as wt
import subprocess
import time

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
ProcessBasicInformation = 0

class PROCESS_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ('Reserved1', ctypes.c_void_p),
        ('PebBaseAddress', ctypes.c_void_p),
        ('Reserved2', ctypes.c_void_p * 2),
        ('UniqueProcessId', ctypes.c_size_t),
        ('InheritedFromUniqueProcessId', ctypes.c_size_t),
    ]

class UNICODE_STRING(ctypes.Structure):
    _fields_ = [
        ('Length', wt.USHORT),
        ('MaximumLength', wt.USHORT),
        ('Buffer', ctypes.c_void_p),
    ]

k32 = ctypes.windll.kernel32
ntdll = ctypes.windll.ntdll
k32.OpenProcess.restype = wt.HANDLE
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
ntdll.NtQueryInformationProcess.argtypes = [wt.HANDLE, wt.INT, ctypes.c_void_p, wt.ULONG, ctypes.POINTER(wt.ULONG)]
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]

def pids(name):
    out = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'],
                                  text=True, encoding='gbk', errors='replace')
    return [int(l.split('","')[1]) for l in out.splitlines() if '"%s"' % name in l]

def cmdline_of(pid):
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        return 'OPEN_FAIL err=%d' % k32.GetLastError()
    try:
        bi = PROCESS_BASIC_INFORMATION()
        ret = ntdll.NtQueryInformationProcess(h, ProcessBasicInformation,
                                              ctypes.byref(bi), ctypes.sizeof(bi), None)
        if ret != 0:
            return 'NQIP_FAIL 0x%x' % (ret & 0xffffffff)
        # PEB.CommandLine 在 64 位 PEB 偏移 0x20 (RTL_USER_PROCESS_PARAMETERS 在 0x10, CommandLine 在 +0x40)?
        # 使用 PEB+0x10 读 ProcessParameters，再 +0x40 读 CommandLine(UNICODE_STRING)
        buf = ctypes.create_string_buffer(16)
        got = ctypes.c_size_t()
        ok = k32.ReadProcessMemory(h, ctypes.c_void_p(bi.PebBaseAddress + 0x20), buf, 8, ctypes.byref(got))
        if not ok or got.value != 8:
            return 'PEB_READ_FAIL'
        params = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]
        ub = ctypes.create_string_buffer(16)
        ok = k32.ReadProcessMemory(h, ctypes.c_void_p((params or 0) + 0x70), ub, 16, ctypes.byref(got))
        if not ok:
            return 'PARAMS_READ_FAIL'
        us = UNICODE_STRING.from_buffer(ub)
        if not us.Buffer or us.Length == 0:
            return '<EMPTY> len=%d buf=%s' % (us.Length, us.Buffer)
        data = ctypes.create_string_buffer(us.Length)
        ok = k32.ReadProcessMemory(h, ctypes.c_void_p(us.Buffer), data, us.Length, ctypes.byref(got))
        if not ok:
            return 'BUF_READ_FAIL'
        return data.raw[:us.Length].decode('utf-16le', 'replace')
    finally:
        k32.CloseHandle(h)

seen = {}
t_end = time.time() + 4.0
while time.time() < t_end:
    for pid in pids('QtWebEngineProcess.exe'):
        if pid in seen:
            continue
        line = cmdline_of(pid)
        if not line.startswith('OPEN_FAIL'):
            seen[pid] = line
            print('%.3f' % time.time(), 'pid=%d' % pid, line[:800], flush=True)
        elif line != 'OPEN_FAIL err=87':
            print('%.3f' % time.time(), 'pid=%d' % pid, line, flush=True)
print('CAPTURED', len(seen))
