# 清除垃圾规则补强验收（2026-12-23）

## 来源与边界
- 参考 GitHub 开源项目：`krezio/roomy`（MIT，C#/.NET 10）、`hsrxr/c-drive-cleaner`（MIT，Python）。
- **仅借鉴公开分类与安全护栏设计**，未下载/捆绑任何第三方二进制，未引入外部联网依赖。
- 改动落点：`源码补丁/junk_scan.py`（新增，替换基线 PYZ 内同名模块）；`junk_window.py` 与 `app.py` 零改动，现有「工具箱 → 实用修复 → 清除垃圾」窗口自动读取新增类别。
- 未升版本号（仍 1.3.26）、未上线、未覆盖线上正式版与已封存的防复发安装包、未改动真机目录。

## 新增 5 类文案（待用户过目确认）
| key | 标题 | 说明文案 | 来源 |
|---|---|---|---|
| `gpu` | 显卡着色器缓存 | NVIDIA / AMD / DirectX 的着色器缓存，可以放心清理，游戏或软件会自动重建（7 天前） | Roomy「Safe, unticked」 |
| `dev` | 开发工具缓存 | VS Code、npm、pip、Yarn、NuGet、Gradle、Cargo 的下载与编译缓存，可清理，下次构建会自动重下（7 天前） | Roomy / c-drive-cleaner |
| `app` | 常用软件缓存 | Discord、Spotify、Teams、Slack 的临时缓存，可清理，不影响聊天记录和登录状态（7 天前） | Roomy |
| `browser_more` | 其他浏览器缓存 | Firefox / Brave / Vivaldi / Opera 的网页缓存，只清 Cache 等缓存子目录，不动书签、密码、Cookie、历史（7 天前） | Roomy / c-drive-cleaner |
| `delivery` | 传递优化缓存 | Windows 更新分发缓存，可放心清理，系统需要时会重新下载（7 天前） | Roomy |

原有 8 类（temp / browser / thumbs / reports / logs / prefetch / update / empty）的 key、标题、说明逐字不变。
「你自己决定」类（旧安装器、休眠文件、Windows.old、长期未玩游戏、下载目录、微信/QQ 聊天数据库）**不纳入自动删除**。

## 安全护栏
- 白名单根全为系统临时/缓存路径；22 个有效根，均不在桌面/文档/下载/图片/视频/音乐/用户主目录内。
- 扫描时 + 删除前双 `_allowed()` 校验；路径归一化、大小写不敏感、根目录本身拒绝。
- 不跟随符号链接 / NTFS 联接点；Firefox Profiles 仅允许进入 Cache/cache2/Code Cache/GPUCache/StartupCache/ShaderCache 子目录。
- 受保护数据文件名硬拦截（Cookie、Bookmarks、Login Data、History、places.sqlite、key4.db、MicroMsg.db、NTUSER.DAT 等）。
- 保留期过滤（1/7 天）、`_ONLY_NAMES` 前缀限制、单根 6000 项上限、占用中文件跳过不强删、
  沿用「默认一项不勾 + 勾选后二次确认」；PowerShell 无窗口。
- `_expand` 手写 `%VAR%` 展开，不依赖 `ntpath.expandvars`（规避嵌入解释器 stdlib 混用时的路径展开失败）。

## 验收结果
| 检查 | 结果 |
|---|---|
| `test_junk_scan_ext_20261223.py`（契约/护栏/隔离删除/本机只读实扫） | 47 PASS, 0 FAIL |
| `verify_junk_ext_pkg_20261223.py`（嵌入 Python 3.12 内加载候选 exe 的 junk_scan） | VERIFY JUNK EXT PASS（13 类、22 有效根、路径展开正常） |
| `verify_1326.py` | VERIFY PASS |
| `verify_update_policy_pkg_20261223.py` | VERIFY POLICY PASS |
| `test_update_policy_20261222.py` / `test_update_policy_flow_20261222.py` / `test_skip_version_ui_20261223.py` | ALL GREEN / ALL GREEN / 14/14 PASS |

本机只读实扫（仅统计，未清理任何文件）：13 类共约 3.0 GB 候选，其中 dev 1.83 GB、temp 842 MB、browser 216 MB、browser_more 44 MB、thumbs 11.6 MB、update 5.2 MB、gpu 1.4 MB。

## 定稿与封存产物（2026-12-23 22:31 更新）
用户授权「按你的想法出结果我测试决定」：上表 5 类文案定稿、用最终候选 exe 重编 1.3.26 封存待发包；空间地图不做。

- 源码：`源码补丁/junk_scan.py` 19005 B / md5 `88be2bd06b1851cb6b6cfc6295ad2b38`
- 最终 exe：`构建链/YlanDM_1.3.26_junk_20261223.exe` = `YlanDM/YlanDM.exe`
  7814682 B / md5 `b0de3259a9dd7267bade26af726f001c`（含防复发策略 + 设置中心两按钮 + 13 类垃圾规则）
- 封存待发安装包：`YlanDM_Setup_1.3.26_防复发_20261223.exe`
  549918716 B / md5 `d6fb477cf97445bb071648d1865efc55`（ISCC 216.531 s，rc=0）
- 封存待发绿色包：`YlanDM_1.3.26_防复发_20261223_win64.zip`
  601041626 B / md5 `3a227a91cb2ead09dd59611f7e62ca26`（2249 文件，零用户状态，7 条内置网址）
- 旧封存版（md5 `31699b3c...` / `fa989524...`）与旧构建源 exe 已备份至 `备份_封存版替换前_20261223_2231/`，备份 md5 全 PASS。
- 线上正式版 `YlanDM_Setup_1.3.26.exe`（md5 `12081402...`）、`YlanDM_1.3.26_win64.zip`（md5 `65c6cccb...`）与线上更新清单均未动；`release_gate.py 1.3.26 --check` 通过；构建根仍只保留两个版本。

## 测试建议
1. 安装或解压封存待发版，打开「工具箱 → 实用修复 → 清除垃圾」，确认清单显示 13 类、默认一项不勾；
2. 先点「重新检查」看各类项数与大小，只勾选自己确认的类别，再点「清理勾选」+「确认执行清理」二次确认；
3. 重点核对新增类：显卡着色器缓存、开发工具缓存、常用软件缓存、其他浏览器缓存（不碰 Cookie/书签/历史）、传递优化缓存；
4. 同时复核设置中心常规页「检查更新」「跳过此版本」与启动不循环提示升级。
