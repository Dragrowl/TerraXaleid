# TODO / 技术债清单

记录时间：2026-12-13（0.1.1-Patch.1 发布之后）

按「会不会再炸一次」排序，不按功能大小排。

---

## P1 · 0.1 范围内必须做（原先漏记）

### 0-A. 双端 Monet 动态取色 —— **已后延**
- 决策（2026-12-13）：依赖「Windows UI 换 Kotlin」，该前提已后延，因此本条一并后延。
- 保留的设计：不做图片取色，只保留三件事 —— 内置若干套 MD3 配色（每套 light / dark / OLED）、跟随系统（Android 12+ dynamic color；Windows 读系统强调色）、HEX 自定义 seed。
- 降级选项（待定）：若 Windows 一直不换 Kotlin，可让两端读**同一份 `palette.json`**，各自用本语言渲染 —— 视觉一致，实现不同。要不要走这条，等后延期间再定。

### 0-B. 换端完成后：应用内「写回完成」弹窗 + 系统分享
- 决策（2026-12-13）：**不做**「额外复制一份改名文件」，也不做 Android 的可选输出目录。
- 交互：`.map` 写回成功后弹窗，内容三行 ——
  1. 一句话说明（「已写回 示例世界 × 鸡」）；
  2. 输出路径明文，如 `手机内部存储/Download/TerrariaSaves/Players/…`（Windows 则是 `%USERPROFILE%\Documents\My Games\Terraria\…`）；
  3. 「分享」按钮 → Android 走 `Intent.ACTION_SEND`（`application/octet-stream`）拉起系统分享抽屉，可发 QQ / TG / 微信，也可用其他 App 打开；Windows 走「在资源管理器中显示」。
- 前提：换端（Windows → Kotlin）完成后一起做。
- 因为有了分享，Android 的「可选输出目录」**降级为非必须**，不做也可以。
- 验收：写回 → 弹窗出现路径 → 点分享 → 系统抽屉里能选到 QQ/Telegram 并成功发送 `.map`。

## P0 · 已知缺陷

### 1. 奇异植物（Strange Plant）地图显示错误
- 现状：地图上该物件显示为错误色块 / 不显示。已记入 `CHANGELOG.md` 的「已知问题」，本轮未修。
- 根因未查：需要先确认它在 `.wld` 里是 tile、还是 tile + frame 组合，以及游戏侧 `MapHelper` 对它是否走特殊分支。
- 成本：先花 30 分钟反查 `MapHelper.cs` 的 tile 映射表，再决定改 L1 还是改调色板。

### 2. 版本号命名已定：后续用 `0.1.N`
- 决策（2026-12-13）：`0.1.1-Patch.1` 是**紧急修订版**，命名保持不动；今后不再用 `-Patch.N`，一律 `0.1.2`、`0.1.3` … `0.1.N`。
- 遗留：Android 当前是 `0.1.1`（versionCode 51），Windows 是 `0.1.1-Patch.1`；下次发版两边都进 `0.1.2` 即自然对齐。

---

## P1 · 这次两个包都起不来的直接原因

### 3. 没有「装出来的包能不能启动」的检查
- 现状：`scripts/verify-all.ps1` 只跑三端 L1 selftest（Python / C# / Kotlin），全部 PASS 也可能发出去打不开的包 —— 这次就是这样。
- 要加：`scripts/smoke-windows.ps1`
  - 解压 `singlefile.exe` 到临时目录 → 启动 → 等 `%LOCALAPPDATA%\TerraXaleid\engine-*` 出现 → 调 `engine_cli.py list` 断言世界数 > 0 → 杀进程 → 退出码非 0 即 FAIL。
  - 对 setup 版同理，跑静默安装后检查。
- 成本：约 1 小时，收益是同类事故不会再发布出去。

### 4. 构建依赖本机一份 79 MB 的引擎目录
- 现状：`windows/TerraXaleid.App/engine/` 共 **79.1 MB**（`engine/python` 79.0 MB，其中 `Lib/site-packages` **57.7 MB**），**未入库**（`.gitignore`），只有 3 个 `.py` 在版本控制里。
- 问题：换一台机器、或将来上 CI，`dotnet publish` 出来的包一定缺引擎 —— 和这次单文件版的问题同源。
- 要改：`scripts/pack-engine.ps1` 增加「从零复现」路径（下载对应 embeddable CPython + 装依赖），或在文档里写死依赖清单。
- 成本：半天。

### 5. numpy 站点包 57.7 MB —— **已决定裁，记为技术债**
- 决策（2026-12-13）：接受「裁 numpy → L1 慢 2–4 倍」换 40 MB 体积，标记为 `>=0.1.1 且 <0.2.0` 区间内的技术债。
- 现状：为 `np.frombuffer` / `np.where` / `np.count_nonzero` 几个调用，打进整包 numpy 1.26.4（含 OpenBLAS）。
- 待做：改成纯 Python + `array`，或保留 numpy 但裁掉 `numpy.libs`（需验证不触发 BLAS 符号）。
- 成本：1 天（含三端一致性回归）。

### 6. 单文件首次启动解压 79 MB，约 30 秒无提示
- 现状：`Engine.cs` 的 `UnpackEngine()` 同步解压，UI 期间是空白窗口。
- 要改：解压放到后台任务 + 窗口里显示进度条；或首次解压前弹一句「正在准备引擎（约 30 秒）」。
- 成本：2 小时。

### 7. 版本号仍是三处手改
- 现状：`TerraXaleid.App.csproj`（`Version` / `FileVersion`）、`app/build.gradle.kts`（`versionCode` / `versionName`）、`TerraXaleid.iss`（`AppVersion` / `VersionInfoVersion`），外加 `README.md`、`CHANGELOG.md`。
- 要改：抽一个 `version.json` 或 `Directory.Build.props`，其余三处引用；`iss` 用 `#define` 读同一个值。
- 成本：半天。

---

## P2 · 体验与一致性

### 8. 任务栏仍显示白方块
- 现状：任务栏显示白方块（截图可见），`TerraXaleid.App` 没有 `.ico`，iss 也没设 `SetupIconFile`。
- 成本：1 小时（画一个 + 接线）。

### 9. 世界卡片状态文案不统一
- 现状：`无地图` / `已有点亮的地图 · 0 KB` / `困难模式之前` 混排；0 KB 是四舍五入结果，容易被当成空文件。
- 要改：统一成 `未点亮` / `已点亮 · 91 KB` / `已点亮 · 损坏`，小于 1 KB 直接显示字节数。
- 成本：1 小时。

### 10. Android 两条授权路径的说明互相干扰（Shizuku / 所有文件访问权限）
- 现状：同一屏两个大块说明，用户不知道先点哪个。
- 要改：按当前实际能力只突出一个，另一个折叠成「其他方式」。
- 成本：2 小时 + 真机验证。

---

## P3 · 整理类

### 11. 发布物料分两处 —— **已决定不并入**
- 决策（2026-12-13）：视频、封面、更新图继续留在 `F:\DSH_Workspace\TerraXaleid\2-视频制作\`，不并入代码仓库。发布时手工取用。

### 12. `dist/` 里堆了历史产物
- 现状：`0.1.0` / `0.1.1` / `0.1.1-Patch.1` / 一个废弃的 `0.1.2` 目录都在。
- 要改：只留最近两个版本的产物，其余删掉（GitHub Release 上已有归档）。

### 13. CHANGELOG 已 727 行
- 现状：所有历史都堆在一个文件。
- 要改：按 minor 版本拆成 `CHANGELOG-0.1.x.md`，主文件只留最近两个 minor。

---

## 已拍板（2026-12-13）

| # | 决定 |
| --- | --- |
| 1 | Windows WPF → Kotlin：**后延**，不在 0.1 内；Monet 双端实现随之顺延 |
| 2 | 版本命名：`0.1.1-Patch.1` 视为紧急修订，今后一律 `0.1.N` |
| 3 | 裁 numpy 换体积：**接受**，记为 `>=0.1.1 <0.2.0` 的技术债 |
| 4 | 视频工程：**不并入**仓库 |

## 仍未定

1. 若不换 Kotlin，Monet 是否走「两端读同一份 `palette.json`、各自渲染」的降级路径。
2. `0.1.2` 的具体范围：只修奇异植物，还是把弹窗+分享一起做。
