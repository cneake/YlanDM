# -*- coding: utf-8 -*-
"""验收：注册强制邮箱 + 密码输入「每敲一个字立刻变圆点」+ 二次确认。

验证点（纯逻辑/源码断言，零 Qt、零数据写入）：
  1. 注册页邮箱框文案改为必填；引导文案不再说「选填」；
  2. _do_register 里邮箱为空被拦截、格式不对被拦截，且不再允许「留空」；
  3. 2026-12-22 全局有效密码框统一 QLineEdit.Password（含登录/注册/改密共 7 处）；
  4. 不再有 PasswordEchoOnEdit、不再有 QLineEdit.Normal 明文密码框；
  5. 上一轮多余的「隐藏密码」切换按钮已移除；
  6. 找回弹窗旧流程仍整段注释保留（可恢复）；
  7. 注册仍把 email 传给 account.register（服务端字段不变）。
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


# 抽出相关函数体
def body(name):
    m = re.search(r'def ' + name + r'\(self\):(.*?)(?=\n    def |\Z)', src, re.S)
    return m.group(1) if m else ''

reg = body('_do_register')
reset = re.search(r'class ResetPasswordDialog\(QDialog\):(.*?)(?=\nclass |\Z)', src, re.S)
reset = reset.group(1) if reset else ''

# ---- 1. 注册强制邮箱：文案 ----
check('邮箱框文案改必填', '必填，用于找回密码和接收通知' in src)
check('不再有「选填，忘记密码时靠它找回」', '选填，忘记密码时靠它找回' not in src)
check('引导文案不再说选填', '邮箱选填用于找回' not in src)
check('引导文案改为必填', '邮箱必填用于找回' in src)

# ---- 2. 注册强制邮箱：校验逻辑 ----
check('邮箱为空被拦截', "if not e:" in reg and '邮箱必填，用于找回密码和接收通知' in reg)
check('邮箱格式校验无条件执行', "if '@' not in e or '.' not in e.rsplit('@', 1)[-1]:" in reg)
check('格式错误文案不再说留空', '或留空' not in reg)
check('格式错误文案明确', '邮箱格式不对，请填正确的邮箱' in reg)
check('仍传 email 给 register', 'account.register(u, p, u, e)' in reg)

# 纯逻辑复现注册校验
def reg_validate(u, e, p, p2):
    if not (u and p and p2):
        return '请把注册信息填完整'
    if not e:
        return '邮箱必填，用于找回密码和接收通知'
    if '@' not in e or '.' not in e.rsplit('@', 1)[-1]:
        return '邮箱格式不对，请填正确的邮箱'
    if p != p2:
        return '两次输入的密码不一致'
    return None

check('逻辑：无邮箱被拦', reg_validate('u1', '', 'abc123', 'abc123') == '邮箱必填，用于找回密码和接收通知')
check('逻辑：坏邮箱被拦', reg_validate('u1', 'abc', 'abc123', 'abc123') == '邮箱格式不对，请填正确的邮箱')
check('逻辑：合法邮箱放行', reg_validate('u1', 'a@b.com', 'abc123', 'abc123') is None)

# ---- 3. 全局密码输入模式（2026-12-22：每敲一字立刻变圆点 = Password） ----
echo_calls = re.findall(r'setEchoMode\((QLineEdit\.\w+)\)',
                       '\n'.join(l for l in src.splitlines() if not l.lstrip().startswith('#')))
check('所有有效 setEchoMode 都是 Password',
      bool(echo_calls) and all(x == 'QLineEdit.Password' for x in echo_calls),
      'modes=%s' % sorted(set(echo_calls)))
check('覆盖全部有效密码框（7 处）', len(echo_calls) == 7, 'count=%d' % len(echo_calls))
check('无 PasswordEchoOnEdit 有效调用', not echo_calls or 'QLineEdit.PasswordEchoOnEdit' not in echo_calls)
check('无明文 Normal 密码框', 'self._new.setEchoMode(QLineEdit.Normal)' not in src)

# 找回弹窗旧流程专用断言（整段注释保留，不生效）
check('重置框旧新密码框仍注释保留',
      '# self._new.setEchoMode(QLineEdit.PasswordEchoOnEdit)' in reset)
check('重置框旧确认框仍注释保留',
      '# self._new2.setEchoMode(QLineEdit.PasswordEchoOnEdit)' in reset)

# ---- 4. 切换按钮已移除 ----
check('隐藏密码按钮已移除', 'QPushButton(\'隐藏密码\'' not in src)
check('_eye 切换逻辑已移除', 'def _toggle_eye' not in src and 'self._eye' not in src)

# ---- 5. 二次确认仍保留 ----
check('二次确认框仍在', 'self._new2 = QLineEdit(self)' in reset)
check('两次不一致仍拦截', 'p != p2' in reset)
check('提交仍用 _new', 'account.reset_password(u, e, c, p)' in reset)

print('\n== %d PASS / %d FAIL ==' % (len(PASS), len(FAIL)))
if FAIL:
    print('FAILED:', FAIL)
    raise SystemExit(1)
