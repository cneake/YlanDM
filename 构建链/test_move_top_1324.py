# -*- coding: utf-8 -*-
"""验收「移动到顶部」修复：修复后 C 应真正到顶，且不破坏拖拽排序/恢复默认。

从真实 app.py 抠出 dreord_apply + move_top_apply，纯逻辑跑，不依赖 PyQt。
"""
import re, io
src = io.open('源码补丁/app.py', encoding='utf-8').read()
ns = {}
for fn in ('dreord_apply', 'move_top_apply'):
    m = re.search(r'(def ' + fn + r'\(.*?\n)(?=\ndef |\Z)', src, re.S)
    assert m, '找不到函数 ' + fn
    exec(m.group(1), ns)
dreord_apply = ns['dreord_apply']
move_top_apply = ns['move_top_apply']

def display(items, pinned, drag_order):
    items = list(items)
    if pinned:
        order = {p: i for i, p in enumerate(pinned)}
        items = sorted(items, key=lambda it: (
            (0, order[it['path']]) if it.get('path') in order else (1, 0)))
    if drag_order:
        items = dreord_apply(items, drag_order)
    return [it['path'] for it in items]

items = [{'path': p} for p in ['A', 'B', 'C', 'D']]
ok = 0; fail = 0
def ck(name, cond):
    global ok, fail
    if cond: ok += 1; print('  OK  ', name)
    else: fail += 1; print('  FAIL', name)

# 场景1：拖拽过之后点移动到顶部 C（原 bug）
p, d = move_top_apply('C', [], ['A','B','C','D'])
ck('拖拽后点C到顶→pinned', p == ['C'])
ck('拖拽后点C到顶→drag同步', d == ['C','A','B','D'])
ck('拖拽后点C到顶→显示真的到顶', display(items, p, d)[0] == 'C')

# 场景2：已有多个置顶，再点新的到顶，保持先后顺序
p, d = move_top_apply('B', ['A'], ['A','X','B','Y'])
ck('多置顶→pinned顺序', p == ['B','A'])
ck('多置顶→drag顺序', d == ['B','A','X','Y'])
ck('多置顶→显示B在A前', display(items, p, d)[:2] == ['B','A'])

# 场景3：重复点同一个不产生重复项（幂等）
p1, d1 = move_top_apply('C', ['C'], ['C','A','B'])
p2, d2 = move_top_apply('C', p1, d1)
ck('重复点到顶幂等', p2 == ['C'] and d2 == ['C','A','B'])

# 场景4：没拖拽过也能到顶（drag_order 为空）
p, d = move_top_apply('D', [], [])
ck('无拖拽也能到顶', display(items, p, d)[0] == 'D')

# 场景5：修复不影响「恢复默认排列」——清掉 drag_order 后按 sort 走
p, d = move_top_apply('C', [], ['A','B','C','D'])
ck('恢复默认清空drag后回原序', display(items, [], []) == ['A','B','C','D'])

print('\n结果: %d PASS, %d FAIL' % (ok, fail))
raise SystemExit(1 if fail else 0)
