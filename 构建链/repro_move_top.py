# -*- coding: utf-8 -*-
"""复现：拖拽顺序(drag_order)是否覆盖「移动到顶部」(pinned)。纯逻辑，不依赖 PyQt。"""
import re, io

src = io.open('源码补丁/app.py', encoding='utf-8').read()

# 从真实源码里抠出 dreord_apply 函数体执行，保证测的就是线上那份逻辑
m = re.search(r'(def dreord_apply\(.*?\n)(?=\ndef |\n    def |\Z)', src, re.S)
ns = {}
exec(m.group(1), ns)
dreord_apply = ns['dreord_apply']


def display(items, pinned, drag_order):
    """复刻 _display_items 的三层顺序：sort(此处用原序) -> pinned -> drag_order"""
    items = list(items)
    if pinned:
        order = {p: i for i, p in enumerate(pinned)}
        items = sorted(items, key=lambda it: (
            (0, order.get(it.get('path'), 0))
            if it.get('path') in order else (1, 0)))
    if drag_order:
        items = dreord_apply(items, drag_order)
    return [it['path'] for it in items]


items = [{'path': p} for p in ['A', 'B', 'C', 'D']]

# 场景：用户之前拖拽过，drag_order 是完整顺序 A B C D
# 现在右键把 C「移动到顶部」→ 只写 pinned=['C']
print('拖拽顺序 drag_order :', ['A', 'B', 'C', 'D'])
print('用户点移动到顶部 C → pinned = [C]')
print('实际显示顺序       :', display(items, ['C'], ['A', 'B', 'C', 'D']))
print('期望显示顺序       :', ['C', 'A', 'B', 'D'])
ok = display(items, ['C'], ['A', 'B', 'C', 'D'])[0] == 'C'
print('结论:', 'C 到顶了(正常)' if ok else '>>> 复现成功：C 被拖拽顺序拉回原位，移动到顶部失效 <<<')
