# -*- coding: utf-8 -*-
"""Verify 1.3.24 patched modules inside YlanDM_1.3.24.exe (runs under python312)."""
import marshal, sys, zlib

sys.path.insert(0, '.')
from pyz_patch import _carchive, _entry_data, _pyz

exe = sys.argv[1]
data = open(exe, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e))
p = _pyz(blob)
toc = dict(p['toc'])


def scan(name):
    """递归收集模块内所有字符串 + 名字 + 函数体。"""
    meta = toc[name]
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
    return (needle in names or any(needle in s for s in strs)
            or any(c.co_name == needle for c in codes))


ok = True
checks = [
    # ---- 1.3.24 新增：诊断包 ----
    ('brand', '1.3.24'),
    ('changelog', '1.3.24'),
    ('changelog', '断点续传'),
    ('diagnostics', '_hook_main'),        # 新模块已进 PYZ
    ('diagnostics', '_hook_thread'),
    ('diagnostics', 'errors.jsonl'),
    ('diagnostics', '不含收纳内容'),
    ('app', 'diag_export'),
    ('app', 'diagnostics'),
    ('app', 'install'),
    ('menu', 'diag_export'),
    ('menu', '导出诊断信息'),
    # ---- 1.3.24 新增：断点续传 ----
    ('updater', 'Range'),
    ('updater', 'Content-Range'),
    ('updater', 'bytes=%d-'),
    ('updater', 'resume_size'),
    ('updater', 'resumable'),
    ('app', 'resumable'),
    ('app', 'resumed'),
    # ---- 1.3.24 新增：移动到顶部修复 ----
    ('app', 'move_top_apply'),
    # ---- 1.3.24 新增：设置中心三项（正圆 / 真实路径 / 透明度） ----
    ('paint', 'SET_OPACITY_TRACK'),
    ('paint', '_set_opacity_slider'),
    ('paint', '_fit_path'),
    ('paint', 'APP_ROOT'),
    ('settings_window', 'win_opacity'),
    ('settings_window', '_opacity_from_x'),
    ('settings_window', '_apply_opacity'),
    ('settings_window', 'APP_ROOT'),
    ('app', 'win_opacity'),        # 启动/保存时套用透明度
    # ---- 回归：1.3.23 全量日志 / 红点 ----
    ('maintenance', '更新日志（全部 %d 个版本）'),
    ('message_window', '_history_messages'),
    ('app', 'refresh_message_badge'),
    # ---- 回归：1.3.22 拖拽重排 / 1.3.21 菜单翻转 / 1.3.20 全新安装 ----
    ('app', 'dreord_key'),
    ('app', 'sort_reset'),
    ('menu', 'sort_reset'),
    ('app', 'place_popup'),
    ('menu', 'availableGeometry'),
    ('app', '_web_guest'),
    ('app', 'builtin_items'),
]
for mod, needle in checks:
    if mod not in toc:
        print('%-16s %-32s MISSING(MODULE)' % (mod, needle))
        ok = False
        continue
    r = hit(mod, needle)
    print('%-16s %-32s %s' % (mod, needle, 'OK' if r else 'MISSING'))
    if not r:
        ok = False
print('PYZ modules', len(toc), 'diagnostics in toc', 'diagnostics' in toc)
print('VERIFY', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
