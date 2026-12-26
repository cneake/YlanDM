# -*- coding: utf-8 -*-
"""轻量提示窗（替代原生 QMessageBox，保持整套皮肤一致）

原生 QMessageBox 是系统灰白外观，跟主界面的青蓝皮肤完全两套风格，
这也是「点按钮出来一个不搭调的框」的来源。这里统一成一个皮窗：
  · 标题栏 + 正文 + 若干按钮
  · 非模态（show 即返回），不阻塞主窗与渲染
"""
from PyQt5.QtWidgets import QTextBrowser, QPushButton

import skinui


class NoticeWindow(skinui.SkinnedWindow):
    def __init__(self, title, text, main=None, buttons=None, width=420,
                 height=220, on_pick=None):
        self._buttons = list(buttons or ['确定'])
        self._on_pick = on_pick
        super().__init__(title, width, height, main=main, footer=True)
        x, y, w, h = self.body_rect()
        self._text = QTextBrowser(self)
        self._text.setGeometry(x + 10, y + 8, w - 20, h - 46)
        self._text.setStyleSheet(skinui.TEXT_CSS)
        self.set_html(text)
        by = y + h - 34
        # 按钮布局：先按文字自适应取理想宽度（build113，避免长标签裁字），
        # 再按窗口 body 实际宽度收敛——四个按钮右对齐时若总宽超出 body，
        # 最左那个会被窗口左缘裁掉（表现为「取消下载」只剩半个字）。这里把
        # 总宽限制在 body 内并居中，保证每个按钮都完整可见、左右留白对称。
        from PyQt5.QtGui import QFontMetrics, QFont
        fm = QFontMetrics(QFont('宋体', 12))
        longest = max((max(fm.width(l), len(l) * 13) for l in self._buttons),
                      default=0)
        n = max(1, len(self._buttons))
        gap = 6
        bw = max(78, longest + 24)
        total = bw * n + gap * (n - 1)
        avail = max(0, w - 20)                 # 左右各留 10px
        if total > avail:                      # 窗口窄/按钮多：等比缩到放得下
            bw = max(1, (avail - gap * (n - 1)) // n)
            total = bw * n + gap * (n - 1)
        bx = x + (w - total) // 2              # 整体居中，不再右对齐溢出
        for i, label in enumerate(self._buttons):
            # live_label=True：回调拿到的是按钮「当前文字」，不是创建时的旧文字，
            # 这样「下载更新 → 取消下载」改名后点击仍能正确分发。
            self.add_button(self, label, bx + i * (bw + gap), by, bw, 22,
                            self._pick, live_label=True)

    # ---------- 供「检查结果刷新同一张窗」复用 ----------
    def set_html(self, text):
        self._text.setHtml('<body style="font-family:宋体;font-size:12px">'
                           + text + '</body>')

    def button(self, label):
        """按当前文字取按钮对象；按钮会改文字时调用方要自己存引用。"""
        for b in self.findChildren(QPushButton):
            if b.text() == label:
                return b
        return None

    def set_button_enabled(self, label, enabled):
        b = self.button(label)
        if b is not None:
            b.setEnabled(bool(enabled))

    def _pick(self, label):
        keep = False
        if self._on_pick is not None:
            try:
                # on_pick 返回 'keep' 表示「本次动作自己接管窗口，别关」
                # （检查更新点「重新检查」时留在原窗显示进度与结果）。
                keep = (self._on_pick(label) == 'keep')
            except Exception as e:
                # build109：旧版 except: pass 把按钮回调异常整个吞掉，表现为
                # 「窗口关了、动作没发生、没有任何提示」。现在至少给可见反馈。
                try:
                    m = getattr(self, '_main', None)
                    if m is not None and hasattr(m, '_toast_msg'):
                        m._toast_msg('操作失败：%s' % e)
                except Exception:
                    pass
        if not keep:
            self.close()


def notice(main, title, text, buttons=None, on_pick=None,
           width=420, height=220):
    """弹一个皮肤提示窗并返回它（不阻塞）。"""
    w = NoticeWindow(title, text, main=main, buttons=buttons,
                     width=width, height=height, on_pick=on_pick)
    if main is not None:
        try:
            # 不能直接 `from app import ...`：以 `python app.py` 运行时模块名是
            # __main__，再 import app 会把整个程序二次加载一遍。这里从已加载模块取。
            import sys
            mod = sys.modules.get('app') or sys.modules.get('__main__')
            place = getattr(mod, '_place_beside', None)
            if place is not None:
                x, y = place(main, w.width(), w.height())
                w.move(x, y)
        except Exception:
            pass
    w.show()
    w.raise_()
    w.activateWindow()
    return w
