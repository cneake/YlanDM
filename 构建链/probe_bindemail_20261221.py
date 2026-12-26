# -*- coding: utf-8 -*-
"""只读探针：检查 exe 的 PYZ 里 account.email() 与登录绑定邮箱引导是否存在。"""
import marshal
import sys
import zlib

sys.path.insert(0, r'G:/_从坏盘救回/_重建_1.3.15/构建链')
from pyz_patch import _carchive, _entry_data, _pyz

exe = sys.argv[1]
data = open(exe, 'rb').read()
arch = _carchive(data)
e = next(x for x in arch['entries'] if x['typecode'] == 'z')
blob = bytes(_entry_data(data, arch, e))
toc = dict(_pyz(blob)['toc'])


def scan(name):
    typ, off, length = toc[name]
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


print('EXE:', exe)
for name in ('account', 'accounts', 'app'):
    if name not in toc:
        print('  %-9s NOT IN TOC' % name)
        continue
    strs, names, codes = scan(name)
    funcs = set(c.co_name for c in codes)
    allstr = '\n'.join(strs)
    print('  %-9s email_func=%s  email_name=%s  acct_profile=%s  email_str=%s'
          % (name, 'email' in funcs, 'email' in names, 'acct_profile' in allstr,
             "'email'" in allstr or '"email"' in allstr))
    if name == 'account':
        for c in codes:
            if c.co_name in ('email', 'login', 'register', 'bind_email', 'send_code'):
                print('    fn %-12s names=%s strs=%s'
                      % (c.co_name, sorted(c.co_names),
                         [x for x in c.co_consts if isinstance(x, str)][:14]))
    if name == 'app':
        for k in ('_maybe_guide_bind_email', 'BindEmailGuideDialog',
                  'bind_email_guide_done_', '绑定邮箱 · 找回密码', '_on_member_entry'):
            print('    app has %-28s %s' % (k, k in funcs or k in names or k in allstr))
