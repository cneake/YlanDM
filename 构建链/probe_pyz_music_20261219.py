# -*- coding: utf-8 -*-
"""只读探针：列出基线 exe PYZ 里所有含 music 的模块，并看 music_source 的接口。"""
import marshal, sys, zlib
sys.path.insert(0, '.')
from pyz_patch import _carchive, _entry_data, _pyz

exe = sys.argv[1]
data = open(exe, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e))
p = _pyz(blob)
toc = p['toc']

print('=== PYZ 里含 music 的模块 ===')
for name, meta in toc:
    if 'music' in name.lower():
        print('%-28s typ=%s len=%d' % (name, meta[0], meta[2]))

def load(name):
    meta = dict(toc)[name]
    typ, off, length = meta
    raw = blob[off:off + length]
    try:
        raw = zlib.decompress(raw)
    except zlib.error:
        pass
    return marshal.loads(raw)

for name in ('music_source', 'music_window'):
    if name not in dict(toc):
        print('\n[%s] 不在 PYZ 中' % name)
        continue
    co = load(name)
    top_names = set(co.co_names)
    funcs = [c.co_name for c in co.co_consts if hasattr(c, 'co_consts')]
    print('\n[%s] 顶层函数/类(%d): %s' % (name, len(funcs), ', '.join(funcs[:40])))
    for key in ('apply', 'KEY', 'set_source', 'current', 'is_valid'):
        print('   %-12s %s' % (key, '有' if key in top_names or key in funcs else '无'))

# 基线 app.py 是否 import music_source
co = load('app')
has_import = 'music_source' in co.co_names
print('\n[app] 引用 music_source:', '是' if has_import else '否')
