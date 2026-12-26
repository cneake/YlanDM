# -*- coding: utf-8 -*-
"""只读方式提取 anywhere_drag 模块的顶层信息，判断事件过滤器安装范围。"""
import sys, marshal, zlib, io
sys.path.insert(0, r'G:/_从坏盘救回/_重建_1.3.15/构建链')
from pyz_patch import _carchive, _entry_data, _pyz

exe = r'G:/_从坏盘救回/_重建_1.3.15/构建链/YlanDM_1.3.24.exe'
data = open(exe, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e)); p = _pyz(blob); toc = dict(p['toc'])
t, off, l = toc['anywhere_drag']
raw = blob[off:off + l]
try:
    raw = zlib.decompress(raw)
except zlib.error:
    pass
co = marshal.loads(raw)
print('MODULE names:', co.co_names)
print('MODULE consts:', [c for c in co.co_consts if not hasattr(c, 'co_code')])

def walk(c, depth=0):
    pad = '  ' * depth
    for k in c.co_consts:
        if hasattr(k, 'co_code'):
            print(pad + 'FUNC', k.co_name, 'args=', k.co_varnames[:k.co_argcount],
                  'names=', k.co_names)
            walk(k, depth + 1)

walk(co)
