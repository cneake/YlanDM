# -*- coding: utf-8 -*-
"""把当前 G 盘重建目录 + D 盘活跃源码/构建链完整备份到 D 盘。

- 保留 mtime（用 copy2）
- 生成 BACKUP_MANIFEST.json：相对路径 / 大小 / mtime / md5
- 复制后逐项比对源与目标的 size + md5，不一致立即报错
- 备份目录不在构建目录内，避免违反「构建目录只留两个版本」
"""
import os, sys, json, hashlib, shutil, time

STAMP = time.strftime('%Y%m%d_%H%M')
ROOT = r'D:/YlanDM_备份_' + STAMP
G_SRC = r'G:/_从坏盘救回/_重建_1.3.15'
D_SRC = r'G:/_从坏盘救回/_重建_1.3.15'

SKIP_DIRS = {'__pycache__', '.git', '_smoke1324', 'out'}
SKIP_EXT = ('.pyc', '.tmp', '.new', '.part')


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def walk(base, rel=''):
    for name in sorted(os.listdir(os.path.join(base, rel))):
        full = os.path.join(base, rel, name)
        r = os.path.join(rel, name) if rel else name
        if os.path.isdir(full):
            if name in SKIP_DIRS:
                continue
            yield from walk(base, r)
        elif os.path.isfile(full):
            if name.endswith(SKIP_EXT):
                continue
            yield r, full


def copy_group(label, src, dst_root):
    os.makedirs(dst_root, exist_ok=True)
    n = 0
    for rel, full in walk(src):
        dst = os.path.join(dst_root, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(full, dst)
        n += 1
    print('%s: 复制 %d 个文件 -> %s' % (label, n, dst_root), flush=True)
    return n


def verify_group(src, dst_root):
    bad = []
    for rel, full in walk(src):
        dst = os.path.join(dst_root, rel)
        if not os.path.isfile(dst):
            bad.append((rel, '目标缺失'))
            continue
        if os.path.getsize(full) != os.path.getsize(dst):
            bad.append((rel, '大小不一致'))
            continue
        if md5(full) != md5(dst):
            bad.append((rel, 'md5 不一致'))
            continue
    return bad


def main():
    os.makedirs(ROOT, exist_ok=True)
    print('备份根目录:', ROOT, flush=True)

    g_dst = os.path.join(ROOT, 'G盘重建目录')
    d_dst = os.path.join(ROOT, 'D盘活跃_源码补丁')
    c_dst = os.path.join(ROOT, 'D盘活跃_构建链')
    copy_group('G盘重建目录', G_SRC, g_dst)
    copy_group('D盘活跃源码', os.path.join(D_SRC, '源码补丁'), d_dst)
    copy_group('D盘活跃构建链', os.path.join(D_SRC, '构建链'), c_dst)

    print('校验中（逐项 md5）...', flush=True)
    bad = []
    bad += [('G盘重建目录/' + r, w) for r, w in verify_group(G_SRC, g_dst)]
    bad += [('D盘活跃_源码补丁/' + r, w) for r, w in verify_group(os.path.join(D_SRC, '源码补丁'), d_dst)]
    bad += [('D盘活跃_构建链/' + r, w) for r, w in verify_group(os.path.join(D_SRC, '构建链'), c_dst)]
    if bad:
        print('!! 校验失败 %d 项，停止:' % len(bad), flush=True)
        for r, w in bad[:20]:
            print('  ', r, w, flush=True)
        return 1

    manifest = {'backup_time': time.strftime('%Y-%m-%d %H:%M:%S'),
                'sources': {'G盘重建目录': G_SRC,
                            'D盘活跃_源码补丁': os.path.join(D_SRC, '源码补丁'),
                            'D盘活跃_构建链': os.path.join(D_SRC, '构建链')},
                'files': []}
    for label, src, dst in [('G盘重建目录', G_SRC, g_dst),
                            ('D盘活跃_源码补丁', os.path.join(D_SRC, '源码补丁'), d_dst),
                            ('D盘活跃_构建链', os.path.join(D_SRC, '构建链'), c_dst)]:
        for rel, full in walk(src):
            st = os.stat(full)
            manifest['files'].append({
                'group': label, 'path': rel, 'size': st.st_size,
                'mtime': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(st.st_mtime)),
                'md5': md5(full)})
    with open(os.path.join(ROOT, 'BACKUP_MANIFEST.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)

    total = sum(x['size'] for x in manifest['files'])
    print('备份完成：%d 个文件，%.2f GB，逐项 md5 全部一致' % (len(manifest['files']), total / 1024 ** 3), flush=True)
    print('清单:', os.path.join(ROOT, 'BACKUP_MANIFEST.json'), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
