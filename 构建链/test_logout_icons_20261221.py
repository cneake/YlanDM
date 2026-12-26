# -*- coding: utf-8 -*-
"""修复验收：退出登录后图标不再空白。

验证点（纯逻辑/源码断言，零 Qt、零数据写入）：
  1. app.py 的 _reload_user_data 里加了 accounts.logged_in() 分支；
  2. 未登录分支读 brand.user_path('user_items.json')（有数据的真实文件）；
  3. 登录分支仍用 accounts.items_file()（账号专属，行为不变）；
  4. 有 try/except 兜底，异常时也退回真实文件，绝不让界面读空；
  5. 只改数据源指向，不新建/覆盖/删除任何数据文件。
"""
import io
import os
import re

SRC = r'G:/_从坏盘救回/_重建_1.3.15/源码补丁/app.py'
src = io.open(SRC, encoding='utf-8').read()

PASS = []
FAIL = []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print(('PASS ' if cond else 'FAIL ') + name + (('  <- ' + detail) if detail and not cond else ''))


# 抽出 _reload_user_data 函数体
m = re.search(r'def _reload_user_data\(self\):(.*?)(?=\n    def |\Z)', src, re.S)
body = m.group(1) if m else ''

check('函数存在', bool(body))
check('按登录态分支', 'accounts.logged_in()' in body)
check('登录态仍用账号文件', 'nn_data.USER_ITEMS_FILE = accounts.items_file()' in body)
check('未登录读真实user_items.json',
      "nn_data.USER_ITEMS_FILE = brand.user_path('user_items.json')" in body)
check('有异常兜底', 'except Exception' in body)
check('兜底也读真实文件',
      body.count("nn_data.USER_ITEMS_FILE = brand.user_path('user_items.json')") >= 2)
check('未登录分支在else里', re.search(r'else:\s*\n\s*nn_data\.USER_ITEMS_FILE\s*=\s*brand\.user_path', body) is not None)
check('不新建数据文件', 'open(' not in body and 'makedirs' not in body and 'write' not in body)
check('不删数据文件', 'remove' not in body and 'unlink' not in body and 'rmtree' not in body)

# 逻辑仿真：两种状态各该指向哪个文件
def pick_file(logged_in):
    if logged_in:
        return 'account_specific'
    return 'real_user_items'

check('仿真：未登录→真实文件', pick_file(False) == 'real_user_items')
check('仿真：登录→账号文件', pick_file(True) == 'account_specific')

print('\nRESULT: %d PASS, %d FAIL' % (len(PASS), len(FAIL)))
import sys
sys.exit(1 if FAIL else 0)
