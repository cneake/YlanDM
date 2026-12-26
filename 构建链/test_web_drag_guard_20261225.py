# -*- coding: utf-8 -*-
"""2026-12-25 音乐窗拖歌曲排序时窗口不跟着走：静态接线 + 行为验收。"""
import ast
import importlib.util
import os
import time
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(ROOT, '源码补丁', 'anywhere_drag.py')
HTML = os.path.join(ROOT, 'YlanDM', '_internal', 'music.html')

py_src = open(PY, encoding='utf-8').read()
html_src = open(HTML, encoding='utf-8').read()
ast.parse(py_src)

# 1. 静态接线
assert 'WEB_DRAG_SENTINEL' in py_src and '__YLAND_DRAG__' in py_src
assert 'def _web_dragging' in py_src
tree = ast.parse(py_src)
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'AnywhereDrag')
tick = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'tick')
assert 'self._web_dragging()' in ast.unparse(tick), 'TICK_NOT_GUARDED'
assert '__YLAND_DRAG__' in html_src and '_YLAND_DRAG_TITLE' in html_src
assert "addEventListener('dragstart'" in html_src
assert "addEventListener('dragend'" in html_src
assert "addEventListener('drop'" in html_src
print('STATIC_WIRING PASS')

# 2. 行为测试
spec = importlib.util.spec_from_file_location('anywhere_drag_guard', PY)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class FakePage:
    def __init__(self, title):
        self._title = title

    def title(self):
        return self._title


class FakeView:
    def __init__(self, title):
        self._page = FakePage(title)

    def page(self):
        return self._page


class FakeWindow:
    def __init__(self, view):
        self._view = view
        self._pos = (100, 100)
        self._visible = True

    def isVisible(self):
        return self._visible

    def isActiveWindow(self):
        return True

    def geometry(self):
        return type('G', (), dict(left=lambda s: 100, right=lambda s: 1068,
                                  top=lambda s: 100, bottom=lambda s: 898))()

    def pos(self):
        return _Point(self._pos[0], self._pos[1])

    def move(self, x, y):
        self._pos = (x, y)

    def findChildren(self, cls):
        return [self._view]


class _Point:
    def __init__(self, x, y=300):
        self._x, self._y = x, y

    def x(self):
        return self._x

    def y(self):
        return self._y


def pt(x, y=300):
    return _Point(x, y)


# 替身 WebEngineView 类，绕开本机 3.13 无 QtWebEngineWidgets 的限制
mod._WEB_VIEW_CLS = FakeView

view = FakeView('亚蓝云音乐')
win = FakeWindow(view)
drag = mod.AnywhereDrag(win, hold_ms=100)
drag._timer.stop()

pos = [pt(300)]
with mock.patch.object(mod, '_left_down', lambda: True), \
     mock.patch.object(mod, '_cursor_pos', lambda: pos[0]):
    # 普通长按拖动：窗口应跟随（不误伤原有功能）
    for i in range(10):
        pos[0] = pt(300 + 15 * i)
        drag.tick()
        time.sleep(0.02)
    assert drag._state == 'dragging', 'NORMAL_DRAG_NOT_STARTED'
    assert win._pos[0] > 100, 'NORMAL_DRAG_NOT_MOVED: %s' % (win._pos,)
    moved_x = win._pos[0]
    print('NORMAL_DRAG PASS', win._pos)

    # 网页 dragstart 到达：即使已在拖窗，也必须立刻停住
    view._page._title = '亚蓝云音乐::__YLAND_DRAG__'
    for dx in (460, 500, 540):
        pos[0] = pt(dx)
        drag.tick()
    assert win._pos[0] == moved_x, 'WINDOW_FOLLOWED_WEB_DRAG: %s' % (win._pos,)
    assert drag._state == 'idle', 'DRAG_STATE_NOT_RESET'
    print('WEB_DRAG_STOP PASS', win._pos)

    # dragend 恢复标题 + 冷却期后，长按拖窗照常可用
    view._page._title = '亚蓝云音乐'
    drag._drag_blocked_until = 0.0
    for i in range(10):
        pos[0] = pt(600 + 15 * i)
        drag.tick()
        time.sleep(0.02)
    assert win._pos[0] > moved_x, 'DRAG_NOT_RESUMED: %s' % (win._pos,)
    print('RESUME_DRAG PASS', win._pos)

print('ALL PASS')
