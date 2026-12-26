# -*- coding: utf-8 -*-
"""本地验收（2026-12-17，小功能叠加，不升版本）：
  ① 单选圈正圆  ② 亚蓝信息页路径=真实根目录且超宽截断  ③ 透明度滑块 20~100

纯逻辑 + 真实 PIL 绘制，不依赖 PyQt5。从真实源码抠函数执行，保证测的就是改动本身。
"""
import io
import os
import re
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, '源码补丁')
sys.path.insert(0, SRC)

ok = 0
fail = 0


def ck(name, cond):
    global ok, fail
    if cond:
        ok += 1
        print('  OK  ', name)
    else:
        fail += 1
        print('  FAIL', name)


import ast
import textwrap


def grab(src, fname):
    """用 AST 按行号精确切出一个顶层/类方法的函数源码，避免正则吞并后面的方法。"""
    tree = ast.parse(src)
    lines = src.splitlines(True)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == fname:
            start = node.lineno - 1
            end = node.end_lineno
            # 类方法带 4 空格缩进，dedent 到模块级才能直接 exec
            return textwrap.dedent(''.join(lines[start:end]))
    raise AssertionError('找不到函数 ' + fname)


# ---------- 依赖 stub：brand / prefs ----------
paint_src = io.open(os.path.join(SRC, 'paint.py'), encoding='utf-8').read()
brand = types.ModuleType('brand')
brand.APP_ROOT = r'C:\Program Files\YlanDM'
brand.DATA_DIR = r'C:\Program Files\YlanDM\_yal'
brand.NAME = '亚蓝桌面管家'
brand.NAME_SETTINGS = '亚蓝设置'
sys.modules['brand'] = brand
# paint 顶层还 import nn_data，测试不涉及它，塞空模块
nn_data = types.ModuleType('nn_data')
nn_data.CATS = []
sys.modules['nn_data'] = nn_data

paint = types.ModuleType('paint')
paint_src_ns = {'brand': brand, 'os': os}
# paint 顶层用 _LazyNumpy 惰性代理，不真引 numpy，直接 exec 全文件即可
paint.__dict__['__file__'] = os.path.join(SRC, 'paint.py')
exec(compile(paint_src, 'paint.py', 'exec'), paint.__dict__)
sys.modules['paint'] = paint

print('=== ① 单选圈正圆 ===')
# 用假 ImageDraw 捕获 ellipse 参数
calls = []


class FakeDraw(object):
    def ellipse(self, box, **kw):
        calls.append(('ellipse', tuple(box), kw))

    def text(self, *a, **kw):
        pass

    def textlength(self, t, font=None):
        return len(t) * 6

    def rounded_rectangle(self, *a, **kw):
        pass


ns = {'font': paint.font}
exec(grab(paint_src, '_set_radio'), ns)
ns['SET_RD_BD'] = paint.SET_RD_BD
ns['SET_CB_OK'] = paint.SET_CB_OK
ns['_set_radio'](FakeDraw(), 142, 219, True)
outer = [c for c in calls if 'outline' in c[2]][0][1]
inner = [c for c in calls if 'fill' in c[2]][0][1]
ow, oh = outer[2] - outer[0], outer[3] - outer[1]
iw, ih = inner[2] - inner[0], inner[3] - inner[1]
ck('外圈是正方形外接框（正圆）%dx%d' % (ow, oh), ow == oh == 12)
ck('内点是正圆 %dx%d' % (iw, ih), iw == ih == 6)
ck('内点居中于外圈', abs((inner[0] + inner[2]) / 2 - (outer[0] + outer[2]) / 2) < 0.1)

# 命中区同步 13x13
sw_src = io.open(os.path.join(SRC, 'settings_window.py'), encoding='utf-8').read()
ck('GEN_RADIO 命中区 13x13', '(142, 219, 13, 13)' in sw_src)
ck('UI_RADIO 命中区 13x13', '(144, 191, 13, 13)' in sw_src)

print('=== ② 路径=真实根目录 + 超宽截断 ===')
ns2 = {'font': paint.font, 'SET_W': paint.SET_W}
exec(grab(paint_src, '_fit_path'), ns2)
fit = ns2['_fit_path']
from PIL import Image, ImageDraw
im = Image.new('RGB', (10, 10))
d = ImageDraw.Draw(im)
fm = paint.font('courier', 11)
short = fit(brand.DATA_DIR, 326, fm, d)
ck('短路径原样返回', short == brand.DATA_DIR)
long_path = r'C:\Program Files\某超长中文目录名\更深一层\再深一层\YlanDM\_yal'
cut = fit(long_path, 120, fm, d)
ck('超宽路径被截断', cut != long_path and cut.endswith('…'))
ck('截断结果不超可用宽度', d.textlength(cut, font=fm) <= 120 + 1)

# about 页用 APP_ROOT / DATA_DIR，不再用 __file__，且无多余引号
ck('about 用 brand.APP_ROOT', 'app_root = brand.APP_ROOT' in paint_src)
ck('about 用 brand.DATA_DIR', 'data_dir = brand.DATA_DIR' in paint_src)
ck('不再用 __file__ 拼路径', "here = os.path.dirname(os.path.abspath(__file__))" not in paint_src)
ck('去掉末尾多余单引号', "chr(39)" not in paint_src)

# 画一次 about 页，确认不抛异常且路径文字落在画布内
img = paint.draw_settings_window(page='about', state={})
ck('about 页可正常绘制 479x364', img.size == (479, 364))

print('=== ③ 透明度滑块 20~100 ===')
ck('paint 定义 MIN=20', paint.SET_OPACITY_MIN == 20)
ck('paint 滑块有命中区常量', hasattr(paint, 'SET_OPACITY_TRACK'))
# 从 settings_window 抠 _opacity_from_x / _apply_opacity 逻辑
sw_ns = {'paintmod': paint}
# 用假 self
class FakeSelf(object):
    page = 'ui'
    def __init__(self):
        self.st = {'win_opacity': 100}
        self._main = None
    _opacity_from_x = None
    _apply_opacity = None

exec(grab(sw_src, '_opacity_from_x'), sw_ns)
exec(grab(sw_src, '_apply_opacity'), sw_ns)
s = FakeSelf()
FakeSelf._opacity_from_x = sw_ns['_opacity_from_x']
FakeSelf._apply_opacity = sw_ns['_apply_opacity']
tx, ty, tw, th = paint.SET_OPACITY_TRACK
ck('轨道最左=20%', s._opacity_from_x(tx) == 20)
ck('轨道最右=100%', s._opacity_from_x(tx + tw) == 100)
ck('轨道中点≈60%', abs(s._opacity_from_x(tx + tw // 2) - 60) <= 1)
v = s._apply_opacity(999)
ck('超上限钳到100', v == 100)
v = s._apply_opacity(-5)
ck('低于下限钳到20', v == 20)
v = s._apply_opacity('abc')
ck('非法值回退100', v == 100)

# app._apply_prefs 有套用透明度
app_src = io.open(os.path.join(SRC, 'app.py'), encoding='utf-8').read()
ck('app 启动/保存时 setWindowOpacity', 'self.setWindowOpacity' in app_src)
ck('app 读 prefs.win_opacity', "prefs.get('win_opacity'" in app_src)
# settings_window 存值到 prefs
ck('settings 写 prefs.win_opacity', "prefs.put('win_opacity'" in sw_src)

print('\n结果: %d PASS, %d FAIL' % (ok, fail))
sys.exit(1 if fail else 0)
