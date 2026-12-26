# -*- coding: utf-8 -*-
"""上线 GenHub 0.2.2（带自定义配置 UI 的自编译版）：
本地自检 → 安装包/签名/updated latest.json 上传 .new → 远程 md5/size 校验
→ 原子替换 → chown www:www → HTTP 复核。

铁律：旧 GenHub_0.2.1_x64-setup.exe 与其 .sig 完全不动（YlanDM 的
_genhub_bootstrap.cmd 仍按 SETUP_MD5=e6013ef8 下载校验该旧包，再用随包
app.exe 覆盖），因此所有版本的 YlanDM 首次静默安装链路不受影响。
已装 0.2.1 的 GenHub 客户端由 updater 读 latest.json 自动升级到 0.2.2。

用法：python deploy_genhub_022.py [--check]   --check 只做本地/远程自检
"""
import base64
import datetime
import hashlib
import io
import json
import os
import subprocess
import sys

import deploy_1326 as D

ROOT = r'G:/_从坏盘救回/_重建_1.3.15'
CHAIN = os.path.join(ROOT, '构建链')
NSIS_DIR = r'D:/codexhubcn/cc-switch-clone/src-tauri/target/release/bundle/nsis'
LOCAL_SETUP = os.path.join(NSIS_DIR, 'GenHub_0.2.2_x64-setup.exe')
LOCAL_SIG = LOCAL_SETUP + '.sig'
LOCAL_LATEST = os.path.join(CHAIN, 'latest_genhub_022.json')
LOCAL_BOOTSTRAP = os.path.join(ROOT, 'YlanDM', '_internal', 'genhub', '_genhub_bootstrap.cmd')
SEVENZIP = os.path.join(ROOT, 'YlanDM', '_internal', 'genhub', '_tools', '7z.exe')

R_SETUP = D.REMOTE_DIR + '/GenHub_0.2.2_x64-setup.exe'
R_SIG = R_SETUP + '.sig'
R_LATEST = D.REMOTE_DIR + '/latest.json'
R_LATEST_BAK = R_LATEST + '.bak_20261225_genhub022'
R_OLD_SETUP = D.REMOTE_DIR + '/GenHub_0.2.1_x64-setup.exe'
OLD_SETUP_MD5 = 'e6013ef858a9c643d4a666be98858389'
URL = 'https://agent.eake.cn/wp-content/downloads/GenHub_0.2.2_x64-setup.exe'
VERSION = '0.2.2'
NOTES = (
    'GenHub 0.2.2：左侧「模型」分组新增「自定义配置」（一键配置之后第二项），'
    '居中遮罩弹窗、不影响主界面；支持「快速填充预设 / 自定义配置」双页签，'
    '可新建自定义 Provider（ID / 名称 / 接口地址 / API Key / 模型）并一键激活；'
    '下拉改为与一键配置同款深色滚动面板；修复自定义配置弹窗调用未注册命令、'
    '以及只能选已有 Provider 的问题。'
)


def md5(p):
    return D.md5_local(p)[0]


def sig_oneline(p):
    return io.open(p, encoding='utf-8').read().strip().replace('\r', '').replace('\n', '')


def build_latest(signature):
    d = {
        'version': VERSION,
        'notes': NOTES,
        'pub_date': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'platforms': {
            'windows-x86_64': {
                'signature': signature,
                'url': URL,
            }
        },
    }
    with io.open(LOCAL_LATEST, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
        f.write('\n')
    return LOCAL_LATEST


def local_checks(pwd):
    checks = []

    def add(name, ok, out=''):
        checks.append((name, bool(ok), out))
        print('%-46s %s  %s' % (name, 'PASS' if ok else 'FAIL', out), flush=True)

    size = os.path.getsize(LOCAL_SETUP)
    h = md5(LOCAL_SETUP)
    add('新安装包存在 / size', 10 * 1024 * 1024 < size < 40 * 1024 * 1024, str(size))
    add('新安装包 MD5 可算', len(h) == 32, h)

    sg = sig_oneline(LOCAL_SIG)
    add('签名文件为 416 字符 base64', len(sg) == 416, str(len(sg)))
    try:
        dec = base64.b64decode(sg)
        add('签名解码含 tauri 私钥签名 + 文件名',
            b'tauri secret key' in dec and b'GenHub_0.2.2_x64-setup.exe' in dec,
            str(len(dec)))
    except Exception as e:
        add('签名解码含 tauri 私钥签名 + 文件名', False, str(e))

    # 解出安装包里的 app.exe，确认带自定义配置且本机四处一致
    tmp = os.path.join(CHAIN, '_gh022_probe')
    os.makedirs(tmp, exist_ok=True)
    r = subprocess.run([SEVENZIP, 'x', '-y', '-o' + tmp, LOCAL_SETUP, 'app.exe'],
                       capture_output=True, text=True, errors='replace')
    inner = os.path.join(tmp, 'app.exe')
    ih = md5(inner) if os.path.exists(inner) else ''
    data = open(inner, 'rb').read() if os.path.exists(inner) else b''
    add('安装包可 7z 解出 app.exe', len(data) > 40 * 1024 * 1024, str(len(data)))
    # Tauri 2 把前端资源压缩嵌入 exe，中文/版本号不是明文；用资源名 + 源文件特征双重验证
    fe = max(__import__('glob').glob(
        r'D:/codexhubcn/cc-switch-clone/src-tauri/dist/assets/index-*.js'),
        key=os.path.getmtime)
    fname = os.path.basename(fe).encode('ascii')
    fes = io.open(fe, encoding='utf-8', errors='ignore').read()
    add('app.exe 嵌入本次前端 %s' % fname.decode(), data.count(fname) > 0, str(data.count(fname)))
    add('本次前端含自定义配置/模型配置',
        fes.count('自定义配置') > 0 and fes.count('模型配置') > 0,
        '%d / %d' % (fes.count('自定义配置'), fes.count('模型配置')))
    add('本次前端版本号为 0.2.2', fes.count('v0.2.2') > 0, 'v0.2.2 x%d' % fes.count('v0.2.2'))
    # 注：0.2.2 安装包解出的 app.exe 与 1.3.27 随包 app.exe(670bbf46) 内容不同，
    # 仅因内嵌版本字符串不同；随包那份同样带自定义配置，且会被 updater 自动更新到 0.2.2。
    bundled = os.path.join(ROOT, 'YlanDM', '_internal', 'genhub', 'app.exe')
    add('1.3.27 随包 app.exe 未被改动', md5(bundled) == '670bbf46f91458cebcd2f7622278a64c', ih[:8])

    # 旧链路不被破坏
    boot = io.open(LOCAL_BOOTSTRAP, encoding='ascii', errors='ignore').read()
    add('bootstrap 仍指向旧 0.2.1 包',
        'GenHub_0.2.1_x64-setup.exe' in boot and 'SETUP_MD5=' + OLD_SETUP_MD5 in boot, '')
    rc, out, err = D.ssh(pwd, 'md5sum %s' % R_OLD_SETUP, timeout=60)
    add('服务器旧 0.2.1 包 md5 未变', OLD_SETUP_MD5 in out, out.strip()[:60])

    return checks, size, h, sg


def main():
    check_only = '--check' in sys.argv
    pwd = D.load_pwd()
    checks, size, expect_md5, signature = local_checks(pwd)
    bad = [n for n, ok, _ in checks if not ok]
    if bad:
        print('LOCAL CHECK FAIL:', bad, flush=True)
        return 1
    latest_local = build_latest(signature)
    lsize, lmd5 = os.path.getsize(latest_local), md5(latest_local)
    sig_size, sig_md5 = os.path.getsize(LOCAL_SIG), md5(LOCAL_SIG)
    print('\n=== 本地自检全 PASS ===', flush=True)
    print('setup %d / %s\nlatest %d / %s\nsig %d / %s'
          % (size, expect_md5, lsize, lmd5, sig_size, sig_md5), flush=True)
    if check_only:
        return 0

    # 备份服务器清单（只备份 latest.json，旧包不碰）
    D.ssh(pwd, 'cd %s && cp -f latest.json %s' % (D.REMOTE_DIR, os.path.basename(R_LATEST_BAK)),
          timeout=60)
    print('\n=== 已备份服务器 latest.json ===', flush=True)

    jobs = [
        (LOCAL_SETUP, R_SETUP + '.new', R_SETUP, size, expect_md5, 'GenHub 0.2.2 安装包'),
        (LOCAL_SIG, R_SIG + '.new', R_SIG, sig_size, sig_md5, 'GenHub 0.2.2 签名'),
        (latest_local, R_LATEST + '.new', R_LATEST, lsize, lmd5, 'latest.json'),
    ]
    for local, new, final, esize, emd5, tag in jobs:
        if not D.upload_resume(pwd, local, new, esize, emd5, tag):
            print('UPLOAD FAIL:', tag, flush=True)
            return 1
        rc, out, err = D.ssh(pwd, 'mv -f %s %s && chown www:www %s' % (new, final, final),
                             timeout=60)
        print('%s: 已原子替换 %s (rc=%s)' % (tag, final, rc), flush=True)

    # 复核
    rc, out, err = D.ssh(pwd,
        'cd %s && echo "=== 最终文件 ===" && ls -l GenHub_0.2.2_x64-setup.exe* latest.json* '
        '| tail -8 && echo "=== md5 ===" && md5sum GenHub_0.2.2_x64-setup.exe '
        'GenHub_0.2.1_x64-setup.exe && echo "=== latest.json ===" && '
        'python3 -c "import json;d=json.load(open(\'latest.json\'));'
        'print(d[\'version\'],d[\'platforms\'][\'windows-x86_64\'][\'url\']);'
        'print(len(d[\'platforms\'][\'windows-x86_64\'][\'signature\']))"' % D.REMOTE_DIR,
        timeout=120)
    print('\n=== 服务器复核 ===\n' + out.strip(), flush=True)

    rc, out, err = D.ssh(pwd,
        'echo "=== HTTP setup ===" && curl -sI -m 30 %s | head -8 && '
        'echo "=== HTTP latest ===" && curl -s -m 30 '
        'https://agent.eake.cn/wp-content/downloads/latest.json | head -c 300'
        % URL, timeout=120)
    print('\n=== HTTP 复核 ===\n' + out.strip(), flush=True)
    ok = ('HTTP/2 200' in out or 'HTTP/1.1 200' in out) and '"version": "0.2.2"' in out
    print('\nRESULT', 'PASS' if ok else 'CHECK', flush=True)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
