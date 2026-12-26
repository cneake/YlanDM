# -*- coding: utf-8 -*-
"""本地验收（2026-12-18，小功能叠加，不升版本）：
亚蓝信息页 = 用途说明 + 隐藏路径 + 「复制路径 / 打开目录」四按钮。
测真实源码：绘制文本、按钮几何、四个点击分支。
"""
import io
import os
import sys
import types

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, '源码补丁')
sys.path.insert(0, SRC)

ok = fail = 0


def ck(name, cond):
    global ok, fail
    if cond:
        ok += 1
        print('  OK  ', name)
    else:
        fail += 1
        print('  FAIL', name)


# ---------- stub 依赖 ----------
brand = types.ModuleType('brand')
brand.APP_ROOT = r'C:\SENTINEL_APP\YlanDM_app'
brand.DATA_DIR = brand.APP_ROOT + r'\_yal'
brand.NAME = '亚蓝桌面管家'
brand.NAME_SETTINGS = '亚蓝设置'
brand.user_path = lambda *p: os.path.join(brand.DATA_DIR, *p)
sys.modules['brand'] = brand
nn_data = types.ModuleType('nn_data')
nn_data.CATS = []
sys.modules['nn_data'] = nn_data
prefs = types.ModuleType('prefs')
prefs.put = lambda *a, **kw: None
sys.modules['prefs'] = prefs

paint = types.ModuleType('paint')
paint.__dict__['__file__'] = os.path.join(SRC, 'paint.py')
exec(compile(io.open(os.path.join(SRC, 'paint.py'), encoding='utf-8').read(),
             'paint.py', 'exec'), paint.__dict__)
sys.modules['paint'] = paint

print('=== ① 绘制：隐藏路径 + 用途说明 + 四按钮 ===')
from PIL import ImageDraw
orig_draw = ImageDraw.Draw
texts = []


class RecDraw:
    def __init__(self, *a, **kw):
        self._d = orig_draw(*a, **kw)

    def __getattr__(self, n):
        return getattr(self._d, n)

    def text(self, xy, text, *a, **kw):
        texts.append(str(text))
        return self._d.text(xy, text, *a, **kw)


paint.ImageDraw.Draw = lambda *a, **kw: RecDraw(*a, **kw)
img = paint.draw_settings_window(page='about')
paint.ImageDraw.Draw = orig_draw
img.save(os.path.join(os.path.dirname(__file__), 'about_page_20261218.png'))
print('  saved about_page_20261218.png', img.size)

ck('no_path_leaked', not any('SENTINEL' in t or ':\\' in t for t in texts))
ck('has_purpose_text', '本页用于查看程序安装位置与用户数据位置。' in texts)
ck('has_upgrade_note', any('升级不会覆盖' in t for t in texts))
ck('has_dir_labels', '安装目录：' in texts and '数据目录：' in texts)
ck('copy_btn_x2', texts.count('复制路径') == 2)
ck('open_btn_x2', texts.count('打开目录') == 2)

btns = paint.SET_ABOUT_BTNS
ck('four_buttons', set(btns) == {'copy_app', 'open_app', 'copy_data', 'open_data'})
rects = list(btns.values())
for i in range(len(rects)):
    x, y, w, h = rects[i]
    ck('in_bounds_%d' % i, x > 130 and x + w < paint.SET_W - 10
       and y > 30 and y + h < 332)
    for j in range(i + 1, len(rects)):
        a, b = rects[i], rects[j]
        overlap = not (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0]
                       or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])
        ck('no_overlap_%d_%d' % (i, j), not overlap)

print('=== ② 交互：复制路径 / 打开目录 ===')
sw = types.ModuleType('settings_window')
sw.__dict__['__file__'] = os.path.join(SRC, 'settings_window.py')
exec(compile(io.open(os.path.join(SRC, 'settings_window.py'), encoding='utf-8').read(),
             'settings_window.py', 'exec'), sw.__dict__)

from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])

msgs = []
opened = []
sw._open_dir = lambda p: (opened.append(p), True)[1]


class Ev:
    def __init__(self, x, y):
        self._x, self._y = x, y

    def x(self):
        return self._x

    def y(self):
        return self._y


fake = types.SimpleNamespace(
    st={'page': 'about'},
    _in=sw.SettingsWindow._in,
    _say=lambda m: msgs.append(m),
    _drag=False,
    _slider_drag=False,
)


def click(key):
    x, y, w, h = sw.ABOUT_BTNS[key]
    sw.SettingsWindow.mouseReleaseEvent(fake, Ev(x + w // 2, y + h // 2))


click('copy_app')
ck('copy_app_clipboard', QApplication.clipboard().text() == brand.APP_ROOT)
ck('copy_app_toast', '安装路径已复制' in msgs)
click('copy_data')
ck('copy_data_clipboard', QApplication.clipboard().text() == brand.DATA_DIR)
ck('copy_data_toast', '数据路径已复制' in msgs)
click('open_app')
click('open_data')
ck('opened_dirs', opened == [brand.APP_ROOT, brand.DATA_DIR])
ck('open_toasts', '已打开安装目录' in msgs and '已打开数据目录' in msgs)
n = len(msgs)
sw.SettingsWindow.mouseReleaseEvent(fake, Ev(200, 300))
ck('blank_click_noop', len(msgs) == n)

print('RESULT %d PASS %d FAIL' % (ok, fail))
sys.exit(0 if fail == 0 else 1)
