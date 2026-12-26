# -*- coding: utf-8 -*-
"""2026-12-22 端到端序列回归：按 app.py 的接线顺序，重放今晚那串循环。

与 test_update_policy_20261222.py 的分工：那边锁单个纯函数的行为，
这里锁「启动 → 发现 → 装失败 → 再启动」整条链路最终会不会再骚扰用户。
所有策略判定都调真实 update_badge 函数，只有窗口/提示用替身记录可观察结果。
跑法：python 构建链/test_update_policy_flow_20261222.py
"""
import importlib.util
import os
import shutil
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), '源码补丁', 'update_badge.py')
spec = importlib.util.spec_from_file_location('ub_flow', SRC)
ub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ub)

CLOCK = [1797948000]


class FakeApp(object):
    """只记录可观察结果：徽标亮没亮、说了什么、有没有去下载。"""

    def __init__(self, root, local):
        self.root = root
        self.local = local
        self.badge = False
        self.toasts = []
        self.downloads = 0
        self.known = {}

    def forget(self):
        self.known = {}
        ub.clear_state(self.root)
        self.badge = False

    def remember(self, latest):
        """对应 _remember_update 的接线顺序。"""
        if not ub.is_newer(latest, self.local):
            return False
        pol = ub.load_policy(self.root)
        ok, _why = ub.should_offer_upgrade(pol, latest, self.local, now=CLOCK[0])
        if not ok:
            self.forget()
            return False
        self.known = {'version': latest}
        ub.save_state(self.root, latest, '', self.local)
        self.badge = True
        return True

    def boot(self, latest):
        """对应 _init_update_badge：先自愈，再按策略决定是否秒亮。"""
        if ub.self_heal(self.root, self.local):
            flag = os.path.join(self.root, ub.BACKUP_DIR, 'upgrade_failed.flag')
            if os.path.isfile(flag):
                os.remove(flag)
        self.known = ub.load_state(self.root)
        v = self.known.get('version')
        if ub.is_newer(v, self.local):
            ok, _ = ub.should_offer_upgrade(ub.load_policy(self.root), v,
                                            self.local, now=CLOCK[0])
            self.badge = bool(ok)
        else:
            self.badge = False
        return self

    def silent_check(self, latest):
        """对应启动 17s 的 _check_update(silent=True)。"""
        if self.remember(latest):
            self.toasts.append('发现新版本 %s，点标题栏 ↑ 可一键升级' % latest)

    def one_click(self, latest):
        """对应 _one_click_upgrade 的守门。"""
        pol = ub.load_policy(self.root)
        target = self.known.get('version') or pol.get('target') or ''
        ok, why = ub.should_offer_upgrade(pol, target, self.local, now=CLOCK[0])
        if not ok and why in ('too_many_failures', 'cooldown', 'skipped'):
            self.toasts.append('多次升级未成功，已暂时不再提醒；'
                               '想重试请到设置里手动「检查更新」')
            return
        self.downloads += 1

    def install_failed(self, latest, rc=5, now=None):
        """对应 _check_upgrade_failed：读 flag → 记失败 → 人话提示。"""
        now = CLOCK[0] if now is None else now
        text = '升级未完成（rc=%s），旧版本已保留；日志：xxx' % rc
        rc = ub.parse_failure_flag(text)
        pol = ub.load_policy(self.root)
        target = self.known.get('version') or pol.get('target') or latest
        if not ub.is_newer(target, self.local):
            ub.self_heal(self.root, self.local)
            self.forget()
            return
        pol = ub.record_failure(pol, target, rc, now=now)
        ub.save_policy(self.root, pol)
        _ok, why = ub.should_offer_upgrade(pol, target, self.local, now=now)
        advice = ub.failure_advice(rc)
        if why == 'too_many_failures':
            self.toasts.append('多次升级未成功（%s），已暂时不再提醒；'
                               '想重试请到设置里手动「检查更新」' % advice)
        elif why == 'cooldown':
            self.toasts.append('升级没装成：%s；稍后再自动提醒' % advice)
        else:
            self.toasts.append('升级没装成：%s；旧版本仍在，可稍后重试' % advice)


def run():
    d = tempfile.mkdtemp(prefix='ylan_flow_')
    try:
        # 今晚 21:51：本机 1.3.25，线上 1.3.26，第一次发现
        a = FakeApp(d, '1.3.25').boot('1.3.26')
        a.silent_check('1.3.26')
        assert a.badge is True and a.toasts[-1].startswith('发现新版本'), a.toasts

        # 21:51 升级失败：说原因，不说「请重新检查更新」
        a.install_failed('1.3.26', 5)
        assert '占用' in a.toasts[-1], a.toasts[-1]
        assert '请重新检查更新' not in a.toasts[-1], a.toasts[-1]

        # 21:57 冷却期内又启动：不亮灯、不弹发现新版本、点徽标也不再下载
        b = FakeApp(d, '1.3.25').boot('1.3.26')
        b.silent_check('1.3.26')
        assert b.badge is False, '冷却期内不应亮徽标'
        assert b.toasts == [], b.toasts
        b.one_click('1.3.26')
        assert b.downloads == 0, '冷却期内不应自动下载'

        # 再失败两次（每次跨过冷却），达上限
        CLOCK[0] += 40000
        b.install_failed('1.3.26', 5, CLOCK[0])
        CLOCK[0] += 40000
        b.install_failed('1.3.26', 5, CLOCK[0])
        assert ub.load_policy(d)['fail_count'] == 3, ub.load_policy(d)
        assert '已暂时不再提醒' in b.toasts[-1], b.toasts[-1]

        # 8 天后启动：依然静默，不再形成闭环
        CLOCK[0] += 8 * 86400
        c = FakeApp(d, '1.3.25').boot('1.3.26')
        c.silent_check('1.3.26')
        assert c.badge is False and c.toasts == [], (c.badge, c.toasts)
        c.one_click('1.3.26')
        assert c.downloads == 0, '达上限后不应再自动下载'

        # 新版本发布：重新给机会，不被旧失败永久锁死（只验纯逻辑，不落盘污染下一场景）
        p = ub.record_failure(ub.load_policy(d), '1.3.27', 5, CLOCK[0])
        ok, why = ub.should_offer_upgrade(p, '1.3.27',
                                          '1.3.25', now=CLOCK[0] + 3600)
        assert (ok, why) == (True, 'ok'), (ok, why)

        # 用户手动装好了（本机已是 1.3.26）：自愈清干净，无幽灵徽标
        e = FakeApp(d, '1.3.26').boot('1.3.26')
        assert e.badge is False, e.badge
        assert ub.load_state(d) == {} and ub.load_policy(d) == {}, '状态应自愈清空'
        print('PASS 完整循环回归：首次发现 → 失败说原因 → 冷却 → 3 次静默 → 新版重开 → 已装好自愈')
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == '__main__':
    run()
    print('ALL GREEN')
