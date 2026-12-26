# -*- coding: utf-8 -*-
"""去掉顶部常驻排列栏；排序改为右键二级菜单右拉；自由拖动作为默认行为留在播放列表。"""
import io

P = r'G:/_从坏盘救回/_重建_1.3.15/YlanDM/_internal/music.html'
s = io.open(P, encoding='utf-8', newline='').read()
CRLF = '\r\n'

def N(t):
    return t.replace('\n', CRLF)

def rep(old, new, tag):
    global s
    a, b = N(old), N(new)
    n = s.count(a)
    assert n == 1, '%s: expect 1, got %d' % (tag, n)
    s = s.replace(a, b)
    print('OK  ' + tag)

# ---- 1. 去掉顶部常驻排列栏的 CSS（保留拖动反馈样式） ----
rep('''  /* 全局排列栏：自由拖动 / 按时间 / 按类型（常驻，所有视图共用） */
  #lbar { display:flex; gap:4px; align-items:center; padding:6px 16px 4px; flex-wrap:wrap; }
  #lbar .lbl { color:#7d9a84; font-size:11px; margin-right:4px; }
  #lbar .srt { border:0; background:transparent; color:#5c7a63; cursor:pointer;
    font:12px "Microsoft YaHei"; padding:3px 10px; border-radius:12px; }
  #lbar .srt:hover { color:#2c4340; }
  #lbar .srt.on { background:#d6ecf4; color:#2b6f8c; }
''', '', '删排列栏 CSS')

# ---- 2. 一级/二级右键菜单 CSS ----
rep('''  #ylanCtxMenu .it:hover { background:#e7f4fa; color:#036785 !important; }
  #ylanCtxMenu .sep { height:1px; background:#e5edf1; margin:4px 0; }''',
'''  #ylanCtxMenu .it:hover { background:#e7f4fa; color:#036785 !important; }
  #ylanCtxMenu .sep { height:1px; background:#e5edf1; margin:4px 0; }
  /* 排序二级菜单：悬停父项向右拉出，与一级菜单同款浅色卡片 */
  #ylanCtxMenu .it.has-sub { position:relative; padding-right:26px; }
  #ylanCtxMenu .it.has-sub::after { content:'›'; position:absolute; right:9px;
    top:5px; color:#8aa8ae; font-size:15px; line-height:12px; }
  #ylanCtxMenu .submenu { display:none; position:absolute; left:100%; top:-5px;
    min-width:118px; padding:4px 0; background:#fbfdfd; border:1px solid #c9dce5;
    border-radius:6px; box-shadow:0 8px 24px rgba(18,58,72,.22); }
  #ylanCtxMenu .it.has-sub:hover > .submenu { display:block; }
  #ylanCtxMenu .submenu .it { padding:6px 14px; }
  #ylanCtxMenu .submenu .it.on { background:#e7f4fa; color:#036785 !important; }''',
'右键二级菜单 CSS')

# ---- 3. 骨架：删排列栏容器 ----
rep('''      </div>
      <div id="lbar_wrap"></div>
      <div id="view">''',
'''      </div>
      <div id="view">''',
'删骨架排列栏')

# ---- 4. setView：去掉 renderListbar 调用 ----
rep('''  _lastOrderSig = '';        // 换视图：按全局排列模式重新摆一次
  renderListbar();''',
'''  _lastOrderSig = '';        // 换视图：重新按当前排序摆一次''',
'setView 去栏')

# ---- 5. renderListbar 换成排序入口函数（供右键调用） ----
start = s.index(N('function renderListbar(){'))
end = s.index(N('// 拖动用事件委托挂在 document 上'), start)
new_fn = N('''// 排序入口：从右键二级菜单调用。自由拖动是默认（manual），
// 所以菜单里只有 按时间 / 按类型 / 恢复默认，不再有顶部常驻栏。
function setListSort(mode){
  state.listSort = mode;
  saveListPref();
  _lastOrderSig = '';
  if (state.view === 'my') renderMy();
  else syncGlobalRows();
}
function resetListSort(){
  state.listSort = 'manual';
  state.songOrder = {};             // 清掉所有视图的手动顺序
  saveListPref();
  _lastOrderSig = '';
  if (state.view === 'my') renderMy();
  else setView(state.view);         // 重新渲染 = 回到后端默认顺序
}

''')
s = s[:start] + new_fn + s[end:]
print('OK  排序入口函数')

# ---- 6. initGlobalLayout：去掉 renderListbar 调用 ----
rep('''function initGlobalLayout(){
  renderListbar();
  var view = document.getElementById('view');''',
'''function initGlobalLayout(){
  var view = document.getElementById('view');''',
'启动去栏')

# ---- 7. 右键菜单：加 addSubmenu 函数 ----
rep('''  function sep(){
    var d = document.createElement('div');
    d.className = 'sep';
    menu.appendChild(d);
  }''',
'''  function sep(){
    var d = document.createElement('div');
    d.className = 'sep';
    menu.appendChild(d);
  }
  // 二级菜单：父项悬停向右拉出；子项点击执行后收起整个菜单
  function addSubmenu(label, items, activeIdx){
    var parent = document.createElement('div');
    parent.className = 'it has-sub';
    parent.textContent = label;
    parent.addEventListener('mousedown', function(e){ e.stopPropagation(); });
    var sub = document.createElement('div');
    sub.className = 'submenu';
    for (var i = 0; i < items.length; i++) (function(it, idx){
      var e = document.createElement('div');
      e.className = 'it' + (idx === activeIdx ? ' on' : '');
      e.textContent = it.label;
      e.addEventListener('mousedown', function(ev){ ev.stopPropagation(); });
      e.addEventListener('click', function(ev){
        ev.stopPropagation(); hide();
        try { it.fn && it.fn(); } catch(err){}
      });
      sub.appendChild(e);
    })(items[i], i);
    parent.appendChild(sub);
    menu.appendChild(parent);
  }''',
'右键 addSubmenu')

# ---- 8. 右键菜单：歌曲行命中时插入「排序」二级菜单 ----
rep('''    if (row && typeof playRow === 'function' && (row.dataset.pv || row.dataset.dlu)){
      addItem('播放 / 暂停此歌曲', function(){ playRow(row); });''',
'''    if (row){
      var sortActive = state.listSort === 'time' ? 0
                     : (state.listSort === 'type' ? 1 : -1);
      addSubmenu('排序', [
        {label:'按时间', fn: function(){ setListSort('time'); }},
        {label:'按类型', fn: function(){ setListSort('type'); }},
        {label:'恢复默认', fn: function(){ resetListSort(); }}
      ], sortActive);
      sep();
    }
    if (row && typeof playRow === 'function' && (row.dataset.pv || row.dataset.dlu)){
      addItem('播放 / 暂停此歌曲', function(){ playRow(row); });''',
'歌曲行右键加排序')

# ---- 9. 菜单靠右时给二级菜单留展开空间 ----
rep('''    var x = Math.min(ev.clientX, window.innerWidth - menu.offsetWidth - 4);''',
'''    // 靠右时给「排序」二级菜单留出向右展开的空间，避免被窗口边缘裁掉
    var x = Math.min(ev.clientX, window.innerWidth - menu.offsetWidth - 148);''',
'菜单右缘留空间')

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('WROTE', P, len(s))
