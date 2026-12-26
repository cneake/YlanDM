# -*- coding: utf-8 -*-
"""验收增强版 junk_scan（参照 Roomy / c-drive-cleaner 补强规则）。

只读 + 临时目录隔离，绝不清理真实用户数据。
"""
import inspect
import os
import sys
import tempfile
import time
import types

PATCH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '源码补丁')
sys.path.insert(0, PATCH)

import junk_scan as J

PASS = 0
FAIL = 0


def check(cond, name, extra=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print('PASS', name)
    else:
        FAIL += 1
        print('FAIL', name, extra)


# 1. 原有 8 类契约不变（key 与标题逐字对齐 build435）
ORIG = [
    ('temp', '系统临时文件'), ('browser', '浏览器缓存'),
    ('thumbs', '缩略图 / 图标缓存'), ('reports', '错误报告 / 崩溃转储'),
    ('logs', '系统日志'), ('prefetch', '预读缓存'),
    ('update', '系统更新缓存'), ('empty', '空文件夹'),
]
cats = J.categories()
got = [(c['key'], c['title']) for c in cats]
check(got[:8] == ORIG, '原有 8 类 key/标题完全不变', got[:8])
check(len(cats) == 13, '新增 5 类，共 13 类', len(cats))
check([c['key'] for c in cats[8:]] ==
      ['gpu', 'dev', 'app', 'browser_more', 'delivery'], '新增类别 key 顺序')
check(all(set(c.keys()) == {'key', 'title', 'note', 'days', 'roots'} for c in cats),
      'categories() 字段契约')

# 2. 对外 API 签名与 junk_window 调用契约
api = {
    'categories': (), 'scan': (), 'clean': ('keys',),
    'human': ('n',), 'recycle_count': (), 'empty_recycle': (),
}
for fn, args in api.items():
    check(callable(getattr(J, fn, None)) and
          list(inspect.signature(getattr(J, fn)).parameters) == list(args),
          'API 签名 ' + fn)

def _norm(p):
    return os.path.normcase(os.path.abspath(p))


# 3. 白名单与个人目录硬保护
home = os.path.expanduser('~')
for bad in (os.path.join(home, 'Desktop', 'x.txt'),
            os.path.join(home, 'Documents', 'a.txt'),
            os.path.join(home, 'Downloads', 'setup.exe'),
            os.path.join(home, 'Pictures', '1.jpg'),
            os.path.join(home, 'AppData', 'Roaming', 'Microsoft', 'Windows', 'x')):
    check(not J._allowed(bad), '护栏拒绝个人/越界路径 ' + os.path.basename(os.path.dirname(bad)))
check(not J._allowed('C:\\Windows\\Temp'), '护栏拒绝白名单根目录本身')
check(not J._allowed(''), '护栏拒绝空路径')

for key in ('temp', 'browser', 'thumbs', 'reports', 'logs', 'prefetch',
            'update', 'empty', 'gpu', 'dev', 'app', 'browser_more', 'delivery'):
    for _k, _t, _n, paths in J._ROOTS:
        if _k == key:
            for root, _d, _r in paths:
                if root and os.path.isdir(root):
                    check(not any(_norm(x) in set(J._user_dir_norms())
                                  for x in [root]), '白名单根不在个人目录 ' + key)
                    break
            break


# 4. 受保护文件名
for bad in ('cookies.sqlite', 'places.sqlite', 'Login Data', 'Bookmarks',
            'MicroMsg.db', 'key4.db', 'History', 'NTUSER.DAT'):
    check(not J._allowed_name('browser_more', bad), '保护数据文件 ' + bad)
check(J._allowed_name('thumbs', 'thumbcache_32.db'), 'thumbs 白名单前缀')
check(not J._allowed_name('thumbs', 'desktop.ini'), 'thumbs 拒绝非缓存文件')

# 5. 临时目录隔离：只读扫描 + 保留期 + 符号链接 + 真空目录
tmp = tempfile.mkdtemp(prefix='ylan_junk_ext_')
root = os.path.join(tmp, 'cache_root')
os.makedirs(os.path.join(root, 'sub', 'deep_empty'))
os.makedirs(os.path.join(root, 'sub_empty'))
old = os.path.join(root, 'old.tmp')
new = os.path.join(root, 'new.tmp')
cookie = os.path.join(root, 'cookies.sqlite')
with open(old, 'wb') as f:
    f.write(b'X' * 100)
os.utime(old, (time.time() - 3 * J._DAY, time.time() - 3 * J._DAY))
with open(new, 'wb') as f:
    f.write(b'Y' * 50)
with open(cookie, 'wb') as f:
    f.write(b'Z' * 80)
outside = os.path.join(tmp, 'outside.txt')
with open(outside, 'wb') as f:
    f.write(b'O' * 70)
link = os.path.join(root, 'link_to_outside')
try:
    os.symlink(outside, link)
except Exception:
    link = None

old_roots = J._ROOTS
try:
    J._ROOTS = (('temp', '系统临时文件', '测试', ((root, 1, True),)),)
    before = {p: os.path.getsize(p) for p in (old, new, cookie, outside)}
    result = J.scan()
    check(len(result) == 1 and result[0]['total'] == 1,
          '只读扫描仅命中 1 个过期文件', result[0]['total'] if result else -1)
    check(all(p != cookie and p != new and p != outside and p != link
              for (p, _s, _m) in result[0]['items']), '扫描排除新文件/保护文件/外部文件/链接')
    check({p: os.path.getsize(p) for p in before} == before, 'scan() 只读不删任何文件')
    check(J._allowed(old) and not J._allowed(outside), '测试根护栏生效')

    st = J.clean(['temp'])
    check(st['deleted'] == 1 and st['bytes'] == 100, 'clean() 只删过期白名单文件', st)
    check(os.path.exists(new) and os.path.exists(cookie) and os.path.exists(outside),
          'clean() 保留新文件/保护文件/外部文件')
    check(not os.path.exists(old), 'clean() 已删除过期文件')
finally:
    J._ROOTS = old_roots

# 6. 本机只读实扫（不清理）
try:
    real = J.scan()
    check(len(real) == 13, '本机实扫返回 13 类', len(real))
    check(all(J._allowed(p) for c in real for (p, _s, _m) in c['items']),
          '本机实扫所有命中项均在白名单内')
    print('SCAN_SUMMARY', [(c['key'], c['total'], c['size']) for c in real])
except Exception as e:
    check(False, '本机实扫无异常', repr(e))

print('RESULT', PASS, 'PASS,', FAIL, 'FAIL')
sys.exit(1 if FAIL else 0)
