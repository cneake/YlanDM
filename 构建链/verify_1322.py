# -*- coding: utf-8 -*-
"""Verify patched modules inside YlanDM_1.3.22.exe (runs under python312)."""
import marshal, sys, zlib

sys.path.insert(0, '.')
from pyz_patch import _carchive, _entry_data, _pyz

exe = sys.argv[1]
data = open(exe, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e))
p = _pyz(blob)


def scan(name):
    """递归收集模块内所有字符串 + 名字，返回 (字符串列表, 名字集合, 函数体列表)。"""
    meta = dict(p['toc'])[name]
    typ, off, length = meta
    raw = blob[off:off + length]
    try:
        raw = zlib.decompress(raw)
    except zlib.error:
        pass
    co = marshal.loads(raw)
    strs, names, codes = [], set(), []
    stack = [co]
    seen = set()
    while stack:
        top = stack.pop()
        if hasattr(top, 'co_consts'):
            names.update(top.co_names)
            names.update(top.co_varnames)
            codes.append(top)
            work = list(top.co_consts)
        elif isinstance(top, (tuple, list, frozenset)):
            work = list(top)
        else:
            continue
        for k in work:
            if isinstance(k, str):
                strs.append(k)
            elif (hasattr(k, 'co_consts')
                  or isinstance(k, (tuple, list, frozenset))):
                key = id(k)
                if key not in seen:
                    seen.add(key)
                    stack.append(k)
    return strs, names, codes


def hit(name, needle):
    strs, names, codes = scan(name)
    if needle in names:
        return True
    if any(needle in s for s in strs):
        return True
    return any(c.co_name == needle for c in codes)


ok = True
checks = [
    ('brand', '1.3.22'),                    # 版本号
    ('changelog', '自由拖动排序'),            # 更新日志
    ('app', 'dreord_key'),                  # key 函数
    ('app', 'dreord_apply'),                # 应用顺序
    ('app', 'dreord_move'),                 # 插到前/后
    ('app', 'dreord_drop_after'),           # 落点判定
    ('app', '_finish_drag'),            # 松手执行重排
    ('app', '_draw_drag'),              # 落点指示线
    ('app', 'sort_reset'),              # 恢复默认排列 action
    ('menu', 'sort_reset'),             # 右键菜单项
    # 回归：1.3.21 菜单边界翻转
    ('app', 'place_popup'),
    ('menu', 'place_popup'),
    ('menu', 'availableGeometry'),
    # 回归：1.3.20 全新安装零收纳 + 官方网址
    ('app', '_web_guest'),
    ('app', 'builtin_items'),
]
for mod, needle in checks:
    r = hit(mod, needle)
    print('%-10s %-24s %s' % (mod, needle, 'OK' if r else 'MISSING'))
    if not r:
        ok = False
print('VERIFY', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
