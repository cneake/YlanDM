# -*- coding: utf-8 -*-
"""Build the green package from the current G-drive program directory.

发布包两条硬规则（用户 2026-12-15 明确，长期有效）：
  1. 全新安装**不能带有任何用户收纳 / 用户状态数据**。旧版曾把
     user_items.json / cats_user.json / ylan_team_data 打进包，升级时
     robocopy 用包里的空 {} 覆盖用户清单 —— 表现就是「更新完桌面管理软件，
     以前收纳的图标全没了」。全新安装缺这些文件时，程序自建默认分类与
     空清单，用户自行收纳。
  2. 「网址 / 推荐网站」里的亚蓝官方入口（brand.BUILTIN_URLS /
     nn_data.BUILTIN_ITEMS 的 7 条 nn: 虚拟项）是**产品自带内容**，不是
     用户收纳，随 exe 的代码与素材一起发布，全新安装 / 未登录时照常显示。
     它们不在任何 json 里，绝不能当成「收纳」被清掉。

因此这里按**文件名**全局排除用户状态文件（不只根目录）：_internal 下
的历史残留空壳也不许进包。
"""
import os
import sys
import zipfile

root = sys.argv[1]
out = sys.argv[2]
skip_names = {'YlanDM_new.exe', 'crash.log'}
# 用户状态文件：按文件名全局排除，任何层级都不进公开包
DROP_STATE_FILES = {
    'user_items.json', 'cats_user.json', 'ui_prefs.json',
    'userdata_rev.json', 'music_lib.json', 'music_collection.json',
    'music_imported.json', 'music_sources.json', 'music_tags.json',
}
# 注意：music_boards.json（榜单定义）与 _boot_tune_backup.json（启动调优
# 备份）是程序自带资源，不是用户收纳，必须留在包里，勿加入上方排除表。
# 用户状态目录：连同内容一起排除
DROP_TOP_DIRS = {'_yal', '_settings', 'ylan_team_data', '__pycache__'}
files = []
for base, dirs, names in os.walk(root):
    rel_base = os.path.relpath(base, root).replace('\\', '/')
    top = '' if rel_base == '.' else rel_base.split('/')[0]
    if top in DROP_TOP_DIRS:
        dirs[:] = []
        continue
    dirs[:] = [d for d in dirs
               if (top + '/' + d if top else d) not in DROP_TOP_DIRS]
    for n in names:
        if n in skip_names or '.bak_' in n:
            continue
        if n in DROP_STATE_FILES:
            continue
        rel = os.path.relpath(os.path.join(base, n), root).replace('\\', '/')
        p = os.path.join(base, n)
        files.append((p, 'YlanDM/' + rel))
files.sort(key=lambda x: x[1])
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for p, arc in files:
        z.write(p, arc)
print('files', len(files), 'zip', out, os.path.getsize(out))

# 发布前自检：出现任何用户状态文件即失败，绝不产出带收纳的包
with zipfile.ZipFile(out) as z:
    bad = [n for n in z.namelist()
           if os.path.basename(n) in DROP_STATE_FILES
           or any(('/' + d + '/') in ('/' + n) for d in DROP_TOP_DIRS)]
    if bad:
        raise SystemExit('FATAL: user state files leaked into package: %r' % bad[:10])
    own = [n for n in z.namelist() if '/item_own_' in n]
    if len(own) < 7:
        raise SystemExit('FATAL: builtin Yalan URL assets missing: %d' % len(own))
print('OK: zero user-state files; builtin Yalan URL assets =', len(own))
