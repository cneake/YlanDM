# -*- coding: utf-8 -*-
"""在嵌入 Python 3.12 运行时验证候选 exe 内的增强版 junk_scan。

用法: python run_patch.py py verify_junk_ext_pkg_20261223.py <候选exe>
"""
import marshal
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pyz_patch

exe = sys.argv[1]
data = open(exe, 'rb').read()
arch = pyz_patch._carchive(data)
entry = next(e for e in arch['entries'] if e['typecode'] == 'z')
blob = bytes(pyz_patch._entry_data(data, arch, entry))
toc = dict(pyz_patch._pyz(blob)['toc'])
typ, off, ln = toc['junk_scan']
raw = blob[off:off + ln]
try:
    raw = __import__('zlib').decompress(raw)
except Exception:
    pass
mod = types.ModuleType('junk_scan')
mod.__file__ = 'junk_scan'
exec(marshal.loads(raw), mod.__dict__)

ok = True


def check(cond, name, extra=''):
    global ok
    print(('PASS ' if cond else 'FAIL ') + name, extra)
    if not cond:
        ok = False


cats = mod.categories()
keys = [c['key'] for c in cats]
check(keys == ['temp', 'browser', 'thumbs', 'reports', 'logs', 'prefetch',
               'update', 'empty', 'gpu', 'dev', 'app', 'browser_more', 'delivery'],
      '13 类完整', keys)
expand = mod._expand('%TEMP%')
check(bool(expand) and os.path.isdir(expand), '嵌入运行时路径展开正常', expand)
roots = sum(c['roots'] for c in cats)
check(roots > 0, '白名单根有效数 > 0', roots)
check(mod._allowed(os.path.join(expand, 'junk_probe.tmp')), '护栏接受白名单内路径')
check(not mod._allowed(os.path.expanduser('~') + '\\Desktop\\a.txt'), '护栏拒绝桌面')
check(not mod._allowed(expand), '护栏拒绝根目录本身')
check(not mod._allowed_name('browser_more', 'cookies.sqlite'), '护栏保护 Cookie 数据库')
print('VERIFY JUNK EXT', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
