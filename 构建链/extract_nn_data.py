# -*- coding: utf-8 -*-
"""从 1.3.24 exe 的 PYZ 里导出 nn_data 为可 import 的 py（数据模块，源码级）。
仅用于本地离屏验证，不改产物。"""
import marshal, sys, os, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pyz_patch import _carchive, _entry_data, _pyz

exe = r'G:/_从坏盘救回/_重建_1.3.15/构建链/YlanDM_1.3.24.exe'
data = open(exe, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e))
toc = dict(_pyz(blob)['toc'])

for name in ('nn_data',):
    typ, off, ln = toc[name]
    raw = blob[off:off + ln]
    import zlib
    try:
        raw = zlib.decompress(raw)
    except Exception:
        pass
    co = marshal.loads(raw)
    # 只执行常量赋值（数据模块），在干净命名空间里跑
    ns = {'__name__': name, '__file__': name + '.py'}
    try:
        exec(co, ns)
        print(name, 'exec OK, keys=', len(ns))
        # 把纯数据 dump 成 py 这样本地可 import
        import pprint
        lines = ['# -*- coding: utf-8 -*-',
                 '# auto-extracted from PYZ for offline test only', '']
        for k, v in ns.items():
            if k.startswith('__'):
                continue
            try:
                lines.append('%s = %r' % (k, v))
            except Exception:
                pass
        out = 'G:/_从坏盘救回/_重建_1.3.15/构建链/' + name + '_extracted.py'
        open(out, 'w', encoding='utf-8').write('\n'.join(lines))
        print('wrote', out, os.path.getsize(out))
    except Exception as ex:
        print(name, 'exec FAIL', repr(ex))
