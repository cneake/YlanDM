# -*- coding: utf-8 -*-
"""核对本机 exe 里 paint._draw_set_about 是否用了 APP_ROOT，以及进程/文件状态。"""
import marshal, sys, os, glob, hashlib, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pyz_patch import _carchive, _entry_data, _pyz


def mod_co(exe, name):
    data = open(exe, 'rb').read()
    arch = _carchive(data)
    e = next(x for x in arch['entries'] if x['typecode'] == 'z')
    blob = bytes(_entry_data(data, arch, e))
    toc = dict(_pyz(blob)['toc'])
    typ, off, ln = toc[name]
    raw = blob[off:off + ln]
    try:
        import zlib
        raw = zlib.decompress(raw)
    except Exception:
        pass
    return marshal.loads(raw)


def collect(co, names, strs):
    names.update(co.co_names)
    names.update(getattr(co, 'co_varnames', ()))
    for k in co.co_consts:
        if isinstance(k, str):
            strs.append(k)
        elif hasattr(k, 'co_consts') or isinstance(k, (tuple, list, frozenset)):
            walk(k, names, strs)


def walk(co, names, strs):
    if hasattr(co, 'co_consts'):
        collect(co, names, strs)
    elif isinstance(co, (tuple, list, frozenset)):
        for k in co:
            walk(k, names, strs)


p = r'C:/Users/Administrator/YlanDM_app/YlanDM.exe'
print('EXE', p, os.path.getsize(p), hashlib.md5(open(p, 'rb').read()).hexdigest())
co = mod_co(p, 'paint')
for f in co.co_consts:
    if hasattr(f, 'co_name') and f.co_name == '_draw_set_about':
        names, strs = set(), []
        walk(f, names, strs)
        print('_draw_set_about co_names:', sorted(names))
        print('_draw_set_about strs:', strs)
br = mod_co(p, 'brand')
names, strs = set(), []
walk(br, names, strs)
print('brand APP_ROOT in names:', 'APP_ROOT' in names, '| HERE:', 'HERE' in names)

print('--- probe done (skip full-disk scan) ---')
raise SystemExit(0)
print('--- other exe copies ---')
for pat in (r'C:/Users/Administrator/**/YlanDM.exe',
            r'D:/**/YlanDM.exe'):
    try:
        for f in glob.glob(pat, recursive=True):
            try:
                print(f, os.path.getsize(f), hashlib.md5(open(f, 'rb').read()).hexdigest())
            except Exception as e:
                print(f, 'ERR', e)
    except Exception as e:
        print('glob err', pat, e)

print('--- running processes ---')
r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq YlanDM.exe', '/FO', 'CSV'],
                   capture_output=True)
print(r.stdout.decode('gbk', 'replace'))
