# -*- coding: utf-8 -*-
"""实测音乐页两处'默认排序'是否生效。不改源文件，生成副本注入 mock 后端 + 探针。"""
import io, re, subprocess, os, glob

SRC = r'G:/_从坏盘救回/_重建_1.3.15/YlanDM/_internal/music.html'
TMP = r'G:/_从坏盘救回/_重建_1.3.15/构建链/_probe_default_sort.html'
EDGES = [
    r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
    r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
]
EDGE = next((p for p in EDGES if os.path.exists(p)), None)
assert EDGE, 'Edge 未找到'

MOCK = r'''<script>
window.__reqs=[];
window.fetch=function(path,opt){
  var p=String(path); window.__reqs.push(p);
  function j(o){return Promise.resolve({ok:true,status:200,json:function(){return Promise.resolve(o);},text:function(){return Promise.resolve(JSON.stringify(o));}});}
  if(p.indexOf('/api/lib/all')>=0) return j({data:{playlists:[{id:'p1',name:'测试歌单',songs:[
    {id:'s1',name:'歌A',t:100,plat:'netease',duration:200},
    {id:'s2',name:'歌B',t:300,plat:'qq',duration:100},
    {id:'s3',name:'歌C',t:200,plat:'netease',duration:300}
  ]}],history:[],searches:[],downloads:[]}});
  if(p.indexOf('/api/ui/config')>=0) return j({});
  if(p.indexOf('/api/member')>=0) return j({view:{logged_in:false}});
  if(p.indexOf('/api/builtin/playlists')>=0) return j({list:[]});
  if(p.indexOf('/api/tags')>=0) return j([]);
  if(p.indexOf('/api/chart/boards')>=0) return j({boards:[]});
  if(p.indexOf('/api/products')>=0) return j({products:[]});
  if(p.indexOf('/api/sources')>=0) return j([]);
  if(p.indexOf('/api/collect/list')>=0) return j([]);
  return j({});
};
</script>'''

PROBE = r'''<script>
(function(){
  var out=[];
  function A(n,c,v){out.push((c?'PASS':'FAIL')+'|'+n+'|'+v);}
  function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
  function ids(){return Array.prototype.map.call(document.querySelectorAll('#my_box .row'),function(r){return r.dataset.id;}).join(',');}
  function fire(el,type,dt){el.dispatchEvent(new DragEvent(type,{bubbles:true,cancelable:true,dataTransfer:dt}));}
  function clickReset(){
    var row=document.querySelector('#my_box .row');
    if(!row) return false;
    row.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true}));
    var menu=document.getElementById('ylanCtxMenu');
    if(!menu) return false;
    var subs=menu.querySelectorAll('.submenu .it'), r=null;
    for(var i=0;i<subs.length;i++) if(subs[i].textContent.indexOf('恢复默认')>=0) r=subs[i];
    if(!r) return false;
    r.click(); return true;
  }
  (async function(){
   try{
     try{localStorage.removeItem('yl_list_sort');localStorage.removeItem('yl_song_order');}catch(e){}
     await sleep(300);
     setView('my');
     await sleep(400);
     var n0=document.querySelectorAll('#my_box .row').length;
     A('我的页渲染出3行',n0===3,'rows='+n0);
     var init=ids();
     A('初始默认顺序 s1,s2,s3',init==='s1,s2,s3',init);

     setListSort('time');
     await sleep(150);
     var t1=ids();
     var dataOrder=orderedSongs(state.my.data.playlists[0].songs).map(function(x){return x.id;}).join(',');
     A('按时间：数据层顺序',dataOrder==='s2,s3,s1',dataOrder);
     A('按时间：DOM层顺序=数据层',t1===dataOrder,'DOM='+t1+' 数据='+dataOrder);

     var row=document.querySelector('#my_box .row');
     row.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true}));
     var menu=document.getElementById('ylanCtxMenu');
     var mt=menu?menu.textContent.replace(/\s+/g,''):'';
     A('右键菜单含排序子菜单',/排序/.test(mt)&&/恢复默认/.test(mt),mt.slice(0,80));
     var subs=menu?menu.querySelectorAll('.submenu .it'):[];
     A('子菜单三项',subs.length===3,'n='+subs.length);

     var okReset=clickReset(); await sleep(250);
     A('恢复默认项可点击',okReset,String(okReset));
     var r1=ids();
     A('恢复默认后回到 s1,s2,s3',r1==='s1,s2,s3',r1);

     // 拖动场景：把第3行拖到第1行前
     var rows=document.querySelectorAll('#my_box .row');
     var dt=new DataTransfer();
     fire(rows[2],'dragstart',dt);
     fire(rows[0],'dragover',dt);
     fire(rows[0],'drop',dt);
     fire(rows[2],'dragend',dt);
     await sleep(250);
     var d1=ids();
     A('拖动后顺序改变',d1!=='s1,s2,s3',d1);

     var okReset2=clickReset(); await sleep(250);
     A('拖动后恢复默认可点击',okReset2,String(okReset2));
     var r2=ids();
     A('拖动后恢复默认回到 s1,s2,s3',r2==='s1,s2,s3',r2);

     // 发现页默认按钮
     setView('discover'); await sleep(300);
     var sb=document.querySelector('#sortbar .srt[data-s="def"]');
     A('发现页默认按钮存在',!!sb,sb?sb.textContent:'null');
     if(sb){
       var nw=document.querySelector('#sortbar .srt[data-s="new"]');
       if(nw){nw.click();await sleep(100);}
       A('点最新后 dsort=new',state.dsort==='new',state.dsort);
       sb.click();await sleep(200);
       A('点默认后 dsort=def',state.dsort==='def',state.dsort);
       var defReq=window.__reqs.filter(function(x){return x.indexOf('sort=default')>=0;});
       A('点默认发出 sort=default 请求',defReq.length>0,'n='+defReq.length);
       A('默认按钮高亮',sb.classList.contains('on'),String(sb.classList.contains('on')));
     }
   }catch(e){ out.push('FAIL|探针自身抛错|'+e.message+' @'+(e.stack||'').split('\n')[1]); }
   var pre=document.createElement('pre'); pre.id='__probe'; pre.style.display='none';
   pre.textContent=out.join('\n'); document.body.appendChild(pre);
 })();
})();
</script>'''

s = io.open(SRC, encoding='utf-8').read()
assert '</head>' in s and '</body>' in s
s = s.replace('</head>', MOCK + '</head>', 1)
s = s.replace('</body>', PROBE + '</body>', 1)
io.open(TMP, 'w', encoding='utf-8').write(s)

prof = r'G:/_从坏盘救回/_重建_1.3.15/构建链/_probe_edge_profile'
cmd = [EDGE, '--headless=new', '--disable-gpu', '--no-first-run',
       '--window-size=1440,1200', '--virtual-time-budget=9000',
       '--user-data-dir=' + prof, '--dump-dom', 'file:///' + TMP.replace('\\', '/')]
r = subprocess.run(cmd, capture_output=True, timeout=180)
dom = r.stdout.decode('utf-8', 'replace') + r.stderr.decode('utf-8', 'replace')
m = re.search(r'<pre id="__probe"[^>]*>(.*?)</pre>', dom, re.S)
if not m:
    print('NO PROBE RESULT')
    print('data-bail:', re.findall(r'data-bail="([^"]*)"', dom)[:3])
    print('dom tail:', dom[-1500:])
else:
    lines = [x for x in m.group(1).splitlines() if x.strip()]
    p = sum(1 for x in lines if x.startswith('PASS'))
    f = sum(1 for x in lines if x.startswith('FAIL'))
    for x in lines:
        print(('✔ ' if x.startswith('PASS') else '✘ ') + x.split('|', 1)[1] if '|' in x else x)
    print('\n通过 %d / 共 %d' % (p, p + f))
