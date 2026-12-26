# -*- coding: utf-8 -*-
"""2026-12-25 两项小调整验收：
1) 点击运行软件的提示字号 8pt，短句一行、长句最多两行（超出省略号）；
2) 音乐窗高度对齐主窗默认高度 H，宽度保留、顶边齐平。
"""
import ast
import os
import sys

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, '源码补丁', 'app.py')
code = open(SRC, encoding='utf-8').read()
tree = ast.parse(code)

# 1. 静态接线
assert 'font:8pt "Microsoft YaHei"' in code, 'TOAST_FONT_NOT_8PT'
main_cls = next(n for n in tree.body
                if isinstance(n, ast.ClassDef) and n.name == 'MainWindow')
methods = {n.name: n for n in main_cls.body if isinstance(n, ast.FunctionDef)}
assert 'H' in ast.unparse(methods['_align_music_height']), 'NO_H_IN_ALIGN'
for caller in ('_preload_music', '_open_music'):
    assert '_align_music_height' in ast.unparse(methods[caller]), 'NOT_CALLED_' + caller
print('STATIC_WIRING PASS')

# 提取方法源码并 exec 到测试替身
def method_src(name):
    return ast.get_source_segment(code, methods[name])

from PyQt5.QtCore import QTimer
from PyQt5.QtGui import QFontMetrics
from PyQt5.QtWidgets import QApplication, QLabel, QWidget

app = QApplication([])


class Dummy:
    def __init__(self, w=255, h=798):
        self._w, self._h = w, h
        self._toast = QLabel('', None)
        self._toast.setStyleSheet(
            'QLabel{background:rgba(40,95,125,0.92);color:#eef6f8;'
            'padding:3px 8px;border-radius:4px;font:8pt "Microsoft YaHei";}')
        self._toast_timer = QTimer()

    def width(self):
        return self._w

    def height(self):
        return self._h


for name in ('_toast_msg', '_align_music_height'):
    setattr(Dummy, name, eval('lambda self, *a, **k: None'))
src = method_src('_toast_msg')
ns = {'QFontMetrics': QFontMetrics}
exec('def _toast_msg(self, text):\n' +
     '\n'.join('    ' + l for l in src.splitlines()[1:]), ns)
Dummy._toast_msg = ns['_toast_msg']
src = method_src('_align_music_height')
ns2 = {}
exec('def _align_music_height(self, mw):\n' +
     '\n'.join('    ' + l for l in src.splitlines()[1:]), ns2)
ns2['H'] = 798
Dummy._align_music_height = ns2['_align_music_height']

# 2. 提示：短句一行、长句两行、超长截断不超宽
d = Dummy()
cases = [
    ('已打开：微信', 1),
    ('已启动：亚蓝桌面管家', 1),
    ('已打开：Google Chrome 浏览器', 2),
    ('无法打开：C:\\Program Files\\SomeVeryLongApp\\app.exe（原文件已不在收纳目录；可删除这条记录）', 2),
]
for text, want in cases:
    d._toast_msg(text)
    shown = d._toast.text()
    lines = shown.split('\n')
    assert 1 <= len(lines) <= 2, 'LINE_COUNT %d: %s' % (len(lines), shown)
    assert len(lines) <= want, 'TOO_MANY_LINES %s' % shown
    assert d._toast.width() <= d.width() - 12, 'TOAST_OVERFLOW'
    fm = QFontMetrics(d._toast.font())
    inner = d.width() - 12 - 18
    assert all(fm.horizontalAdvance(l) <= inner for l in lines), 'TEXT_OVERFLOW ' + shown
    print('TOAST', len(lines), 'line(s)', repr(shown))

# 3. 音乐窗高度对齐
mw = QWidget(None)
mw.resize(968, 552)
d._align_music_height(mw)
assert mw.height() == 798, 'MUSIC_HEIGHT %d' % mw.height()
assert mw.minimumHeight() == 798 and mw.maximumHeight() == 798, 'MUSIC_HEIGHT_NOT_LOCKED'
assert mw.width() == 968, 'MUSIC_WIDTH_CHANGED'
print('MUSIC_ALIGN PASS 968x798')
print('ALL PASS')
