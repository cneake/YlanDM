# -*- coding: utf-8 -*-
"""1.3.26 纯逻辑验收：全量更新日志回归 + 诊断包 + 更新包断点续传。

不依赖 PyQt5：用 stub 注入依赖后加载真实源码；断线/续传用本地 HTTP
服务真实回归（支持 Range / 忽略 Range / 错位区间 / 416）。
"""
import hashlib
import http.server
import io
import json
import os
import re
import sys
import tempfile
import threading
import types
import zipfile

import build_paths as P

PATCH = P.PATCH_DIR
MANIFEST = os.path.join(P.CHAIN_DIR, 'YlanDM_update_1.3.26.json')
TMP = tempfile.mkdtemp(prefix='ylan1325_')
VER = '1.3.26'

# ---- 公共 stub ----
brand = types.ModuleType('brand')
brand.NAME = '亚蓝桌面管家'
brand.APP_VERSION = VER
brand.APP_BUILD = '2026-12-22'
brand.APP_ROOT = TMP
brand.DATA_DIR = os.path.join(TMP, '_yal')
brand.SITE_HOME = 'https://www.eake.cn/'
brand.SITE_UPDATE_MANIFEST = 'https://agent.eake.cn/wp-content/downloads/YlanDM_update.json'
brand.user_path = lambda *parts: os.path.join(TMP, *parts)
brand.data_path = lambda name: os.path.join(brand.DATA_DIR, name)
sys.modules['brand'] = brand

sys.path.insert(0, PATCH)
import changelog
import diagnostics
import updater


def stub(name, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m
    return m


qtw = stub('PyQt5.QtWidgets', QListWidget=object, QListWidgetItem=object,
           QTextBrowser=object)
qtc = stub('PyQt5.QtCore', Qt=object)
qt5 = types.ModuleType('PyQt5'); qt5.QtWidgets = qtw; qt5.QtCore = qtc
sys.modules['PyQt5'] = qt5
stub('skinui', SkinnedWindow=object, LIST_CSS='', TEXT_CSS='')
stub('maintenance', check_update=lambda: {})
stub('message_source', load=lambda: ('free', [], ''), mark_read=lambda mid=None: True,
     FREE='free', TEAM='team', mode=lambda: 'free')


def load_mod(name):
    path = os.path.join(PATCH, name + '.py')
    m = types.ModuleType(name)
    m.__file__ = path
    exec(compile(io.open(path, encoding='utf-8').read(), path, 'exec'), m.__dict__)
    return m


mw = load_mod('message_window')
mt = load_mod('maintenance')

fails = []


def ck(label, cond, extra=''):
    print('%-56s %s %s' % (label, 'PASS' if cond else 'FAIL', extra))
    if not cond:
        fails.append(label)


# ================= 1. 1.3.23 回归：每版一条日志 / 全量渲染 ===========
hist = changelog.HISTORY
msgs = mw._history_messages()
ck('HISTORY 首条 == 本版', hist[0]['version'] == VER and hist[0]['date'] == brand.APP_BUILD)
ck('消息条数 == HISTORY 版本数', len(msgs) == len(hist), '%d / %d' % (len(msgs), len(hist)))
ids = [m['id'] for m in msgs]
ck('id 唯一且对应每版', ids == ['log-' + x['version'] for x in hist])
ck('正文含该版 summary 与全部 items',
   all((mw._esc(x['summary']) in m['body']) and
       all(mw._esc(i) in m['body'] for i in x['items'])
       for x, m in zip(hist, msgs)))


def pending():
    return sum(1 for m in mw.messages()
               if not m['read'] and str(m['id']).startswith('log-'))


ck('初始未读日志 == 版本数', pending() == len(hist), str(pending()))
ck('「全部已读」后红点归零', (mw.mark_read(None), pending() == 0)[1])
d = json.load(io.open(MANIFEST, encoding='utf-8'))
cloud = d['changelog']
ck('线上清单 changelog == HISTORY 全量',
   [x['version'] for x in cloud] == [x['version'] for x in hist], '%d 版' % len(cloud))
res = {'ok': True, 'has_new': False, 'local': VER, 'latest': VER,
       'changelog': cloud, 'verified': True, 'fresh': True, 'source': '在线',
       'checked_at': '2026-12-19 00:30:00', 'reason': '校验通过', 'notes': '',
       'md5': d['md5'], 'size': d['size'], 'file': d['file']}
html = mt.update_report_html(res, brand.APP_BUILD)
ck('报告标题含版本数', ('全部 %d 个版本' % len(cloud)) in html)
ck('报告渲染全部版本（无 5 条截断）',
   all(('· %s' % x['date']) in html and x['version'] in html for x in cloud))
ck('失败态也返回全量日志', len(mt.failed_result('网络异常')['changelog']) == len(hist))

# ================= 2. 诊断包：钩子 / 留痕 / 脱敏 / 导出 ================
old_main, old_thread = sys.excepthook, getattr(threading, 'excepthook', None)
called = []
sys.excepthook = lambda *a: called.append(1)   # 模拟 run.py 原有的 crash.log 钩子
ck('install() 幂等且装上全局钩子',
   diagnostics.install() and diagnostics.install() and
   sys.excepthook is diagnostics._hook_main)
try:
    raise RuntimeError('测试异常 用户目录不该外泄')
except RuntimeError as ex:
    r = diagnostics.record('selftest', type(ex), ex, ex.__traceback__, 'MainThread')
ck('record 写入 JSONL', r.get('ok') is True)
rows = diagnostics.errors()
ck('errors() 读回记录', len(rows) >= 1 and rows[0]['type'] == 'RuntimeError')
ck('记录含版本/来源/时间且路径脱敏',
   all(k in rows[0] for k in ('time', 'version', 'where', 'type', 'message', 'traceback'))
   and os.path.expanduser('~') not in rows[0]['traceback'])
ck('记录不含用户数据字段',
   not any(k in rows[0] for k in ('user_items', 'cats', 'password', 'token')))
ex = diagnostics.export(dest=TMP)
ck('export 生成 zip', ex.get('ok') is True and os.path.isfile(ex['path']), ex.get('reason', ''))
if ex.get('ok'):
    with zipfile.ZipFile(ex['path']) as z:
        names = z.namelist()
        txt = z.read('诊断说明.txt').decode('utf-8')
    ck('导出包含说明 + errors.jsonl', '诊断说明.txt' in names and 'errors.jsonl' in names)
    ck('说明写明版本与隐私口径',
       VER in txt and '不含收纳内容' in txt and '密码' in txt)
ck('导出记录数与 errors 一致', ex.get('count') == len(rows))
ck('诊断目录落在 _yal 下（不进公开包）',
   os.path.normpath(diagnostics.diag_dir()).startswith(os.path.normpath(brand.DATA_DIR)))
try:
    raise RuntimeError('链式钩子回归')
except RuntimeError as _e:
    diagnostics._hook_main(type(_e), _e, _e.__traceback__)
ck('原 excepthook 仍被链式调用（crash.log 不退化）', len(called) == 1)
sys.excepthook, threading.excepthook = old_main, old_thread

# ================= 3. 断点续传：本地 HTTP 真实回归 =====================
DATA = bytes((i * 7 + 13) % 256 for i in range(1024 * 1024))
DIGEST = hashlib.md5(DATA).hexdigest()
MODE = {'v': 'range'}


class RangeHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        rng = self.headers.get('Range')
        mode = MODE['v']
        if mode == '416' and rng:
            self.send_response(416)
            self.send_header('Content-Range', 'bytes */%d' % len(DATA))
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        if rng and mode != 'ignore':
            m = re.match(r'bytes=(\d+)-', rng)
            start = int(m.group(1)) if m else 0
            if mode == 'wrong':
                start += 7                      # 故意返回错位区间
            body = DATA[start:]
            self.send_response(206)
            self.send_header('Content-Range', 'bytes %d-%d/%d'
                             % (start, len(DATA) - 1, len(DATA)))
        else:
            body, start = DATA, 0
            self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Accept-Ranges', 'bytes')
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), RangeHandler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = 'http://127.0.0.1:%d/YlanDM_Setup_1.3.26.exe' % srv.server_address[1]
CH = 4096


def dl(name, cancel_at=None, md5=DIGEST, chunk=CH):
    path = os.path.join(TMP, name)
    ev = threading.Event()
    seen = []

    def prog(p):
        seen.append(p)
        if cancel_at and p.get('got', 0) >= cancel_at and not p.get('resumed'):
            ev.set()
        if cancel_at and p.get('resumed') and p.get('got', 0) >= cancel_at + 200000:
            ev.set()
    r = updater.download(URL, path, expected_size=len(DATA), expected_md5=md5,
                         progress=prog, cancel=ev, timeout=10, chunk=chunk)
    return path, r, seen


# 3.1 首次完整下载
MODE['v'] = 'range'
p1, r1, s1 = dl('full.exe')
ck('完整下载成功且 MD5 正确', r1['ok'] and r1['md5'] == DIGEST, r1.get('reason', ''))
ck('完成后 .part 已原子替换', not os.path.exists(p1 + '.part') and os.path.getsize(p1) == len(DATA))

# 3.2 中断保留进度
p2, r2, s2 = dl('resume.exe', cancel_at=300000)
ck('取消后返回 resumable=True 且带已下字节',
   (not r2['ok']) and r2.get('resumable') and r2['size'] > 0, str(r2.get('size')))
ck('中断后 .part 被保留', os.path.isfile(p2 + '.part'))
ck('resume_size() 与返回一致', updater.resume_size(p2) == r2['size'])

# 3.3 从断点继续（206）
p2b, r3, s3 = dl('resume.exe')
ck('续传成功且最终 MD5 与全文件一致', r3['ok'] and r3['md5'] == DIGEST, r3.get('reason', ''))
ck('本次确实走了断点', r3.get('resumed') == r2['size'] and any(x.get('resumed') for x in s3))
ck('续传后 .part 清理', not os.path.exists(p2b + '.part'))
# 验证只补了剩余字节（服务端日志口径：续传请求带 Range）
ck('进度从断点字节数起算', s3[0].get('got') == r2['size'])

# 3.4 服务器忽略 Range（200）→ 从头下，仍校验通过
p4 = os.path.join(TMP, 'ignore.exe')
with open(p4 + '.part', 'wb') as f:
    f.write(DATA[:400000])
MODE['v'] = 'ignore'
r4 = updater.download(URL, p4, expected_size=len(DATA), expected_md5=DIGEST,
                      timeout=10, chunk=CH)
ck('服务器忽略 Range 时从头重下且 MD5 正确',
   r4['ok'] and r4['md5'] == DIGEST and r4.get('resumed') == 0, r4.get('reason', ''))

# 3.5 错位 Content-Range → 从头下
p5 = os.path.join(TMP, 'wrong.exe')
with open(p5 + '.part', 'wb') as f:
    f.write(DATA[:400000])
MODE['v'] = 'wrong'
r5 = updater.download(URL, p5, expected_size=len(DATA), expected_md5=DIGEST,
                      timeout=10, chunk=CH)
ck('区间错位时丢弃进度重下且 MD5 正确',
   r5['ok'] and r5['md5'] == DIGEST and r5.get('resumed') == 0, r5.get('reason', ''))

# 3.6 416 → 从头下
p6 = os.path.join(TMP, 's416.exe')
with open(p6 + '.part', 'wb') as f:
    f.write(DATA[:400000])
MODE['v'] = '416'
r6 = updater.download(URL, p6, expected_size=len(DATA), expected_md5=DIGEST,
                      timeout=10, chunk=CH)
ck('416 时丢弃进度重下且 MD5 正确',
   r6['ok'] and r6['md5'] == DIGEST and r6.get('resumed') == 0, r6.get('reason', ''))

# 3.7 MD5 不符 → 删 .part，不允许反复续错包
MODE['v'] = 'range'
p7 = os.path.join(TMP, 'badmd5.exe')
r7 = updater.download(URL, p7, expected_size=len(DATA),
                      expected_md5='0' * 32, timeout=10, chunk=CH)
ck('MD5 不符时删 .part 且 resumable=False',
   (not r7['ok']) and not r7.get('resumable') and not os.path.exists(p7 + '.part'))

# 3.8 URL 合法性把关不受影响
ck('download_target 仍拒绝非 https',
   updater.download_target({'download': 'http://x/a.exe', 'file': 'a.exe',
                            'size': 10, 'md5': '0' * 32})['ok'] is False)
t = updater.download_target({'download': 'https://agent.eake.cn/a.exe',
                             'file': 'a.exe', 'size': 10, 'md5': '0' * 32})
ck('download_target 正常任务放行', t['ok'] is True)

srv.shutdown()
print('RESULT', 'PASS' if not fails else 'FAIL', '失败项', fails)
sys.exit(0 if not fails else 1)
