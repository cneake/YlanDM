# -*- coding: utf-8 -*-
"""真机验证：用真实鼠标点击切换焦点，验证 anywhere_drag 激活守卫。

SetForegroundWindow 从后台脚本调用受 Windows 前台锁定限制，无法可靠切换；
改用真实点击（等价用户手动操作）切焦点。点击是短按(<250ms)，不会触发拖动。
"""
import ctypes, sys, time, types
from PyQt5.QtWidgets import QApplication, QWidget
from PyQt5.QtCore import QPoint

u = ctypes.windll.user32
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
src = open(SRC, encoding='utf-8').read()
mod = types.ModuleType('ad_live_click')
exec(compile(src, SRC, 'exec'), mod.__dict__)

app = QApplication(sys.argv)
music = QWidget(); music.setWindowTitle('ADCLICK_music')
music.setGeometry(300, 150, 380, 280); music.show()
other = QWidget(); other.setWindowTitle('ADCLICK_other')
other.setGeometry(750, 150, 380, 280); other.show()
app.processEvents(); time.sleep(0.4); app.processEvents()

def click(x, y):
    u.SetCursorPos(x, y)
    u.mouse_event(0x0002, 0, 0, 0, 0)   # LEFTDOWN
    time.sleep(0.05)
    u.mouse_event(0x0004, 0, 0, 0, 0)   # LEFTUP
    app.processEvents(); time.sleep(0.4); app.processEvents()

CURSOR = [QPoint(0, 0)]
DOWN = {'v': False}
mod._left_down = lambda: DOWN['v']
mod._cursor_pos = lambda: CURSOR[0]
mod._user32 = object()
drag = mod.AnywhereDrag(music, exclude=lambda p: p.y() < 30)

# 1) 真实点击音乐窗标题栏 → 成为活动窗口
click(300 + 190, 150 + 12)   # music 标题栏中间
ck('点击后 music.isActiveWindow()=True', music.isActiveWindow(), music.isActiveWindow())
ck('_active() 判定活动', drag._active() is True, drag._active())

# 长按拖动（受控输入，不发真实鼠标）
DOWN['v'] = True
drag.tick()
drag._t0 = time.monotonic() - 1
CURSOR[0] = QPoint(280, 260)
drag.tick()
CURSOR[0] = QPoint(330, 280)
drag.tick()
p1 = music.pos()
ck('激活时长按真的移动窗口', (p1.x(), p1.y()) != (300, 150), (p1.x(), p1.y()))
DOWN['v'] = False; drag.tick()

# 2) 真实点击别的窗 → music 失去焦点
click(750 + 190, 150 + 12)   # other 标题栏
ck('点击别窗后 music.isActiveWindow()=False', not music.isActiveWindow(), music.isActiveWindow())
ck('点击别窗后 _active()=False（守卫触发）', drag._active() is False, drag._active())

before = music.pos()
CURSOR[0] = QPoint(before.x() + 40, before.y() + 40)
DOWN['v'] = True
drag.tick()
drag._t0 = time.monotonic() - 1
CURSOR[0] = QPoint(before.x() + 150, before.y() + 150)
drag.tick()
CURSOR[0] = QPoint(before.x() + 220, before.y() + 220)
drag.tick()
after = music.pos()
ck('切到别窗后长按划过不带走音乐窗',
   (after.x(), after.y()) == (before.x(), before.y()),
   'before=%s after=%s' % ((before.x(), before.y()), (after.x(), after.y())))
DOWN['v'] = False

# 3) 真实点击切回音乐窗 → 恢复
click(300 + 190, 150 + 12)
ck('切回后 music.isActiveWindow()=True', music.isActiveWindow(), music.isActiveWindow())
ck('切回后 _active()=True', drag._active() is True, drag._active())
DOWN['v'] = True
# 光标放内容区（相对窗口 y>30 避开标题栏排除区）
g = music.geometry()
CURSOR[0] = QPoint(g.left() + 60, g.top() + 60)
drag.tick()
ck('切回后能重新 armed', drag._state == 'armed', drag._state)
DOWN['v'] = False; drag.tick()

print('\n结果: %d PASS / %d FAIL' % (PASS, FAIL))
sys.exit(0 if FAIL == 0 else 1)
