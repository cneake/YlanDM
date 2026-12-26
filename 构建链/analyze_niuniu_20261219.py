# -*- coding: utf-8 -*-
"""只读分析：把源码里"牛牛/真机/复刻/OX"相关字样按 token 类型分类，
判断哪些能安全替换（注释/docstring）、哪些要小心（代码字符串/标识符）。"""
import io, tokenize, os, sys

SRC = r'G:/_从坏盘救回/_重建_1.3.15\源码补丁'
FILES = ['app.py','paint.py','menu.py','brand.py','changelog.py',
         'desktop_data.py','settings_window.py','message_window.py',
         'maintenance.py','anywhere_drag.py','diagnostics.py']
WORDS = ['牛牛','OX.exe','真机','复刻','1:1','原版','OXuiLib','OX\\','_ref_niuniu','niuniu']

def classify_tokens(path):
    with open(path, 'rb') as f:
        raw = f.read()
    text = raw.decode('utf-8')
    lines = text.splitlines()
    toks = {}
    try:
        for t in tokenize.tokenize(io.BytesIO(raw).readline):
            if t.type in (tokenize.COMMENT, tokenize.STRING, tokenize.NAME, tokenize.NUMBER, tokenize.OP):
                toks.setdefault(t.start[0], []).append((tokenize.tok_name[t.type], t.string))
    except Exception as e:
        pass
    return lines, toks

grand = {}
for fn in FILES:
    p = os.path.join(SRC, fn)
    if not os.path.exists(p):
        continue
    lines, toks = classify_tokens(p)
    cats = {'COMMENT':0, 'STRING':0, 'CODE':0, 'OTHER':0}
    detail = []
    for ln, line in enumerate(lines, 1):
        if not any(w in line for w in WORDS):
            continue
        tk = toks.get(ln, [])
        types = set(t[0] for t in tk)
        if 'COMMENT' in types and (len(types)==1 or (types <= {'COMMENT','OP','NAME','STRING'} and line.lstrip().startswith('#'))):
            cat = 'COMMENT'
        elif 'STRING' in types and types <= {'STRING','OP','NAME','NUMBER','INDENT'}:
            cat = 'STRING'
        elif 'COMMENT' in types and not line.lstrip().startswith('#'):
            cat = 'OTHER'  # 行尾注释+代码混合
        else:
            cat = 'CODE'
        cats[cat] += 1
        detail.append((ln, cat, line.strip()[:110]))
    grand[fn] = (cats, detail)
    print('===== %s =====' % fn)
    print('  分类:', cats)
    # 只打印 STRING 和 CODE 的明细（这两类需要人工确认）
    for ln, cat, txt in detail:
        if cat in ('STRING','CODE','OTHER'):
            print('  [%s] L%d: %s' % (cat, ln, txt))
    print()

print('===== 总计 =====')
tot = {'COMMENT':0,'STRING':0,'CODE':0,'OTHER':0}
for fn,(cats,_) in grand.items():
    for k in tot: tot[k]+=cats[k]
print(tot)
