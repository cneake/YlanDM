"""Passive observer: record the user's manual GenHub installation. No actions taken."""
import os, time, subprocess, winreg, glob

ROOT = r'G:\_从坏盘救回\_重建_1.3.15\构建链'
LOG = os.path.join(ROOT, '_genhub_manual_watch.log')
END = time.time() + 600  # watch up to 10 minutes
LOCAL = r'C:\Users\Administrator\AppData\Local'
ROAM = r'C:\Users\Administrator\AppData\Roaming'
LNK = r'C:\ProgramData\Microsoft\Windows\Start Menu\Programs\GenHub.lnk'
GENHUB_LOG = os.path.join(LOCAL, r'com.genhub.app\logs\GenHub.log')
CRASHPAD = os.path.join(LOCAL, r'com.genhub.app\EBWebView\Crashpad')
SCAN_DIRS = [
    r'C:\Program Files\GenHub', r'C:\Program Files (x86)\GenHub',
    r'C:\Users\Administrator\AppData\Local\Programs\GenHub',
    r'C:\Users\Administrator\AppData\Local\YlanDM\GenHub',
    r'C:\Users\Administrator\GenHub', r'C:\GHtest',
]


def sh(args):
    try:
        return subprocess.run(args, capture_output=True, timeout=8).stdout.decode('gbk', 'replace')
    except Exception:
        return ''


def snap():
    tl = sh(['tasklist', '/fo', 'csv', '/nh'])
    names = []
    for line in tl.splitlines():
        p = line.split('","')
        if not p:
            continue
        n = p[0].lstrip('"').lower()
        if any(k in n for k in ('genhub', 'app.exe', 'msedgewebview2')):
            names.append(n + ':' + (p[1] if len(p) > 1 else '?'))
    ns = sh(['netstat', '-ano'])
    ports = sorted(l.strip() for l in ns.splitlines()
                   if 'LISTENING' in l and any(x in l for x in (':7899', ':1420', ':9231')))
    # command lines of GenHub processes
    cl = sh(['powershell.exe', '-NoProfile', '-Command',
             "Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'GenHub|app.exe' } | "
             "ForEach-Object { $_.Name + '|' + $_.ProcessId + '|' + $_.CommandLine }"])
    cmds = sorted(set(x.strip() for x in cl.splitlines() if x.strip()))
    # install dirs / files
    files = []
    for d in SCAN_DIRS:
        if os.path.isdir(d):
            for root, dirs, fs in os.walk(d):
                for f in fs:
                    fp = os.path.join(root, f)
                    try:
                        files.append('%s=%d' % (fp, os.path.getsize(fp)))
                    except OSError:
                        pass
                if len(files) > 60:
                    break
    # uninstall reg
    reg = []
    for hive, path in ((winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\GenHub'),
                       (winreg.HKEY_CURRENT_USER, r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\GenHub')):
        try:
            k = winreg.OpenKey(hive, path)
            v = dict()
            i = 0
            while True:
                try:
                    a, b, _ = winreg.EnumValue(k, i)
                    v[a] = b
                    i += 1
                except OSError:
                    break
            reg.append(str(hive) + ':' + str(v.get('InstallLocation')) + '/' + str(v.get('DisplayVersion')))
            winreg.CloseKey(k)
        except OSError:
            pass
    lnk = 'LNK' if os.path.exists(LNK) else '-'
    try:
        tail = open(GENHUB_LOG, encoding='utf-8', errors='replace').read().strip().splitlines()[-1]
    except Exception:
        tail = ''
    dumps = len(glob.glob(os.path.join(CRASHPAD, 'reports', '*.dmp'))) if os.path.isdir(CRASHPAD) else 0
    return {
        'proc': sorted(set(names)), 'ports': ports, 'cmd': cmds,
        'files': sorted(files), 'reg': reg, 'lnk': lnk, 'log': tail, 'dumps': dumps,
    }


def fmt(s):
    return ('PROC=%s | PORTS=%s | CMD=%s | FILES=%s | REG=%s | %s | LOG=%s | DUMPS=%d'
            % (';'.join(s['proc']) or '-', ';'.join(s['ports']) or '-',
               ' // '.join(s['cmd']) or '-', ';'.join(s['files']) or '-',
               ';'.join(s['reg']) or '-', s['lnk'], s['log'][-160:], s['dumps']))


with open(LOG, 'w', encoding='utf-8') as f:
    f.write('[%s] WATCH_START baseline\n' % time.strftime('%H:%M:%S'))
    f.write('[%s] %s\n' % (time.strftime('%H:%M:%S'), fmt(snap())))
    f.flush()
    prev = snap()
    while time.time() < END:
        time.sleep(3)
        cur = snap()
        if cur != prev:
            changed = [k for k in cur if cur[k] != prev[k]]
            f.write('[%s] CHANGED=%s\n' % (time.strftime('%H:%M:%S'), ','.join(changed)))
            f.write('[%s] %s\n' % (time.strftime('%H:%M:%S'), fmt(cur)))
            f.flush()
            prev = cur
    f.write('[%s] WATCH_END\n' % time.strftime('%H:%M:%S'))
