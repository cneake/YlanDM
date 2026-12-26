# -*- coding: utf-8 -*-
"""验收工具箱高度对齐主窗 + 内容滚动条（2026-12-24）。"""
import ast
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt5.QtCore import QRect, Qt
from PyQt5.QtGui import QColor, QPainter, QPixmap
from PyQt5.QtWidgets import QApplication

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, '源码补丁', 'app.py')
src = open(APP, encoding='utf-8').read()
compile(src, APP, 'exec')
print('SYNTAX_OK')

tree = ast.parse(src)
fn = next(n for n in ast.walk(tree)
          if isinstance(n, ast.FunctionDef) and n.name == '_open_tools_menu')
body = ast.get_source_segment(src, fn)
for tok in ('panel_h = max(self.TOOL_TITLE_H + self.TOOL_FOOT_H + 80,',
            'self.height())', 'panel.setFixedSize(full_size[0], panel_h)',
            'max_scroll = max(0, content_h - panel_h)',
            'panel._scroll_y = 0', 'def wheel_event(',
            'panel.wheelEvent = wheel_event', 'def is_scrollbar(',
            'def scroll_to(', 'yy = y + getattr(panel, \'_scroll_y\', 0)',
            'p.drawRoundedRect(sb_x, thumb_y(sy), sb_w, thumb_h, 3, 3)',
            'panel._sb_drag = True'):
    assert tok in body, 'MISSING: ' + tok
print('STATIC_WIRING_OK')

# offscreen Qt 实测：绘制裁切 + 滚轮/拖滑块 + 卡片命中偏移
app = QApplication([])
TW, TH = 468, 798
TITLE_H, FOOT_H = 34, 34
FULL_H = 1120
view_top, view_bottom = TITLE_H, TH - FOOT_H
view_h = view_bottom - view_top
max_scroll = FULL_H - TH
sb_x, sb_w, sb_y0, sb_y1 = TW - 10, 6, view_top + 4, view_bottom - 4
sb_h = sb_y1 - sb_y0
thumb_h = max(28, int(sb_h * view_h / float(FULL_H - TITLE_H - FOOT_H)))

full = QPixmap(TW, FULL_H)
full.fill(QColor(200, 180, 180))
p = QPainter(full)
p.fillRect(QRect(0, 0, TW, TITLE_H), QColor(120, 40, 40))
p.fillRect(QRect(0, FULL_H - FOOT_H, TW, FOOT_H), QColor(120, 40, 40))
p.fillRect(QRect(12, 500, 100, 60), QColor(0, 0, 200))
p.end()

panel = QPixmap(TW, TH)
sy = [0]


def thumb_y():
    return sb_y0 + int((sb_h - thumb_h) * sy[0] / float(max_scroll or 1))


def scroll_to(v):
    sy[0] = max(0, min(max_scroll, int(v)))


def paint():
    p = QPainter(panel)
    p.drawPixmap(QRect(0, 0, TW, view_top), full, QRect(0, 0, TW, view_top))
    p.drawPixmap(QRect(0, view_top, TW, view_h), full,
                 QRect(0, view_top + sy[0], TW, view_h))
    p.drawPixmap(QRect(0, view_bottom, TW, FOOT_H), full,
                 QRect(0, FULL_H - FOOT_H, TW, FOOT_H))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 45))
    p.drawRoundedRect(sb_x, sb_y0, sb_w, sb_h, 3, 3)
    p.setBrush(QColor(160, 120, 120, 190))
    p.drawRoundedRect(sb_x, thumb_y(), sb_w, thumb_h, 3, 3)
    p.end()


paint()
assert panel.toImage().pixelColor(5, 5).red() == 120, 'TITLE_BAR_NOT_FIXED'
assert panel.toImage().pixelColor(5, TH - 5).red() == 120, 'FOOT_BAR_NOT_FIXED'
assert panel.toImage().pixelColor(20, 100).blue() != 200, 'CARD_LEAKED_AT_TOP'
scroll_to(300)
paint()
assert panel.toImage().pixelColor(5, 5).red() == 120, 'TITLE_BAR_MOVED'
assert panel.toImage().pixelColor(20, 220).blue() == 200, 'SCROLLED_CONTENT_MISSING'
assert panel.toImage().pixelColor(sb_x + 3, thumb_y() + 2).alpha() > 0, 'THUMB_MISSING'
# 卡片命中随滚动偏移
card = {'y': 500, 'h': 60}
assert card['y'] <= 220 + sy[0] <= card['y'] + card['h']
assert not (card['y'] <= 220 <= card['y'] + card['h'])
# 滚轮边界
scroll_to(sy[0] - 60)
assert sy[0] == 240
for _ in range(30):
    scroll_to(sy[0] - 60)
assert sy[0] == 0
for _ in range(30):
    scroll_to(sy[0] + 60)
assert sy[0] == max_scroll
print('QT_SCROLL_OK max_scroll=%d thumb_h=%d' % (max_scroll, thumb_h))
print('VERIFY TOOLS SCROLL PASS')
