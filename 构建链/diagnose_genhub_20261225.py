# -*- coding: utf-8 -*-
"""诊断 GenHub 本地窗口 localhost 拒绝连接：抓 WebView 实际 URL 与后端 stderr。"""
import json
import os
import subprocess
import time
import urllib.request

APP_DIR = r'C:/Users/Administrator/YlanDM_app/_internal/genhub'
APP_EXE = os.path.join(APP_DIR, 'app.exe')
CMD = os.path.join(APP_DIR, 'GenHub-预装.cmd')
LOG = r'G:/_从坏盘救回/_重建_1.3.15/构建链/genhub_diag_20261225.log'
PORT = 9229

# 结束现有 GenHub 进程
subprocess.run(['taskkill', '/F', '/IM', 'app.exe'], capture_output=True)
time.sleep(1.0)

env = os.environ.copy()
env['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = '--remote-debugging-port=%d' % PORT
env['GENHUB_TOOL_BUNDLE_URL'] = 'file:///' + APP_DIR.replace('\\', '/') + '/tool-bundles/manifest.local.json'

f = open(LOG, 'wb')
p = subprocess.Popen([APP_EXE], cwd=APP_DIR, env=env, stdout=f, stderr=subprocess.STDOUT)
print('STARTED pid', p.pid, flush=True)

for i in range(20):
    time.sleep(0.5)
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/json' % PORT, timeout=1) as r:
            tabs = json.loads(r.read().decode('utf-8', 'replace'))
        print('TABS', json.dumps(
            [{'type': t.get('type'), 'title': t.get('title'),
              'url': t.get('url')} for t in tabs], ensure_ascii=False), flush=True)
        break
    except Exception as e:
        if i == 19:
            print('DEBUG_PORT_UNAVAILABLE', repr(e), flush=True)
else:
    pass

time.sleep(2.0)
f.flush()
f.close()
print('LOG_TAIL', open(LOG, 'rb').read()[-3000:].decode('utf-8', 'replace'), flush=True)
