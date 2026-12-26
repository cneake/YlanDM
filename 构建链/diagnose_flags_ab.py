# -*- coding: utf-8 -*-
"""对照实验：干净启动 vs 诊断日志参数启动，各跑 N 轮自动点开云音乐，统计白板率。"""
import hashlib
import os
import subprocess
import sys
import time

sys.path.insert(0, r'G:/_从坏盘救回/_重建_1.3.15/构建链')
import diagnose_music_intermittent as D

APP = r'C:\Users\Administrator\YlanDM_app'
EXE = os.path.join(APP, 'YlanDM.exe')
TMP = r'C:\Users\Administrator\AppData\Local\Temp'
ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 4


def launch(env_extra, stdio=False):
    env = os.environ.copy()
    for k in list(env):
        if k.startswith('QTWEBENGINE') or k.startswith('QT_LOGGING') or k == 'QT_PLUGIN_PATH':
            del env[k]
    env.update(env_extra)
    logf = open(os.path.join(TMP, 'ab_stdio.log'), 'wb') if stdio else None
    try:
        p = subprocess.Popen([EXE], cwd=APP, env=env,
                             stdout=logf, stderr=subprocess.STDOUT if logf else None,
                             creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                             close_fds=True)
    finally:
        if logf:
            logf.close()
    for _ in range(60):
        time.sleep(0.3)
        m = D.find_window('亚蓝桌面管家')
        if m:
            return m[0][0]
    return None


def run_group(label, env_extra, stdio=False):
    print('=== GROUP %s ===' % label, flush=True)
    stats = []
    for i in range(1, ROUNDS + 1):
        D.kill_all()
        main_hwnd = launch(env_extra, stdio)
        if not main_hwnd:
            print('  R%02d LAUNCH_FAIL' % i, flush=True)
            stats.append('LAUNCH_FAIL')
            continue
        music_hwnd = D.click_music(main_hwnd)
        if not music_hwnd:
            print('  R%02d NO_WINDOW' % i, flush=True)
            stats.append('NO_WINDOW')
            continue
        time.sleep(2.2)
        distinct, dom = D.grab(music_hwnd, 'flagab_%s_%02d' % (label, i))
        web = D.tasklist_count('QtWebEngineProcess.exe')
        st = 'OK' if distinct > 100 else 'BLANK'
        stats.append(st)
        print('  R%02d %-5s distinct=%-7d dom=%s web=%d' % (i, st, distinct, dom, web), flush=True)
    print('  >> %s: OK=%d BLANK=%d / %d' %
          (label, stats.count('OK'), stats.count('BLANK'), ROUNDS), flush=True)
    return stats


if __name__ == '__main__':
    print('EXE md5=', hashlib.md5(open(EXE, 'rb').read()).hexdigest(),
          'size=', os.path.getsize(EXE), flush=True)
    clean = run_group('clean', {})
    diag = run_group('diag', {
        'QTWEBENGINE_CHROMIUM_FLAGS': (
            '--disable-gpu --no-sandbox --no-proxy-server '
            '--enable-logging --v=1 --log-file=' + os.path.join(TMP, 'qtweb_probe.log')),
        'QT_LOGGING_RULES': '*.debug=true',
    }, stdio=True)
