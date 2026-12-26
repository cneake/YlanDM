# -*- coding: utf-8 -*-
"""把「手动拖动」升级为全局布置的「自由拖动」：一条常驻排列栏 + 一套事件委托。
只改 music.html，不动 app.py / PYZ / exe / 版本号 / 清单。
"""
import io, sys

P = r'G:/_从坏盘救回/_重建_1.3.15/YlanDM/_internal/music.html'
s = io.open(P, encoding='utf-8', newline='').read()
CRLF = '\r\n'

def norm(t):
    return t.replace('\n', CRLF)

def rep(old, new, tag):
    global s
    a, b = norm(old), norm(new)
    n = s.count(a)
    assert n == 1, '%s: expect 1 occurrence, got %d' % (tag, n)
    s = s.replace(a, b)
    print('OK  ' + tag)

# ---------- 1. CSS 注释 / 全局栏留白 ----------
rep(
'''  /* 音乐列表排序：手动拖动 / 按时间 / 按类型（与发现页排序栏同款样式） */
  #lbar { display:flex; gap:4px; align-items:center; padding:6px 12px 2px; flex-wrap:wrap; }''',
'''  /* 全局排列栏：自由拖动 / 按时间 / 按类型（常驻，所有视图共用） */
  #lbar { display:flex; gap:4px; align-items:center; padding:6px 16px 4px; flex-wrap:wrap; }''',
'CSS 全局排列栏')

# ---------- 2. 骨架：topbar 下常驻排列栏 ----------
rep(
'''        <span id="vtitle">发现</span>
      </div>
      <div id="view">''',
'''        <span id="vtitle">发现</span>
      </div>
      <div id="lbar_wrap"></div>
      <div id="view">''',
'页面骨架插入全局栏')

# ---------- 3. showMy 不再局部创建排列栏 ----------
rep(
'''    box.innerHTML = '<div id="mem_card"></div><div id="my_tabs"></div>'
                  + '<div id="lbar_wrap"></div><div id="my_box"></div>';''',
'''    box.innerHTML = '<div id="mem_card"></div><div id="my_tabs"></div>'
                  + '<div id="my_box"></div>';''',
'showMy 去掉局部栏')

# ---------- 4. setView：换视图重置排列签名并重绘全局栏 ----------
rep(
'''  syncMidbar();  // 三栏：只在「我的/歌单详情」显示中间列
  stopLxPoll();''',
'''  syncMidbar();  // 三栏：只在「我的/歌单详情」显示中间列
  stopLxPoll();
  _lastOrderSig = '';        // 换视图：按全局排列模式重新摆一次
  renderListbar();''',
'setView 接全局排列')

# ---------- 5. 排序模块整体替换为全局实现 ----------
old_block = s[s.index(norm('// ===== 音乐列表排序：手动(自由拖动) / 按时间 / 按类型 =====')):
              s.index(norm('// 中间歌单列（三栏）：和老 plbar 的 chip 共用同一份 state.my.data。'))]

new_block = norm('''// ===== 全局排列：自由拖动 / 按时间 / 按类型 / 恢复默认 =====
// 全局布置：一条常驻排列栏 + 一套挂在 document 上的事件委托 + 一个观察器，
// 覆盖所有视图里（含异步追加）的 .row，不再按页面各写一份。
// 只改显示顺序，不改音乐库数据；偏好与手动顺序存 localStorage。
state.listSort = (function(){
  try { return localStorage.getItem('yl_list_sort') || 'manual'; } catch(e){ return 'manual'; }
})();
state.songOrder = (function(){
  try { return JSON.parse(localStorage.getItem('yl_song_order') || '{}') || {}; }
  catch(e){ return {}; }
})();
state.dragRow = null;
state.dragPl = '';

function saveListPref(){
  try {
    localStorage.setItem('yl_list_sort', state.listSort);
    localStorage.setItem('yl_song_order', JSON.stringify(state.songOrder));
  } catch(e){}
}
// 「我的」按页 + 歌单分开存；其它视图按视图名存。全局共用同一份配置。
function listKey(){
  return (state.view === 'my' ? state.my.tab : state.view)
       + '|' + (state.my.pid || '');
}
function listTime(s){ return +(s && (s.t || s.time || s.add_time || s.duration)) || 0; }
function listType(s){
  if (!s) return '';
  return s.plat || s.source || String(s.id || '').split(':')[0] ||
         (/\\.(\\w+)$/.exec(s.name || '') || ['',''])[1].toLowerCase();
}
// 数据层排序（「我的」页 renderMy 用）：返回排好序的新数组，不改后端数据
function orderedSongs(list){
  var a = (list || []).slice(), mode = state.listSort, i;
  if (mode === 'manual'){
    var ord = state.songOrder[listKey()] || [], pos = {};
    for (i = 0; i < ord.length; i++) pos[ord[i]] = i;
    var known = [], rest = [];
    a.forEach(function(s){ (s && pos[s.id] !== undefined ? known : rest).push(s); });
    known.sort(function(x, y){ return pos[x.id] - pos[y.id]; });
    return known.concat(rest);
  }
  if (mode === 'time') return a.sort(function(x, y){ return listTime(y) - listTime(x); });
  if (mode === 'type') return a.sort(function(x, y){
    var c = listType(x).localeCompare(listType(y));
    return c || (listTime(y) - listTime(x));
  });
  return a;
}

// ---- 全局 DOM 层：任何视图、任何异步追加的行都自动纳入 ----
function globalRowBox(){
  var v = document.getElementById('v_' + state.view);
  if (!v) return null;
  var boxes = v.querySelectorAll('.rows-box, #my_box'), best = null, n = 0;
  for (var i = 0; i < boxes.length; i++){
    var c = boxes[i].querySelectorAll('.row').length;
    if (c > n){ n = c; best = boxes[i]; }
  }
  return best;
}
function rowTime(r){
  var m = /(\\d{4})-(\\d{2})-(\\d{2})/.exec(r.dataset.at || '');
  if (m) return +(m[1] + m[2] + m[3]);
  var d = r.querySelector('.col.dur'), t = d ? d.textContent.trim() : '';
  var mm = /^(\\d+):(\\d+)$/.exec(t);
  return mm ? (+mm[1]) * 60 + (+mm[2]) : 0;
}
function rowType(r){
  var id = r.dataset.id || '', pre = id.split(':')[0];
  if (pre && pre !== id) return pre;
  var ext = /\\.(\\w+)(?:\\?|$)/.exec(r.dataset.pv || '');
  return (ext ? ext[1] : (r.dataset.dlsrc || r.dataset.cs || '')).toLowerCase();
}
function clearDropMarks(){
  document.querySelectorAll('.row.drop-before').forEach(function(x){
    x.classList.remove('drop-before'); });
}
function saveOrderFromDom(box){
  if (!box) return;
  var ids = [];
  box.querySelectorAll('.row').forEach(function(r){ ids.push(r.dataset.id || ''); });
  state.songOrder[listKey()] = ids;
  saveListPref();
  if (state.view === 'my'){ _lastOrderSig = ''; renderMy(); }
}
var _lastOrderSig = '';
function applyGlobalOrder(){
  var box = globalRowBox(); if (!box) return;
  var rows = Array.prototype.slice.call(box.querySelectorAll('.row'));
  if (!rows.length) return;
  var mode = state.listSort, target = rows.slice(), i;
  if (mode === 'manual'){
    var ord = state.songOrder[listKey()] || [], pos = {};
    for (i = 0; i < ord.length; i++) if (pos[ord[i]] === undefined) pos[ord[i]] = i;
    var known = [], rest = [];
    target.forEach(function(r){ (pos[r.dataset.id || ''] !== undefined ? known : rest).push(r); });
    known.sort(function(a, b){ return pos[a.dataset.id || ''] - pos[b.dataset.id || '']; });
    target = known.concat(rest);
  } else if (mode === 'time'){
    target.sort(function(a, b){ return rowTime(b) - rowTime(a); });
  } else if (mode === 'type'){
    target.sort(function(a, b){
      return rowType(a).localeCompare(rowType(b)) || (rowTime(b) - rowTime(a)); });
  }
  var sig = mode + '|' + target.map(function(r){ return r.dataset.id || ''; }).join(',');
  if (sig === _lastOrderSig) return;      // 已排好：避免观察器反复重排
  _lastOrderSig = sig;
  var more = box.querySelector('button.more');
  for (i = 0; i < target.length; i++) box.insertBefore(target[i], more || null);
}
function syncGlobalRows(){
  var v = document.getElementById('v_' + state.view); if (!v) return;
  var on = (state.listSort === 'manual');
  v.querySelectorAll('.row').forEach(function(r){
    r.draggable = on; r.classList.toggle('grab', on);
  });
  applyGlobalOrder();
}
function renderListbar(){
  var bar = document.getElementById('lbar_wrap');
  if (!bar) return;
  bar.innerHTML = '<div id="lbar"><span class="lbl">排列</span>'
    + '<button class="srt" data-ls="manual" title="按住任意一首歌拖到别的位置，全局列表都能拖">自由拖动</button>'
    + '<button class="srt" data-ls="time" title="按添加时间 / 时长排列">按时间</button>'
    + '<button class="srt" data-ls="type" title="按音源 / 文件类型排列">按类型</button>'
    + '<button class="srt" data-ls="reset" title="清掉手动顺序，回到默认排列">恢复默认</button></div>';
  var bs = bar.querySelectorAll('.srt');
  for (var i = 0; i < bs.length; i++) (function(b){
    if (b.dataset.ls !== 'reset')
      b.classList.toggle('on', b.dataset.ls === state.listSort);
    b.onclick = function(){
      if (b.dataset.ls === 'reset'){
        state.listSort = 'manual';
        state.songOrder = {};             // 全局恢复默认：清掉所有视图的手动顺序
        saveListPref();
        _lastOrderSig = '';
        renderListbar();
        setView(state.view);              // 重新渲染 = 回到后端默认顺序
        return;
      }
      state.listSort = b.dataset.ls;
      saveListPref();
      _lastOrderSig = '';
      renderListbar();
      if (state.view === 'my') renderMy();
      else syncGlobalRows();
    };
  })(bs[i]);
}

// 拖动用事件委托挂在 document 上：动态追加的行不用逐个绑定，全局生效。
function _dragRowOf(ev){
  var t = ev.target;
  return (t && t.closest) ? t.closest('.row') : null;
}
function _sameBox(a, b){
  var box = globalRowBox();
  return !!box && box.contains(a) && box.contains(b);
}
document.addEventListener('dragstart', function(ev){
  var r = _dragRowOf(ev);
  if (state.listSort !== 'manual' || !r || !r.classList.contains('grab')) return;
  state.dragRow = r; r.classList.add('drag');
  try { ev.dataTransfer.effectAllowed = 'move';
        ev.dataTransfer.setData('text/plain', r.dataset.id || ''); } catch(e){}
}, true);
document.addEventListener('dragover', function(ev){
  var r = _dragRowOf(ev);
  if (state.listSort !== 'manual' || !state.dragRow || !r
      || r === state.dragRow || !_sameBox(state.dragRow, r)) return;
  ev.preventDefault();
  clearDropMarks(); r.classList.add('drop-before');
}, true);
document.addEventListener('dragleave', function(ev){
  var r = _dragRowOf(ev); if (r) r.classList.remove('drop-before');
}, true);
document.addEventListener('drop', function(ev){
  var r = _dragRowOf(ev), src = state.dragRow;
  if (!src || !r || !_sameBox(src, r)) return;
  ev.preventDefault();
  clearDropMarks();
  var box = r.parentNode;
  if (src !== r && box) box.insertBefore(src, r);
  state.dragRow = null;
  saveOrderFromDom(box);
  applyGlobalOrder();
}, true);
document.addEventListener('dragend', function(){
  if (state.dragRow) state.dragRow.classList.remove('drag');
  state.dragRow = null; clearDropMarks();
}, true);

var _layoutTimer = null;
function initGlobalLayout(){
  renderListbar();
  var view = document.getElementById('view');
  if (view && window.MutationObserver){
    new MutationObserver(function(){
      clearTimeout(_layoutTimer);
      _layoutTimer = setTimeout(syncGlobalRows, 50);
    }).observe(view, { childList:true, subtree:true });
  }
  syncGlobalRows();
}

''')
assert s.count(old_block) == 1, '排序模块块不唯一'
s = s.replace(old_block, new_block)
print('OK  排序模块 → 全局实现')

# ---------- 6. libRow 局部拖动交给全局委托 ----------
start = s.index(norm('  // 手动模式：按住这一行拖到别的位置即可改顺序（只改显示顺序，不动音乐库数据）'))
end = s.index(norm('  var sub = s.album || platName(s.plat) || \'\';'), start)
s = s[:start] + norm('  // 自由拖动由全局事件委托接管（initGlobalLayout），这里不再单独绑定。\n') + s[end:]
print('OK  libRow 去掉局部拖动')

# ---------- 7. renderMy 不再局部重绘全局栏 ----------
rep(
'''  bindLibTransfer();
  renderListbar();''',
'''  bindLibTransfer();''',
'renderMy 去掉局部栏重绘')

# ---------- 8. 启动入口 ----------
rep(
'''  var offline = new URLSearchParams(location.search).get('offline') === '1';
  offlineMode = offline;
  if (offline){''',
'''  var offline = new URLSearchParams(location.search).get('offline') === '1';
  offlineMode = offline;
  initGlobalLayout();        // 全局排列栏 + 观察器，先于首次 setView 装好
  if (offline){''',
'启动调用 initGlobalLayout')

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('WROTE', P, len(s))
