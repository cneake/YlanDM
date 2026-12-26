# -*- coding: utf-8 -*-
"""只清"文字层"：替换注释与 docstring 里的牛牛/真机/复刻/OX 字样。
绝不改：功能代码、素材文件名、eake.cn 网址、加载路径。

原理：用 tokenize 拿到每个 COMMENT/STRING token 的精确字符偏移，
只在 token 内部做替换，从后往前改，避免偏移失效。多行 docstring 整体替换。

用法：python clean_niuniu_20261219.py <file1.py> [file2.py ...]
"""
import io, tokenize, sys, os

# 只替换"注释"和"文档字符串"内的词；按长度降序，避免短词先替换破坏长词
REPL = [
    ('牛牛桌面管理大师', '桌面管理程序'),
    ('牛牛工作室', '开发团队'),
    ('牛牛', '原程序'),
    ('真机', '原程序'),
    ('复刻版', '本程序'),
    ('复刻', '重制'),
    ('1:1', '逐像素'),
    ('OX.exe', '原程序'),
    ('OXuiLib', '原程序界面库'),
    ('OX 原版', '原版'),
    ('OX 目录', '原程序目录'),
    ('OX 皮肤', '原程序皮肤'),
    ('OX 内嵌', '原程序内嵌'),
    ('OX ', '原程序 '),
    ('C:\\Program Files\\OX', '原程序目录'),
    ('_ref_niuniu', '参照目录'),
]

# 保护：这些片段即使在 docstring 里也不得破坏（路径/网址/文件名/环境变量）
PROTECT = [
    'www.eake.cn', 'agent.eake.cn', 'chat.eake.cn', 'diaodu.eake.cn',
    'wp-content/downloads', 't.eake.cn', 'https://', 'http://',
    'assets_real', 'skin_frames', 'live_real_', 'tab_band_ox.png',
    'bar_home.png', 'footer_gear.png', 'footer_peacock.png',
    'cloud_empty.png', 'content_clean.png', 'about.png',
    'subwin_lock.png', 'menu_hot_bk.png', 'feedback_real.png',
    'screenlock_real.png', 'real_full.png', 'd01.png',
    'NN_NO_EXTERNAL_LAUNCH', 'YLAN_MUSIC_TITLE_SKIN', 'YLAN_PANEL_SKIN',
]

def protect_text(s):
    marks = []
    for i, p in enumerate(PROTECT):
        if p in s:
            tag = '\x00P%d\x00' % i
            s = s.replace(p, tag)
            marks.append((tag, p))
    return s, marks

def restore_text(s, marks):
    for tag, p in marks:
        s = s.replace(tag, p)
    return s

def apply_repl(s):
    for a, b in REPL:
        s = s.replace(a, b)
    return s

def clean_file(path):
    raw = open(path, 'rb').read()
    text = raw.decode('utf-8')
    # 收集所有 COMMENT/STRING token 的精确字符偏移
    edits = []  # (start_char, end_char, new_token_text)
    for t in tokenize.tokenize(io.BytesIO(raw).readline):
        if t.type not in (tokenize.COMMENT, tokenize.STRING):
            continue
        # 把 (行,列) 转成全局字符偏移
        start = sum(len(line) for line in text.splitlines(keepends=True)[:t.start[0]-1]) + t.start[1]
        end = sum(len(line) for line in text.splitlines(keepends=True)[:t.end[0]-1]) + t.end[1]
        orig = t.string
        prot, marks = protect_text(orig)
        newp = apply_repl(prot)
        new = restore_text(newp, marks)
        if new != orig:
            edits.append((start, end, new))
    # 从后往前应用，避免偏移失效
    for start, end, new in sorted(edits, reverse=True):
        text = text[:start] + new + text[end:]
    if len(edits):
        open(path, 'wb').write(text.encode('utf-8'))
    return len(edits)

if __name__ == '__main__':
    total = 0
    for f in sys.argv[1:]:
        n = clean_file(f)
        total += n
        print('%s  替换 token 数: %d' % (os.path.basename(f), n))
    print('合计替换 token 数:', total)
