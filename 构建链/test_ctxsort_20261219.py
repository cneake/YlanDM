# -*- coding: utf-8 -*-
"""右键二级排序菜单 + 默认自由拖动 + 顶部栏移除 的本地验收。"""
import io, os, re, glob, hashlib, subprocess, sys

BUILD = r'G:/_从坏盘救回/_重建_1.3.15'
PATCH = os.path.join(BUILD, '源码补丁')
HTML = os.path.join(BUILD, 'YlanDM/_internal/music.html')
LOCAL = r'C:/Users/Administrator/YlanDM_app/_internal/music.html'
CHAIN = os.path.join(BUILD, '构建链')
PASS = FAIL = 0

def ck(name, cond):
    global PASS, FAIL
    if cond: PASS += 1
    else: FAIL += 1; print('FAIL ' + name)

def md5(p):
    return hashlib.md5(open(p, 'rb').read()).hexdigest()

s = io.open(HTML, encoding='utf-8').read()
app = io.open(os.path.join(PATCH, 'app.py'), encoding='utf-8').read()
brand = io.open(os.path.join(PATCH, 'brand.py'), encoding='utf-8').read()
hist = io.open(os.path.join(PATCH, 'changelog.py'), encoding='utf-8').read()

# ---- 1. 顶部常驻栏彻底移除 ----
ck('骨架无 lbar_wrap', 'lbar_wrap' not in s)
ck('无 #lbar CSS', '#lbar {' not in s)
ck('无 renderListbar 函数/调用', 'renderListbar' not in s)
ck('发现页自带排序栏保留（默认/最新/最热）',
   'data-s="def"' in s and 'data-s="new"' in s and 'data-s="hot"' in s)
ck('发现页「歌单 发现好音乐」标题保留', '发现好音乐' in s)

# ---- 2. 右键二级菜单 ----
ck('二级菜单 CSS：has-sub / submenu',
   '#ylanCtxMenu .it.has-sub' in s and '#ylanCtxMenu .submenu' in s)
ck('悬停右拉 left:100%', 'left:100%' in s and
   '#ylanCtxMenu .it.has-sub:hover > .submenu' in s)
ck('addSubmenu 函数存在', 'function addSubmenu(label, items, activeIdx)' in s)
ck('歌曲行右键插入「排序」', 'addSubmenu(\'排序\'' in s)
ck('三个排序项：按时间/按类型/恢复默认', all(t in s for t in
   ("label:'按时间'", "label:'按类型'", "label:'恢复默认'")))
ck('排序项调用排序入口函数', all(t in s for t in
   ("setListSort('time')", "setListSort('type')", 'resetListSort()')))
ck('当前排序高亮（on 态）', 'idx === activeIdx' in s)
ck('靠右时给二级菜单留空间', 'menu.offsetWidth - 148' in s)
ck('右键菜单仍压掉原生英文菜单', 'ev.preventDefault();' in s and 'ylanCtxMenu' in s)

# ---- 3. 排序入口 + 默认自由拖动 ----
ck('排序入口 setListSort / resetListSort',
   'function setListSort(mode)' in s and 'function resetListSort()' in s)
ck('自由拖动是默认（localStorage 缺省 manual）',
   "localStorage.getItem('yl_list_sort') || 'manual'" in s)
ck('恢复默认 = manual + 清全部顺序',
   "state.listSort = 'manual';" in s and 'state.songOrder = {};' in s)
ck('排序偏好持久化',
   "localStorage.setItem('yl_list_sort'" in s and
   "localStorage.setItem('yl_song_order'" in s)
ck('数据层排序仍按页+歌单存', 'function listKey()' in s and
   'state.songOrder[listKey()]' in s)
ck('三处列表接排序', all(('orderedSongs(%s || [])' % n) in s for n in
   ('cur.songs', 'd.history', 'd.downloads')))
ck('拖动行默认挂 grab/draggable',
   "r.draggable = on; r.classList.toggle('grab', on);" in s and 'on = (state.listSort' in s)
ck('拖动事件委托保留', all(("document.addEventListener('%s'" % t) in s for t in
   ('dragstart', 'dragover', 'dragleave', 'drop', 'dragend')))
ck('签名防抖 + 观察器保留',
   'if (sig === _lastOrderSig) return;' in s and
   '.observe(view, { childList:true, subtree:true })' in s)
ck('无手掌光标 / 无半透明拖拽态',
   'cursor:grab' not in s and
   all(x not in s for x in ('.row.drag { opacity:.4; }',
                            '.mbitem.drag { opacity:.4; }',
                            '.plchip.drag { opacity:.4; }')))
ck('1px 淡插入线', 'inset 0 1px 0 rgba(63,149,184,.55)' in s)
ck('无 id 行不污染顺序', 'if (id) ids.push(id);' in s)

# ---- 4. 版本纪律 ----
ck('未动 Python 源码', all(k not in app for k in
   ('addSubmenu', 'setListSort', 'ctxsort')))
ck('brand.APP_VERSION 仍 1.3.24',
   re.search(r"APP_VERSION\s*=\s*['\"]1\.3\.24['\"]", brand) is not None)
ck('changelog 未新增版本', '1.3.25' not in hist and '1.3.24' in hist)
ck('两副本一致', md5(HTML) == md5(LOCAL))
ck('未生成新版本安装包', not glob.glob(os.path.join(BUILD, '**', '*1.3.2[5-9]*'), recursive=True))
ck('留有本轮备份', os.path.exists(HTML + '.bak_before_ctxsort_20261219'))

# ---- 5. 语法 + 逻辑 + 回归 ----
blocks = re.findall(r'<script[^>]*>(.*?)</script>', s, re.S)
js = os.path.join(CHAIN, 'music_html_check.js')
io.open(js, 'w', encoding='utf-8').write('\n'.join(blocks))
r = subprocess.run(['node', '--check', js], capture_output=True)
ck('整页 JS 语法 OK', r.returncode == 0)
r = subprocess.run(['node', os.path.join(CHAIN, 'js_logic_check_20261219.js'), HTML],
                   capture_output=True, text=True, encoding='utf-8')
ck('排序/拖动逻辑验收 29 PASS', r.returncode == 0 and '29 PASS / 0 FAIL' in (r.stdout or ''))
if r.returncode != 0: print((r.stdout or '') + (r.stderr or ''))
for f in ('test_music_list_sort_20261218.py', 'test_music_source_20261218.py'):
    r = subprocess.run([sys.executable, os.path.join(CHAIN, f)],
                       capture_output=True, text=True, encoding='utf-8', cwd=CHAIN)
    ck('回归 ' + f, r.returncode == 0)
    if r.returncode != 0: print((r.stdout or '')[-1500:])

print('RESULT %d PASS / %d FAIL' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
