# 同版本封存验收 · 升级防复发 + 跳过此版本（2026-12-23）

> **同版本 1.3.26 重打包，未升版本号、未上线、未替换线上清单、未动真机目录。**
> 线上正式版仍为 `YlanDM_Setup_1.3.26.exe`（md5 `1208140278e1b47d5a8823f0d484165d`），
> 清单 `build 2026-12-22 / published 2026-12-22 12:45:00` 未改。本目录产物为**本地封存待发版**。

## 一、包含内容

1. 12-22 升级失败防复发策略（源码补丁 `update_badge.py` + `app.py` 四处接线）：
   `_yal/update_policy.json` 原子写、失败 1h/6h 退避、同版本 3 次静默、换版重置、rc=5 翻人话、启动自愈、手动检查出口；exe/zip 两条安装分支统一写失败标记。
2. 12-23 新增：`skip_version` 接进设置中心常规页（`settings_window.py`）：
   「检查更新」按钮（手动重试出口）+「跳过此版本 x.x.xx」按钮（仅在已发现更新且未跳过时显示；不受冷却/静默限制；只影响该版本，新版发布自动失效）。不改 `paint.py` 底图、不加新模块、不动主窗首帧渲染指纹。

## 二、真跑验收

| 项 | 结果 |
|---|---|
| `test_update_policy_20261222.py`（10 例） | ALL GREEN |
| `test_update_policy_flow_20261222.py`（端到端序列回归） | ALL GREEN |
| `test_skip_version_ui_20261223.py`（14 例） | RESULT PASS (14/14) |
| `run_patch.py py verify_1326.py <候选 exe>` | VERIFY PASS（PYZ modules 651） |
| `run_patch.py py verify_update_policy_pkg_20261223.py <候选 exe>` | VERIFY POLICY PASS（24 项特征） |
| `ISCC.exe ... YlanDM_G盘重建_1.3.26_防复发_20261223.iss` | Successful compile (250.000 sec) |
| `build_green_zip.py` | files 2249 / zero user-state files / builtin Yalan URL assets = 7 |

## 三、产物指纹（md5）

| 文件 | size | md5 |
|---|---|---|
| `构建链/YlanDM_1.3.26_policy_20261223.exe`（PYZ 补丁后主程序） | 7811957 | `f4f407bb4d090f4ede6108e0be9f3301` |
| `YlanDM_Setup_1.3.26_防复发_20261223.exe` | 549915129 | `31699b3c4130908349f96e95c9aa5ba4` |
| `YlanDM_1.3.26_防复发_20261223_win64.zip` | 601038621 | `fa989524f7e27ff9bf27ab633d40a38a` |
| `YlanDM_Setup_1.3.26.exe`（线上原版，未动） | 549774551 | `1208140278e1b47d5a8823f0d484165d` |
| `YlanDM_1.3.26_win64.zip`（线上原版，未动） | 601032074 | `65c6cccb27fde0e46559590250778d12` |

## 四、备份与回滚

- 构建源 exe 改前备份：`备份_打包防复发_20261223_1810/YlanDM.exe.before_policy`（即线上版 exe，md5 `ab34b92e432ab796bf8e5169a70977ae`）。
- 设置中心源码改前备份：`源码补丁/settings_window.py.bak_pre_skip_version_20261223`。
- 新增 ISS：`构建链/YlanDM_G盘重建_1.3.26_防复发_20261223.iss`（只改 OutputBaseFilename，OutputBaseFilename 指向候选名，不覆盖线上 ISS）。

## 五、待用户决定

此候选包尚未上线。若后续要发布：需用户明确授权「上线」，并生成对应的候选清单（md5/size 换成上表候选值）、按铁律 `.new 上传 → 远程 md5/size 校验 → rm 旧版 + mv 原子替换 → chown www:www → HTTP 复核`，且每次上传新安装包即删旧版本备份。同版本重发不会弹更新提示（要触发提示必须升号）。
