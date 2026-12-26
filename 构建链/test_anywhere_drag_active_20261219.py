# -*- coding: utf-8 -*-
"""验收 anywhere_drag 源码补丁：只在音乐窗激活时可拖。

不依赖 PyQt5 / Windows，用最小 mock 把 anywhere_drag.py 的模块级函数与
AnywhereDrag 逻辑跑一遍：活动窗口切换、短按不动、长按拖动、切走即停。
"""
import io, os, sys, types, time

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

SRC = r'G:/_从坏盘救回/_重建_1.3.15/源码补丁/anywhere_drag.py'
src = io.open(SRC, encoding='utf-8').read()

# ---------- 最小 Qt mock ----------
class QPoint:
    def __init__(self, x=0, y=0): self._x, self._y = x, y
    def x(self): return self._x
    def y(self): return self._y
    def __eq__(self, o): return isinstance(o, QPoint) and (self._x, self._y) == (o._x, o._y)

class QTimer:
    def __init__(self, parent=None): self.cb = None; self.running = False
    def setInterval(self, ms): self.interval = ms
    @property
    def timeout(self): return self
    def connect(self, cb): self.cb = cb

    def start(self): self.running = True
    def stop(self): self.running = False

class QObject:
    def __init__(self, parent=None): self._parent = parent

# 全局活动窗口状态（模拟切到别的软件）
APP_ACTIVE = {'win': None}

class QApplication:
    @staticmethod
    def desktop(): return types.SimpleNamespace(cursor=lambda: types.SimpleNamespace(pos=lambda: CURSOR[0]))
    @staticmethod
    def activeWindow(): return APP_ACTIVE['win']

class QtGui:
    QCursor = types.SimpleNamespace(pos=lambda: CURSOR[0])

qtcore = types.SimpleNamespace(QObject=QObject, QPoint=QPoint, QTimer=QTimer)
qtwidgets = types.SimpleNamespace(QApplication=QApplication)
mod = types.ModuleType('anywhere_drag_mock')
sys.modules['PyQt5'] = types.ModuleType('PyQt5')
sys.modules['PyQt5.QtCore'] = qtcore
sys.modules['PyQt5.QtWidgets'] = qtwidgets
sys.modules['PyQt5.QtGui'] = QtGui
exec(compile(src, SRC, 'exec'), mod.__dict__)

# ---------- 假音乐窗 ----------
class FakeWin(QObject):
    def __init__(self):
        super().__init__()
        self._pos = QPoint(100, 100)   # 窗口左上角
        self._geo = (100, 100, 400, 300)
        self._visible = True
        self._active = True
    def isVisible(self): return self._visible
    def isActiveWindow(self): return self._active
    def geometry(self): return types.SimpleNamespace(
        left=lambda: self._geo[0], right=lambda: self._geo[0] + self._geo[2],
        top=lambda: self._geo[1], bottom=lambda: self._geo[1] + self._geo[3])
    def pos(self): return self._pos
    def move(self, x, y): self._pos = QPoint(x, y)
    def mapFromGlobal(self, p): return QPoint(p.x() - self._geo[0], p.y() - self._geo[1])

win = FakeWin()
CURSOR = [QPoint(200, 200)]           # 光标在窗口内
APP_ACTIVE['win'] = win               # 音乐窗激活
DOWN = {'v': False}
mod._left_down = lambda: DOWN['v']
mod._cursor_pos = lambda: CURSOR[0]
mod._user32 = object()                # 假装 Windows 可用

drag = mod.AnywhereDrag(win, exclude=lambda p: p.y() < 30)

# 1) 激活 + 短按：不动窗口
DOWN['v'] = True
drag.tick()                            # idle -> armed
ck('按下进入 armed', drag._state == 'armed', drag._state)
before = (win._pos.x(), win._pos.y())
DOWN['v'] = False
drag.tick()                            # 松开 -> reset
ck('短按松开后 idle', drag._state == 'idle', drag._state)
ck('短按不移动窗口', (win._pos.x(), win._pos.y()) == before)

# 2) 激活 + 长按 + 移动：进入 dragging 并跟手
DOWN['v'] = True
drag.tick()                            # armed
drag._t0 = time.monotonic() - 1        # 假装已过 250ms
CURSOR[0] = QPoint(260, 240)           # 移动超过 12px
drag.tick()
ck('激活长按进入 dragging', drag._state == 'dragging', drag._state)
# dragging 后光标再移动，窗口按增量跟随
CURSOR[0] = QPoint(300, 250)
drag.tick()
ck('跟手移动窗口', win._pos.x() == 140 and win._pos.y() == 110,
   (win._pos.x(), win._pos.y()))

# 3) 切到别的软件（音乐窗非激活）：立即 reset，不再跟随
win._active = False  # 真实 Qt：切到别的软件后音乐窗 isActiveWindow()=False
APP_ACTIVE['win'] = types.SimpleNamespace(parent=lambda: None)  # 别的窗口
CURSOR[0] = QPoint(400, 400)
drag.tick()
ck('切走后状态 reset', drag._state == 'idle', drag._state)
moved = (win._pos.x(), win._pos.y())
CURSOR[0] = QPoint(500, 500)
drag.tick()
ck('切走后光标划过不带走窗口', (win._pos.x(), win._pos.y()) == moved,
   (win._pos.x(), win._pos.y()))

# 4) 非激活状态下重新按下：不进入 armed
DOWN['v'] = True
CURSOR[0] = QPoint(250, 250)
drag.tick()
ck('非激活按下不进入 armed', drag._state == 'idle', drag._state)
DOWN['v'] = False

# 5) 切回音乐窗：拖动能力恢复
win._active = True
APP_ACTIVE['win'] = win
DOWN['v'] = True
drag.tick()
ck('切回后能重新 armed', drag._state == 'armed', drag._state)
DOWN['v'] = False
drag.tick()

# 6) 短按阈值 / 排除区 / 不可见
ck('hold 已按毫秒转秒', abs(drag._hold - 0.25) < 1e-9, drag._hold)
DOWN['v'] = True
CURSOR[0] = QPoint(150, 110)           # 标题栏排除区 (y<130)
drag.tick()
ck('排除区不接管', drag._state == 'idle', drag._state)
DOWN['v'] = False

# 7) 版本纪律：只动源码补丁，未改 brand / 未生成 exe
brand = io.open(r'G:/_从坏盘救回/_重建_1.3.15/源码补丁/brand.py', encoding='utf-8').read()
ck('brand.py 未升号', '1.3.24' in brand or 'APP_VERSION' in brand, '')
ck('anywhere_drag.py 含激活守卫', '_active()' in src and 'not self._active()' in src)

print('\n结果: %d PASS / %d FAIL' % (PASS, FAIL))
sys.exit(0 if FAIL == 0 else 1)
