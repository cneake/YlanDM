// 全局排列模块的纯逻辑验收：mock 一个极简 DOM，跑排序 / 签名防抖 / 拖动委托。
const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
const a = html.indexOf('// ===== 全局排列');
const b = html.indexOf('// 中间歌单列（三栏）');
if (a < 0 || b < 0) throw new Error('全局排列模块边界找不到');
const code = html.slice(a, b);

let PASS = 0, FAIL = 0;
function ck(name, cond){ if (cond){ PASS++; } else { FAIL++; console.log('FAIL ' + name); } }

// ---------- 极简 DOM ----------
const handlers = {};
let currentView = null;
global.localStorage = {
  _d: {},
  getItem(k){ return Object.prototype.hasOwnProperty.call(this._d, k) ? this._d[k] : null; },
  setItem(k, v){ this._d[k] = String(v); }
};
global.state = { view: 'my', my: { tab: 'pl', pid: 'p1' }, cur: '' };
global.renderMy = function(){ global.__renderMyCalls = (global.__renderMyCalls || 0) + 1; };
function matches(el, sel){
  return sel.split(',').map(x => x.trim()).some(one => {
    if (one === '.row') return el._cl.has('row');
    if (one === '.rows-box') return el._cl.has('rows-box');
    if (one === '.row.drop-before') return el._cl.has('row') && el._cl.has('drop-before');
    if (one === 'button.more') return el.tag === 'button' && el._cl.has('more');
    if (one === '.col.dur') return el._cl.has('dur');
    if (one === '#my_box') return el.id === 'my_box';
    if (one === '.srt') return el._cl.has('srt');
    return false;
  });
}
class El {
  constructor(tag, cls, id){
    this.tag = tag || 'div'; this.id = id || '';
    this._cl = new Set(String(cls || '').split(/\s+/).filter(Boolean));
    this.dataset = {}; this.children = []; this.parentNode = null;
    this.draggable = false; this.textContent = '';
    const self = this;
    this.classList = {
      add(c){ self._cl.add(c); }, remove(c){ self._cl.delete(c); },
      contains(c){ return self._cl.has(c); },
      toggle(c, on){ if (on === undefined) on = !self._cl.has(c);
                     if (on) self._cl.add(c); else self._cl.delete(c); return on; }
    };
  }
  get className(){ return [...this._cl].join(' '); }
  set innerHTML(v){ this.children = []; }
  descendants(){
    let out = [];
    for (const c of this.children){ out.push(c); out = out.concat(c.descendants()); }
    return out;
  }
  querySelectorAll(sel){ return this.descendants().filter(x => matches(x, sel)); }
  querySelector(sel){ return this.querySelectorAll(sel)[0] || null; }
  appendChild(n){ if (n.parentNode) n.parentNode.removeChild(n);
                  n.parentNode = this; this.children.push(n); return n; }
  removeChild(n){ const i = this.children.indexOf(n);
                  if (i >= 0) this.children.splice(i, 1); n.parentNode = null; }
  insertBefore(n, ref){
    if (n.parentNode) n.parentNode.removeChild(n);
    const i = ref ? this.children.indexOf(ref) : -1;
    if (i < 0) this.children.push(n); else this.children.splice(i, 0, n);
    n.parentNode = this; return n;
  }
  contains(n){ return n === this || this.descendants().indexOf(n) >= 0; }
  closest(sel){
    let p = this;
    while (p){ if (matches(p, sel)) return p; p = p.parentNode; }
    return null;
  }
}
function row(id, opt){
  const r = new El('div', 'row');
  r.dataset.id = id;
  Object.assign(r.dataset, (opt && opt.data) || {});
  if (opt && opt.dur){
    const d = new El('span', 'col dur'); d.textContent = opt.dur; r.appendChild(d);
  }
  return r;
}
global.document = {
  addEventListener(t, f){ (handlers[t] = handlers[t] || []).push(f); },
  querySelectorAll(sel){ return currentView ? currentView.querySelectorAll(sel) : []; },
  getElementById(id){
    if (id === 'v_' + state.view) return currentView;
    if (id === 'view') return currentView;
    return null;
  }
};
function fire(type, ev){
  (handlers[type] || []).forEach(f => f(Object.assign({
    target: null, preventDefault(){}, dataTransfer: {
      effectAllowed: '', setData(){}
    }
  }, ev)));
}

// ---------- 装载模块 ----------
eval(code);
ck('全局排列模块装载成功', typeof applyGlobalOrder === 'function');
ck('拖动委托挂在 document 上（dragstart/dragover/drop/dragend）',
   ['dragstart','dragover','drop','dragend'].every(t => (handlers[t] || []).length === 1));

// ---------- 数据层 orderedSongs ----------
const songs = [
  {id:'a', name:'a.mp3', plat:'qq',    t:100},
  {id:'b', name:'b.flac', plat:'wy',   t:300},
  {id:'c', name:'c.mp3', plat:'qq',    t:200}
];
state.listSort = 'time';
ck('按时间：数据层降序', orderedSongs(songs).map(x => x.id).join(',') === 'b,c,a');
state.listSort = 'type';
ck('按类型：同类型内按时间', orderedSongs(songs).map(x => x.id).join(',') === 'c,a,b');
state.listSort = 'manual';
state.songOrder[listKey()] = ['c','a'];
ck('自由拖动：已排的在前、新的在后', orderedSongs(songs).map(x => x.id).join(',') === 'c,a,b');
ck('orderedSongs 不改原数组', songs.map(x => x.id).join(',') === 'a,b,c');
ck('listKey 全局：我的页=tab|pid', listKey() === 'pl|p1');
state.view = 'chart';
ck('listKey 全局：其它页=view|', listKey() === 'chart|');
// ---------- DOM 层 applyGlobalOrder ----------
// 12-19 实测修复：我的页由数据层 orderedSongs 排序，DOM 层跳过（避免字段错配）；
// DOM 重排现在只针对其它视图，这里用 chart 造场景。
state.view = 'chart';
currentView = new El('div', 'vw');
const box = new El('div', 'rows-box', 'my_box'); currentView.appendChild(box);
const rows = [
  row('a', {data:{at:'2024-01-01 12:00', pv:'/x/a.mp3'}, dur:'1:10'}),
  row('b', {data:{at:'2025-06-02 08:00', pv:'/x/b.flac'}, dur:'3:20'}),
  row('c', {data:{at:'2023-03-03 09:00', pv:'/x/c.mp3'}, dur:'2:00'})
];
rows.forEach(r => box.appendChild(r));
const more = new El('button', 'more'); box.appendChild(more);
function ids(){ return box.querySelectorAll('.row').map(r => r.dataset.id).join(','); }

ck('globalRowBox 找到行容器', globalRowBox() === box);
ck('rowTime 读 addtime', rowTime(rows[0]) === 20240101 && rowTime(rows[2]) === 20230303);
ck('rowType 读扩展名', rowType(rows[0]) === 'mp3' && rowType(rows[1]) === 'flac');
ck('初始顺序', ids() === 'a,b,c');

state.listSort = 'time'; _lastOrderSig = ''; applyGlobalOrder();
ck('全局按时间重排 DOM', ids() === 'b,a,c');
ck('加载更多按钮始终在最后', box.children[box.children.length - 1] === more);
const sigAfter = _lastOrderSig;
applyGlobalOrder();
ck('签名防抖：顺序不变时不再动 DOM', _lastOrderSig === sigAfter);

state.listSort = 'type'; _lastOrderSig = ''; applyGlobalOrder();
ck('全局按类型重排 DOM（按扩展名分组，组内按时间）', ids() === 'b,a,c');

state.listSort = 'manual'; state.songOrder[listKey()] = ['c','a'];
_lastOrderSig = ''; applyGlobalOrder();
ck('自由拖动顺序应用到 DOM', ids() === 'c,a,b');
ck('同步 grab / draggable（全局所有行）', (function(){
  syncGlobalRows();
  return box.querySelectorAll('.row').every(r => r.draggable && r.classList.contains('grab'));
})());
state.listSort = 'time'; syncGlobalRows();
ck('切到排序模式后取消拖动属性', box.querySelectorAll('.row').every(r => !r.draggable));

// ---------- 拖动委托 ----------
state.listSort = 'manual'; _lastOrderSig = ''; syncGlobalRows();
const src = box.querySelectorAll('.row')[0];   // c
const dst = box.querySelectorAll('.row')[2];   // b
fire('dragstart', {target: src});
ck('dragstart 记录源行', state.dragRow === src && src.classList.contains('drag'));
fire('dragover', {target: dst});
ck('dragover 标插入线', dst.classList.contains('drop-before'));
fire('drop', {target: dst});
ck('drop 后清除插入线', box.querySelectorAll('.row.drop-before').length === 0);
ck('drop 把源行插到目标前', (function(){
  const a = box.querySelectorAll('.row');
  return a.indexOf(src) + 1 === a.indexOf(dst);
})());
ck('drop 保存全局顺序', state.songOrder[listKey()].join(',') === ids());
ck('drop 落盘 localStorage', JSON.parse(localStorage.getItem('yl_song_order'))[listKey()].join(',') === ids());
fire('dragend', {});
ck('dragend 清理状态', state.dragRow === null && !src.classList.contains('drag'));

// 非拖动模式不应触发委托
state.listSort = 'time'; syncGlobalRows(); const before = ids();
fire('dragstart', {target: box.querySelectorAll('.row')[0]});
ck('按时间模式下不进入拖动', state.dragRow === null);
ck('按时间模式下顺序不受拖动影响', ids() === before);

// 自己补齐的边界：没有 id 的行不应把空串写进顺序，污染排序
state.listSort = 'manual'; _lastOrderSig = ''; syncGlobalRows();
box.insertBefore(row(''), more);
saveOrderFromDom(box);
ck('无 id 的行不写进顺序',
   state.songOrder[listKey()].every(x => x !== '') &&
   state.songOrder[listKey()].join(',') ===
     box.querySelectorAll('.row').map(r => r.dataset.id).filter(Boolean).join(','));

console.log('JS_LOGIC ' + PASS + ' PASS / ' + FAIL + ' FAIL');
process.exit(FAIL ? 1 : 0);
