# -*- coding: utf-8 -*-
"""最后一次精确定位：抓内置 GenHub WebView 实际加载的 URL。"""
import json
import os
import shutil
import subprocess
import time
import urllib.request

APP = r'C:/Users/Administrator/YlanDM_app/_internal/genhub'
BAK = os.path.join(APP, 'app.exe.bak_pre_official_20261225')
PORT = 9231

subprocess.run(['taskkill', '/F', '/IM', 'app.exe'], capture_output=True)
subprocess.run(['taskkill', '/F', '/IM', 'msedgewebview2.exe'], capture_output=True)
time.sleep(1.5)
shutil.copyfile(BAK, os.path.join(APP, 'app.exe'))

env = os.environ.copy()
env['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = '--remote-debugging-port=%d' % PORT
env['GENHUB_TOOL_BUNDLE_URL'] = 'file:///' + APP.replace('\\', '/') + '/tool-bundles/manifest.local.json'
p = subprocess.Popen([os.path.join(APP, 'app.exe')], cwd=APP, env=env,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print('STARTED', p.pid, flush=True)
for i in range(16):
    time.sleep(0.5)
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/json' % PORT, timeout=1) as r:
            tabs = json.loads(r.read().decode('utf-8', 'replace'))
        print('TABS', json.dumps([{'title': t.get('title'), 'url': t.get('url')}
                                  for t in tabs], ensure_ascii=False), flush=True)
        break
    except Exception as e:
        if i == 15:
            print('NO_DEBUG_PORT', repr(e), flush=True)
out = subprocess.run(['netstat', '-ano'], capture_output=True).stdout.decode('gbk', 'replace')
print('LISTEN_7899', [l.strip() for l in out.splitlines() if 'LISTENING' in l and '7899' in l], flush=True)
