; 亚蓝桌面管家 一键安装脚本（Inno Setup 6.7.4）
; 编译：ISCC.exe YlanDM_G盘重建_1.3.XX.iss
; ★ 2026-12-16 路径参数化：不再把盘符写死在脚本里。
;   历史教训：原 installer/YlanDM.iss 全篇硬编码 E:，E 盘一掉 ISCC 直接找不到
;   文件、构建链整体跑不通；重建时改成 G: 后仍是绝对路径，换盘照样会重演。
;   三个根均可用 ISCC 的 /D 覆盖（命令行优先），未传 /D 时走默认值：
;     BuildRoot  = 构建工作区（含 YlanDM\ 构建源、源码补丁、构建链）
;     AssetsDir  = 安装向导素材（ico/bmp/isl/license）
;     OutputRoot = 安装包输出目录，默认等于 BuildRoot
;   例：ISCC.exe /DBuildRoot=D:\YlanDM_build /DAssetsDir=D:\YlanDM_build\assets ^
;       /DOutputRoot=D:\YlanDM_build\out YlanDM_G盘重建_1.3.25.iss
;   只改输出位置做验证：ISCC.exe /DOutputRoot=D:\_ylan_iss_test <本文件>

#ifndef BuildRoot
  #define BuildRoot "G:\_从坏盘救回\_重建_1.3.15"
#endif
#ifndef AssetsDir
  #define AssetsDir "G:\_从坏盘救回\wokBudyy\桌面管理\niuniu\installer"
#endif
#ifndef OutputRoot
  #define OutputRoot BuildRoot
#endif

[Setup]
AppName=亚蓝桌面管家
AppVersion=1.3.26
AppVerName=亚蓝桌面管家 1.3.26
AppPublisher=亚蓝 (Ylan)
AppPublisherURL=https://www.eake.cn/
; build381：默认安装目录改纯英文，避免中文路径下 QtWebEngine 初始化崩溃
; （音乐窗会被 webengine_guard 拦成静态快照）。UsePreviousAppDir=no 已在位，
; 升级不会被注册表旧中文目录覆盖。
DefaultDirName={localappdata}\YlanDM
UsePreviousAppDir=no
DefaultGroupName=亚蓝桌面管家
OutputDir={#OutputRoot}
OutputBaseFilename=YlanDM_Setup_1.3.26_防复发_20261223
SetupIconFile={#AssetsDir}\setup.ico
UninstallDisplayIcon={app}\YlanDM.exe
WizardImageFile={#AssetsDir}\wizard.bmp
WizardSmallImageFile={#AssetsDir}\wizard_small.bmp
LicenseFile={#AssetsDir}\license.txt
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
WizardStyle=modern
DisableWelcomePage=no
; 卸载前先关闭仍在运行的本体，否则 {app} 下的 dll/exe 被占用会删不干净。
CloseApplications=yes
; ★ build446 (1.3.15)：源目录必须指向本次「ACE 无黑框 + 卸载按钮恢复 + 系统工具组」产物 build446。
;   历史教训：曾出现版本号写新版、内容却是旧构建，新机装完照旧不合格。
SourceDir={#BuildRoot}\YlanDM
; 内置简体中文语言包（instaler 目录下的 ChineseSimplified.isl），安装向导全中文
ShowLanguageDialog=no

[Languages]
Name: "chinesesimplified"; MessagesFile: "{#AssetsDir}\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "额外任务："; Flags: unchecked

[Icons]
Name: "{group}\亚蓝桌面管家"; Filename: "{app}\YlanDM.exe"; IconFilename: "{app}\YlanDM.exe"
Name: "{group}\卸载 亚蓝桌面管家"; Filename: "{uninstallexe}"
Name: "{autodesktop}\亚蓝桌面管家"; Filename: "{app}\YlanDM.exe"; IconFilename: "{app}\YlanDM.exe"; Tasks: desktopicon

[Files]
; 发布铁律：全新安装零用户收纳；「网址」分类里的亚蓝官方内置入口属产品自带，必须保留。
; 2026-12-15 事故修复：绝不把用户状态文件打进安装包，升级时就不会覆盖
; 用户已有的 user_items.json / cats_user.json（否则更新后收纳图标全消失）。
Source: "*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "user_items.json;cats_user.json;ui_prefs.json;userdata_rev.json;music_lib.json;music_collection.json;music_imported.json;music_sources.json;music_tags.json;*.bak_*;crash.log;_yal\*;_settings\*;ylan_team_data\*"

[UninstallDelete]
; ★ 1.3.11：用户数据按「升级不覆盖」设计全落在 {app}（exe 同级）：
;   user_items.json / cats_user.json / _yal\（账号、登录态、缓存）/ _settings\（prefs）。
;   Inno 默认只删自己装过的文件，这些运行时生成的目录会留一地残渣。
;   卸载 = 用户主动不要了，整包清空，不留任何一个字节。
Type: filesandordirs; Name: "{app}"

[Run]
Filename: "{app}\YlanDM.exe"; Description: "启动 亚蓝桌面管家"; Flags: nowait postinstall skipifsilent
