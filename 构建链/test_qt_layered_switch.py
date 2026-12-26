"""验证 Qt 运行时切换 WA_TranslucentBackground 是否真的改变窗口的 WS_EX_LAYERED。

用户 2026-12-17 反馈「拖动无效」：怀疑 app._sync_window_alpha_attr() 在窗口
创建后 setAttribute 不生效（Qt 文档要求 translucent 在创建前设置）。
"""
import ctypes
import sys
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QWidget

app = QApplication(sys.argv)
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
u = ctypes.windll.user32


def style(w):
    return u.GetWindowLongW(int(w.winId()), GWL_EXSTYLE)


def layered(w):
    return bool(style(w) & WS_EX_LAYERED)


def settle():
    app.processEvents()


# A: 创建/show 前设置 translucent
a = QWidget()
a.setAttribute(Qt.WA_TranslucentBackground, True)
a.setAttribute(Qt.WA_OpaquePaintEvent, False)
a.show()
settle()
print('A show-before translucent   : layered=%s exstyle=0x%08X opaque=%s trans=%s' %
      (layered(a), style(a), a.testAttribute(Qt.WA_OpaquePaintEvent),
       a.testAttribute(Qt.WA_TranslucentBackground)))

# B: show 后再切换（模拟用户把滑块从 100 拖到 <100）
b = QWidget()
b.setAttribute(Qt.WA_OpaquePaintEvent, True)
b.show()
settle()
print('B shown opaque              : layered=%s exstyle=0x%08X opaque=%s trans=%s' %
      (layered(b), style(b), b.testAttribute(Qt.WA_OpaquePaintEvent),
       b.testAttribute(Qt.WA_TranslucentBackground)))
b.setAttribute(Qt.WA_OpaquePaintEvent, False)
b.setAttribute(Qt.WA_TranslucentBackground, True)
settle()
print('B after runtime switch      : layered=%s exstyle=0x%08X opaque=%s trans=%s' %
      (layered(b), style(b), b.testAttribute(Qt.WA_OpaquePaintEvent),
       b.testAttribute(Qt.WA_TranslucentBackground)))

# 对照：setWindowOpacity 会加 layered 吗
c = QWidget()
c.show()
settle()
c.setWindowOpacity(0.7)
settle()
print('C setWindowOpacity(0.7)     : layered=%s exstyle=0x%08X' % (layered(c), style(c)))

print('RESULT create_before=%s runtime_switch=%s opacity_api=%s' %
      (layered(a), layered(b), layered(c)))
