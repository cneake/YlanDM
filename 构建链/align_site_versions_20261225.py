# -*- coding: utf-8 -*-
"""官网两个产品的版本对齐（用户 2026-12-25 指令）：
   GenHub 0.2.2 / YlanDM 1.3.27。

线上页面由 WordPress 渲染：
  /genhub-cn/       -> wp_posts ID 2177 + 模板 page-codexhub-cn.php（隐藏兼容块）
  /product-center/  -> wp_posts ID 3392（静态 product-center.html 为同源副本）
关联展示页 yalandm.html、product-genhub.html 一并同步。

先备份（文件 cp + post_content 导出），再精确替换，最后 HTTP 复核。
"""
import urllib.request
import deploy_1326 as D

SITE = '/www/wwwroot/agent.eake.cn'
THEME = SITE + '/wp-content/themes/ylan-agent'
TAG = '_bak_20261225_veralign'
FILES = [
    THEME + '/page-codexhub-cn.php',
    SITE + '/product-center.html',       # 站点根副本
    SITE + '/yalandm.html',
    THEME + '/product-genhub.html',
    THEME + '/product-center.html',      # 真实渲染源（page-product-center.php 读它）
]


def sh(pwd, cmd, timeout=180):
    rc, out, err = D.ssh(pwd, cmd, timeout=timeout)
    print(out.strip()[:2500], flush=True)
    if (err or '').strip():
        print('ERR', (err or '').strip()[:300], flush=True)
    return rc, out, err


def main():
    pwd = D.load_pwd()
    if '--verify' in __import__('sys').argv:
        return verify(pwd)
    print('=== 1. 备份 ===', flush=True)
    sh(pwd, 'cd %s; for f in %s; do cp -f "$f" "${f}%s"; done; echo "文件备份:"; '
       'for f in %s; do ls -l "${f}%s" | awk "{print \\$5,\\$9}"; done; '
       'wp eval --allow-root \'file_put_contents("%s/backups/post_2177_veralign_20261225.html",get_post(2177)->post_content);'
       'file_put_contents("%s/backups/post_3392_veralign_20261225.html",get_post(3392)->post_content);'
       'echo "post_content 已导出\\n";\''
       % (SITE, ' '.join(FILES), TAG, ' '.join(FILES), TAG, SITE, SITE))

    print('\n=== 2. WP 页面内容替换 ===', flush=True)
    php = ('$a=array(2177,3392);'
           '$r=array(2177=>array("0.2.1"=>"0.2.2","18.6MB"=>"19.8MB"),'
           '3392=>array("v1.3.14"=>"v1.3.27"));'
           'foreach($a as $id){$p=get_post($id);$c=$p->post_content;$n=$c;'
           'foreach($r[$id] as $k=>$v){$n=str_replace($k,$v,$n);}'
           'wp_update_post(array("ID"=>$id,"post_content"=>$n));'
           'echo "post $id: ",strlen($c)," -> ",strlen($n),"\\n";'
           'foreach(array_keys($r[$id]) as $k){echo "  old $k = ",substr_count($n,$k),"\\n";}}')
    sh(pwd, "cd %s && wp eval --allow-root '%s'" % (SITE, php))

    print('\n=== 3. 静态文件替换 ===', flush=True)
    seds = [
        (FILES[0], "s/0\\.2\\.1/0.2.2/g"),
        (FILES[1], "s/v1\\.3\\.14/v1.3.27/g"),
        (FILES[2], "s/v1\\.3\\.26/v1.3.27/g"),
        (FILES[3], "s/V0\\.2\\.1/V0.2.2/g; s/16 MB/19.8 MB/g"),
        (FILES[4], "s/v1\\.3\\.14/v1.3.27/g"),
    ]
    for f, expr in seds:
        sh(pwd, "sed -i '%s' %s && echo OK %s" % (expr, f, f))

    return verify(pwd)


def verify(pwd):
    print('\n=== 4. 服务器复核 ===', flush=True)
    sh(pwd, 'cd %s; echo "--- 残留旧版本 ---"; '
       'grep -c "0\\.2\\.1\\|v1\\.3\\.14\\|v1\\.3\\.26" %s %s %s %s %s 2>/dev/null; '
       'echo "--- 新版本 ---"; '
       'grep -o "0\\.2\\.2\\|v1\\.3\\.27\\|19\\.8MB\\|19\\.8 MB" %s %s %s %s %s | sort | uniq -c; '
       'echo "--- WP post ---"; '
       'wp eval --allow-root \'foreach(array(2177,3392) as $id){$c=get_post($id)->post_content;'
       'echo $id," 0.2.1=",substr_count($c,"0.2.1")," 0.2.2=",substr_count($c,"0.2.2"),'
       '" v1.3.14=",substr_count($c,"v1.3.14")," v1.3.27=",substr_count($c,"v1.3.27"),"\\n";}\''
       % (SITE, FILES[0], FILES[1], FILES[2], FILES[3], FILES[4],
          FILES[0], FILES[1], FILES[2], FILES[3], FILES[4]))

    print('\n=== 5. HTTP 复核 ===', flush=True)
    checks = [
        ('https://agent.eake.cn/genhub-cn/', ['V0.2.2', 'GenHub_0.2.2_x64-setup.exe', '19.8MB'], ['0.2.1']),
        ('https://agent.eake.cn/product-center/', ['v1.3.27'], ['v1.3.14']),
        ('https://agent.eake.cn/yalandm.html', ['v1.3.27'], ['v1.3.26']),
    ]
    allok = True
    for url, need, forbid in checks:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        html = urllib.request.urlopen(req, timeout=40).read().decode('utf-8', 'replace')
        ok = all(x in html for x in need) and not any(x in html for x in forbid)
        allok &= ok
        print('%-46s %s  need=%s forbid=%s'
              % (url, 'PASS' if ok else 'FAIL',
                 [x for x in need if x in html], [x for x in forbid if x in html]), flush=True)
    print('\nRESULT', 'PASS' if allok else 'FAIL', flush=True)


if __name__ == '__main__':
    main()
