# -*- coding: utf-8 -*-
"""Verify patched modules inside YlanDM_1.3.21.exe (runs under python312)."""
import marshal, sys, zlib

sys.path.insert(0, '.')
from pyz_patch import _carchive, _entry_data, _pyz

exe = sys.argv[1]
data = open(exe, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e))
p = _pyz(blob)


def consts(name):
    meta = dict(p['toc'])[name]
    typ, off, length = meta
    raw = blob[off:off + length]
    try:
        raw = zlib.decompress(raw)
    except zlib.error:
        pass
    co = marshal.loads(raw)
    out = []
    names = set()
    stack = [co]
    while stack:
        c = stack.pop()
        names.update(c.co_names)
        names.update(c.co_varnames)
        for k in c.co_consts:
            if isinstance(k, str):
                out.append(k)
            elif hasattr(k, 'co_consts'):
                stack.append(k)
    return out, names


ok = True
for mod, needles in (
    ('brand', ['1.3.21']),
    ('changelog', ['1.3.21', '超出屏幕']),
    # 修复本体：app 调用 place_popup；menu 定义该函数并读屏幕可用区
    ('app', ['place_popup']),
    ('menu', ['place_popup', 'availableGeometry', 'screenAt']),
    # 回归：1.3.20 的全新安装零收纳 + 官方网址逻辑仍在
    ('app', ['_web_guest', 'builtin_items']),
):
    cs, names = consts(mod)
    for n in needles:
        hit = any(n in s for s in cs) or n in names
        print('%-10s %-28s %s' % (mod, n, 'OK' if hit else 'MISSING'))
        if not hit:
            ok = False
print('VERIFY', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
