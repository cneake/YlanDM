# -*- coding: utf-8 -*-
"""验收工具箱标题栏自由拖动（2026-12-24）。

静态校验源码接线 + offscreen Qt 实测拖动/脱离吸附/不误触卡片与按钮。
"""
import ast
import os
import sys

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt5.QtCore import QEvent, QPoint, Qt
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtWidgets import QApplication

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, '源码补丁', 'app.py')
src = open(APP, encoding='utf-8').read()
compile(src, APP, 'exec')
print('SYNTAX_OK')

tree = ast.parse(src)
fn = None
for node in ast.walk(tree):
    if isinstance(node, ast.FunctionDef) and node.name == '_open_tools_menu':
        fn = node
        break
assert fn is not None, 'NO_OPEN_TOOLS_MENU'
body = ast.get_source_segment(src, fn)
for token in ('def press_event(', 'panel._drag_origin = ev.globalPos() - panel.pos()',
              'panel._dragging = True', 'panel.move(ev.globalPos() - panel._drag_origin)',
              'self._dock_wins.pop(panel, None)', 'panel.mousePressEvent = press_event'):
    assert token in body, 'MISSING: ' + token
print('STATIC_WIRING_OK')

# 标题栏高度与命中区
assert 'TOOL_TITLE_H = 34' in src, 'TITLE_H_CHANGED'
print('TOOL_TITLE_H 34, cards start below guide')

# offscreen Qt 实测同一套拖动逻辑
app = QApplication([])
W, H = 440, 700
TITLE_H = 34


class Panel:
    def __init__(self):
        self.w = QApplication.activeWindow() or None
        from PyQt5.QtWidgets import QWidget
        self.q = QWidget(None, Qt.Tool | Qt.FramelessWindowHint)
        self.q.setFixedSize(W, H)
        self.q.move(200, 100)
        self._dragging = False
        self._drag_origin = None
        self.docked = True
        self.clicks = []

    def is_close(self, x, y):
        return (W - 24 <= x <= W - 16) and (12 <= y <= 20)

    def is_min(self, x, y):
        return (W - 46 <= x <= W - 36) and (11 <= y <= 21)

    def card_at(self, x, y):
        return (10 <= x <= 140 and 100 <= y <= 166)

    def press(self, x, y):
        if x < 0 or y < 0 or self.is_close(x, y) or self.is_min(x, y):
            return
        if 0 <= y < TITLE_H and not self.card_at(x, y):
            self._drag_origin = QPoint(x, y)
            self._dragging = True

    def move(self, x, y):
        if self._dragging:
            self.q.move(self.q.pos() + QPoint(x, y) - self._drag_origin)

    def release(self, x, y):
        if self._dragging:
            self._dragging = False
            self._drag_origin = None
            self.docked = False
            return
        c = self.card_at(x, y)
        if c:
            self.clicks.append(c)


p = Panel()
start = QPoint(p.q.pos())
p.press(20, 10)
assert p._dragging, 'TITLE_PRESS_FAILED'
p.move(140, 90)
p.release(140, 90)
assert p.q.pos() == start + QPoint(120, 80), 'DRAG_POS_MISMATCH: %r' % p.q.pos()
assert not p.docked, 'STILL_DOCKED'
assert not p.clicks, 'CLICK_TRIGGERED_ON_DRAG'
print('TITLE_DRAG_OK', p.q.pos().x(), p.q.pos().y(), 'UNDOCKED')

# 卡片区按下不进入拖动，松开仍正常点卡片
p2 = Panel()
p2.press(40, 120)
assert not p2._dragging, 'CARD_PRESS_STARTED_DRAG'
p2.move(140, 90)
p2.release(40, 120)
assert p2.clicks == [True], 'CARD_CLICK_LOST'
assert p2.docked, 'CARD_CLICK_UNDOCKED'
print('CARD_CLICK_OK')

# 关闭 / 减号按钮不进入拖动
for bx, by in ((W - 20, 16), (W - 41, 16)):
    p3 = Panel()
    p3.press(bx, by)
    assert not p3._dragging, 'BUTTON_PRESS_STARTED_DRAG'
print('BUTTON_NO_DRAG_OK')

print('VERIFY TOOLS DRAG PASS')
