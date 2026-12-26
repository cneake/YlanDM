# -*- coding: utf-8 -*-
"""验收：skip_version 接入设置中心（2026-12-23）

纯逻辑 + 结构验收：不启动真机 UI、不联网、不覆盖用户数据。
运行：python 构建链/test_skip_version_ui_20261223.py
"""
import os
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATCH = os.path.join(ROOT, '源码补丁')
sys.path.insert(0, PATCH)

# nn_data / prefs 只存在于基线 PYZ 中，纯逻辑验收里用空壳顶替（顶层不依赖其成员）
sys.modules.setdefault('nn_data', types.ModuleType('nn_data'))
sys.modules.setdefault('prefs', types.ModuleType('prefs'))

import brand
import update_badge

_TMP = tempfile.mkdtemp(prefix='ylan_skip_ui_')
_OLD_DATA = brand.DATA_DIR
brand.DATA_DIR = _TMP        # 导入期 SET_FILE 也不碰真实用户目录
import settings_window as SW

results = []


def check(name, cond, detail=''):
    results.append((name, bool(cond), detail))
    print('%-42s %s%s' % (name, 'PASS' if cond else 'FAIL',
                          ('  ' + detail) if detail else ''))


# 1. 结构：常量与文案都在设置中心源码里
src = open(os.path.join(PATCH, 'settings_window.py'), encoding='utf-8').read()
check('常量与按钮接线存在',
      all(k in src for k in ('UPDATE_CHECK_BTN', 'UPDATE_SKIP_BTN',
                             'update_badge.skip_version', '_on_skip_version',
                             '_on_manual_check_update', '跳过此版本', '检查更新')))
check('按钮位于常规页右侧空白区',
      SW.UPDATE_CHECK_BTN[0] == 336 and SW.UPDATE_SKIP_BTN[0] == 336
      and SW.UPDATE_SKIP_BTN[1] > SW.UPDATE_CHECK_BTN[1]
      and SW.UPDATE_SKIP_BTN[1] + SW.UPDATE_SKIP_BTN[3] < 332)
check('clicked 槽不误收 bool 参数', 'lambda _checked=False' in src)
check('未改 paint.py 底图常量',
      open(os.path.join(PATCH, 'paint.py'), encoding='utf-8').read().count('SET_ABOUT_BTNS') >= 1)

# 2. 纯逻辑：用临时目录隔离用户数据
tmp = _TMP
try:
    # 借 SettingsWindow 的两个方法，不构造 QWidget（无头安全）
    sw = SW.SettingsWindow.__new__(SW.SettingsWindow)
    said = []
    sw._say = lambda msg: said.append(msg)
    sw._render = lambda: None
    sw._main = None

    check('无待升级版本时无跳过目标', sw._pending_skip_version(tmp) == '')

    update_badge.save_state(tmp, '1.3.99', '2026-12-23', brand.APP_VERSION)
    check('发现新版本时给出跳过目标', sw._pending_skip_version(tmp) == '1.3.99')

    # 冷却期：仍允许跳过（用户主动不想升，不该被冷却拦住）
    pol = update_badge.record_failure({}, '1.3.99', 5)
    update_badge.save_policy(tmp, pol)
    check('冷却期仍可跳过', sw._pending_skip_version(tmp) == '1.3.99')

    # 3 次失败静默期：仍允许跳过
    pol = update_badge.record_failure(pol, '1.3.99', 5)
    pol = update_badge.record_failure(pol, '1.3.99', 5)
    update_badge.save_policy(tmp, pol)
    check('多次失败静默期仍可跳过', sw._pending_skip_version(tmp) == '1.3.99')

    # 主程序忘记升级状态 + 策略写入
    class FakeMain:
        def __init__(self):
            self.forgot = 0
        def _forget_update(self):
            self.forgot += 1
    sw._main = FakeMain()
    sw._on_skip_version(tmp)
    saved = update_badge.load_policy(tmp)
    check('跳过写入策略', saved.get('skip_version') == '1.3.99')
    check('跳过熄灭徽标状态', sw._main.forgot == 1)
    check('跳过给出明确提示', any('已跳过版本 1.3.99' in s for s in said))
    check('跳过后按钮不再可用', sw._pending_skip_version(tmp) == '')

    # 新版发布：跳过自动失效，重新给机会
    update_badge.save_state(tmp, '1.4.0', '2026-12-24', brand.APP_VERSION)
    check('新版发布后跳过失效', sw._pending_skip_version(tmp) == '1.4.0')

    # 已跳过版本不该亮灯
    pol = update_badge.skip_version({}, '1.4.0')
    ok, why = update_badge.should_offer_upgrade(pol, '1.4.0', brand.APP_VERSION)
    check('策略判定 skipped', (not ok) and why == 'skipped')
finally:
    brand.DATA_DIR = _OLD_DATA

passed = sum(1 for _n, ok, _d in results if ok)
print('RESULT %s (%d/%d)' % ('PASS' if passed == len(results) else 'FAIL',
                            passed, len(results)))
sys.exit(0 if passed == len(results) else 1)
