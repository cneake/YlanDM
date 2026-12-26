# -*- coding: utf-8 -*-
"""图形化垃圾清理的可复用核心：只读扫描 + 按类别删除（Python 层）。

2026-12-23 增强（参照 GitHub 开源项目 krezio/roomy 与 hsrxr/c-drive-cleaner
的公开分类与安全护栏设计，不引入任何第三方二进制或联网依赖）：

  · 保留 build435 的 8 个原有类别与全部对外接口（categories / scan / clean /
    human / recycle_count / empty_recycle），junk_window 无需改动即可自动显示新类别；
  · 新增 GPU 着色器缓存、开发工具缓存、常用软件缓存、其他浏览器缓存、
    Windows 传递优化缓存 5 类，全部为「缓存可重建、不碰个人数据」的白名单路径；
  · 沿用「默认一项不勾 + 勾选后二次确认」交互主权，不强杀占用进程；
  · 强化安全护栏：双校验（扫描时 + 删除前各一次）、路径归一化、不跟随
    符号链接/联接点、禁止受保护的数据文件名、禁止用户个人目录；
  · 「你自己决定」类（旧安装器、休眠文件、Windows.old、未玩的游戏、
    下载目录、微信/QQ 聊天数据库）一律不纳入自动删除规则。

设计红线：
  · 只删「白名单根目录」下的文件与真正空的文件夹；根目录一律是系统
    临时/缓存位置，绝不包含 桌面 / 文档 / 下载 / 图片 / 用户自己挑的任
    何目录；
  · 扫描阶段绝对只读，不写盘、不删任何东西；
  · 删除前对每个路径再做一次 _allowed() 校验，防止规则写错误伤。
"""
import os
import time
import winreg

_DAY = 86400
_MAX_PER_ROOT = 6000

# 只按文件名前缀清理的类别（其余类别扫描目录下全部符合保留期的文件）
_ONLY_NAMES = {
    'thumbs': ('thumbcache_', 'iconcache_'),
}

# 限制只进入这些子目录（Firefox profile 目录名随机，绝不能递归删整个 profile）
_SUBDIRS = {
    'browser_more': frozenset(('cache', 'cache2', 'code cache', 'gpucache',
                               'startupcache', 'shadercache')),
}

# 即使落在缓存目录里也绝不删除的数据文件
_PROTECTED_NAMES = frozenset((
    'bookmarks', 'cookies', 'cookies.sqlite', 'login data', 'logins.json',
    'history', 'places.sqlite', 'key4.db', 'key3.db', 'cert9.db', 'cert8.db',
    'ntuser.dat', 'micromsg.db', 'nt_db',
    'web data', 'preferences', 'places.sqlite-wal',
))

# 用户个人目录硬保护：任何白名单根都不得落在这些目录内
_USER_DIRS = ('desktop', 'documents', 'downloads', 'pictures', 'videos',
              'music', 'favorites', 'contacts', 'links', 'saved games',
              '3d objects', 'search')

# (key, 标题, 大白话说明, ((路径, 保留天数, 是否递归), ...))
_ROOTS = (
    ('temp', '系统临时文件',
     '程序运行时产生的临时文件（%TEMP% 与 Windows\\Temp），1 天前，占用中的自动跳过',
     (('%TEMP%', 1, True), ('%WINDIR%\\Temp', 1, True))),

    ('browser', '浏览器缓存',
     'Edge / Chrome 的网页缓存与 Cookies 之外的临时数据（不动书签、密码、历史）',
     (('%LOCALAPPDATA%\\Microsoft\\Edge\\User Data\\Default\\Cache', 1, True),
      ('%LOCALAPPDATA%\\Microsoft\\Edge\\User Data\\Default\\Code Cache', 1, True),
      ('%LOCALAPPDATA%\\Google\\Chrome\\User Data\\Default\\Cache', 1, True),
      ('%LOCALAPPDATA%\\Google\\Chrome\\User Data\\Default\\Code Cache', 1, True),
      ('%LOCALAPPDATA%\\Microsoft\\Windows\\INetCache', 1, True))),

    ('thumbs', '缩略图 / 图标缓存',
     '资源管理器缩略图与图标缓存，删后首次打开文件夹会重建（7 天前）',
     (('%LOCALAPPDATA%\\Microsoft\\Windows\\Explorer', 7, False),)),

    ('reports', '错误报告 / 崩溃转储',
     'Windows 错误报告与程序崩溃转储（7 天前）',
     (('%LOCALAPPDATA%\\Microsoft\\Windows\\WER', 7, True),
      ('%LOCALAPPDATA%\\CrashDumps', 7, True),
      ('%ProgramData%\\Microsoft\\Windows\\WER', 7, True))),

    ('logs', '系统日志',
     'Windows 事件日志与 CBS 日志等（7 天前，不动正在写入的）',
     (('%WINDIR%\\Logs', 7, True),)),

    ('prefetch', '预读缓存',
     'Windows 预读记录，删后首次启动程序略慢（7 天前）',
     (('%WINDIR%\\Prefetch', 7, False),)),

    ('update', '系统更新缓存',
     'Windows Update 下载缓存（7 天前，不动已安装更新）',
     (('%WINDIR%\\SoftwareDistribution\\Download', 7, True),)),

    ('empty', '空文件夹',
     '临时目录中真正空的文件夹（嵌套空目录从最深层删，不删临时目录本身）',
     (('%TEMP%', 0, True), ('%WINDIR%\\Temp', 0, True))),

    # ---- 以下 5 类参照 Roomy / c-drive-cleaner 补强，均为「缓存可重建」 ----
    ('gpu', '显卡着色器缓存',
     'NVIDIA / AMD / DirectX 的着色器缓存，可以放心清理，游戏或软件会自动重建（7 天前）',
     (('%LOCALAPPDATA%\\NVIDIA\\DXCache', 7, True),
      ('%LOCALAPPDATA%\\NVIDIA\\GLCache', 7, True),
      ('%LOCALAPPDATA%\\AMD\\DxcCache', 7, True),
      ('%LOCALAPPDATA%\\D3DSCache', 7, True))),

    ('dev', '开发工具缓存',
     'VS Code、npm、pip、Yarn、NuGet、Gradle、Cargo 的下载与编译缓存，可清理，下次构建会自动重下（7 天前）',
     (('%APPDATA%\\Code\\Cache', 7, True),
      ('%APPDATA%\\Code\\CachedData', 7, True),
      ('%APPDATA%\\Code\\GPUCache', 7, True),
      ('%APPDATA%\\npm-cache', 7, True),
      ('%LOCALAPPDATA%\\pip\\Cache', 7, True),
      ('%LOCALAPPDATA%\\Yarn\\Cache', 7, True),
      ('%LOCALAPPDATA%\\NuGet\\Cache', 7, True),
      ('%USERPROFILE%\\.gradle\\caches', 7, True),
      ('%USERPROFILE%\\.cargo\\registry\\cache', 7, True))),

    ('app', '常用软件缓存',
     'Discord、Spotify、Teams、Slack 的临时缓存，可清理，不影响聊天记录和登录状态（7 天前）',
     (('%APPDATA%\\Discord\\Cache', 7, True),
      ('%APPDATA%\\Discord\\Code Cache', 7, True),
      ('%APPDATA%\\Discord\\GPUCache', 7, True),
      ('%LOCALAPPDATA%\\Spotify\\Cache', 7, True),
      ('%APPDATA%\\Microsoft\\Teams\\Cache', 7, True),
      ('%APPDATA%\\Slack\\Cache', 7, True))),

    ('browser_more', '其他浏览器缓存',
     'Firefox / Brave / Vivaldi / Opera 的网页缓存，只清 Cache 等缓存子目录，不动书签、密码、Cookie、历史（7 天前）',
     (('%LOCALAPPDATA%\\Mozilla\\Firefox\\Profiles', 7, True),
      ('%LOCALAPPDATA%\\BraveSoftware\\Brave-Browser\\User Data\\Default\\Cache', 7, True),
      ('%LOCALAPPDATA%\\BraveSoftware\\Brave-Browser\\User Data\\Default\\Code Cache', 7, True),
      ('%LOCALAPPDATA%\\Vivaldi\\User Data\\Default\\Cache', 7, True),
      ('%APPDATA%\\Opera Software\\Opera Stable\\Cache', 7, True))),

    ('delivery', '传递优化缓存',
     'Windows 更新分发缓存，可放心清理，系统需要时会重新下载（7 天前）',
     (('%WINDIR%\\SoftwareDistribution\\DeliveryOptimization', 7, True),
      ('%LOCALAPPDATA%\\Microsoft\\Windows\\DeliveryOptimization', 7, True))),
)


def _env(name, default=''):
    try:
        return os.environ.get(name, default) or winreg.QueryValueEx(
            winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment'), name)[0]
    except Exception:
        return default


def _expand(s):
    """展开 %VAR% 与 ~，返回绝对路径；失败返回 ''。

    手写 %VAR% 展开，不依赖 ntpath.expandvars（后者会导入 string/re，
    在某些嵌入解释器混用 stdlib 的场景下会失败）。
    """
    try:
        v = str(s)
        guard = 0
        while '%' in v:
            guard += 1
            if guard > 16:
                return ''
            i = v.find('%')
            j = v.find('%', i + 1)
            if j < 0:
                return ''
            name = v[i + 1:j]
            val = os.environ.get(name)
            if val is None:
                val = _env(name)
            if not val:
                return ''
            v = v[:i] + val + v[j + 1:]
        if v.startswith('~'):
            home = os.environ.get('USERPROFILE') or _env('USERPROFILE')
            if not home:
                return ''
            v = home + v[1:]
        return os.path.abspath(v)
    except Exception:
        return ''


_ROOTS = tuple(
    (key, title, note,
     tuple((_expand(p), days, rec) for (p, days, rec) in paths))
    for (key, title, note, paths) in _ROOTS
)


def _norm(p):
    return os.path.normcase(os.path.abspath(p))


def _roots_for(key=None):
    """返回 [(key, root, days, recursive)]，过滤空路径与个人目录。"""
    out = []
    for k, _title, _note, paths in _ROOTS:
        if key is not None and k != key:
            continue
        for root, days, rec in paths:
            if not root or not os.path.isdir(root):
                continue
            nr = _norm(root)
            if nr in _user_dir_norms():
                continue
            out.append((k, root, days, rec))
    return out


def _user_dir_norms():
    """用户个人目录的规范化集合（硬保护，绝不允许成为白名单根）。"""
    home = os.environ.get('USERPROFILE') or os.path.expanduser('~')
    try:
        from winreg import OpenKey, HKEY_CURRENT_USER, QueryValueEx
        for folder in ('Desktop', 'Personal', '{374DE290-123F-4565-9164-39C4925E467B}',
                       'My Pictures', 'My Video', 'My Music', 'Favorites'):
            try:
                p = QueryValueEx(OpenKey(
                    HKEY_CURRENT_USER,
                    r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders'),
                    folder)[0]
                p = _expand(p)
                if p:
                    yield _norm(p)
            except Exception:
                pass
    except Exception:
        pass
    for name in _USER_DIRS:
        yield _norm(os.path.join(home, name))
    yield _norm(home)


def categories():
    """返回给 GUI 的类别元信息（不含扫描结果）。"""
    out = []
    for key, title, note, paths in _ROOTS:
        n = sum(1 for (root, _d, _r) in paths if root and os.path.isdir(root))
        days = min((d for (_r, d, _rec) in paths), default=0)
        out.append({'key': key, 'title': title, 'note': note,
                    'days': days, 'roots': n})
    return out


def _collect_empty(root):
    """只读收集 root 下「真正空」的目录 → [(path, 0, mtime)]。

    从最深层往上层判定：一个目录只有既没有文件、所有子目录也都在空集里，
    才算空。os.walk(topdown=False) 保证子目录先入集合。根本身跳过；
    符号链接目录不进空集（宁可漏删，不跟随链接）。
    """
    empty = set()
    out = []
    nroot = _norm(root)
    try:
        for cur, dirs, files in os.walk(root, topdown=False, followlinks=False):
            if files:
                continue
            ncur = _norm(cur)
            if ncur == nroot:
                continue
            if any(_norm(os.path.join(cur, d)) not in empty for d in dirs):
                continue
            try:
                st = os.stat(cur)
                import stat as _stat
                if _stat.S_ISLNK(st.st_mode):
                    continue
                empty.add(ncur)
                out.append((cur, 0, st.st_mtime))
                if len(out) >= _MAX_PER_ROOT:
                    break
            except Exception:
                continue
    except Exception:
        pass
    return out


def _allowed_name(key, name):
    low = name.lower()
    if low in _PROTECTED_NAMES:
        return False
    only = _ONLY_NAMES.get(key)
    if only and not any(low.startswith(x) for x in only):
        return False
    return True


def _collect(root, days, recursive, key):
    """只读收集 root 下符合保留期的文件（或空文件夹）→ [(path,size,mtime)]。

    days=0 表示只检查空文件夹；recursive=False 只看一层；
    不跟随符号链接/联接点；被占用或无权限的文件静默跳过。
    """
    if not recursive:
        if days == 0:
            return _collect_empty(root)
        out = []
        cutoff = time.time() - days * _DAY
        try:
            with os.scandir(root) as it:
                for e in it:
                    try:
                        if e.is_symlink():
                            continue
                        if e.is_file(follow_symlinks=False) and _allowed_name(key, e.name):
                            st = e.stat(follow_symlinks=False)
                            if st.st_mtime < cutoff:
                                out.append((e.path, st.st_size, st.st_mtime))
                                if len(out) >= _MAX_PER_ROOT:
                                    break
                    except Exception:
                        continue
        except Exception:
            pass
        return out

    out = []
    cutoff = time.time() - days * _DAY
    nroot = _norm(root)
    # 仅对 Firefox Profiles 根启用「只进缓存子目录」限制；
    # 其余精确写死的 Cache 路径照常递归扫描。
    sub_allow = _SUBDIRS.get(key) if os.path.basename(nroot).lower() == 'profiles' else None
    try:
        for cur, dirs, files in os.walk(root, topdown=True, followlinks=False):
            ncur = _norm(cur)
            # 不跟随目录符号链接 / NTFS 联接点
            dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(cur, d))]
            if sub_allow and ncur != nroot:
                dirs[:] = [d for d in dirs if d.lower() in sub_allow]
                if os.path.basename(cur).lower() not in sub_allow:
                    files = []
            for name in files:
                if not _allowed_name(key, name):
                    continue
                p = os.path.join(cur, name)
                try:
                    st = os.stat(p, follow_symlinks=False)
                    import stat as _stat
                    if _stat.S_ISLNK(st.st_mode):
                        continue
                    if days == 0:
                        continue
                    if st.st_mtime < cutoff:
                        out.append((p, st.st_size, st.st_mtime))
                        if len(out) >= _MAX_PER_ROOT:
                            return out
                except Exception:
                    continue
    except Exception:
        pass
    return out


def scan():
    """只读扫描所有类别 → [{key,title,note,days,items,total,size}]."""
    out = []
    for key, title, note, paths in _ROOTS:
        seen = set()
        items = []
        days = min((d for (_r, d, _rec) in paths), default=0)
        for root, d, rec in paths:
            if not root or not os.path.isdir(root):
                continue
            nroot = _norm(root)
            if nroot in seen:
                continue
            seen.add(nroot)
            if key == 'empty':
                items.extend(_collect_empty(root))
            else:
                items.extend(_collect(root, d, rec, key))
        items.sort(key=lambda x: x[1], reverse=True)
        out.append({'key': key, 'title': title, 'note': note, 'days': days,
                    'items': items, 'total': len(items),
                    'size': sum(x[1] for x in items)})
    return out


def _allowed(path):
    """路径必须落在某个白名单根目录下（大小写不敏感、规范化），且不是根目录本身。"""
    try:
        target = _norm(path)
        for _key, _title, _note, paths in _ROOTS:
            for root, _days, _rec in paths:
                if not root:
                    continue
                base = _norm(root)
                if target.startswith(base + os.sep) or target.startswith(base + '/'):
                    return True
        return False
    except Exception:
        return False


def clean(keys):
    """按勾选类别删除。keys 为类别 key 列表；只删白名单内的旧文件与真空目录。

    返回 {'deleted': n, 'dirs': n, 'bytes': b, 'failed': n, 'by_key': {...}}.
    删除前每个路径都会再过一次 _allowed()，扫描与删除双校验。
    """
    want = frozenset(keys or ())
    stat = {'deleted': 0, 'dirs': 0, 'bytes': 0, 'failed': 0, 'by_key': {}}
    roots = _roots_for()
    for key, root, days, rec in roots:
        if key not in want:
            continue
        for p, size, _mtime in _collect(root, days, rec, key):
            if not _allowed(p):
                stat['failed'] += 1
                continue
            try:
                os.remove(p)
                stat['deleted'] += 1
                stat['bytes'] += size
                stat['by_key'][key] = stat['by_key'].get(key, 0) + 1
            except Exception:
                stat['failed'] += 1
        if key == 'empty':
            for p, _size, _mtime in _collect_empty(root):
                if not _allowed(p):
                    stat['failed'] += 1
                    continue
                try:
                    os.rmdir(p)
                    stat['dirs'] += 1
                except Exception:
                    stat['failed'] += 1
    return stat


def _run_powershell(command, timeout=30):
    """无窗口执行 PowerShell，杜绝弹出黑色命令行窗口。"""
    import subprocess
    si = getattr(subprocess, 'STARTUPINFO', None)
    kw = {}
    if si is not None:
        s = si()
        s.dwFlags = getattr(subprocess, 'STARTF_USESHOWWINDOW', 1)
        s.wShowWindow = 0
        kw['startupinfo'] = s
        kw['creationflags'] = getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)
        kw['stdin'] = subprocess.DEVNULL
        kw['stdout'] = subprocess.PIPE
        kw['stderr'] = subprocess.DEVNULL
    return subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy',
                           'Bypass', '-Command', command],
                          timeout=timeout, **kw)


def recycle_count():
    """回收站项数（只读）；失败返回 -1（GUI 显示「不可用」）。"""
    try:
        r = _run_powershell(
            '$s=New-Object -ComObject Shell.Application; '
            '$b=$s.NameSpace(10); if($b){$b.Items().Count}else{0}')
        txt = (r.stdout or b'').decode('utf-8', 'replace').strip()
        return int(txt) if txt.isdigit() else -1
    except Exception:
        return -1


def empty_recycle():
    """清空回收站（仅此项；GUI 明确勾选后才调用）。成功返回 True。"""
    try:
        r = _run_powershell('Clear-RecycleBin -Force -ErrorAction SilentlyContinue')
        return r.returncode == 0
    except Exception:
        return False


def human(n):
    try:
        n = float(n)
        if n < 1024:
            return '%.0f B' % n
        for unit in ('KB', 'MB', 'GB'):
            n /= 1024
            if n < 1024 or unit == 'GB':
                return '%.1f %s' % (n, unit)
        return '%.1f GB' % n
    except Exception:
        return '0 B'
