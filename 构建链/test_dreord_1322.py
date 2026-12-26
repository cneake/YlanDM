# -*- coding: utf-8 -*-
"""build440 拖拽重排纯逻辑测试：用 AST 从真实 app.py 抽四个纯函数执行，
零 Qt 依赖。覆盖：插到前/后、多选整组搬、拖到自己身上不动、恢复默认、
分类隔离 key、新项排末尾。"""
import ast
import os

APP = os.path.join(os.path.dirname(__file__), '..', '源码补丁', 'app.py')
src = open(APP, encoding='utf-8').read()
tree = ast.parse(src)
wanted = {'dreord_key', 'dreord_apply', 'dreord_move', 'dreord_drop_after'}
nodes = [n for n in tree.body
         if isinstance(n, ast.FunctionDef) and n.name in wanted]
assert {n.name for n in nodes} == wanted, '未找齐四个纯函数'
consts = ast.Module(body=nodes, type_ignores=[])
ns = {'DREORD_KEY_PREFIX': 'drag_order|'}
exec(compile(consts, APP, 'exec'), ns)

dreord_key = ns['dreord_key']
dreord_apply = ns['dreord_apply']
dreord_move = ns['dreord_move']
dreord_drop_after = ns['dreord_drop_after']

passed = 0
def check(cond, msg):
    global passed
    assert cond, 'FAIL: ' + msg
    passed += 1
    print('  ok -', msg)

print('[1] key 分类隔离')
check(dreord_key('桌面软件', '常用') != dreord_key('桌面软件', '开发'),
      '不同子组不同 key')
check(dreord_key('桌面软件', '常用') != dreord_key('网址', '常用'),
      '不同分类不同 key')
check(dreord_key('桌面软件', '常用') == 'drag_order|桌面软件|常用',
      'key 格式稳定')

print('[2] 插到目标前/后（单图标，用户核心场景）')
paths = ['a', 'b', 'c', 'd']  # a=百度网盘 ... d=夸克
# 把 d(夸克) 插到 a(百度网盘) 前面
check(dreord_move(paths, ['d'], 'a', False) == ['d', 'a', 'b', 'c'],
      '夸克拖到百度网盘前面')
check(dreord_move(paths, ['d'], 'a', True) == ['a', 'd', 'b', 'c'],
      '夸克拖到百度网盘后面')
# 把 a 插到末尾 c 后面
check(dreord_move(paths, ['a'], 'd', True) == ['b', 'c', 'd', 'a'],
      '首项拖到末项后面')

print('[3] 多选整组搬（保持组内相对顺序）')
paths2 = ['a', 'b', 'c', 'd', 'e', 'f']
check(dreord_move(paths2, ['e', 'f'], 'b', False) == ['a', 'e', 'f', 'b', 'c', 'd'],
      '选中 e,f 一起拖到 b 前，组内顺序不变')
check(dreord_move(paths2, ['a', 'c'], 'f', True) == ['b', 'd', 'e', 'f', 'a', 'c'],
      '不连续多选拖到末尾')

print('[4] 边界：拖到自己身上 / 目标在组内 → 不动')
check(dreord_move(paths, ['b'], 'b', False) == paths,
      '拖到自己身上不产生变化')
check(dreord_move(paths, ['b', 'c'], 'c', True) == paths,
      '目标在拖动组内 → 原样返回')
check(dreord_move(paths, ['a', 'b', 'c', 'd'], 'a', False) == paths,
      '全部都被拖动 → 原样返回')
check(dreord_move(paths, ['a'], '不存在', False) == paths,
      '目标不存在 → 原样返回')

print('[5] dreord_apply：应用顺序 + 新项排末尾')
items = [{'path': p, 'name': p.upper()} for p in paths]
order = ['d', 'a', 'b', 'c']
check([x['path'] for x in dreord_apply(items, order)] == ['d', 'a', 'b', 'c'],
      '按自定义顺序重排')
items2 = items + [{'path': 'z', 'name': 'Z'}]  # 新出现的项
check([x['path'] for x in dreord_apply(items2, order)] ==
      ['d', 'a', 'b', 'c', 'z'], '未列入的新项排末尾')
check([x['path'] for x in dreord_apply(items, [])] == paths,
      '空顺序 → 原样（恢复默认）')
check([x['path'] for x in dreord_apply(items, ['d'])] == ['d', 'a', 'b', 'c'],
      '部分顺序 → 列出的在前，其余保持原相对顺序')

print('[6] 落点前/后判定（格子左半=前，右半=后）')
check(dreord_drop_after(40, 37, 108) is False, '格子左半 → 插前面')
check(dreord_drop_after(120, 37, 108) is True, '格子右半 → 插后面')

print('\nALL PASS: %d checks' % passed)
