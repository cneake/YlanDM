# -*- coding: utf-8 -*-
"""只读：对比源码补丁模块与 1.3.24 exe 里同名模块的字符串集合差异。
用法: probe_mod_diff_20261219.py <exe> <模块名> <源码路径>"""
import marshal, sys, zlib
sys.path.insert(0, '.')
from pyz_patch import _carchive, _entry_data, _pyz


def all_strings(co):
    out = set()
    stack = [co]
    seen = set()
    while stack:
        top = stack.pop()
        if id(top) in seen:
            continue
        seen.add(id(top))
        for k in getattr(top, 'co_consts', ()):
            if isinstance(k, str):
                out.add(k)
            elif hasattr(k, 'co_consts') or isinstance(k, (tuple, list, frozenset)):
                stack.append(k)
        for k in getattr(top, 'co_names', ()):
            if isinstance(k, str):
                out.add(k)
    return out


exe, mod, src = sys.argv[1], sys.argv[2], sys.argv[3]
data = open(exe, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e))
p = _pyz(blob)
meta = dict(p['toc'])[mod]
typ, off, length = meta
raw = blob[off:off + length]
try:
    raw = zlib.decompress(raw)
except zlib.error:
    pass
co_base = marshal.loads(raw)
source = open(src, 'rb').read()
co_patch = compile(source, src, 'exec', dont_inherit=True, optimize=0)

sb, sp = all_strings(co_base), all_strings(co_patch)
def meaningful(s):
    return len(s) >= 4 or any('\u4e00' <= c <= '\u9fff' for c in s)
added = sorted(s for s in (sp - sb) if meaningful(s))
removed = sorted(s for s in (sb - sp) if meaningful(s))
print('=== %s 新增字符串 (%d) ===' % (mod, len(added)))
for s in added:
    print('  +', repr(s[:100]))
print('=== %s 删除字符串 (%d) ===' % (mod, len(removed)))
for s in removed:
    print('  -', repr(s[:100]))
