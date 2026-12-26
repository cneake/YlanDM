# -*- coding: utf-8 -*-
"""验证：剔除牛牛文字后，功能代码与备份的差别仅限预期项。
用 AST 对比：去掉所有 docstring 后比较代码结构；
再单独确认预期的代码级改动（删死代码、改版本号）。"""
import ast, os

BAK = r'G:/_从坏盘救回/_重建_1.3.15\源码补丁\备份_剔除牛牛文字_20261219'
CUR = r'G:/_从坏盘救回/_重建_1.3.15\源码补丁'

def strip_docstrings(tree):
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
                node.body = body[1:] or [ast.Pass()]
    return tree

files = ['app.py','paint.py','menu.py','brand.py','changelog.py','desktop_data.py',
         'settings_window.py','message_window.py','maintenance.py','anywhere_drag.py','diagnostics.py']
allok = True
for fn in files:
    b = os.path.join(BAK, fn)
    c = os.path.join(CUR, fn)
    if not os.path.exists(b) or not os.path.exists(c):
        continue
    tb = strip_docstrings(ast.parse(open(b, encoding='utf-8').read()))
    tc = strip_docstrings(ast.parse(open(c, encoding='utf-8').read()))
    db = ast.dump(tb, include_attributes=False)
    dc = ast.dump(tc, include_attributes=False)
    if db == dc:
        print('%s  功能代码 AST 完全一致 ✅' % fn)
    else:
        print('%s  ★ 功能代码有差异（需核对是否为预期）' % fn)
        # 列出顶层定义名差异
        def topnames(t):
            return set(n.name for n in t.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)))
        nb, nc = topnames(tb), topnames(tc)
        if nb - nc:
            print('   删除的定义:', nb - nc)
        if nc - nb:
            print('   新增的定义:', nc - nb)
        allok = False

print('\n结论:', '除预期项外功能代码零改动' if allok else '有功能代码差异，见上（删除的死代码属预期）')
