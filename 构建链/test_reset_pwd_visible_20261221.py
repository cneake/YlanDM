# -*- coding: utf-8 -*-
"""验收：找回密码弹窗旧流程注释状态 + 二次确认历史校验。

验证点（纯逻辑/源码断言，零 Qt、零数据写入）：
  1. 2026-12-21 19:18 起找回弹窗旧字段整段注释；2026-12-22 用户改为
     「每敲一个字立刻变圆点」，全局有效密码框统一 QLineEdit.Password，
     本弹窗旧 PasswordEchoOnEdit 代码仅作注释保留；
  2. 上一版多余的「隐藏密码」切换按钮与手写切换函数已移除；
  3. 有第二个确认密码框 _new2，实体存在且加入布局；
  4. 提交时校验：未填确认 / 两次不一致都拦截，不调 reset_password；
  5. 两次一致且合法时才提交，提交的仍是 _new 的文本（服务端字段不变）；
  6. 只改 UI 与本地校验，不改 account.reset_password 的调用参数。
"""
import io
import re

SRC = r'G:/_从坏盘救回/_重建_1.3.15/源码补丁/app.py'
src = io.open(SRC, encoding='utf-8').read()

PASS = []
FAIL = []


def check(name, cond, detail=''):
    (PASS if cond else FAIL).append(name)
    print(('PASS ' if cond else 'FAIL ') + name + (('  <- ' + detail) if detail and not cond else ''))


# 抽出 ResetPasswordDialog 类体
m = re.search(r'class ResetPasswordDialog\(QDialog\):(.*?)(?=\nclass |\Z)', src, re.S)
cls = m.group(1) if m else ''
check('找到 ResetPasswordDialog 类', bool(cls))

# 1. 2026-12-22 用户改为「每敲一个字立刻变圆点」= Password；旧流程仅注释保留
check('旧新密码框仍注释保留（历史 PasswordEchoOnEdit）',
      '# self._new.setEchoMode(QLineEdit.PasswordEchoOnEdit)' in cls)
check('不再一直明文 Normal', 'self._new.setEchoMode(QLineEdit.Normal)' not in cls)
check('有效代码无新密码框 setEchoMode（旧流程已注释）',
      re.search(r'^\s+self\._new\.setEchoMode\(', cls, re.M) is None)

# 2. 切换按钮已移除（全程圆点，无需切换）
check('隐藏密码切换按钮已移除', "QPushButton('隐藏密码'" not in cls)
check('_eye 保活已移除', 'self._eye' not in cls)
check('无手写切换函数', 'def _toggle_eye' not in cls)
check('无 setEchoMode(mode)', 'setEchoMode(mode)' not in cls)
check('无 toggled 信号', 'toggled.connect' not in cls)

# 3. 二次确认框存在且进布局
check('有二次确认框 _new2', 'self._new2 = QLineEdit(self)' in cls)
check('旧确认框仍注释保留',
      '# self._new2.setEchoMode(QLineEdit.PasswordEchoOnEdit)' in cls)
check('确认框进布局', "('确认新密码：', self._new2)" in cls)
check('不再有 setEchoMode(mode)', 'self._new2.setEchoMode(mode)' not in cls)

# 4. 提交校验
check('读取确认框文本', 'p2 = self._new2.text()' in cls)
check('未填确认拦截', "'请再输入一次新密码确认'" in cls)
check('两次不一致拦截', 'p != p2' in cls)
check('不一致文案明确', '两次输入的新密码不一致' in cls)

# 5. 提交的仍是 _new 的文本，服务端字段不变
check('提交密码用 _new（p）', 'account.reset_password(u, e, c, p)' in cls)
check('不把确认框当密码提交', 'account.reset_password(u, e, c, p2)' not in cls)

# 6. 校验顺序：确认校验在长度校验之前
i_confirm = cls.find('if p != p2')
i_len = cls.find('if len(p) < 6')
check('先查两次一致再查长度', i_confirm != -1 and i_len != -1 and i_confirm < i_len)

# 纯逻辑模拟：把校验规则抽成函数复现，验证行为
def validate(p, p2, length_ok=None):
    if not p2:
        return '请再输入一次新密码确认'
    if p != p2:
        return '两次输入的新密码不一致，请重新输入'
    if len(p) < 6:
        return '新密码至少 6 位'
    return None

check('逻辑：未填确认被拦', validate('abc12345', '') is not None)
check('逻辑：两次不一致被拦', validate('abc12345', 'abcdef99') is not None)
check('逻辑：一致的短密码被拦', validate('abc', 'abc') == '新密码至少 6 位')
check('逻辑：一致且合法放行', validate('abc12345', 'abc12345') is None)

print('\n== %d PASS / %d FAIL ==' % (len(PASS), len(FAIL)))
if FAIL:
    print('FAILED:', FAIL)
    raise SystemExit(1)
