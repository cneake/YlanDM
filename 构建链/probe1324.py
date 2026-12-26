# -*- coding: utf-8 -*-
"""1.3.24：验证新增 PYZ 模块的 3.12 bytecode 可被真实加载执行。"""
import marshal, sys, types, zlib
sys.path.insert(0, '.')
from pyz_patch import _carchive, _entry_data, _pyz
data = open('YlanDM_1.3.24.exe','rb').read(); arch=_carchive(data)
e=next(x for x in arch['entries'] if x['typecode']=='z')
blob=bytes(_entry_data(data,arch,e)); p=_pyz(blob); toc=dict(p['toc'])
b=types.ModuleType('brand'); b.APP_VERSION='1.3.24'; b.DATA_DIR='.'
sys.modules['brand']=b
typ,off,length=toc['diagnostics']
raw=zlib.decompress(blob[off:off+length])
co=marshal.loads(raw)
m=types.ModuleType('diagnostics'); sys.modules['diagnostics']=m
exec(co, m.__dict__)
print('co_names sample', co.co_names[:8])
print('install', m.install(), 'diag_dir', m.diag_dir())
print('PROBE PASS')
