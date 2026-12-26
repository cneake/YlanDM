# -*- coding: utf-8 -*-
"""离屏验证：Qt 窗口透明链路上，黑底 fillRect 会不会盖掉背景透明。"""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QImage, QPixmap, QPainter, QColor
from PyQt5.QtCore import Qt

app = QApplication.instance() or QApplication([])

W, H = 60, 40
# 一张半透明图：左半 alpha=128，右半 alpha=255（模拟背景/前景）
img = QImage(W, H, QImage.Format_RGBA8888)
img.fill(0)
for y in range(H):
    for x in range(W):
        a = 128 if x < W // 2 else 255
        img.setPixelColor(x, y, QColor(200, 220, 240, a))
pix = QPixmap.fromImage(img)


def render(fill_black):
    """模拟 paintEvent：可选先铺黑底，再贴半透明 pixmap，读回结果中心像素。"""
    surface = QImage(W, H, QImage.Format_RGBA8888)
    surface.fill(Qt.transparent)
    p = QPainter(surface)
    if fill_black:
        p.fillRect(surface.rect(), QColor(0, 0, 0, 255))
    p.drawPixmap(0, 0, pix)
    p.end()
    return surface.pixelColor(10, 20), surface.pixelColor(50, 20)


c_bg_black, c_fg_black = render(True)
c_bg_clean, c_fg_clean = render(False)

print('with black fill : bg(alpha=%d) fg(alpha=%d)' %
      (c_bg_black.alpha(), c_fg_black.alpha()))
print('without black   : bg(alpha=%d) fg(alpha=%d)' %
      (c_bg_clean.alpha(), c_fg_clean.alpha()))

checks = [
    ('black_fill_kills_bg_transparency', c_bg_black.alpha() == 255),
    ('clean_keeps_bg_transparent', c_bg_clean.alpha() in (127, 128)),
    ('fg_always_opaque_black', c_fg_black.alpha() == 255),
    ('fg_always_opaque_clean', c_fg_clean.alpha() == 255),
]
ok = True
for n, r in checks:
    print('%-32s %s' % (n, 'PASS' if r else 'FAIL'))
    ok = ok and r
print('TEST', 'PASS' if ok else 'FAIL')
raise SystemExit(0 if ok else 1)
