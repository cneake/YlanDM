# -*- coding: utf-8 -*-
"""本地验收：云音乐「音源失效→填个音源就能用」极简方案。

只跑纯逻辑 + 源码静态检查，不编译、不打包、不升版本、不上线。
用法：python test_music_source_20261218.py
"""
import os
import sys
import types
import io

ROOT = r'G:/_从坏盘救回/_重建_1.3.15'
SRC = os.path.join(ROOT, '源码补丁')
PASS = [0]
FAIL = [0]


def ck(name, cond, extra=''):
    if cond:
        PASS[0] += 1
        print('PASS', name)
    else:
        FAIL[0] += 1
        print('FAIL', name, extra)


def read(name):
    return io.open(os.path.join(SRC, name), encoding='utf-8').read()


# ---------- 1. 纯逻辑：用假 brand/prefs 隔离真实环境 ----------
class FakePrefs(dict):
    def get(self, k, d=None):
        return dict.get(self, k, d)

    def put(self, k, v):
        self[k] = v


fake_prefs = FakePrefs()
fake_brand = types.SimpleNamespace(SITE_MUSIC='https://will-be-overwritten.invalid/')
sys.modules['prefs'] = fake_prefs
sys.modules['brand'] = fake_brand
sys.path.insert(0, SRC)
import music_source as ms

ck('未填音源时用默认', ms.current() == ms.DEFAULT, ms.current())
ck('默认音源是 freesound 官方站', 'freesound.cn' in ms.DEFAULT)
ck('网址校验 https 通过', ms.is_valid('https://music.example.com/'))
ck('网址校验 http 通过', ms.is_valid('http://music.example.com'))
ck('网址校验 随便一段字 不通过', not ms.is_valid('随便搜的站'))
ck('网址校验 空 不通过', not ms.is_valid(''))

ok, msg = ms.set_source('随便搜的站')
ck('无效网址被拒绝', not ok and 'http' in msg, msg)
ck('无效网址不写配置', 'music_source' not in fake_prefs)

ok, msg = ms.set_source('  https://music.example.com/  ')
ck('有效网址接受', ok and '换好' in msg, msg)
ck('写入用户音源并去空格', fake_prefs.get('music_source') == 'https://music.example.com/')
ck('brand.SITE_MUSIC 同步为用户音源', fake_brand.SITE_MUSIC == 'https://music.example.com/')

fake_brand.SITE_MUSIC = 'https://wrong.invalid/'
ms.apply()
ck('启动时 apply() 能把音源同步回来', fake_brand.SITE_MUSIC == 'https://music.example.com/')

ok, msg = ms.set_source('   ')
ck('留空恢复默认', ok and '默认' in msg, msg)
ck('恢复默认后配置为空', fake_prefs.get('music_source') == '')
ck('恢复默认后 brand 回到默认', fake_brand.SITE_MUSIC == ms.DEFAULT)

# ---------- 2. 静态检查：复杂自愈已撤干净 ----------
app = read('app.py')
ck('app.py 不再引用 music_health', 'music_health' not in app)
ck('app.py 不再有渲染进程/连续采样自愈',
   'renderProcessTerminated' not in app and '连续 3 次' not in app)
ck('app.py 启动时应用音源', 'music_source.apply()' in app)
ck('app.py 打开云音乐没有附加检测', app.count('_open_music') >= 1 and 'attach(' not in app)

# ---------- 2b. 白板上的音源失效提示 ----------
hint_start = app.find('def _ensure_music_source_hint')
ask_start = app.find('def _ask_music_source')
ck('白板提示方法存在', hint_start > 0 and ask_start > hint_start)
hint_body = app[hint_start:ask_start]
ask_body = app[ask_start:app.find('def _open_feedback')]
ck('白板上直接写「音源失效」', '音源失效？点这里换个网址' in hint_body)
ck('提示是窗口上的常驻可点文字', 'QPushButton' in hint_body and 'mw' in hint_body)
ck('提示不含任何检测/轮询/日志', all(k not in hint_body for k in
    ('QTimer', 'diagnostics', 'renderProcessTerminated', '纯色', 'grab', 'reload')))
ck('点提示只做一件事：填音源', 'music_source.set_source' in ask_body and 'QInputDialog.getText' in ask_body)
ck('打开云音乐时挂上白板提示', '_ensure_music_source_hint(mw)' in app[app.find('def _open_music'):hint_start])

ms_src = read('music_source.py')
ck('音源模块无定时器/日志/自愈', all(k not in ms_src for k in
    ('QTimer', 'diagnostics', 'renderProcessTerminated', '纯色', 'reload')))
ck('音源模块不新增任何检测动作', 'def current' in ms_src and 'def set_source' in ms_src and 'def apply' in ms_src)

sw = read('settings_window.py')
ck('设置中心有音源输入框', 'SOURCE_INPUT' in sw and '_src_edit' in sw)
ck('设置中心写明「音源失效」提示', '音源失效' in sw)
ck('保存时调用音源设置并校验', 'music_source.set_source' in sw and 'raise ValueError(msg)' in sw)
ck('只在真换了音源才提示', "old != self._src_edit.text().strip()" in sw)

# ---------- 3. 版本纪律：不升号、不写 HISTORY、不动产物 ----------
brand_src = read('brand.py')
ck('APP_VERSION 仍是 1.3.24', "APP_VERSION = '1.3.24'" in brand_src)
ck('brand.py 与备份字节一致（未改动）', brand_src == read('brand.py.bak_before_music_source_20261218'))
cl = read('changelog.py')
ck('HISTORY 首条仍是 1.3.24', "'version': '1.3.24'" in cl[:2000] or '"version": "1.3.24"' in cl[:2000])
chain = os.path.join(ROOT, '构建链')
ck('未生成新安装包', not any(f.startswith('YlanDM_Setup_1.3.25') for f in os.listdir(chain)))
ck('自愈模块已封存', os.path.isfile(os.path.join(SRC, 'music_health.py.bak_discarded_20261218')))

print('\n结果: %d PASS / %d FAIL' % (PASS[0], FAIL[0]))
print('下次发版提醒：pyz_patch.py patch 的模块清单要显式加 music_source=源码补丁/music_source.py')
sys.exit(1 if FAIL[0] else 0)
