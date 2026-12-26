# -*- coding: utf-8 -*-
"""build275：弹窗「界面任意位置长按左键拖动」。

为什么不用普通 mousePressEvent：音乐窗主体是 QWebEngineView，它把鼠标事件
全吞了（原程序证据：MusicWindow.mouseMoveEvent 一次都收不到）。所以这里走
Windows 全局按键轮询：GetAsyncKeyState(VK_LBUTTON) + QCursor.pos()，
不依赖 Qt 事件传递，对自绘窗 / WebEngine 窗一视同仁。

行为：
  · 在窗口内按下左键 → 记下时刻
  · 持续按住 >= HOLD_MS（默认 250ms）→ 进入拖动，窗口跟随光标
  · 松开 → 立即结束；短按（<250ms）不动窗口，按钮点击照常
  · 标题栏等排除区（由 exclude 回调判定）不接管，沿用原有即时拖动

2026-12-19 改动（用户要求）：只有音乐窗是当前活动窗口时才允许拖动。
  · 在其它软件里按住左键、光标划过音乐窗时，音乐窗不是活动窗口，
    tick 直接 reset，不再被误带着走。
  · 音乐窗自己激活时，任意位置长按拖动照常，行为不变。

退出期安全：QTimer 挂在窗口上，随窗口销毁；不持主窗强引用；非 Windows
平台 / 无 user32 时整体退化成 no-op，不报错。
"""
import time

from PyQt5.QtCore import QObject, QPoint, QTimer
from PyQt5.QtWidgets import QApplication

try:
    import ctypes
    _user32 = ctypes.windll.user32
except Exception:
    _user32 = None

VK_LBUTTON = 0x01
HOLD_MS = 250
WEB_DRAG_SENTINEL = '__YLAND_DRAG__'   # 与 music.html 的 title 哨兵一致
_WEB_VIEW_CLS = None


def _left_down():
    """左键是否处于按下态（全局，含其它窗口）。"""
    try:
        return bool(_user32.GetAsyncKeyState(VK_LBUTTON) & 0x8000)
    except Exception:
        return False


def _cursor_pos():
    try:
        return QApplication.desktop().cursor().pos()
    except Exception:
        try:
            from PyQt5.QtGui import QCursor
            return QCursor.pos()
        except Exception:
            return QPoint()


def _in_rect(pt, rect):
    """窗口坐标点是否落在 (x,y,w,h) 矩形内；按钮排除区用。"""
    x, y, w, h = rect
    try:
        return x <= pt.x() <= x + w and y <= pt.y() <= y + h
    except Exception:
        return False


class AnywhereDrag(QObject):
    """给一个无边框窗挂上任意位置长按拖动。window 必须是 QWidget。"""

    def __init__(self, window, exclude=None, hold_ms=HOLD_MS, parent=None):
        super().__init__(parent)
        self._win = window
        self._exclude = exclude
        self._hold = min(max(60, int(hold_ms or HOLD_MS)), 1000.0) / 1000.0
        self._state = 'idle'
        self._t0 = 0.0
        self._p0 = QPoint()
        self._w0 = QPoint()
        self._enabled = True
        self._timer = QTimer(self)
        self._timer.setInterval(20)
        self._timer.timeout.connect(self.tick)
        self._timer.start()

    def set_enabled(self, on):
        self._enabled = bool(on)
        if not self._enabled:
            self.reset()

    def reset(self):
        self._state = 'idle'
        self._t0 = 0.0

    def _in_window(self, pos):
        try:
            g = self._win.geometry()
            return g.left() <= pos.x() <= g.right() and g.top() <= pos.y() <= g.bottom()
        except Exception:
            return False

    def _excluded(self, pos):
        try:
            return bool(self._exclude) and bool(self._exclude(self._win.mapFromGlobal(pos)))
        except Exception:
            return False

    def _active(self):
        """音乐窗（或其子窗）是否为当前活动窗口。"""
        try:
            if self._win.isActiveWindow():
                return True
            aw = QApplication.activeWindow()
            if aw is None:
                return False
            w = aw
            while w is not None:
                if w is self._win:
                    return True
                w = w.parent()
            return False
        except Exception:
            # 判断失败时退回旧行为，避免误伤拖动
            return True

    def _web_dragging(self):
        """网页内部是否正在 HTML5 拖拽排序（music.html 用 title 哨兵通知）。

        音乐窗主体是 QWebEngineView，网页拖歌曲/歌单排序时左键按住并移动，
        与全局轮询的「任意位置长按拖窗」条件完全重合；这里让网页拖拽期间
        暂停拖窗，松开后照常可长按拖动窗口。
        """
        global _WEB_VIEW_CLS
        if _WEB_VIEW_CLS is None:
            try:
                from PyQt5.QtWebEngineWidgets import QWebEngineView
                _WEB_VIEW_CLS = QWebEngineView
            except Exception:
                return False
        try:
            views = self._win.findChildren(_WEB_VIEW_CLS)
        except RuntimeError:
            return False
        for v in views:
            try:
                page = v.page()
                title = page.title() if page is not None else ''
            except RuntimeError:
                return False
            except Exception:
                continue
            if WEB_DRAG_SENTINEL in (title or ''):
                return True
        return False

    def tick(self):
        try:
            if not self._enabled or not _user32 or not self._win.isVisible():
                self.reset()
                return
            # 2026-12-19：音乐窗不是活动窗口时（用户在其它软件操作），
            # 立即清空拖动状态，绝不让光标划过把它带跑。
            if not self._active():
                self.reset()
                return
            # 2026-12-25：网页内拖歌曲/歌单排序时禁用长按拖窗，避免窗口跟着走。
            if self._web_dragging():
                self.reset()
                self._drag_blocked_until = time.monotonic() + 0.15
                return
            if time.monotonic() < getattr(self, '_drag_blocked_until', 0.0):
                self.reset()
                return
            if not _left_down():
                self.reset()
                return
            pos = _cursor_pos()
            if self._state == 'dragging':
                if self._web_dragging():
                    self.reset()
                    return
                if pos.x() != self._p0.x() or pos.y() != self._p0.y():
                    self._win.move(self._w0.x() + (pos.x() - self._p0.x()),
                                   self._w0.y() + (pos.y() - self._p0.y()))
                return
            if not self._in_window(pos) or self._excluded(pos):
                self.reset()
                return
            if self._state == 'idle':
                self._state = 'armed'
                self._t0 = time.monotonic()
                self._p0 = pos
                self._w0 = self._win.pos()
            if (time.monotonic() - self._t0) >= self._hold:
                if abs(pos.x() - self._p0.x()) >= 12 or abs(pos.y() - self._p0.y()) >= 12:
                    self._state = 'dragging'
                    self._p0 = pos
                    self._w0 = self._win.pos()
        except RuntimeError:
            try:
                self._timer.stop()
            except RuntimeError:
                pass

    def force_drag(self, global_pos):
        self._state = 'dragging'
        self._p0 = QPoint(global_pos)
        self._w0 = self._win.pos()

    def drag_by(self, dx, dy):
        if self._state == 'dragging':
            self._win.move(self._w0.x() + dx, self._w0.y() + dy)
        return self._win.pos()
