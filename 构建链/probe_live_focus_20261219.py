# -*- coding: utf-8 -*-
"""真机 Qt 语义探针：验证「切到别的软件时 isActiveWindow() 变 False」。

mock 测试里「切走」是手动设的，这个探针用真实 QWidget + Windows 真实焦点
切换（SetForegroundWindow），验证 anywhere_drag 的 _active() 守卫在真实窗口
焦点变化下确实触发。不发送真实鼠标事件（按键/光标用受控值），避免干扰桌面。
"""
import ctypes, sys, time, types
from PyQt5.QtWidgets import QApplication, QWidget
from PyQt5.QtCore import QPoint, QTimer, QObject

PASS = 0
FAIL = 0
def ck(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print('PASS', name)
    else:
        FAIL += 1
        print('FAIL', name, '|', detail)

# 用源码补丁构造模块（真机 Qt 语义，当前解释器编译即可）
SRC = r'G:/_从坏盘救回/_重建_1.3.15/源码补丁/anywhere_drag.py'
src = open(SRC, encoding='utf-8').read()
mod = types.ModuleType('ad_live')
exec(compile(src, SRC, 'exec'), mod.__dict__)

app = QApplication(sys.argv)

# 两个真实顶层窗：模拟音乐窗 + 模拟别的软件
music = QWidget()
music.setWindowTitle('AD_PROBE_music')
music.setGeometry(120, 120, 400, 300)
music.show()
other = QWidget()
other.setWindowTitle('AD_PROBE_other')
other.setGeometry(700, 120, 400, 300)
other.show()
app.processEvents()
time.sleep(0.3)
app.processEvents()

def foreground(hwnd):
    ctypes.windll.user32.ShowWindow(hwnd, 9)   # SW_RESTORE
    ctypes.windll.user32.SetForegroundWindow(hwnd)
    app.processEvents()
    time.sleep(0.3)
    app.processEvents()

# 受控输入（不发真实鼠标事件）
CURSOR = [QPoint(220, 220)]
DOWN = {'v': False}
mod._left_down = lambda: DOWN['v']
mod._cursor_pos = lambda: CURSOR[0]
mod._user32 = object()

drag = mod.AnywhereDrag(music, exclude=lambda p: p.y() < 30)

# ---- 场景1：音乐窗是活动窗口 → 允许拖动 ----
foreground(int(music.winId()))
ck('音乐窗 SetForegroundWindow 后 isActiveWindow=True', music.isActiveWindow(),
   music.isActiveWindow())
ck('_active() 判定为活动', drag._active() is True, drag._active())

DOWN['v'] = True
drag.tick()                              # idle -> armed
drag._t0 = time.monotonic() - 1          # 假装已长按 250ms
CURSOR[0] = QPoint(280, 260)              # 移动 > 12px
drag.tick()                              # -> dragging
CURSOR[0] = QPoint(320, 270)
drag.tick()
moved_pos = music.pos()
ck('激活时长按拖动窗口真的移动', moved_pos.x() != 120 or moved_pos.y() != 120,
   (moved_pos.x(), moved_pos.y()))
DOWN['v'] = False
drag.tick()

# ---- 场景2：切到别的软件 → isActiveWindow() 应变 False → 守卫触发 ----
foreground(int(other.winId()))
ck('切到别的窗后 music.isActiveWindow()=False', not music.isActiveWindow(),
   music.isActiveWindow())
ck('切到别的窗后 other.isActiveWindow()=True', other.isActiveWindow(),
   other.isActiveWindow())
ck('_active() 判定为非活动（守卫触发）', drag._active() is False, drag._active())

# 光标划过音乐窗区域 + 长按：窗口不能被带走
before = music.pos()
CURSOR[0] = QPoint(before.x() + 30, before.y() + 30)
DOWN['v'] = True
drag.tick()
drag._t0 = time.monotonic() - 1
CURSOR[0] = QPoint(before.x() + 120, before.y() + 120)
drag.tick()
drag.tick()
CURSOR[0] = QPoint(before.x() + 200, before.y() + 200)
drag.tick()
after = music.pos()
ck('切到别的窗后长按划过，音乐窗不被带走',
   (after.x(), after.y()) == (before.x(), before.y()),
   'before=%s after=%s' % ((before.x(), before.y()), (after.x(), after.y())))
ck('切到别的窗后状态保持 idle', drag._state == 'idle', drag._state)
DOWN['v'] = False

# ---- 场景3：切回音乐窗 → 拖动恢复 ----
foreground(int(music.winId()))
ck('切回后 _active()=True', drag._active() is True, drag._active())
DOWN['v'] = True
CURSOR[0] = QPoint(music.pos().x() + 40, music.pos().y() + 40)
drag.tick()
ck('切回后能重新 armed', drag._state == 'armed', drag._state)
DOWN['v'] = False
drag.tick()

print('\n结果: %d PASS / %d FAIL' % (PASS, FAIL))
sys.exit(0 if FAIL == 0 else 1)
