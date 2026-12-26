# -*- coding: utf-8 -*-
"""生成内嵌 2027 新春皮肤资源的 Python 模块（4 份资源）。"""
import base64
import os

BASE = r'G:\_从坏盘救回\_重建_1.3.15\构建链\新春皮肤_2027'
DST = r'G:\_从坏盘救回\_重建_1.3.15\源码补丁\spring_skin_asset.py'

FILES = (
    ('WALL', '新春_2027_最终.jpg'),
    ('THUMB', '14_spring.png'),
    ('FRAME', '软件合成预览.png'),
    ('BOOT', '新春首屏帧.png'),
)

out = [
    '# -*- coding: utf-8 -*-',
    '"""2027 新春内置皮肤资源：随程序打包，运行时释放到用户数据目录。"""',
    'import base64',
    'import os',
    '',
]
for key, fn in FILES:
    b64 = base64.b64encode(open(os.path.join(BASE, fn), 'rb').read()).decode('ascii')
    out.append('_%s_B64 = (' % key)
    for i in range(0, len(b64), 76):
        out.append('    %r' % b64[i:i + 76])
    out.append(')')
    out.append('')

out.append('''_CACHE = None

DEFAULT_SKIN_INDEX = 14

_BLOBS = {
    'wall':  _WALL_B64,
    'thumb': _THUMB_B64,
    'frame': _FRAME_B64,
    'boot':  _BOOT_B64,
}
_NAMES = {
    'wall':  'spring_festival_2027.jpg',
    'thumb': '14_spring.png',
    'frame': '14.png',
    'boot':  '14_boot.png',
}


def ensure_files():
    """释放四份资源到 <程序目录>/_yal/skins_builtin/，返回 dict。

    ★ 2026-12-22 11:10 修复「改了看不到」：早期只在文件不存在时写入，
      换新版壁纸/帧后磁盘上旧文件仍在，启动直接复用旧图（顶部竖线、
      蓝色控件都来自旧帧）。改为逐份比对内嵌字节，不一致即覆盖，
      保证每次升级后磁盘资源与包内资源严格一致。
    """
    global _CACHE
    if _CACHE and all(os.path.isfile(v) and os.path.getsize(v) > 1000
                      for v in _CACHE.values()):
        return _CACHE
    import brand
    d = brand.data_path('skins_builtin')
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        return {}
    res = {k: os.path.join(d, _NAMES[k]) for k in _BLOBS}
    for key, b64 in _BLOBS.items():
        p = res[key]
        raw = base64.b64decode(b64)
        try:
            if os.path.isfile(p) and open(p, 'rb').read() == raw:
                continue
        except Exception:
            pass
        try:
            with open(p, 'wb') as f:
                f.write(raw)
        except Exception:
            pass
    _CACHE = res
    return res


def wallpaper():
    return ensure_files().get('wall', '')


def frame():
    return ensure_files().get('frame', '')


def thumb():
    return ensure_files().get('thumb', '')


def boot_frame():
    return ensure_files().get('boot', '')
''')

open(DST, 'w', encoding='utf-8').write('\n'.join(out))
print('written', DST, os.path.getsize(DST))
