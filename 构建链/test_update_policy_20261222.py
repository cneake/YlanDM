# -*- coding: utf-8 -*-
"""2026-12-22 回归：升级失败不得形成「提示 → 装失败 → 再提示」闭环。

复现的是今晚真实场景：本机 1.3.25、线上 1.3.26，静默安装被
icreateLol.exe 占用 VCRUNTIME140.dll 反复 rc=5 回滚，而升级脚本既
没有失败次数也没有冷却，用户每次启动都被引导去「重新检查更新」。

这些断言全部针对**行为**（跑起来返回什么、文件最终在不在），
不是「代码里有没有某段字」。
跑法：python 构建链/test_update_policy_20261222.py
"""
import importlib.util
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), '源码补丁', 'update_badge.py')

spec = importlib.util.spec_from_file_location('update_badge_under_test', SRC)
ub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ub)

NOW = 1797948000          # 固定时钟，断言不依赖真实时间
TARGET = '1.3.26'
LOCAL = '1.3.25'


def check(name, fn):
    fn()
    print('PASS', name)


def t_baseline():
    """没失败过、本机落后：应当允许提示与一键升级。"""
    ok, why = ub.should_offer_upgrade({}, TARGET, LOCAL, now=NOW)
    assert (ok, why) == (True, 'ok'), (ok, why)


def t_current_selfheal():
    """本机已经达到目标版本：绝不能再亮灯（今晚 exe 已 1.3.26 的幽灵提示）。"""
    ok, why = ub.should_offer_upgrade({'target': TARGET, 'fail_count': 3},
                                      TARGET, '1.3.26', now=NOW)
    assert (ok, why) == (False, 'current'), (ok, why)


def t_first_failure_cooldown():
    """第 1 次失败：冷却 1 小时内不提示，过了就恢复。"""
    p = ub.record_failure({}, TARGET, rc=5, now=NOW)
    assert p['fail_count'] == 1 and p['target'] == TARGET, p
    ok, why = ub.should_offer_upgrade(p, TARGET, LOCAL, now=NOW + 60)
    assert (ok, why) == (False, 'cooldown'), (ok, why)
    ok, why = ub.should_offer_upgrade(p, TARGET, LOCAL, now=NOW + 3600)
    assert (ok, why) == (True, 'ok'), (ok, why)


def t_three_failures_stop():
    """连续 3 次失败：彻底停提示，7 天后也不再骚扰。"""
    p = {}
    for i in range(3):
        p = ub.record_failure(p, TARGET, rc=5, now=NOW + i * 40000)
    assert p['fail_count'] == 3, p
    ok, why = ub.should_offer_upgrade(p, TARGET, LOCAL,
                                      now=NOW + 8 * 86400)
    assert (ok, why) == (False, 'too_many_failures'), (ok, why)


def t_new_version_resets():
    """换了新版本发布：重新给一次机会，不能被旧版本的失败永久锁死。"""
    p = {}
    for i in range(3):
        p = ub.record_failure(p, TARGET, rc=5, now=NOW + i * 40000)
    p2 = ub.record_failure(p, '1.3.27', rc=5, now=NOW + 200000)
    assert p2['fail_count'] == 1 and p2['target'] == '1.3.27', p2
    ok, why = ub.should_offer_upgrade(p2, '1.3.27', LOCAL, now=NOW + 200000 + 3600)
    assert (ok, why) == (True, 'ok'), (ok, why)


def t_success_clears():
    p = ub.record_failure(ub.record_failure({}, TARGET, 5, NOW), TARGET, 5, NOW + 40000)
    p2 = ub.record_success(p, TARGET)
    ok, why = ub.should_offer_upgrade(p2, TARGET, LOCAL, now=NOW)
    assert (ok, why) == (True, 'ok'), (ok, why, p2)


def t_skip():
    p = ub.skip_version({}, TARGET)
    ok, why = ub.should_offer_upgrade(p, TARGET, LOCAL, now=NOW)
    assert (ok, why) == (False, 'skipped'), (ok, why)
    # 跳过的只是这个版本，下一个版本照常提示
    ok, why = ub.should_offer_upgrade(p, '1.3.27', LOCAL, now=NOW)
    assert (ok, why) == (True, 'ok'), (ok, why)


def t_advice_and_flag():
    assert '占用' in ub.failure_advice(5), ub.failure_advice(5)
    assert '手动' in ub.failure_advice(None), ub.failure_advice(None)
    assert ub.parse_failure_flag('升级未完成（rc=5），旧版本已保留；日志：xxx') == 5
    assert ub.parse_failure_flag('升级未完成，旧版本已保留') is None


def t_policy_io_and_selfheal():
    """磁盘行为：坏文件容错 + 原子写 + 已达标自愈清干净。"""
    d = tempfile.mkdtemp(prefix='ylan_policy_')
    try:
        assert ub.load_policy(d) == {}
        assert ub.save_policy(d, {'target': TARGET, 'fail_count': 3}) is True
        assert ub.load_policy(d)['fail_count'] == 3
        with open(ub.policy_path(d), 'w', encoding='utf-8') as f:
            f.write('{ not json')
        assert ub.load_policy(d) == {}          # 坏文件绝不影响启动

        # 今晚的残留：状态说发现 1.3.26、策略记着 3 次失败，但 exe 其实是 1.3.26
        ub.save_state(d, TARGET, '', LOCAL)
        ub.save_policy(d, {'target': TARGET, 'fail_count': 3,
                           'last_rc': 5, 'suppressed_until': NOW + 999999})
        assert os.path.isfile(ub.state_path(d))
        assert ub.self_heal(d, '1.3.26') is True
        assert not os.path.isfile(ub.state_path(d)), '状态文件应被自愈清掉'
        assert ub.load_policy(d) == {}, '策略应被自愈清掉'
        assert ub.self_heal(d, '1.3.26') is False   # 幂等
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t_boundaries():
    """边界/对抗：空值、非法字段、超大数值、外部写入失败路径。"""
    assert ub.should_offer_upgrade({}, '', LOCAL, now=NOW)[1] == 'current'
    ok, why = ub.should_offer_upgrade(
        {'fail_count': 'oops', 'suppressed_until': 'x'}, TARGET, LOCAL, now=NOW)
    assert (ok, why) == (True, 'ok'), (ok, why)      # 坏字段不能锁死用户
    assert ub.should_offer_upgrade({'suppressed_until': 10 ** 15},
                                   TARGET, LOCAL, now=NOW)[1] == 'cooldown'
    assert ub.parse_failure_flag(None) is None
    assert ub.parse_failure_flag('没有 rc 的旧标记') is None
    p = ub.record_failure({}, TARGET, rc=None, now='bad')
    assert p['fail_count'] == 1 and isinstance(p['last_fail_at'], int), p
    d = tempfile.mkdtemp(prefix='ylan_bound_')
    try:
        blocker = os.path.join(d, 'block')
        with open(blocker, 'w') as f:
            f.write('x')
        # 父路径是文件 → 写失败必须返回 False 且不抛
        assert ub.save_policy(os.path.join(blocker, 'sub'), {'a': 1}) is False
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == '__main__':
    for n, f in sorted((k, v) for k, v in globals().items()
                       if k.startswith('t_') and callable(v)):
        check(n, f)
    print('ALL GREEN')
