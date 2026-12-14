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
- 进展（2026-12-15）：Android 完成弹窗已有（分享 / 导出为 Windows 格式 / 撤销本次 / 关闭）；Windows 端
  `DoneDialog` 同样弹出完成弹窗，**分享** = 单文件弹「另存为」（`SaveFileDialog`），多文件弹文件夹选择（`OpenFolderDialog`），
  另有 **撤销本次** 与 **关闭**；单角色点亮与批量点亮（Ctrl+B）都会弹。
- 前提：换端（Windows → Kotlin）完成后一起做。
- 因为有了分享，Android 的「可选输出目录」**降级为非必须**，不做也可以。
- 验收：写回 → 弹窗出现路径 → 点分享 → 系统抽屉里能选到 QQ/Telegram 并成功发送 `.map`。

## P0 · 已知缺陷

### 1. 奇异植物（Strange Plant）地图显示错误 —— **已修**（2026-12-15）
- 现象（用户实测）：地图上显示成「染料绿蘑菇」，靠近重新探索后变成「红色奇异植物」。
- 根因：**`.map` 的 `Type` 不是 tile id，而是 `MapHelper.tileLookup[tileId] + baseOption`。**
- 反编译证据（`ilspycmd -t Terraria.Map.MapHelper Terraria.exe` → `tools/video/MapHelper.u8.cs`）：
  - `:1901 CreateMapTile`：`baseType = tileLookup[tileCache.type]`，最后
    `return MapTile.Create((ushort)(baseType + baseOption), (byte)newLight, (byte)newColor);`
  - `:1717-1734`：`tilePosition = 1`，遍历 `0..TileID.Count`，凡 `tileOptionCounts[t] > 0` 的 tile
    依次占 `tileOptionCounts[t]` 个 colorLookup 槽位，`tileLookup[t]` 记起始下标。
  - `baseOption` 由 `GetTileBaseOption(i, j, tileId, ...)` 按 frame 给出（例：tile 227 有 12 个颜色变体）。
- 实测对照（游戏自己写的 map 1.85 MB vs `<world>.wld`，脚本 `tools/video/pair_map.py`）：
  | wld tile | 游戏写的 Type | 我们现在写的 |
  |---|---|---|
  | 1 | 1 | 1 |
  | 2 | 2 | 2 |
  | 53 | 72 | 53 |
  | 59 | 78 | 59 |
  | 227（奇异植物） | 335（337 格）+338+340 | 227 |
  | 229 | 348（654 格） | 229 |
  | 231 | 350（54 格） | 231 |
  | 232 | 351（412 格） | 232 |
  全量 5,214,234 格：`type = tile` 的相符率 **0%**，233 个 tile id 全部偏移。
- 为什么之前没发现：我们没有把「游戏写的 map」当基准校过一次；`verify-all.ps1` 只比三端互相一致，
  三端都用同一个错误映射，所以永远 PASS。
- 静态解析不全：正则抓 `array[t][k] = new Color(...)` 只得 471 个 tile，推算 `227 → 181`（实测 335）、
  `53 → 50`（实测 72）—— 有一批 tile 的颜色是循环填的，抓不到。
- 修复路线（三选一，倾向 1）：
  1. 运行时导出（最准）：小工具加载 `Terraria.exe` 反射读 `MapHelper.tileLookup`（`:173 public static ushort[]`）
     与 `colorLookup`，落 JSON 给三端共用。
  2. IL 符号执行：模拟 `GenerateMapTile` 的 static ctor 填 `array` 二维表，复现 `tileOptionCounts` 累加。
  3. 样本校准：用游戏写过的 map 按「同 tile 的 Type 众数 = baseType」反推，缺的 id 用静态表补。
- 改动面：`mapfmt.build_arrays`（写 Type）、Kotlin `MapFile.kt`、`verify-all.ps1` 的 GridDigest 期望值；
  C# `PcMapFormat` 已冻结，只留档。
- 顺带：奇异植物四色要跟游戏一致，`baseOption` 需按 frame 选；整图点亮可先一律 0（颜色偏一档，不认错物件）。
- 成本：路线 1 约 2–3 小时（含三端回归）；路线 3 约 1 小时但表不全。
- 已修：`mapfmt.py` / `MapFile.kt` / `MapHeader.kt` 的 `Type` 基址改为 0（与 `tileLookup` 一致），并加
  `scripts/verify-map-types.py` 对照游戏所写 `.map` header 校验；回声漆同类问题见提交 `809f5ad`。

### 2. 版本号命名已定：后续用 `0.1.N`
- 决策（2026-12-13）：`0.1.1-Patch.1` 是**紧急修订版**，命名保持不动；今后不再用 `-Patch.N`，一律 `0.1.2`、`0.1.3` … `0.1.N`。
- 遗留：Android 当前是 `0.1.1`（versionCode 51），Windows 是 `0.1.1-Patch.1`；下次发版两边都进 `0.1.2` 即自然对齐。

---

## P1 · 这次两个包都起不来的直接原因

### 3. 没有「装出来的包能不能启动」的检查 —— **已做**
- 现状：`scripts/verify-all.ps1` 只跑三端 L1 selftest（Python / C# / Kotlin），全部 PASS 也可能发出去打不开的包 —— 这次就是这样。
- 已完成：`scripts/smoke-windows.ps1`（2026-12-15）
  - 单文件：把 exe 复制到隔离临时目录 → 启动 → 等 `%LOCALAPPDATA%\TerraXaleid\engine-<FileVersion>` 出现（先备份并移走已有缓存）→ 跑内置 `python.exe -c "import numpy"` → `engine_cli.py list <空目录>` 断言 `{"ok":true,"count":0,"worlds":[]}` → 杀进程 → 恢复缓存。
  - 安装版：`-SetupExe` 指定 setup，临时目录 `/VERYSILENT /CURRENTUSER /DIR=…` 安装 → 校验 `engine\engine_cli.py` 同样跑一遍 → `unins000.exe /VERYSILENT` 卸载。
  - 发现并修复：`dist\TerraXaleid-0.1.1-Patch.1-win-x64-setup.exe` 原 91,268,100 B 是损坏的（Inno 报 "setup files are corrupted"），用 ISCC 重新编译为 93,518,034 B 并替换了 GitHub Release `v0.1.1-patch.1` 的对应资产（asset id 881466486）。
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

### 6. 单文件首次启动解压 79 MB，约 30 秒无提示 —— **已做**（2026-12-15）
- 原状：`Engine.cs` 的 `UnpackEngine()` 同步解压，UI 期间是空白窗口。
- 已改：`App.OnStartup` 在 `NeedsFirstRunUnpack()` 为真时先显示置顶提示窗（「正在准备引擎 / 首次启动需要解压运行环境（约 30 秒）」），解压完成后再关闭并进入主窗口；文案四语言（`App.PreparingTitle` / `App.PreparingBody`）。
- 实测：干净缓存下启动，420×150 提示窗约在 1.0 s 出现、约 1.4 s 后消失，主窗口约 3 s 出现。

### 7. 版本号仍是三处手改
- 现状：`TerraXaleid.App.csproj`（`Version` / `FileVersion`）、`app/build.gradle.kts`（`versionCode` / `versionName`）、`TerraXaleid.iss`（`AppVersion` / `VersionInfoVersion`），外加 `README.md`、`CHANGELOG.md`。
- 要改：抽一个 `version.json` 或 `Directory.Build.props`，其余三处引用；`iss` 用 `#define` 读同一个值。
- 成本：半天。

---

## P2 · 体验与一致性

### 9. 世界卡片状态文案不统一 —— **已做**（2026-12-15）
- 原状：`无地图` / `已有点亮的地图 · 0 KB` / `困难模式之前` 混排；0 KB 是四舍五入结果，容易被当成空文件。
- 已改（Windows + Android，四语言）：角色卡统一为 `未点亮` / `已点亮 · 91 KB` / `已点亮 · 损坏`（大小用 `SizeLabel` / `Backups.sizeLabel`，<1 KB 直接显示字节数）；世界卡空状态统一为 `未点亮`。
- 损坏判定：不再只看文件大小，改为 `MapHeader.Parse` / `MapHeader.parse` 解析头部成功才算有效地图；解析失败显示「已点亮 · 损坏」且不作为模板。

### 10. Android 两条授权路径的说明互相干扰（Shizuku / 所有文件访问权限）— 已改文案
- 现状：`perm_body` 写成「访问游戏的 Android/data 需要所有文件访问权限」，与 Shizuku 的说明互相矛盾，也把该权限的用途说错了。
- 实际作用：`MANAGE_EXTERNAL_STORAGE` 只用于读写 `/sdcard/Download/TerrariaSaves`、`Documents/TerrariaSaves` 等**便携目录**里的存档副本（Shizuku 不可用时的兜底路线）；游戏自己的 `Android/data` 它本来就读不到，那是 Shizuku 的事。
- 已改：四语言 `perm_title` / `perm_body` 改成只描述便携目录用途；权限保留不删。
- 成本：已改完（2026-12-15）。

---

## P3 · 整理类

### 11. 发布物料分两处 —— **已决定不并入**
- 决策（2026-12-13）：视频、封面、更新图继续留在 `workspace/TerraXaleid\2-视频制作\`，不并入代码仓库。发布时手工取用。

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
