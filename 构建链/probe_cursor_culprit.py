# -*- coding: utf-8 -*-
"""定位反复把系统光标切成 IDC_APPSTARTING（箭头+漏斗）的进程。

做法：逐个临时挂起可疑进程 1.5s（NtSuspendProcess），采样光标分布，
finally 里立刻 NtResumeProcess。不杀进程、不改数据、不卸软件。
"""
import ctypes, time, os
from ctypes import wintypes

u = ctypes.windll.user32
k = ctypes.windll.kernel32
n = ctypes.windll.ntdll

PROCESS_SUSPEND_RESUME = 0x0800
k.OpenProcess.restype = wintypes.HANDLE
k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k.CloseHandle.argtypes = [wintypes.HANDLE]
n.NtSuspendProcess.argtypes = [wintypes.HANDLE]
n.NtResumeProcess.argtypes = [wintypes.HANDLE]


class CI(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.DWORD), ('flags', wintypes.DWORD),
                ('hCursor', wintypes.HANDLE), ('ptScreenPos', wintypes.POINT)]


class PT(ctypes.Structure):
    _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]


def sample(sec=1.5):
    seen = {}
    t0 = time.time()
    while time.time() - t0 < sec:
        c = CI()
        c.cbSize = ctypes.sizeof(CI)
        u.GetCursorInfo(ctypes.byref(c))
        cid = int(c.hCursor) if c.hCursor else 0
        seen[cid] = seen.get(cid, 0) + 1
        time.sleep(0.03)
    return seen


ARROW = 65539
BUSY = 65561  # IDC_APPSTARTING 箭头+小漏斗


def busy_pct(seen):
    tot = sum(seen.values()) or 1
    return 100.0 * seen.get(BUSY, 0) / tot


def get_procs():
    import subprocess
    out = subprocess.check_output(
        ['tasklist', '/FO', 'CSV', '/NH'], text=True, encoding='gbk', errors='replace')
    rows = []
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 2:
            try:
                nm = parts[0]
                if nm.lower().endswith('.exe'):
                    nm = nm[:-4]
                rows.append((nm, int(parts[1])))
            except ValueError:
                pass
    return rows


CANDIDATE_NAMES = {
    'SogouCloud', 'ctfmon', 'wps', 'wpscloudsvr',
    'NVIDIA Share', 'NVIDIA Web Helper', 'nvcontainer', 'NVDisplay.Container',
    'Weixin', 'WeChatAppEx', 'explorer', 'SearchApp', 'SearchIndexer',
    'RuntimeBroker', 'sandbox-center', 'editor_sdk', 'node',
    'MpDefenderCoreService', 'MoUsoCoreWorker',
}


def main():
    orig = PT()
    u.GetCursorPos(ctypes.byref(orig))
    u.SetCursorPos(1380, 300)  # 桌面空白处，固定采样点
    time.sleep(0.2)
    base = sample(2.0)
    print('BASELINE busy=%.1f%% %s' % (busy_pct(base), base), flush=True)

    procs = [(name, pid) for name, pid in get_procs()
             if name in CANDIDATE_NAMES and pid != os.getpid()]
    results = []
    for name, pid in procs:
        h = k.OpenProcess(PROCESS_SUSPEND_RESUME, False, pid)
        if not h:
            print('SKIP %-22s pid=%d open failed' % (name, pid), flush=True)
            continue
        try:
            rc = n.NtSuspendProcess(h)
            if rc != 0:
                print('SKIP %-22s pid=%d suspend rc=%s' % (name, pid, rc), flush=True)
                continue
            time.sleep(0.25)
            s = sample(1.5)
            pct = busy_pct(s)
            results.append((pct, name, pid, s))
            print('TEST %-22s pid=%-6d busy=%.1f%% %s' % (name, pid, pct, s), flush=True)
        finally:
            n.NtResumeProcess(h)
            k.CloseHandle(h)
            time.sleep(0.2)

    u.SetCursorPos(orig.x, orig.y)
    print('=== SORTED BY BUSY%% (lowest first = likely culprit) ===', flush=True)
    for pct, name, pid, s in sorted(results):
        print('  %6.1f%%  %-22s pid=%d' % (pct, name, pid), flush=True)


if __name__ == '__main__':
    main()
