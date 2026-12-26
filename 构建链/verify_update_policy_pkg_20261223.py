# -*- coding: utf-8 -*-
"""Verify 2026-12-23 防复发 + skip_version 设置界面已进 PYZ（runs under python312）。"""
import marshal
import sys
import zlib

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
    meta = toc[name]
    typ, off, length = meta
    raw = blob[off:off + length]
    try:
        raw = zlib.decompress(raw)
    except zlib.error:
        pass
    co = marshal.loads(raw)
    strs, names, codes = [], set(), []
    stack, seen = [co], set()
    while stack:
        top = stack.pop()
        if id(top) in seen:
            continue
        seen.add(id(top))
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
            elif (hasattr(k, 'co_consts') or isinstance(k, (tuple, list, frozenset))):
                stack.append(k)
    return strs, names, codes


def hit(name, needle):
    strs, names, codes = scan(name)
    return (needle in names or any(needle in s for s in strs)
            or any(c.co_name == needle for c in codes))


ok = True
checks = [
    ('app', 'self_heal'),
    ('app', 'should_offer_upgrade'),
    ('app', 'record_failure'),
    ('app', 'failure_advice'),
    ('app', 'parse_failure_flag'),
    ('app', 'save_policy'),
    ('app', '升级没装成'),
    ('app', '多次升级未成功'),
    ('app', '想重试请到设置里手动「检查更新」'),
    ('update_badge', 'update_policy.json'),
    ('update_badge', 'MAX_FAILS'),
    ('update_badge', 'COOLDOWN_STEPS'),
    ('update_badge', 'SUPPRESS_SECONDS'),
    ('update_badge', 'skip_version'),
    ('update_badge', 'setup_script'),
    ('update_badge', 'apply_script'),
    ('update_badge', '/LOG="%LOG%.inno"'),
    ('update_badge', 'upgrade_failed.flag'),
    ('settings_window', 'UPDATE_SKIP_BTN'),
    ('settings_window', 'UPDATE_CHECK_BTN'),
    ('settings_window', '_on_skip_version'),
    ('settings_window', '_on_manual_check_update'),
    ('settings_window', '_pending_skip_version'),
    ('settings_window', '跳过此版本'),
]
for mod, needle in checks:
    r = hit(mod, needle)
    print('%-18s %-34s %s' % (mod, needle, 'OK' if r else 'MISSING'))
    if not r:
        ok = False
if len(toc) not in (649, 650, 651):
    print('MODULE COUNT EXPECTED 649/650/651, GOT', len(toc))
    ok = False
print('VERIFY POLICY', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
