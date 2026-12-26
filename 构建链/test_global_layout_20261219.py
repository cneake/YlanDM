# -*- coding: utf-8 -*-
"""「手动拖动 → 自由拖动，全局布置」本地验收（静态结构 + 版本纪律 + 调用逻辑验收）。"""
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

# ---- 当前方案（08:32 起）：顶部常驻栏已移除，排序进右键二级菜单 ----
ck('顶部常驻栏已移除', 'lbar_wrap' not in s and 'renderListbar' not in s)
ck('showMy 不再局部创建排列栏',
   "box.innerHTML = '<div id=\"mem_card\"></div><div id=\"my_tabs\"></div>'\n                  + '<div id=\"my_box\"></div>';" in s)
ck('右键二级菜单三项排序', all(t in s for t in
   ("label:'按时间'", "label:'按类型'", "label:'恢复默认'")))
ck('排序入口函数存在', 'function setListSort(mode)' in s and 'function resetListSort()' in s)
ck('自由拖动是默认（manual）', "getItem('yl_list_sort') || 'manual'" in s)
ck('不再出现「手动拖动」文案', '手动拖动' not in s)
ck('拖动标记 CSS 保留', '.row.grab { cursor:default; }' in s)
ck('无手掌光标（用户明确不喜欢）',
   'cursor:grab' not in s and 'cursor:grabbing' not in s and
   '.mbitem.grab { cursor:default; }' in s)
ck('去掉光标不影响拖动标记', "r.classList.toggle('grab', on);" in s)
# 按用户偏好自定的一套拖动反馈：克制、不显眼、与主窗图标拖拽一致
ck('不做半透明拖拽态（行 / 歌单列 / 老歌单标签统一）',
   all(x not in s for x in ('.row.drag { opacity:.4; }',
                            '.mbitem.drag { opacity:.4; }',
                            '.plchip.drag { opacity:.4; }')))
ck('不再有 2px 粗蓝插入线', 'box-shadow:0 -2px 0 #3f95b8' not in s)
ck('落点只给 1px 淡插入线', 'inset 0 1px 0 rgba(63,149,184,.55)' in s)
ck('拖动行只轻微高亮', '.row.drag, .row.drag:hover { background:#eef7fb; }' in s)
ck('拖动反馈放在 hover 之后不被盖掉',
   s.index('.row:hover { background:#f7fdf8') < s.index('.row.drag, .row.drag:hover'))
ck('无 id 的行不污染顺序', 'if (id) ids.push(id);' in s)
ck('右键子菜单可悬停右拉', '.it.has-sub:hover > .submenu { display:block; }' in s)

# ---- 全局作用范围 ----
ck('setView 换视图时重置排列签名',
   "_lastOrderSig = '';        // 换视图：重新按当前排序摆一次" in s)
ck('启动入口安装全局布局', 'initGlobalLayout();        // 全局排列栏 + 观察器，先于首次 setView 装好' in s)
ck('MutationObserver 观察整个 #view',
   '.observe(view, { childList:true, subtree:true })' in s)
for t in ('dragstart', 'dragover', 'dragleave', 'drop', 'dragend'):
    ck('拖动委托挂 document：' + t, "document.addEventListener('%s'" % t in s)
ck('renderMy 不再局部重绘全局栏',
   'bindLibTransfer();\n  renderListbar();' not in s)
ck('libRow 局部拖动已交给全局委托',
   '自由拖动由全局事件委托接管（initGlobalLayout）' in s and
   '  // 手动模式：按住这一行拖到别的位置' not in s)
ck('三个「我的」列表仍接数据层排序', all(x in s for x in (
   'orderedSongs(cur.songs || [])', 'orderedSongs(d.history || [])',
   'orderedSongs(d.downloads || [])')) and 'function orderedSongs(list)' in s)
ck('中间歌单列拖动（后端 pl_order）保留', "libPost('pl_order'" in s)
ck('globalRowBox 覆盖所有视图行容器', "querySelectorAll('.rows-box, #my_box')" in s)
ck('syncGlobalRows 给全局行统一挂/摘拖动属性', 'r.draggable = on; r.classList.toggle(\'grab\', on);' in s)
ck('恢复默认清所有视图顺序并重载当前视图',
   'state.songOrder = {};' in s and 'setView(state.view);' in s)
ck('listKey 全局稳定（其它视图不带残留歌单 id）',
   "if (state.view === 'my') return state.my.tab + '|' + (state.my.pid || '');" in s)
ck('签名防抖避免观察器反复重排', 'if (sig === _lastOrderSig) return;' in s)
ck('加载更多按钮始终留在最后', "var more = box.querySelector('button.more');" in s)
ck('dragend 用类名兜底清理拖动态', "document.querySelectorAll('.row.drag')" in s)

# ---- 版本纪律 ----
ck('未动 Python 源码（无全局布局痕迹）',
   all(k not in app for k in ('initGlobalLayout', 'globalRowBox', '_lastOrderSig')))
ck('brand.APP_VERSION 仍为 1.3.24', re.search(r"APP_VERSION\s*=\s*['\"]1\.3\.24['\"]", brand) is not None)
ck('changelog 未新增版本条目', '1.3.25' not in hist and '1.3.24' in hist)
ck('两副本 music.html 完全一致', md5(HTML) == md5(LOCAL))
newpkg = [p for p in glob.glob(os.path.join(BUILD, '**', '*Setup*1.3.2[5-9]*'), recursive=True)]
ck('未生成新版本安装包/清单', not newpkg)
ck('构建副本留有本轮备份', os.path.exists(HTML + '.bak_before_global_layout_20261219'))
ck('本机副本留有本轮备份', os.path.exists(LOCAL + '.bak_before_global_layout_20261219'))

# ---- 语法 + 逻辑验收 ----
blocks = re.findall(r'<script[^>]*>(.*?)</script>', s, re.S)
js = os.path.join(CHAIN, 'music_html_check.js')
io.open(js, 'w', encoding='utf-8').write('\n'.join(blocks))
r = subprocess.run(['node', '--check', js], capture_output=True)
ck('整页 JS 语法 OK（node --check）', r.returncode == 0)
r = subprocess.run(['node', os.path.join(CHAIN, 'js_logic_check_20261219.js'), HTML],
                   capture_output=True, text=True, encoding='utf-8')
ck('全局排列逻辑验收 29 PASS', r.returncode == 0 and '29 PASS / 0 FAIL' in (r.stdout or ''))
if r.returncode != 0: print((r.stdout or '') + (r.stderr or ''))
r = subprocess.run([sys.executable, os.path.join(CHAIN, 'test_music_list_sort_20261218.py')],
                   capture_output=True, text=True, encoding='utf-8', cwd=CHAIN)
ck('上一轮列表排序验收仍通过', r.returncode == 0)
r = subprocess.run([sys.executable, os.path.join(CHAIN, 'test_music_source_20261218.py')],
                   capture_output=True, text=True, encoding='utf-8', cwd=CHAIN)
ck('上一轮音源/白板提示验收仍通过', r.returncode == 0)

print('RESULT %d PASS / %d FAIL' % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
