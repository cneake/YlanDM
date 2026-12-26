# -*- coding: utf-8 -*-
"""music_health 本地验收：纯逻辑 + 真实 QTimer/QPixmap/信号接线。"""
import os
import sys
import time
import types
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, r'G:/_从坏盘救回/_重建_1.3.15/源码补丁')

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtGui import QColor, QPixmap
from PyQt5.QtWidgets import QApplication, QWidget

import music_health

app = QApplication.instance() or QApplication([])


def solid(color='#cce8cf'):
    pm = QPixmap(400, 300)
    pm.fill(QColor(color))
    return pm


class MainStub:
    def __init__(self):
        self.messages = []
        self._music = None
        self.opened = 0

    def _toast_msg(self, text):
        self.messages.append(text)

    def _open_music(self):
        self.opened += 1


class PageStub(QObject):
    renderProcessTerminated = pyqtSignal(int)


class WindowStub(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self._view = QWidget(self)
        self._port = 12345
        self._page_ready = True
        self._load_retry = 0
        self._failed_shown = False
        self.reloads = 0
        self.shows = 0
        self.page_stub = PageStub(self)

    def _reload_page(self):
        self.reloads += 1
        self._page_ready = False

    def page(self):
        return self.page_stub

    def showEvent(self, ev):
        self.shows += 1
        super().showEvent(ev)


class TestMusicHealth(unittest.TestCase):
    def setUp(self):
        self.main = MainStub()
        self.mw = WindowStub(self.main)
        self.main._music = self.mw
        self.old_rebuild = music_health._rebuild_window
        self.old_reload = music_health._reload_once

    def tearDown(self):
        music_health._rebuild_window = self.old_rebuild
        music_health._reload_once = self.old_reload
        self.mw.close()

    def test_solid_pixmap_is_blank(self):
        self.assertTrue(music_health.is_blank_pixmap(solid()))

    def test_null_pixmap_not_blank(self):
        self.assertFalse(music_health.is_blank_pixmap(QPixmap()))

    def test_rich_pixmap_not_blank(self):
        pm = QPixmap(400, 300)
        pm.fill(QColor('#eef7ef'))
        from PyQt5.QtGui import QPainter
        p = QPainter(pm)
        for i in range(20):
            p.fillRect(i * 19, i * 13, 8, 8, QColor(i * 11, 255 - i * 9, i * 7))
        p.end()
        self.assertFalse(music_health.is_blank_pixmap(pm))

    def test_attach_idempotent(self):
        music_health.attach(self.mw, self.main)
        first = self.mw._music_health_state['timer']
        music_health.attach(self.mw, self.main)
        self.assertIs(first, self.mw._music_health_state['timer'])

    def test_recovery_limit(self):
        self.main._music_health_recoveries = (time.time(), 2)
        self.assertFalse(music_health._can_recover(self.main))
        self.main._music_health_recoveries = (time.time() - 301, 2)
        self.assertTrue(music_health._can_recover(self.main))

    def test_three_blanks_then_reload(self):
        rebuilt = []
        music_health._rebuild_window = lambda main, old: rebuilt.append(old) or True
        music_health.attach(self.mw, self.main)
        st = self.mw._music_health_state
        self.mw.show()
        self.mw._view.show()
        st['shown_at'] = time.time() - 10
        self.mw._view.grab = lambda: solid()
        for _ in range(3):
            st['last_reload'] = 0
            st['timer'].timeout.emit()
        self.assertEqual(self.mw.reloads, 1)
        self.assertEqual(rebuilt, [])
        self.assertEqual(len(self.main.messages), 1)

    def test_second_failure_rebuilds(self):
        rebuilt = []
        music_health._rebuild_window = lambda main, old: rebuilt.append(old) or True
        music_health.attach(self.mw, self.main)
        st = self.mw._music_health_state
        self.mw.show()
        self.mw._view.show()
        st['shown_at'] = time.time() - 10
        self.mw._view.grab = lambda: solid()
        for _ in range(3):
            st['last_reload'] = 0
            st['timer'].timeout.emit()
        for _ in range(3):
            st['last_reload'] = 0
            st['timer'].timeout.emit()
        self.mw._page_ready = True
        for _ in range(3):
            st['last_reload'] = 0
            st['timer'].timeout.emit()
        self.assertEqual(self.mw.reloads, 1)
        self.assertEqual(rebuilt, [self.mw])
        self.assertIn('云音乐已自动恢复。', self.main.messages)

    def test_renderer_signal_is_rate_limited_and_rebuilds(self):
        rebuilt = []
        music_health._rebuild_window = lambda main, old: rebuilt.append(old) or True
        self.mw._view.page = lambda: self.mw.page_stub
        music_health.attach(self.mw, self.main)
        st = self.mw._music_health_state
        self.mw.show()
        self.mw._view.show()
        st['shown_at'] = time.time() - 10
        self.mw.page_stub.renderProcessTerminated.emit(2)
        self.mw.page_stub.renderProcessTerminated.emit(2)
        self.assertEqual(rebuilt, [])
        for _ in range(3):
            st['last_reload'] = 0
            st['timer'].timeout.emit()
        self.assertEqual(rebuilt, [self.mw])
        self.assertEqual(self.mw.reloads, 0)

    def test_native_failure_hint(self):
        self.mw.show()
        music_health._show_native_failure(self.mw)
        label = getattr(self.mw, '_music_health_failure_label', None)
        self.assertIsNotNone(label)
        self.assertTrue(label.isVisible())
        self.assertIn('云音乐组件暂时无法启动', label.text())

    def test_show_event_preserved(self):
        music_health.attach(self.mw, self.main)
        self.mw.show()
        self.assertEqual(self.mw.shows, 1)
        self.assertGreater(self.mw._music_health_state['shown_at'], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
