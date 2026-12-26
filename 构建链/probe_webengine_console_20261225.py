# -*- coding: utf-8 -*-
"""探针：验证 QtWebEngine 的 javaScriptConsoleMessage 能否实时把网页 drag 状态传给 Python。"""
import os
import sys

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
sys.path.insert(0, r'C:/Users/Administrator/YlanDM_app/_internal')
from PyQt5.QtCore import QTimer, QUrl
from PyQt5.QtWidgets import QApplication
from PyQt5.QtWebEngineWidgets import QWebEngineView

app = QApplication(sys.argv)
v = QWebEngineView()
got = []
v.page().javaScriptConsoleMessage.connect(lambda lvl, msg, line, src: got.append(msg))

html = """<!doctype html><html><body>
<div id="a" draggable="true" style="width:100px;height:40px;background:#ccc">drag me</div>
<script>
document.addEventListener('dragstart', function(){ console.log('__YLAND_DRAG_ON__'); }, true);
document.addEventListener('dragend', function(){ console.log('__YLAND_DRAG_OFF__'); }, true);
</script></body></html>"""
v.setHtml(html)


def run():
    v.page().runJavaScript(
        "var e=document.createEvent('Event');e.initEvent('dragstart',true,true);"
        "document.dispatchEvent(e);"
        "var e2=document.createEvent('Event');e2.initEvent('dragend',true,true);"
        "document.dispatchEvent(e2);'ok'",
        lambda r: None)
    QTimer.singleShot(800, finish)


def finish():
    print('CONSOLE_GOT', got, flush=True)
    assert '__YLAND_DRAG_ON__' in got and '__YLAND_DRAG_OFF__' in got, 'CONSOLE_SIGNAL_MISSING'
    print('PROBE PASS', flush=True)
    app.quit()


QTimer.singleShot(600, run)
sys.exit(app.exec_())
