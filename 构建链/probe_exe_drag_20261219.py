# -*- coding: utf-8 -*-
"""从测试 exe 里加载 anywhere_drag 的真实字节码执行，mock 模拟切窗+拖动。

与 test_anywhere_drag_active_20261219.py 的区别：那份 exec 的是源码文本，
这份 exec 的是从 exe 的 PYZ 里 marshal.loads 出来的 code object —— 也就是
用户实际运行的那份代码。在嵌入 Python 3.12 下跑（run_patch.py py），字节码
版本匹配。
"""
import io, marshal, sys, types, time, zlib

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

# ---------- 从测试 exe 提取真实 code object ----------
sys.path.insert(0, r'G:/_从坏盘救回/_重建_1.3.15/构建链')
from pyz_patch import _carchive, _entry_data, _pyz
EXE = r'G:/_从坏盘救回/_重建_1.3.15/构建链/YlanDM_test_anywhere_active_20261219.exe'
data = open(EXE, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e))
toc = dict(_pyz(blob)['toc'])
t, off, l = toc['anywhere_drag']
raw = blob[off:off + l]
try:
    raw = zlib.decompress(raw)
except zlib.error:
    pass
code = marshal.loads(raw)   # 这就是 exe 里 actual 的字节码

# 证明来源是 exe 而非源码：tick 必须引用 _active
def find(c, name):
    for k in c.co_consts:
        if hasattr(k, 'co_code'):
            if k.co_name == name:
                return k
            r = find(k, name)
            if r:
                return r
tick_code = find(code, 'tick')
ck('exe 字节码 tick 含 _active 守卫',
   bool(tick_code) and '_active' in tick_code.co_names)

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

APP_ACTIVE = {'win': None}
class QApplication:
    @staticmethod
    def desktop(): return types.SimpleNamespace(cursor=lambda: types.SimpleNamespace(pos=lambda: CURSOR[0]))
    @staticmethod
    def activeWindow(): return APP_ACTIVE['win']

qtcore = types.SimpleNamespace(QObject=QObject, QPoint=QPoint, QTimer=QTimer)
qtwidgets = types.SimpleNamespace(QApplication=QApplication)
sys.modules['PyQt5'] = types.ModuleType('PyQt5')
sys.modules['PyQt5.QtCore'] = qtcore
sys.modules['PyQt5.QtWidgets'] = qtwidgets
sys.modules['PyQt5.QtGui'] = types.SimpleNamespace(QCursor=types.SimpleNamespace(pos=lambda: CURSOR[0]))

mod = types.ModuleType('anywhere_drag_from_exe')
exec(code, mod.__dict__)   # 用 exe 里的真实字节码构造模块

# ---------- 假音乐窗 ----------
class FakeWin(QObject):
    def __init__(self):
        super().__init__()
        self._pos = QPoint(100, 100)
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
CURSOR = [QPoint(200, 200)]
APP_ACTIVE['win'] = win
DOWN = {'v': False}
mod._left_down = lambda: DOWN['v']
mod._cursor_pos = lambda: CURSOR[0]
mod._user32 = object()

drag = mod.AnywhereDrag(win, exclude=lambda p: p.y() < 30)

# 1) 激活 + 短按：不动
DOWN['v'] = True
drag.tick()
ck('激活按下进入 armed', drag._state == 'armed', drag._state)
before = (win._pos.x(), win._pos.y())
DOWN['v'] = False
drag.tick()
ck('短按松开回 idle', drag._state == 'idle', drag._state)
ck('短按不移动窗口', (win._pos.x(), win._pos.y()) == before)

# 2) 激活 + 长按 + 移动：dragging + 跟手
DOWN['v'] = True
drag.tick()
drag._t0 = time.monotonic() - 1
CURSOR[0] = QPoint(260, 240)
drag.tick()
ck('激活长按进入 dragging', drag._state == 'dragging', drag._state)
CURSOR[0] = QPoint(300, 250)
drag.tick()
ck('激活跟手移动窗口', win._pos.x() == 140 and win._pos.y() == 110,
   (win._pos.x(), win._pos.y()))

# 3) 切到别的软件：立即 reset，光标划过不带走
win._active = False
APP_ACTIVE['win'] = types.SimpleNamespace(parent=lambda: None)
CURSOR[0] = QPoint(400, 400)
drag.tick()
ck('切走后状态 reset', drag._state == 'idle', drag._state)
moved = (win._pos.x(), win._pos.y())
CURSOR[0] = QPoint(500, 500)
drag.tick()
ck('切走后光标划过不带走窗口', (win._pos.x(), win._pos.y()) == moved,
   (win._pos.x(), win._pos.y()))

# 4) 非激活下重新按下：不 armed
DOWN['v'] = True
CURSOR[0] = QPoint(250, 250)
drag.tick()
ck('非激活按下不进入 armed', drag._state == 'idle', drag._state)
DOWN['v'] = False

# 5) 切回音乐窗：恢复
win._active = True
APP_ACTIVE['win'] = win
DOWN['v'] = True
drag.tick()
ck('切回后能重新 armed', drag._state == 'armed', drag._state)
DOWN['v'] = False
drag.tick()

# 6) hold / 排除区
ck('hold 毫秒转秒', abs(drag._hold - 0.25) < 1e-9, drag._hold)
DOWN['v'] = True
CURSOR[0] = QPoint(150, 110)   # 标题栏排除区
drag.tick()
ck('排除区不接管', drag._state == 'idle', drag._state)
DOWN['v'] = False

print('\n结果: %d PASS / %d FAIL' % (PASS, FAIL))
sys.exit(0 if FAIL == 0 else 1)
