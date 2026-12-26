# -*- coding: utf-8 -*-
"""验证 menu.place_popup 的边界翻转（注入假 PyQt5/PIL，加载真实 menu.py）。
无 QApplication → place_popup 走 1920x1080 兜底工作区。
"""
import sys
import types


class QPoint:
    def __init__(self, x, y):
        self._x, self._y = x, y

    def x(self):
        return self._x

    def y(self):
        return self._y


class QRect:
    def __init__(self, x, y, w, h):
        self._x, self._y, self._w, self._h = x, y, w, h

    def left(self):
        return self._x

    def top(self):
        return self._y

    def right(self):
        return self._x + self._w

    def bottom(self):
        return self._y + self._h

    def isEmpty(self):
        return self._w <= 0 or self._h <= 0


class _Qt:
    Popup = 1
    FramelessWindowHint = 2
    NoDropShadowWindowHint = 4
    WA_TranslucentBackground = 5
    WA_TransparentForMouseEvents = 6
    Key_Escape = 7


class _Widget:
    def __init__(self, *a, **k):
        pass


def _signal(*a, **k):
    return lambda *x, **y: None


qtcore = types.ModuleType('PyQt5.QtCore')
qtcore.Qt = _Qt
qtcore.pyqtSignal = _signal
qtcore.QPoint = QPoint
qtcore.QRect = QRect
qtgui = types.ModuleType('PyQt5.QtGui')
qtgui.QImage = object
qtgui.QPixmap = object
qtwidgets = types.ModuleType('PyQt5.QtWidgets')
qtwidgets.QWidget = _Widget
qtwidgets.QLabel = _Widget
qtwidgets.QApplication = type('QApplication', (), {'instance': staticmethod(lambda: None)})
pyqt5 = types.ModuleType('PyQt5')
pyqt5.QtCore = qtcore
pyqt5.QtGui = qtgui
pyqt5.QtWidgets = qtwidgets
sys.modules.update({
    'PyQt5': pyqt5, 'PyQt5.QtCore': qtcore,
    'PyQt5.QtGui': qtgui, 'PyQt5.QtWidgets': qtwidgets,
})

# PIL 也只需 import 层面存在（place_popup 不触碰图像函数）
for mname, attrs in (('PIL', []), ('PIL.Image', []), ('PIL.ImageDraw', []),
                     ('PIL.ImageFont', [])):
    sys.modules[mname] = types.ModuleType(mname)
sys.modules['PIL'].Image = sys.modules['PIL.Image']
sys.modules['PIL.Image'].Image = object
sys.modules['PIL.Image'].LANCZOS = 1
sys.modules['PIL.ImageDraw'].Draw = object
sys.modules['PIL.ImageFont'].truetype = lambda *a, **k: None
sys.modules['PIL.ImageFont'].load_default = lambda *a, **k: None

sys.path.insert(0, r'G:\_从坏盘救回\_重建_1.3.15\源码补丁')
import menu


class _Size:
    def __init__(self, w, h):
        self._w, self._h = w, h

    def width(self):
        return self._w

    def height(self):
        return self._h


class FakeWidget:
    """复刻真实 PopupMenu：self.width 是整数属性，遮蔽 QWidget.width()。"""
    def __init__(self, w, h):
        self.width = w            # 与 PopupMenu.__init__ 一致，故意遮蔽方法
        self._w, self._h = w, h

    def size(self):
        return _Size(self._w, self._h)

    def move(self, p):
        self.pos = p


def check(name, ax, ay, w, h, exp_x, exp_y):
    wd = FakeWidget(w, h)
    got = menu.place_popup(wd, QPoint(ax, ay))
    ok = (got.x(), got.y()) == (exp_x, exp_y)
    print('%-26s %s  got=(%d,%d) exp=(%d,%d)' %
          (name, 'OK' if ok else 'FAIL', got.x(), got.y(), exp_x, exp_y))
    return ok


ok = True
W, H = 158, 300                      # 内容区图标菜单宽 + 约13项高
ok &= check('normal below-right', 500, 500, W, H, 500, 504)
ok &= check('bottom -> flip above', 500, 1000, W, H, 500, 696)
ok &= check('right edge -> flip left', 1900, 500, W, H, 1742, 504)
ok &= check('bottom+right -> both', 1900, 1000, W, H, 1742, 696)
ok &= check('near top -> stays below', 100, 5, W, H, 100, 9)
print('POPUP TEST', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
