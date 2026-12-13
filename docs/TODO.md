# TODO / 技术债清单

记录时间：2026-12-13（0.1.1-Patch.1 发布之后）

按「会不会再炸一次」排序，不按功能大小排。

---

## P1 · 0.1 范围内必须做（原先漏记）

### 0-A. 双端 Monet 动态取色
- 目标：参考 FlClash 的主题面板，但**不做图像取色**。只保留三件事：
  1. **内置若干套 MD3 配色**（默认紫、蓝、绿、青、黄、橙、红、中性灰，每套 light / dark / OLED 三档）；
  2. **跟随系统**：Android 12+ 用 `dynamicLightColorScheme` / `dynamicDarkColorScheme`；Windows 读系统强调色（`HKCU\Software\Microsoft\Windows\DWM\AccentColor`，或 WinRT `UISettings.GetColorValue(UIColorType.Accent)`）；
  3. **HEX 自定义**：一个输入框 + 校验，从 seed color 生成 tonal palette（HCT，JVM 可用 material-color-utilities）。
- **前置依赖**：Windows 端 UI 仍是 WPF（C#），要「双端同一套 Kotlin 实现」就得先把 WPF 换到 Compose Desktop。**这一步是 0.1 的关键路径，需要拍板。**
- 验收：同一 seed 在两端生成的 `primary/onPrimary/surface` 等 token 完全一致；切换主题即时生效且不重启；OLED 档的 `surface` 必须是 `#000000`。

### 0-B. `.map` 可选输出路径（默认系统 Downloads）
- 目标：导出/写回时可以指定目录，默认 `Download`。
- Android：SAF `ACTION_OPEN_DOCUMENT_TREE` 选目录并持久化 URI 权限；默认 `Environment.DIRECTORY_DOWNLOADS`。
- Windows：文件夹选择对话框；默认 `%USERPROFILE%\Downloads`。
- 文件名规则待定：`<世界名>-<角色名>.map` 还是保持 GUID？GUID 是游戏认的名字，手动放到别处时必须保留 GUID 才能被读。
- 验收：选一个自定义目录 → 导出成功 → 目录里出现可被游戏读取的 `.map`（GUID 命名）；重启 App 后仍记得上次选的目录。

## P0 · 已知缺陷

### 1. 奇异植物（Strange Plant）地图显示错误
- 现状：地图上该物件显示为错误色块 / 不显示。已记入 `CHANGELOG.md` 的「已知问题」，本轮未修。
- 根因未查：需要先确认它在 `.wld` 里是 tile、还是 tile + frame 组合，以及游戏侧 `MapHelper` 对它是否走特殊分支。
- 成本：先花 30 分钟反查 `MapHelper.cs` 的 tile 映射表，再决定改 L1 还是改调色板。

### 2. Android 与 Windows 版本号已分叉
- 现状：Android `0.1.1`（versionCode 51），Windows `0.1.1-Patch.1`（FileVersion 0.1.1.1）。
- 问题：同一个下载页要解释两套版本号，用户会以为 Windows 更新更快。
- 待定：下一次发版时 Android 是否跟着叫 `0.1.1-Patch.1`，或统一改成 `0.1.2`。**这条要人拍板。**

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

### 5. numpy 站点包 57.7 MB，只用到几个函数
- 现状：为了 `np.frombuffer` / `np.where` / `np.count_nonzero` 之类，打进整包 numpy 1.26.4（含 OpenBLAS）。
- 问题：占单文件 exe 的 1/3，首启解压慢。
- 可选：改成纯 Python + `array`，预计 L1 慢 2–4 倍（11.5 M 格）；或保留 numpy 但裁掉 `numpy.libs`（需验证不触发 BLAS 符号）。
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

### 11. 发布物料分两处
- 视频、封面、更新图的工程在 `F:\DSH_Workspace\TerraXaleid\2-视频制作\`，代码在 `G:\terramap`。发布时要在两个盘之间来回拷。
- 待定：是否把 `2-视频制作\01-预览` 的成品软链/复制进仓库 `docs/assets/release/`。

### 12. `dist/` 里堆了历史产物
- 现状：`0.1.0` / `0.1.1` / `0.1.1-Patch.1` / 一个废弃的 `0.1.2` 目录都在。
- 要改：只留最近两个版本的产物，其余删掉（GitHub Release 上已有归档）。

### 13. CHANGELOG 已 727 行
- 现状：所有历史都堆在一个文件。
- 要改：按 minor 版本拆成 `CHANGELOG-0.1.x.md`，主文件只留最近两个 minor。

---

## 需要人拍板的

1. **Windows 端 WPF → Compose Desktop（Kotlin）是否在 0.1 内做** —— Monet 双端统一实现的前提（0-A）。
2. Android 是否跟随 Windows 的 `-Patch.N` 命名（P0-2）。
3. 是否接受「裁 numpy → L1 慢 2–4 倍」换 40 MB 体积（P1-5）。
4. 是否把视频工程并进仓库（P3-11）。
