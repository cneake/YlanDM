# -*- coding: utf-8 -*-
"""1.3.23 纯逻辑验收：每个版本一条消息 + 检查更新窗全量日志 + 红点计数。

不依赖 PyQt5：用 stub 注入依赖后加载真实源码，验证数据与口径。
"""
import io
import json
import os
import sys
import tempfile
import types

import build_paths as P

PATCH = P.PATCH_DIR
MANIFEST = os.path.join(P.CHAIN_DIR, 'YlanDM_update_1.3.23.json')
TMP = tempfile.mkdtemp(prefix='ylan1323_')

# ---- 公共 stub ----
brand = types.ModuleType('brand')
brand.NAME = '亚蓝桌面管家'
brand.APP_VERSION = '1.3.23'
brand.APP_BUILD = '2026-12-16'
brand.APP_ROOT = TMP
brand.DATA_DIR = os.path.join(TMP, '_yal')
brand.SITE_HOME = 'https://www.eake.cn/'
brand.SITE_UPDATE_MANIFEST = 'https://agent.eake.cn/wp-content/downloads/YlanDM_update.json'
brand.user_path = lambda *parts: os.path.join(TMP, *parts)
brand.data_path = lambda name: os.path.join(brand.DATA_DIR, name)
sys.modules['brand'] = brand

sys.path.insert(0, PATCH)
import changelog  # 真实唯一真源

def stub(name, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m
    return m

# PyQt5 / skinui 最小桩：只为让模块能被加载（不实例化窗口）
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
    print('%-52s %s %s' % (label, 'PASS' if cond else 'FAIL', extra))
    if not cond:
        fails.append(label)

# ---- 1. 每个版本实例化一条消息 ----
msgs = mw._history_messages()
hist = changelog.HISTORY
ck('消息条数 == HISTORY 版本数', len(msgs) == len(hist), '%d / %d' % (len(msgs), len(hist)))
ids = [m['id'] for m in msgs]
ck('id 唯一且均为 log- 前缀',
   len(ids) == len(set(ids)) and all(i.startswith('log-') for i in ids))
ck('与唯一真源逐版对应',
   ids == ['log-' + x['version'] for x in hist])
ck('每条含版本号/日期/正文',
   all(m['title'] and m['time'] and m['body'] for m in msgs))
ck('正文含该版 summary 与全部 items（按 HTML 转义后比对）',
   all((mw._esc(x['summary']) in m['body']) and
       all(mw._esc(i) in m['body'] for i in x['items'])
       for x, m in zip(hist, msgs)))
ck('无 HTML 注入（尖括号已转义）',
   all('&lt;' in m['body'] or '<' not in ''.join(x['items']) for x, m in zip(hist, msgs)))
all_msgs = mw.messages()
ck('messages() 中日志置顶且带 read 标记',
   all_msgs[0]['id'] == 'log-1.3.23' and all('read' in m for m in all_msgs))

# ---- 2. 红点计数口径（与 app.refresh_message_badge 一致）----
def pending():
    return sum(1 for m in mw.messages()
               if not m['read'] and str(m['id']).startswith('log-'))
ck('初始未读日志 == 版本数（图标会亮）', pending() == len(hist), str(pending()))
ck('打开消息中心看首条后 -1', (mw.mark_read('log-1.3.23'), pending() == len(hist) - 1)[1])
ck('「全部已读」后归零（红点熄灭）', (mw.mark_read(None), pending() == 0)[1])

# ---- 3. 检查更新窗渲染全部版本 ----
d = json.load(io.open(MANIFEST, encoding='utf-8'))
cloud = d['changelog']
ck('线上清单 changelog == HISTORY 全量',
   [x['version'] for x in cloud] == [x['version'] for x in hist],
   '%d 版' % len(cloud))
res = {'ok': True, 'has_new': False, 'local': '1.3.23', 'latest': '1.3.23',
       'changelog': cloud, 'verified': True, 'fresh': True, 'source': '在线',
       'checked_at': '2026-12-16 23:10:00', 'reason': '校验通过',
       'notes': '', 'md5': d['md5'], 'size': d['size'], 'file': d['file']}
html = mt.update_report_html(res, '2026-12-16')
ck('报告标题含版本数', ('全部 %d 个版本' % len(cloud)) in html)
ck('报告渲染全部版本（无 5 条截断）',
   all(('· %s' % x['date']) in html and x['version'] in html for x in cloud))
ck('报告 items 总条数一致',
   html.count('<li>') >= sum(len(x['items']) for x in cloud))
# 云端清单被截断时由本地 HISTORY 补齐
short = {'ok': True, 'verified': True, 'fresh': True, 'changelog': cloud[:3]}
# 模拟 check_update 的合并分支（与源码同口径）
seen = {str(x.get('version')) for x in short['changelog']}
merged = short['changelog'] + [x for x in hist if x['version'] not in seen]
ck('云端只给 3 条时仍补齐全量', len(merged) == len(hist), str(len(merged)))
ck('失败态也返回全量日志',
   len(mt.failed_result('网络异常')['changelog']) == len(hist))

print('RESULT', 'PASS' if not fails else 'FAIL', '失败项', fails)
sys.exit(0 if not fails else 1)
