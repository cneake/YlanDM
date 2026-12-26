# -*- coding: utf-8 -*-
"""给「亚蓝桌面管家」下载加真实计数器。
复用站点已有 /download-stats.php 计数 API（GET 全部 / POST file_key +1），
与 GenHub 页面同机制；不动下载直链、不动布局、不改可见源文案。
运行：python add_ylandm_dlcount_20261225.py [--verify]
"""
import sys, base64
import deploy_1326 as D

SITE = '/www/wwwroot/agent.eake.cn'
FILES = [
    SITE + '/yalandm.html',
    SITE + '/product-center.html',
    SITE + '/wp-content/themes/ylan-agent/product-center.html',
]
KEY = 'ylandm_setup'
BAK = '_bak_20261225_dlcount'
API = 'https://agent.eake.cn/download-stats.php'

JS = r'''<script>
/* 亚蓝桌面管家 下载计数器（复用 download-stats.php，file_key=ylandm_setup） */
(function(){
  var U='https://agent.eake.cn/download-stats.php',K='ylandm_setup';
  var links=document.querySelectorAll('a[href*="YlanDM_Setup.exe"]');
  if(!links.length)return;
  var tips=[];
  Array.prototype.forEach.call(links,function(a){
    a.addEventListener('click',function(){
      try{var x=new XMLHttpRequest();x.open('POST',U,true);
        x.setRequestHeader('Content-Type','application/json');
        x.send(JSON.stringify({file_key:K}));}catch(e){}
    },true);
    var box=a.closest?a.closest('.cta-row, .actions'):null;
    if(box&&box.parentNode&&!box.parentNode.querySelector('.yl-dl-tip')){
      var p=document.createElement('p');p.className='yl-dl-tip';
      p.style.cssText='margin:8px 0 0;font-size:12px;color:var(--sub,rgba(255,255,255,.55));';
      p.textContent='\u7d2f\u8ba1\u4e0b\u8f7d \u2014 \u6b21';
      box.insertAdjacentElement('afterend',p);
      tips.push(p);
    }
  });
  try{var g=new XMLHttpRequest();g.open('GET',U,true);
    g.onload=function(){if(g.status!==200)return;
      try{var d=JSON.parse(g.responseText).data||[],n=0;
        d.forEach(function(r){if(r.file_key===K)n=parseInt(r.count,10)||0;});
        tips.forEach(function(p){p.textContent='\u7d2f\u8ba1\u4e0b\u8f7d '+n+' \u6b21';});
      }catch(e){}};
    g.send();}catch(e){}
})();
</script>
'''

REMOTE_PY = r'''# -*- coding: utf-8 -*-
import io, os, shutil
SITE='/www/wwwroot/agent.eake.cn'
FILES=[SITE+'/yalandm.html',SITE+'/product-center.html',SITE+'/wp-content/themes/ylan-agent/product-center.html']
BAK='_bak_20261225_dlcount'
JS = %r
for f in FILES:
    b=f+BAK
    if not os.path.exists(b): shutil.copy2(f,b)
    s=io.open(f,encoding='utf-8',errors='replace',newline='').read()
    if 'ylandm_setup' in s:
        print('SKIP already present:',f); continue
    assert '</body>' in s, 'no </body>: '+f
    s=s.replace('</body>', JS+'\n</body>', 1)
    io.open(f,'w',encoding='utf-8',newline='').write(s)
    print('OK',f,len(s))
''' % JS


def sh(pwd, cmd, timeout=180):
    rc, out, err = D.ssh(pwd, cmd, timeout=timeout)
    return (out or '').strip(), (err or '').strip(), rc


def remote_py(pwd, script):
    b = base64.b64encode(script.encode('utf-8')).decode()
    return sh(pwd, 'echo %s | base64 -d > /tmp/_dlcnt.py && python3 /tmp/_dlcnt.py; rc=$?; rm -f /tmp/_dlcnt.py; exit $rc' % b)


def verify(pwd):
    print('=== 1. DB 计数行 ===', flush=True)
    o, e, rc = sh(pwd, 'cd %s; wp db query --allow-root "SELECT file_key,count,updated_at FROM wp_download_stats ORDER BY id;" 2>/dev/null' % SITE)
    print(o)

    print('=== 2. 计数 API GET ===', flush=True)
    o, e, rc = sh(pwd, 'curl -s -m 20 %s' % API)
    print(o[:600])

    print('=== 3. 计数 API POST 实测（随后归零） ===', flush=True)
    o, e, rc = sh(pwd, 'curl -s -m 20 -X POST -H "Content-Type: application/json" -d \'{"file_key":"%s"}\' %s; echo; cd %s; wp db query --allow-root "UPDATE wp_download_stats SET count=0 WHERE file_key=\'%s\';" 2>/dev/null; echo "归零后:"; wp db query --allow-root "SELECT file_key,count FROM wp_download_stats WHERE file_key=\'%s\';" 2>/dev/null' % (KEY, API, SITE, KEY, KEY))
    print(o)

    print('=== 4. 三份页面源文件已注入 ===', flush=True)
    o, e, rc = sh(pwd, 'cd %s; for f in yalandm.html product-center.html wp-content/themes/ylan-agent/product-center.html; do echo -n "$f  ylandm_setup="; grep -c ylandm_setup "$f"; done; echo "备份:"; ls -l yalandm.html%s product-center.html%s wp-content/themes/ylan-agent/product-center.html%s | awk \'{print $5,$9}\'' % (SITE, BAK, BAK, BAK))
    print(o)

    print('=== 5. 线上页面 HTTP 复核 ===', flush=True)
    o, e, rc = sh(pwd, 'for u in https://agent.eake.cn/yalandm.html https://agent.eake.cn/product-center/; do echo -n "$u  "; code=$(curl -s -o /tmp/_p.html -w "%{http_code}" -m 30 "$u"); echo -n "HTTP $code  ylandm_setup="; grep -c ylandm_setup /tmp/_p.html; done; rm -f /tmp/_p.html; echo "安装包直链:"; curl -sI -m 20 https://agent.eake.cn/wp-content/downloads/YlanDM_Setup.exe | head -3')
    print(o)


def main():
    pwd = D.load_pwd()
    if '--verify' in sys.argv:
        verify(pwd)
        return

    print('=== 1. 备份 + 插入计数 JS ===', flush=True)
    o, e, rc = remote_py(pwd, REMOTE_PY)
    print(o)
    if e: print('ERR', e[:400])
    if rc != 0: sys.exit('插入失败 rc=%s' % rc)

    print('=== 2. 插入计数行（不动已有两行） ===', flush=True)
    o, e, rc = sh(pwd, 'cd %s; wp db query --allow-root "INSERT IGNORE INTO wp_download_stats (file_key,count) VALUES (\'%s\',0);" 2>/dev/null; wp db query --allow-root "SELECT file_key,count FROM wp_download_stats ORDER BY id;" 2>/dev/null' % (SITE, KEY))
    print(o)

    print('=== 3. 复核 ===', flush=True)
    verify(pwd)


if __name__ == '__main__':
    main()
