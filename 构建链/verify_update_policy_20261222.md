# 验证报告 · 升级失败防复发（2026-12-22）

工件根：G:\_从坏盘救回\_重建_1.3.15（本次沿用项目既有「构建链/」验收脚本惯例，未新建 spec 体系）

## 一、要根治的问题

今晚真实事故：静默安装被 WeGame 的 `icreateLol.exe` 占用 `_internal\VCRUNTIME140*.dll` → Inno rc=5 回滚 → 旧版保留；而升级链路**没有失败次数、没有冷却、没有退出通道、状态不能自愈**，于是「亮徽标 → 提示 → 点一键升级 → 装失败 → 重启再提示」形成闭环。另有幽灵提示：新版 exe 已落地（1.3.26），状态文件却仍停在「本机 1.3.25 / 发现 1.3.26」。

## 二、改动清单

| 文件 | 改了什么 |
| --- | --- |
| `源码补丁/update_badge.py` | 新增「升级失败策略」纯逻辑区：`update_policy.json` 原子读写、`should_offer_upgrade` / `record_failure` / `record_success` / `skip_version` / `failure_advice` / `parse_failure_flag` / `self_heal`；常量 `MAX_FAILS=3`、`COOLDOWN_STEPS=(0,3600,21600)`、`SUPPRESS_SECONDS=7天`；`setup_script` 成功分支清策略、失败标记带 rc；`apply_script`（zip 分支）失败也统一写标记、成功清策略 |
| `源码补丁/app.py` | `_init_update_badge` 启动自愈 + 亮灯前查策略；`_remember_update` 统一守门（静默/手动两条路径都收敛）；`_one_click_upgrade` 抑制时不再下载、给手动出口；`_check_upgrade_failed` 记失败 + rc 翻人话 + 按策略分级提示 + 写入失败上浮；`_check_upgrade_failed` 不再说「请重新检查更新」 |
| `构建链/test_update_policy_20261222.py` | 纯逻辑单测 10 例（含边界/对抗） |
| `构建链/test_update_policy_flow_20261222.py` | 端到端序列回归：按 app.py 接线顺序重放今晚闭环 |

策略行为：第 1/2 次失败分别冷却 1h / 6h；同一版本连续 3 次失败后**该版本静默**（7 天后也不再骚扰）；新版发布时计数重置重新给机会；用户手动跳过只影响该版本；本机版本已达目标则自愈清状态与策略、熄灯。

## 三、逐任务验证证据

命令与输出（均在 `构建链/` / `源码补丁/` 下真跑）：

1. **TDD 红**：先写 `test_update_policy_20261222.py` 跑 → `AttributeError: module ... has no attribute 'failure_advice'`（红）。
2. **TDD 绿**：实现后 `python 构建链/test_update_policy_20261222.py` → 10 个 `PASS` + `ALL GREEN`。
3. **变异自查**：把 `MAX_FAILS = 3` 改成 `99`，`t_three_failures_stop` 变红 `(True, 'ok')`；还原后重跑 `ALL GREEN`。测试真咬合实现，不是装饰品。
4. **端到端序列回归**：`python 构建链/test_update_policy_flow_20261222.py` → `PASS 完整循环回归：首次发现 → 失败说原因 → 冷却 → 3 次静默 → 新版重开 → 已装好自愈` / `ALL GREEN`。过程中发现并修正了替身时钟注入与场景污染两处测试自身问题。
5. **边界/对抗**（`t_boundaries`）：空/非法 target、坏字段 `fail_count='oops'`、超大 `suppressed_until=10^15`、`parse_failure_flag(None)`、`record_failure(now='bad')`、父路径为文件的写入失败 → 全部通过；实现侧据红改绿补了 `_int` 兜底。
6. **外部写入不静默丢**：`save_policy` 返回 False 时 `_check_upgrade_failed` 上浮到用户可见 toast 并留手动出口。
7. **语法**：`compile()` 检查 `app.py`、`update_badge.py` 均 `OK`。
8. **生成物复核**：`setup_script` / `apply_script` 关键行打印核对；`write_setup_script` / `write_apply_script` 写出的 .cmd 按 GBK 可完整解码（78 / 74 行），中文目录场景不坏。

## 四、CRO 代码审查闸门（未通过，如实记录）

- 已装：`npm install -g --registry=https://registry.npmmirror.com @alibaba-group/open-code-review` → `open-code-review v1.15.0 (b4f617a6) windows/amd64`。
- 接通失败：`ocr llm test` →
  `[E_CRO_LLM_AUTH] resolve LLM endpoint: no valid LLM endpoint configured; one of OCR_LLM_URL/OCR_LLM_TOKEN/OCR_LLM_MODEL, ~/.opencodereview/config.json, or ANTHROPIC_BASE_URL/ANTHROPIC_AUTH_TOKEN/ANTHROPIC_MODEL must be set`
- 按技能纪律：**没有降级档，不用「人工按清单看一遍」冒充机审**，故本次未跑 `ocr scan` 的审查输出，闸门状态为**未接通/未通过**。
- 下一步（需用户自己的模型凭据，不代填、不索要明文）：`ocr config provider` 选供应商 → 填自己的 API key → `ocr config model` → `ocr llm test` 通过后再跑
  `ocr scan --path G:\_从坏盘救回\_重建_1.3.15\源码补丁 --audience agent --background "亚蓝桌面管家一键升级失败防复发；重点看状态文件原子写、失败计数边界、提示是否会形成循环" --output <文件>`。
  本机无 Git 仓库，故用 `scan` 而非 `review`。

## 五、环境与交付清单

- 新装全局工具：`@alibaba-group/open-code-review` v1.15.0（`ocr version` 已验）。
- 改动前备份：`源码补丁/update_badge.py.bak_pre_inno_log_20261222`（上一轮）；本轮改动均可用该备份与日志比对。
- 未打包、未上线、未上传、未升版本号、未动服务器数据、未杀任何 LOL/WeGame 进程；改动只在权威源码 + 两个验收脚本。

## 六、已知限制

- 策略改动在**权威源码**里，需下次打包才进入 exe；本机当前运行的 1.3.26 exe 仍是旧逻辑（但今晚已把残留状态清干净，不会循环提示）。
- `skip_version` 已实现且有单测，但尚未接进设置 UI（预留接口，需要时再接）。
- CRO 机审未接通（见第四节），本次验收证据由两套真跑测试 + 变异自查 + compile + 生成物复核背书。
- 未验证项：真实 Inno 安装成功/失败全链路在当前环境重跑（今晚已用真实安装包带 /LOG 复现过 rc=5 与 rc=5 回滚，未再重复安装）。
