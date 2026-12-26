# -*- coding: utf-8 -*-
"""按「只留两个版本」清理 1.3.20~1.3.25 旧版安装包/ZIP（2026-12-23）。

两阶段：
  python cleanup_old_artifacts_20261223.py backup   # 逐份备份 + md5 校验 + 写清单
  python cleanup_old_artifacts_20261223.py delete   # 仅当备份 100% PASS，分批删并逐批验证
绝不碰：1.3.26 线上版、1.3.26_防复发 封存待发版、构建链内 PYZ 基线 exe、文档、源码补丁。
"""
import hashlib
import json
import os
import sys

ROOT = r'G:\_从坏盘救回\_重建_1.3.15'
BAK = os.path.join(ROOT, '备份_旧版产物清理_20261223_1825')
MANIFEST = os.path.join(BAK, '清理清单.json')

OLD_VERS = ('1.3.20', '1.3.21', '1.3.22', '1.3.23', '1.3.24', '1.3.25')
FILES = []
for v in OLD_VERS:
    FILES.append('YlanDM_Setup_%s.exe' % v)
    FILES.append('YlanDM_%s_win64.zip' % v)
for v in ('1.3.22', '1.3.23', '1.3.24', '1.3.25'):
    FILES.append('out/YlanDM_Setup_%s.exe' % v)

KEEP = [
    'YlanDM_Setup_1.3.26.exe',
    'YlanDM_1.3.26_win64.zip',
    'YlanDM_Setup_1.3.26_防复发_20261223.exe',
    'YlanDM_1.3.26_防复发_20261223_win64.zip',
    'out/YlanDM_Setup_1.3.26.exe',
]


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def do_backup():
    items = []
    for rel in FILES:
        src = os.path.join(ROOT, rel.replace('/', os.sep))
        dst = os.path.join(BAK, rel.replace('/', os.sep))
        if not os.path.isfile(src):
            raise SystemExit('缺少待清理文件: ' + src)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        src_md5 = md5(src)
        if not (os.path.isfile(dst) and os.path.getsize(dst) == os.path.getsize(src)
                and md5(dst) == src_md5):
            import shutil
            shutil.copy2(src, dst)
        ok = (os.path.getsize(dst) == os.path.getsize(src) and md5(dst) == src_md5)
        items.append({'rel': rel, 'size': os.path.getsize(src), 'md5': src_md5,
                      'backup_md5_pass': ok})
        print('BACKUP %-46s %s' % (rel, 'PASS' if ok else 'FAIL'))
    all_ok = all(i['backup_md5_pass'] for i in items)
    with open(MANIFEST, 'w', encoding='utf-8') as f:
        json.dump({'time': '2026-12-23', 'all_pass': all_ok,
                   'kept': KEEP, 'items': items}, f, ensure_ascii=False, indent=2)
    print('BACKUP_SUMMARY %d files, all_pass=%s' % (len(items), all_ok))
    return 0 if all_ok else 1


def do_delete():
    if not os.path.isfile(MANIFEST):
        raise SystemExit('无备份清单，拒绝删除')
    m = json.load(open(MANIFEST, encoding='utf-8'))
    if not m.get('all_pass') or len(m.get('items', [])) != len(FILES):
        raise SystemExit('备份未全部 PASS，拒绝删除')
    for i in m['items']:
        b = os.path.join(BAK, i['rel'].replace('/', os.sep))
        if not os.path.isfile(b) or os.path.getsize(b) != i['size'] or md5(b) != i['md5']:
            raise SystemExit('备份复核失败，拒绝删除: ' + i['rel'])
    # 分批删：每批一个版本（root 安装包 + zip，out 安装包）
    batches = [('1.3.20', []), ('1.3.21', []), ('1.3.22', ['out/YlanDM_Setup_1.3.22.exe']),
               ('1.3.23', ['out/YlanDM_Setup_1.3.23.exe']),
               ('1.3.24', ['out/YlanDM_Setup_1.3.24.exe']),
               ('1.3.25', ['out/YlanDM_Setup_1.3.25.exe'])]
    for ver, extra in batches:
        group = ['YlanDM_Setup_%s.exe' % ver, 'YlanDM_%s_win64.zip' % ver] + extra
        for rel in group:
            p = os.path.join(ROOT, rel.replace('/', os.sep))
            if os.path.isfile(p):
                os.remove(p)
        left = [rel for rel in group
                if os.path.isfile(os.path.join(ROOT, rel.replace('/', os.sep)))]
        for rel in KEEP:
            p = os.path.join(ROOT, rel.replace('/', os.sep))
            if not os.path.isfile(p):
                raise SystemExit('误删保留产物！' + rel)
        print('BATCH %s deleted=%d left=%d KEEP_OK' % (ver, len(group), len(left)))
        if left:
            raise SystemExit('分批删除未净: %r' % left)
    print('DELETE_SUMMARY PASS, deleted %d files, kept %d' % (len(FILES), len(KEEP)))
    return 0


if __name__ == '__main__':
    sys.exit(do_backup() if sys.argv[1] == 'backup' else do_delete())
