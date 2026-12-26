# -*- coding: utf-8 -*-
"""验收清除垃圾窗口说明区「完整列出、无滚动条」。

用法（本机 Python 3.13 运行）：
  python verify_junk_window_intro_20261224.py <candidate.exe>
"""
import marshal
import os
import sys
import types
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pyz_patch

EXE = sys.argv[1]
raw = open(EXE, 'rb').read()
arch = pyz_patch._carchive(raw)
pyz_entry = next(e for e in arch['entries'] if e['typecode'] == 'z')
blob = bytes(pyz_patch._entry_data(raw, arch, pyz_entry))
TOC = dict(pyz_patch._pyz(blob)['toc'])

assert 'junk_window' in TOC, 'MISSING_MODULE'
print('MODULES_OK junk_window (single self-contained module)')


def load_code(mod):
    typ, off, ln = TOC[mod]
    data = blob[off:off + ln]
    try:
        data = zlib.decompress(data)
    except Exception:
        pass
    return marshal.loads(data)


# 内嵌基线载荷可正常解压为 3.12 code object
new_code = load_code('junk_window')
hex_const = next(c for c in new_code.co_consts
                 if isinstance(c, str) and len(c) > 10000 and all(ch in '0123456789abcdef' for ch in c))
inner = zlib.decompress(bytes.fromhex(hex_const))
orig_code = marshal.loads(inner)
assert orig_code.co_name == '<module>', 'BAD_BASE_PAYLOAD'
print('BASE_PAYLOAD_OK', len(inner), 'bytes')

# 新 junk_window 中含 5 段原文与滚动条禁用
strings = []
codes = [new_code]
while codes:
    c = codes.pop()
    codes.extend(x for x in c.co_consts if isinstance(x, types.CodeType))
    strings.extend(x for x in c.co_consts if isinstance(x, str))
    strings.extend(x for x in c.co_names if isinstance(x, str))
joined = '\n'.join(strings)
needles = [
    '清除系统垃圾',
    '先<b>检查一遍</b>',
    '<b>绝不碰</b>：桌面 / 文档 / 下载 / 图片里的个人文件',
    '包含临时目录里<b>真正空的文件夹</b>：',
    '临时文件 1 天前、系统缓存 7 天前才算垃圾',
    'ScrollBarAlwaysOff',
]
for n in needles:
    assert n in joined, 'MISSING: ' + n
print('INTRO_5_PARAGRAPHS_OK + SCROLLBAR_OFF_CODE_OK')

# 用 Qt 实际渲染说明 HTML，测文档高度 vs 可视高度
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt5.QtWidgets import QApplication, QTextBrowser
from PyQt5.QtCore import Qt

app = QApplication.instance() or QApplication([])
patch_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              '..', '源码补丁', 'junk_window.py'),
                 encoding='utf-8').read()
ns = {'__name__': 'jw_stub'}
# 仅取 _intro_html 函数体，不执行依赖导入
start = patch_src.index('def _intro_html():')
end = patch_src.index('_orig_init =')
exec(patch_src[start:end], ns)
html = ns['_intro_html']()

tb = QTextBrowser()
tb.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
tb.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
tb.resize(620, 128 + 36)
tb.setHtml(html)
tb.show()
app.processEvents()
doc_h = tb.document().size().height()
view_h = tb.viewport().height()
print('QT_RENDER DOC_H %.1f VIEW_H %.1f' % (doc_h, view_h))
assert doc_h > 0, 'HTML_NOT_RENDERED'
assert doc_h <= view_h + 1, 'INTRO_CLIPPED: doc %.1f > view %.1f' % (doc_h, view_h)
assert doc_h >= view_h * 0.85, 'FONT_TOO_SMALL: doc %.1f / view %.1f' % (doc_h, view_h)
print('INTRO_FITS_OK')
print('VERIFY JUNK WINDOW INTRO PASS')
