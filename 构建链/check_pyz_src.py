# -*- coding: utf-8 -*-
"""对比 niuniu 源码与 1.3.22 PYZ 内模块的 code object 是否一致。"""
import marshal, sys, zlib, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pyz_patch import _carchive, _entry_data, _pyz

exe = r'G:/_从坏盘救回/_重建_1.3.15/构建链/YlanDM_1.3.22.exe'
src_root = r'G:/_从坏盘救回/wokBudyy/桌面管理/niuniu'
data = open(exe, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e))
p = _pyz(blob)
toc = dict(p['toc'])
mods = ['maintenance', 'message_window', 'message_source', 'changelog', 'brand', 'skinui', 'notice']
for name in mods:
    if name not in toc:
        print('%-16s NOT IN PYZ' % name); continue
    typ, off, length = toc[name]
    raw = blob[off:off+length]
    try: raw = zlib.decompress(raw)
    except zlib.error: pass
    pyz_code = marshal.loads(raw)
    sp = os.path.join(src_root, name + '.py')
    if not os.path.isfile(sp):
        print('%-16s no source' % name); continue
    src_code = compile(open(sp, 'rb').read(), sp, 'exec', dont_inherit=True, optimize=0)
    same = marshal.dumps(pyz_code) == marshal.dumps(src_code)
    print('%-16s %s  (pyz %d / src %d bytes)' % (name, 'SAME' if same else 'DIFFERENT',
          len(marshal.dumps(pyz_code)), len(marshal.dumps(src_code))))
