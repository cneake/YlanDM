# -*- coding: utf-8 -*-
"""忽略 co_filename 后对比 PYZ 模块与 niuniu 源码的 code object。"""
import marshal, sys, zlib, os, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pyz_patch import _carchive, _entry_data, _pyz

exe = r'G:/_从坏盘救回/_重建_1.3.15/构建链/YlanDM_1.3.22.exe'
src_root = r'G:/_从坏盘救回/wokBudyy/桌面管理/niuniu'
data = open(exe, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e))
toc = dict(_pyz(blob)['toc'])

def norm(co, fn='X'):
    consts = tuple(norm(c, fn) if isinstance(c, types.CodeType) else c for c in co.co_consts)
    return co.replace(co_filename=fn, co_consts=consts)

def same_code(a, b):
    return marshal.dumps(norm(a)) == marshal.dumps(norm(b))

mods = ['maintenance','message_window','message_source','changelog','brand','skinui','notice','paint','desktop_data','app','menu']
for name in mods:
    if name not in toc: print('%-16s NOT IN PYZ' % name); continue
    typ, off, length = toc[name]
    raw = blob[off:off+length]
    try: raw = zlib.decompress(raw)
    except zlib.error: pass
    pyz_code = marshal.loads(raw)
    sp = os.path.join(src_root, name + '.py')
    if not os.path.isfile(sp): print('%-16s no source' % name); continue
    src_code = compile(open(sp,'rb').read(), sp, 'exec', dont_inherit=True, optimize=0)
    print('%-16s %s' % (name, 'SAME' if same_code(pyz_code, src_code) else 'DIFFERENT'))
