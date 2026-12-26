# -*- coding: utf-8 -*-
"""验收：云端有比本机更新的版本时，消息中心要显示那一版的更新日志。

纯逻辑、无头、不联网、不写真机数据：
  · 模拟本机 1.3.24 客户端（brand.APP_VERSION=1.3.24，HISTORY 裁到 1.3.24）
  · 用真实的 YlanDM_update_1.3.25.json 当云端清单塞进 maintenance 缓存
  · 走 message_window._history_messages() / messages() 真实代码路径断言
"""
import json
import os
import shutil
import sys
import tempfile
import time
import types

SRC = r'G:/_从坏盘救回/_重建_1.3.15\源码补丁'
MANIFEST = r'G:/_从坏盘救回/_重建_1.3.15\构建链\YlanDM_update_1.3.25.json'
sys.path.insert(0, SRC)


def stub(name, **attrs):
    m = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(m, k, v)
    sys.modules[name] = m
    return m


# 只在 PYZ 内的 UI/团队服务依赖：stub 掉，让 message_window 纯函数可导入
stub('skinui', SkinnedWindow=object, LIST_CSS='', TEXT_CSS='')
stub('team_client', connected=lambda: False)
stub('message_source', FREE='free', TEAM='team', mode=lambda: 'free',
     load=lambda: ('free', [], ''), mark_read=lambda mid=None: True)

import brand                 # noqa: E402
import changelog             # noqa: E402
import maintenance           # noqa: E402
import message_window as mw  # noqa: E402

# ---- 模拟 1.3.24 客户端：本机版本与随包 HISTORY 都停在 1.3.24 ----
LOCAL = '1.3.24'
brand.APP_VERSION = LOCAL
changelog.HISTORY = [x for x in changelog.HISTORY
                     if maintenance.version_tuple(x.get('version'))
                     <= maintenance.version_tuple(LOCAL)]
assert changelog.HISTORY[0]['version'] == LOCAL, '模拟客户端 HISTORY 应为 1.3.24'

# ---- 消息状态文件改到临时目录，绝不写真机 messages.json ----
TMP = tempfile.mkdtemp(prefix='ylan_msgtest_')
mw.MSG_FILE = os.path.join(TMP, '_settings', 'messages.json')

MAN = json.load(open(MANIFEST, encoding='utf-8'))

PASS = [0]
FAIL = [0]


def check(name, cond, extra=''):
    if cond:
        PASS[0] += 1
        print('  PASS  ' + name)
    else:
        FAIL[0] += 1
        print('  FAIL  ' + name + ('  ' + str(extra) if extra else ''))


def set_man(man):
    maintenance._ONLINE.update(man=man, ts=time.time(), err='')


def first(msgs):
    return msgs[0] if msgs else {}


print('=== 1. 云端清单 1.3.25，本机 1.3.24（真机场景回放）===')
set_man(MAN)
res = maintenance.check_update()
check('云端清单通过校验', res['verified'] is True, res['reason'])
check('has_new 为真', res['has_new'] is True, res['latest'])
msgs = mw._history_messages()
check('日志共 35 条（云端全量）', len(msgs) == 35, len(msgs))
check('首条是 1.3.25', first(msgs).get('id') == 'log-1.3.25', first(msgs).get('id'))
t0 = first(msgs).get('title', '')
b0 = first(msgs).get('body', '')
check('标题标出「有新版本」', '有新版本' in t0 and '1.3.25' in t0, t0)
check('正文说明云端新版本与当前版本',
      '云端已发布新版本 1.3.25' in b0 and '你当前是 1.3.24' in b0)
check('正文给出更新入口', '检查更新' in b0 and '下载更新' in b0)
check('正文含这一版摘要', '自动归类' in b0)
for kw in ('自动归类', '音源失效', '自由拖动', '亚蓝信息'):
    check('正文含 1.3.25 更新项：%s' % kw, kw in b0)
check('正文含 7 条更新项', b0.count('<li>') >= 7, b0.count('<li>'))
ids = [m['id'] for m in msgs]
check('历史版本仍在（1.3.24 / 1.3.23）',
      'log-1.3.24' in ids and 'log-1.3.23' in ids)
check('无重复 id', len(ids) == len(set(ids)))
hist_titles = {m['id']: m['title'] for m in msgs}
check('历史版本不误标「有新版本」', '有新版本' not in hist_titles.get('log-1.3.24', ''))
vers = [maintenance.version_tuple(m['id'][4:]) for m in msgs]
check('最新在前（版本号降序）', vers == sorted(vers, reverse=True), vers[:4])

print('=== 2. 未读 / 红点角标 / 已读持久化（临时文件）===')
allm = mw.messages()
new = next((m for m in allm if m['id'] == 'log-1.3.25'), None)
check('新版本日志是未读消息', bool(new) and new['read'] is False)
pending = sum(1 for m in allm
              if not m.get('read') and str(m.get('id', '')).startswith('log-'))
check('消息红点统计到新版本日志', pending == 35, pending)
check('未读计数 > 0', mw.unread_count() > 0)
ok = mw.mark_read('log-1.3.25')
check('标记已读写盘成功', ok is True)
check('状态文件只写在临时目录', os.path.isfile(mw.MSG_FILE) and mw.MSG_FILE.startswith(TMP))
allm2 = mw.messages()
new2 = next((m for m in allm2 if m['id'] == 'log-1.3.25'), None)
check('新版本日志已变已读', bool(new2) and new2['read'] is True)
pending2 = sum(1 for m in allm2
               if not m.get('read') and str(m.get('id', '')).startswith('log-'))
check('红点计数减 1', pending2 == 34, pending2)

print('=== 3. 云端文案 HTML 转义（防注入）===')
evil = json.loads(json.dumps(MAN, ensure_ascii=False))
evil['changelog'][0]['items'] = ['<script>alert(1)</script> & 正常内容']
set_man(evil)
b = first(mw._history_messages()).get('body', '')
check('裸 script 标签被转义', '<script>' not in b and '&lt;script&gt;' in b)
check('& 被转义', '&amp;' in b)

print('=== 4. 不联网 / 不弹窗 ===')
calls = []
_orig = maintenance.fetch_update_manifest


def _no_net(*a, **kw):
    calls.append(1)
    raise AssertionError('消息中心不得发起联网请求')


maintenance.fetch_update_manifest = _no_net
try:
    set_man(MAN)
    got = mw._history_messages()
    check('生成日志未触发联网', not calls and got)
finally:
    maintenance.fetch_update_manifest = _orig

print('=== 5. 云端清单未通过校验 → 回退本地 HISTORY ===')
bad = json.loads(json.dumps(MAN, ensure_ascii=False))
bad.pop('download', None)
set_man(bad)
r = maintenance.check_update()
check('不合法清单未通过校验', r['verified'] is False)
ms = mw._history_messages()
check('回退后 34 条（本地 HISTORY 全量）', len(ms) == 34, len(ms))
check('回退后首条是 1.3.24', first(ms).get('id') == 'log-1.3.24', first(ms).get('id'))
check('回退后不误标「有新版本」', '有新版本' not in first(ms).get('title', ''))
check('回退后正文无云端引导语', '云端已发布新版本' not in first(ms).get('body', ''))

print('=== 6. 云端版本不比本机新 → 不显示新版本标记 ===')
same = json.loads(json.dumps(MAN, ensure_ascii=False))
same['version'] = '1.3.24'
same['changelog'] = [x for x in same['changelog'] if x.get('version') != '1.3.25']
set_man(same)
r2 = maintenance.check_update()
check('has_new 为假', r2['has_new'] is False)
ms2 = mw._history_messages()
check('无「有新版本」标题', not any('有新版本' in m['title'] for m in ms2))
check('无云端引导语', not any('云端已发布新版本' in m['body'] for m in ms2))
check('日志仍是全量（云端 34 + 本地补齐）', len([m for m in ms2 if m['id'].startswith('log-')]) >= 34)

print('=== 7. 布局 / 按钮零改动（静态核对）===')
src = open(os.path.join(SRC, 'message_window.py'), encoding='utf-8').read()
check('窗口尺寸不变', 'W, H = 500, 360' in src)
for btn in ('全部已读', '检查更新', '意见反馈', '关闭'):
    check('按钮仍在：%s' % btn, "add_button(self, '%s'" % btn in src)
check('企业档分支未动', 'message_source.load()' in src)

shutil.rmtree(TMP, ignore_errors=True)
print('\nRESULT %d PASS / %d FAIL' % (PASS[0], FAIL[0]))
sys.exit(0 if FAIL[0] == 0 else 1)
