# -*- coding: utf-8 -*-
"""只读：对比源码补丁 app.py 与 1.3.24 exe 里 app 模块的字符串集合差异。
用嵌入 python312（run_patch.py py）跑，保证 marshal 兼容。"""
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


exe = sys.argv[1]
src = sys.argv[2]
data = open(exe, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e))
p = _pyz(blob)
meta = dict(p['toc'])['app']
typ, off, length = meta
raw = blob[off:off + length]
try:
    raw = zlib.decompress(raw)
except zlib.error:
    pass
co_base = marshal.loads(raw)

source = open(src, 'rb').read()
co_patch = compile(source, src, 'exec', dont_inherit=True, optimize=0)

s_base = all_strings(co_base)
s_patch = all_strings(co_patch)

added = sorted(s_patch - s_base)
removed = sorted(s_base - s_patch)

# 只看"有意义"的字符串：长度>=4 或含中文
def meaningful(s):
    return len(s) >= 4 or any('\u4e00' <= c <= '\u9fff' for c in s)

added = [s for s in added if meaningful(s)]
removed = [s for s in removed if meaningful(s)]

print('=== 源码补丁相对 1.3.24 新增字符串 (%d) ===' % len(added))
for s in added:
    print('  +', repr(s[:120]))
print('=== 源码补丁相对 1.3.24 删除字符串 (%d) ===' % len(removed))
for s in removed:
    print('  -', repr(s[:120]))

print('\n=== 被否决改动关键词是否在源码补丁里 ===')
full = '\n'.join(s_patch)
for kw in ('single-process', 'single_process', 'sandbox-center',
           '--disable-gpu', 'music_health', 'SRE module',
           '像素', '自检', '自愈'):
    print('  %-16s %s' % (kw, '出现' if kw in full else '无'))
