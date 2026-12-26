# -*- coding: utf-8 -*-
"""实测发现页'默认/最新/最热'歌单排序 + 热门精选排序按钮。"""
import io, re, subprocess, os

SRC = r'G:/_从坏盘救回/_重建_1.3.15/YlanDM/_internal/music.html'
TMP = r'G:/_从坏盘救回/_重建_1.3.15/构建链/_probe_discover_sort.html'
EDGES = [r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
         r'C:\Program Files\Microsoft\Edge\Application\msedge.exe']
EDGE = next((p for p in EDGES if os.path.exists(p)), None)

# 发现页热门精选行（带 addtime）；歌单广场按 sort 参数返回不同顺序
HOT = [
    {'soundid':'h1','title':'热门甲','addtime':'2026-01-01','playtime':100,'preview':''},
    {'soundid':'h2','title':'热门乙','addtime':'2026-03-01','playtime':200,'preview':''},
    {'soundid':'h3','title':'热门丙','addtime':'2026-02-01','playtime':300,'preview':''},
]
PL_BY_SORT = {
    'default': ['歌单默认1','歌单默认2','歌单默认3'],
    'new': ['歌单最新1','歌单最新2','歌单最新3'],
    'hot': ['歌单最热1','歌单最热2','歌单最热3'],
}

MOCK = r'''<script>
window.__reqs=[];
function j(o){return Promise.resolve({ok:true,status:200,json:function(){return Promise.resolve(o);},text:function(){return Promise.resolve(JSON.stringify(o));}});}
window.fetch=function(path,opt){
  var p=String(path); window.__reqs.push(p);
  if(p.indexOf('/api/lib/all')>=0) return j({data:{playlists:[],history:[],searches:[],downloads:[]}});
  if(p.indexOf('/api/ui/config')>=0) return j({});
  if(p.indexOf('/api/member')>=0) return j({view:{logged_in:false}});
  if(p.indexOf('/api/tags')>=0) return j([]);
  if(p.indexOf('/api/chart/boards')>=0) return j({boards:[]});
  if(p.indexOf('/api/products')>=0) return j({products:[]});
  if(p.indexOf('/api/sources')>=0) return j([]);
  if(p.indexOf('/api/collect/list')>=0) return j([]);
  if(p.indexOf('/api/builtin/playlists')>=0){
    var m=/sort=([^&]+)/.exec(p); var key=m?m[1]:'default';
    var names=(__PL[key]||__PL.default);
    return j({list:names.map(function(n,i){return {id:'p'+i,name:n,cover:'',creator:'x',trackCount:1,playCount:1};})});
  }
  if(p.indexOf('/api/sound/data/hot')>=0) return j({result:__HOT});
  return j({});
};
window.post=function(path,body){
  window.__reqs.push('POST '+path);
  if(path==='sound/data/hot') return j({result:__HOT});
  if(path==='/api/builtin/playlists'||path==='builtin/playlists'){
    var s=(body&&body.sort)||'default';
    return j({list:(__PL[s]||__PL.default).map(function(n,i){return {id:'p'+i,name:n,cover:'',creator:'x',trackCount:1,playCount:1};})});
  }
  return j({});
};
window.__HOT=__HOT_JSON__;
window.__PL=__PL_JSON__;
</script>'''.replace('__HOT_JSON__', __import__('json').dumps(HOT)).replace('__PL_JSON__', __import__('json').dumps(PL_BY_SORT))

PROBE = r'''<script>
(function(){
  var out=[];
  function A(n,c,v){out.push((c?'PASS':'FAIL')+'|'+n+'|'+v);}
  function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
  function plNames(){return Array.prototype.map.call(document.querySelectorAll('#agg_list .pl-name'),function(x){return x.textContent;}).join(',');}
  function hotIds(){return Array.prototype.map.call(document.querySelectorAll('#d_rows .hcard'),function(x){return x.dataset.id;}).join(',');}
  (async function(){
   try{
     try{localStorage.removeItem('yl_list_sort');localStorage.removeItem('yl_song_order');}catch(e){}
     await sleep(1200);  // 等发现页 mock 数据渲染（MIN_GAP 800ms）
     A('发现页已渲染歌单',plNames().length>0,plNames());
     A('发现页已渲染热门精选',hotIds().length>0,hotIds());
     var defPl=plNames();

     // 点「最新」
     var nw=document.querySelector('#sortbar .srt[data-s="new"]');
     if(nw){nw.click();await sleep(200);}
     var newPl=plNames();
     A('最新：歌单列表变化',newPl!==defPl,'默认='+defPl+' 最新='+newPl);
     A('最新：请求 sort=new',window.__reqs.some(function(x){return x.indexOf('sort=new')>=0;}),String(window.__reqs.filter(function(x){return x.indexOf('sort=') >=0;}).slice(-3)));

     // 点「最热」
     var ht=document.querySelector('#sortbar .srt[data-s="hot"]');
     if(ht){ht.click();await sleep(200);}
     var hotPl=plNames();
     A('最热：歌单列表变化',hotPl!==newPl,'最新='+newPl+' 最热='+hotPl);

     // 点回「默认」
     var df=document.querySelector('#sortbar .srt[data-s="def"]');
     if(df){df.click();await sleep(200);}
     var backPl=plNames();
     A('默认：歌单列表回到初始',backPl===defPl,'初始='+defPl+' 回默认='+backPl);

     // 热门精选：点最新后 applyDsort 应按 addtime 重排 h2,h3,h1
     var nw2=document.querySelector('#sortbar .srt[data-s="new"]');
     if(nw2){nw2.click();await sleep(250);}
     var hotAfter=hotIds();
     A('热门精选：最新按 addtime 重排 h2,h3,h1',hotAfter==='h2,h3,h1',hotAfter);
   }catch(e){ out.push('FAIL|探针自身抛错|'+e.message+' @'+(e.stack||'').split('\n')[1]); }
   var pre=document.createElement('pre');pre.id='__probe';pre.style.display='none';
   pre.textContent=out.join('\n');document.body.appendChild(pre);
 })();
})();
</script>'''

s = io.open(SRC, encoding='utf-8').read()
s = s.replace('</head>', MOCK + '</head>', 1)
s = s.replace('</body>', PROBE + '</body>', 1)
io.open(TMP, 'w', encoding='utf-8').write(s)

prof = r'G:/_从坏盘救回/_重建_1.3.15/构建链/_probe_edge_profile2'
cmd = [EDGE,'--headless=new','--disable-gpu','--no-first-run','--window-size=1440,1200',
       '--virtual-time-budget=12000','--user-data-dir='+prof,'--dump-dom','file:///'+TMP.replace('\\','/')]
r = subprocess.run(cmd, capture_output=True, timeout=180)
dom = r.stdout.decode('utf-8','replace')+r.stderr.decode('utf-8','replace')
m = re.search(r'<pre id="__probe"[^>]*>(.*?)</pre>', dom, re.S)
if not m:
    print('NO PROBE RESULT'); print('tail:',dom[-1200:])
else:
    lines=[x for x in m.group(1).splitlines() if x.strip()]
    p=sum(1 for x in lines if x.startswith('PASS')); f=sum(1 for x in lines if x.startswith('FAIL'))
    for x in lines: print(('✔ ' if x.startswith('PASS') else '✘ ')+x.split('|',1)[1] if '|' in x else x)
    print('\n通过 %d / 共 %d'%(p,p+f))
