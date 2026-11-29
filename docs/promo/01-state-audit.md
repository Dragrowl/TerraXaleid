# 0.1.0 状态核账 + 卖点核实（宣传片事实底座）

核对时间：2026-11-30 04:35（Asia/Hong_Kong）
核对方式：读代码 / 读产物 / 跑自检 / 实测 Windows 端 / 实测 MuMu 模拟器（Android 15）。
**本文件里每一条都是查过的，不是从文档抄的。**

---

## 一、版本核账

| 位置 | 值 | 状态 |
|---|---|---|
| `windows\TerraXaleid.App\TerraXaleid.App.csproj` | `<Version>0.1.0-rc.18</Version>` + `<FileVersion>0.1.0.18</FileVersion>` | ✅ 现役（2026-11-30 由 `beta.5` 并入 `rc` 线） |
| `android\app\build.gradle.kts` | `versionName = "0.1.0-rc.18"` / `versionCode = 47` | ✅ 现役 |
| `windows\installer\TerraXaleid.iss` | `AppVersion "0.1.0-rc.18"` / `VersionInfoVersion=0.1.0.18` | ✅ 已同步 |
| 仓库根 `VERSION` | `0.1.0-dev.1` → 已改 `0.1.0-rc.18` | ✅ 2026-11-30 修正 |
| git HEAD | `9fd5b03` | ✅ |
| 模拟器实装 | `0.1.0-rc.18` / `versionCode 47` | ✅ 我装的，装成功 |

结论（2026-11-30 更新）：**0.1.0 正式版尚不存在**，现状是**双端同号 `0.1.0-rc.18`**。宣传片若打 `0.1.0` 大标题，不能把 `rc` 说成正式版。

## 二、各平台实测

| 平台 | 实测结论 | 证据 |
|---|---|---|
| L1 Python / C# / Kotlin | 三方自检全绿 | `scripts\verify-all.ps1` → `RESULT: PASS`（0.9s / 6s / 10.2s） |
| Windows 桌面端 | 真机跑通：世界列表（17 世界）→ 角色列表（9 角色）→ 点亮 → 撤销 | 截图 + 文件字节数回归 |
| Android | rc.18 在 MuMu（Android 15，API 35）启动成功，首次运行弹权限引导页 | `adb` 实测截图 |
| CLI | `dist\TerraXaleid-0.1.0-rc.18-win-x64-singlefile.exe`（68 MB 单文件，免运行时） | 产物存在 |

## 三、卖点核实（逐条，带证据）

| # | 卖点 | 判定 | 证据 |
|---|---|---|---|
| S1 | 整张地图一次点亮，无黑区 | ✅ **成立** | maintainer 实机按 M 验证记录（CHANGELOG rc.18，含取色 `121,121,121` / `50,45,39`）；我这边点亮产物 1,863,180 B 可解码出 6,114,783 个有效格 |
| S2 | 世界文件一字节不动 | ✅ **成立，且有本机铁证** | 我 04:23 点亮、04:35 撤销后，`柔弱的颤抖几把.wld` 仍是 `6,963,160 B`，`LastWriteTime = 04:07:17`（＝游戏自己存档时刻，未被工具碰过）。代码侧 grep 无任何 `.wld` 写入路径，`WorldFile.cs:11` 注释 "Read-only by construction" |
| S3 | 手机端不需要电脑 / 不需要 adb | ✅ **成立** | Shizuku 路径在 Android 侧出现 121 处；全仓库 Android 代码 **0 处** `su` / `Runtime.exec` / `ProcessBuilder`；另有便携目录兜底 |
| S4 | 写前自动备份、一键撤销 | ✅ **成立** | 实测：点亮 → 点「撤销本次」→ 文件从 1,863,180 B 还原为 1,892,790 B 且 mtime 保持 04:07:17；轮换 `.map → .bak → .bak.1 → .bak.2`（`MainWindow.xaml.cs:832` 注释与实现一致，上限 2 份） |
| S5 | 地图删回全黑重新探索 | ✅ **成立** | `MainWindow.xaml.cs:809 OnDeleteMap`；Android 侧同功能 |
| S6 | 三语言逐格一致 | ✅ **成立** | `docs/L1-STATUS.md:32` 三方 `GridDigest = D4FEC839…FB5DE`；`:33` C# 与 Python 整文件 sha256 相同 `ABEBD4AB…1290150`（2,179,420 B）。**限定**：整文件 sha256 只覆盖有 PC 写出的 C#/Python，Kotlin 无 PC 写出（见"不可以说"） |
| S7 | 四语言界面 + 深色/OLED | ✅ **成立** | `values`(简中) / `values-en` / `values-ja` / `values-zh-rTW` 四套，`update_*` 各 9 条齐；Windows `App.Background #000000`（`MainWindow.xaml.cs:1287`）；`values-night` |
| S8 | 支持 1.4.5.x 与 1.4.6 | ✅ **成立** | 三语言均双版本：`MapHeader.cs:29/41`（33097/329）、`MapHeader.kt:57`、`mapfmt.py:60-61`（33094/33097）、`worldfmt.py:212`（326/329） |
| S9 | 桌面端免装 Python，单文件双击即用 | ✅ **成立** | `dist\TerraXaleid-0.1.0-rc.18-win-x64-singlefile.exe` 68 MB 自包含 |
| S10 | 免费开源 GPL-3.0-or-later，无账号无云 | ✅ **成立** | LICENSE；代码无任何网络登录；Android 全应用仅「检查更新」一次 GET |

## 四、明确不能说的（复核后仍然禁止）

- ❌ 跨平台地图转码（PC ↔ 手机）：Kotlin 侧无 PC `.map` 写出实现，A3 排在 0.1.1。
- ❌ iOS / macOS / Linux。
- ❌ 编辑世界 / 改物品 / 改进度：`AI_HANDOFF §2.5` 写明设计上永远不做。
- ❌ 云同步 / 账号 / 在线服务。
- ❌ 「Windows 已是正式版」——它是 `0.1.0-rc.18`，`rc` 不等于正式版。
- ⚠️ 慎用「三端一致」：准确说法是**三语言核心逐格一致**，界面是三套独立实现（Android Compose M3 / Windows WPF 自绘），不是同一套 UI 代码。

## 五、环境事实（影响分镜可行性）

- MuMu 12 已连：`127.0.0.1:16416`（`adb root` 可用 → `uid=0`），设备 `V2536A`，**Android 15 / API 35 / x86_64 / 1440×2560 @360dpi**。
- 模拟器已装 `io.terraxaleid.android 0.1.0-rc.18`（我升级的，原先 rc.17）。
- Shizuku 已装（`moe.shizuku.privileged.api`）但**服务未启动**；app 首次运行停在权限引导页（「授权 Shizuku」/「所有文件访问权限」两卡）。
- 真实 Android 截图可用于宣传片；`docs/assets/shots/*.png` 是**刻意设计的造型稿**（用 `endfield_by_butan.ttf` 明日方舟萨卡兹语字体把文字渲染成几何块，放在外观设置处专门用来**去掉有效信息、只表达主题色切换**），**不可当真实 UI 截图用**。
- 真实地图渲染链路已验证：解码 `revealed-pc.map` → 6400×1800 图像，丛林/沙漠金字塔/雪原/地牢/地狱带全部可辨（样张 `F:\DSH_Workspace\assets\renders\map-full.png`）。

## 六、需要人类定调的三处措辞（影响字幕）

1. 片头大标题写 **`0.1.0`** 还是 **`0.1.0 正式版`**？双端都是 `rc.18`，写「正式版」与事实不符。
2. Windows 端出不出镜？出镜就叫「Windows 0.1.0-rc.18」，不出镜则整片只讲 Android + 数据事实。
3. 是否在片中用「三语言逐格一致 + 自检全绿」这类工程证据？（可信度强，但普通玩家可能无感。）

> 创意方向仍待拍板（见 `docs/promo/00-directions.md`）。方向定了我才写分镜与渲染代码。
