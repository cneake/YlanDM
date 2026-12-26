# -*- coding: utf-8 -*-
"""本地验收：音乐列表排序（自由拖动 / 按时间 / 按类型）。

只做静态检查 + JS 语法检查，不编译、不打包、不升版本、不上线。
用法：python test_music_list_sort_20261218.py
"""
import hashlib
import io
import os
import re
import subprocess

SRC = r'G:/_从坏盘救回/_重建_1.3.15/YlanDM/_internal/music.html'
LOCAL = r'C:/Users/Administrator/YlanDM_app/_internal/music.html'
PATCH = r'G:/_从坏盘救回/_重建_1.3.15/源码补丁'
CHAIN = r'G:/_从坏盘救回/_重建_1.3.15/构建链'
P = [0]
F = [0]


def ck(name, cond, extra=''):
    if cond:
        P[0] += 1
        print('PASS', name)
    else:
        F[0] += 1
        print('FAIL', name, extra)


def read(p):
    return io.open(p, encoding='utf-8').read()


def md5(p):
    return hashlib.md5(open(p, 'rb').read()).hexdigest()


s = read(SRC)

# ---------- 1. 排序栏 ----------
ck('拖动反馈样式存在', '.row.drop-before' in s and '.row.grab' in s)
ck('排序偏好持久化', "localStorage.getItem('yl_list_sort')" in s and
   "localStorage.setItem('yl_song_order'" in s)
ck('排序改为右键二级菜单（12-19 重设）：三个入口', all(t in s for t in
   ("label:'按时间'", "label:'按类型'", "label:'恢复默认'")))
ck('排序入口函数存在', 'function setListSort(mode)' in s and 'function resetListSort()' in s)
ck('顶部常驻栏已移除', 'lbar_wrap' not in s and 'renderListbar' not in s)

# ---------- 2. 排序逻辑 ----------
ck('排序只改显示顺序不改数据', 'function orderedSongs(list)' in s and
   '(list || []).slice()' in s)
ck('按时间用添加时间/时长', 'function listTime(s)' in s and
   'listTime(y) - listTime(x)' in s)
ck('按类型用音源/扩展名', 'function listType(s)' in s and
   'localeCompare(listType(y))' in s)
ck('手动顺序按页+歌单分开存', 'function listKey()' in s and
   'state.songOrder[listKey()]' in s)
for name in ('cur.songs', 'd.history', 'd.downloads'):
    ck('列表接入排序: ' + name, 'orderedSongs(%s || [])' % name in s)

# ---------- 3. 自由拖动 ----------
ck('歌曲行可拖动（12-19 起由全局委托统一挂）',
   "r.draggable = on; r.classList.toggle('grab', on);" in s and
   "document.addEventListener('dragstart'" in s)
ck('拖完保存顺序并重绘', 'state.songOrder[listKey()] = ids' in s and
   'saveListPref();' in s and 'renderMy();' in s)
ck('我的歌单可拖动并复用后端接口', 'it.draggable = true' in s and
   "libPost('pl_order', { ids: ids })" in s)
ck('拖动有插入指示线', '.drop-before' in s and 'box.insertBefore(src, r)' in s)

# ---------- 4. JS 语法 ----------
blocks = re.findall(r'<script[^>]*>(.*?)</script>', s, re.S)
js = os.path.join(CHAIN, 'music_html_check.js')
io.open(js, 'w', encoding='utf-8').write('\n'.join(blocks))
r = subprocess.run(['node', '--check', js], capture_output=True, text=True)
ck('整页 JS 语法通过 node --check', r.returncode == 0, (r.stderr or '')[-300:])

# ---------- 5. 版本纪律 / 不碰正常底层 ----------
ck('构建副本与本机副本一致', md5(SRC) == md5(LOCAL))
_app = read(os.path.join(PATCH, 'app.py'))
ck('未改 app.py（沿用白板提示版）',
   'def _ensure_music_source_hint' in _app and 'orderedSongs' not in _app
   and 'renderListbar' not in _app)
ck('未改 brand.py', md5(os.path.join(PATCH, 'brand.py')) ==
   md5(os.path.join(PATCH, 'brand.py.bak_before_music_source_20261218')))
ck('APP_VERSION 仍是 1.3.24', "APP_VERSION = '1.3.24'" in read(os.path.join(PATCH, 'brand.py')))
ck('未生成新安装包/清单', not any(f.startswith('YlanDM_Setup_1.3.25')
   for f in os.listdir(CHAIN)))

print('\n结果: %d PASS / %d FAIL' % (P[0], F[0]))
raise SystemExit(1 if F[0] else 0)
