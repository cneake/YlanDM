# -*- coding: utf-8 -*-
"""官网 GenHub 版本 0.2.2 → 0.2.3 对齐（配合 deploy_genhub_023.py）。
WP 页面 2177 内容 + 模板 page-codexhub-cn.php 隐藏兼容块 + 主题 product-genhub.html。
先备份再精确替换，最后 HTTP 复核。用法：python align_genhub_023_20261225.py [--verify]
"""
import sys
import urllib.request
import deploy_1326 as D

SITE = '/www/wwwroot/agent.eake.cn'
THEME = SITE + '/wp-content/themes/ylan-agent'
TAG = '_bak_20261225_gh023'
FILES = [
    THEME + '/page-codexhub-cn.php',
    THEME + '/product-genhub.html',
]


def sh(pwd, cmd, timeout=180):
    rc, out, err = D.ssh(pwd, cmd, timeout=timeout)
    if (out or '').strip():
        print(out.strip()[:2500], flush=True)
    if (err or '').strip():
        print('ERR', (err or '').strip()[:300], flush=True)
    return rc, out, err


def main():
    pwd = D.load_pwd()
    if '--verify' in sys.argv:
        return verify(pwd)

    print('=== 1. 备份 ===', flush=True)
    sh(pwd, 'cd %s; for f in %s; do cp -f "$f" "${f}%s"; done; '
       'wp eval --allow-root \'file_put_contents("%s/backups/post_2177_gh023_20261225.html",'
       'get_post(2177)->post_content);echo "post_content 已导出\\n";\''
       % (SITE, ' '.join(FILES), TAG, SITE))

    print('\n=== 2. WP 2177 替换 ===', flush=True)
    php = ('$p=get_post(2177);$c=$p->post_content;'
           '$n=str_replace(array("0.2.2","19.8MB"),array("0.2.3","19.9MB"),$c);'
           'wp_update_post(array("ID"=>2177,"post_content"=>$n));'
           'echo "2177: ",strlen($c)," -> ",strlen($n),"\\n";'
           'foreach(["0.2.2","0.2.3","GenHub_0.2.3_x64-setup.exe"] as $w)'
           '{echo "  $w = ",substr_count($n,$w),"\\n";}')
    sh(pwd, "cd %s && wp eval --allow-root '%s'" % (SITE, php))

    print('\n=== 3. 模板文件替换 ===', flush=True)
    for f in FILES:
        sh(pwd, "sed -i 's/0\\.2\\.2/0.2.3/g; s/19\\.8 MB/19.9 MB/g' %s && echo OK %s" % (f, f))

    return verify(pwd)


def verify(pwd):
    print('\n=== 4. 服务器复核 ===', flush=True)
    sh(pwd, 'cd %s; echo "--- 旧版本残留 ---"; grep -c "0\\.2\\.2" %s %s 2>/dev/null; '
       'echo "--- 新版本 ---"; grep -o "0\\.2\\.3" %s %s | sort | uniq -c; '
       'echo "--- WP post ---"; wp eval --allow-root \'$c=get_post(2177)->post_content;'
       'echo "0.2.2=",substr_count($c,"0.2.2")," 0.2.3=",substr_count($c,"0.2.3"),'
       '" 0.2.3包=",substr_count($c,"GenHub_0.2.3_x64-setup.exe"),"\\n";\''
       % (SITE, FILES[0], FILES[1], FILES[0], FILES[1]))

    print('\n=== 5. HTTP 复核 ===', flush=True)
    checks = [
        ('https://agent.eake.cn/genhub-cn/',
         ['V0.2.3', 'GenHub_0.2.3_x64-setup.exe', '19.9MB'],
         ['V0.2.2', 'GenHub_0.2.2_x64-setup.exe']),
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
