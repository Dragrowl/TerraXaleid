# AI 交接文档（TerraXaleid）

> 读者：**下一个接手的 AI Agent**。你没参加过之前的开发，读完这份文件 + 仓库本身，应当能回答三件事：
> ① TerraXaleid 是什么、现在做到哪；② 哪些东西能改、哪些一碰就坏；③ 我接下来第一步干什么。
>
> 本文所有事实来自 **2026-11-30 对仓库实况的勘察**（版本文件、源码、`git log`、`docs/`、脚本），不是聊天记录转述。凡是我没能核实的地方都标了「待确认」，不要把它当结论用。

---

## 0. 先读什么（10 分钟上手路径）

| 顺序 | 文件 | 为什么 |
|---|---|---|
| 1 | 本文件 §1–§6 | 建立全局模型 |
| 2 | `AGENTS.md`（仓库根，84 行） | **权威硬约定**：L1 禁用 API、三语言同步、8 条不变量、提交与发布规则 |
| 3 | `README.md` / `README_EN.md` | 面向用户的能力边界（也是宣传视频的卖点来源） |
| 4 | `docs/ARCHITECTURE.md` | 三层架构 + L1 接口契约（**注：§2.2 / §3.2 / §6 已过时，见 §11**） |
| 5 | `docs/L1-STATUS.md` | 黄金样本、等价判定、已验证的坑、遗留项 |
| 6 | `CHANGELOG.md` 顶部两节 | 最近两个版本改了什么、为什么 |

---

## 1. 项目概览（工程事实，非宣传）

- **是什么**：TerraXaleid（原名 terramap）是一个 **Terraria 地图缓存（`.map`）点亮工具**。它读世界存档 `.wld`，按游戏自己的渲染优先级逐格算出「这格在地图上应该长什么样」，写出一份合法的 `.map`。
- **解决什么问题**：原版游戏里地图靠角色走过才点亮，一个新角色/新世界开头是大片黑区。本工具让整张世界地图一次点亮，而**世界本身（物块、物品、NPC、进度）一个字节都不改**。
- **核心用户**：Terraria 玩家（尤其中文圈）；开发风格偏「自用工具 + 公开仓库」（GPL-3.0-or-later）。
- **整体目标**：同一份数据逻辑（L1）支撑多平台壳（L2/L3）；当前三份 L1 实现（Python / C# / Kotlin）逐格结果一致，是各平台界面的公共底座。
- **当前阶段**：Android 与 Windows 都在 `0.1.0-rc.18`（**双端同号**，维护者 2026-11-30 确认 Windows 并入 rc 线，`beta.1`–`beta.5` 为历史序列），功能冻结，只修显示与稳定性；iOS 无计划（待确认，仓库中无相关代码）。
- **0.1.0 正式版意味着**：`rc` 线不再有大功能，只允许显示/稳定性修复；`0.1.0` 打出来后即「首个可用正式版」，之后才允许出现 `0.1.1`（A3 跨平台地图转码已预排在 0.1.1）。版本号约定见 `CHANGELOG.md` 的「版本号约定」一节。

---

## 2. 当前功能状态

### 2.1 已稳定实现（有实机/自检验证）

- **读 `.wld`**：世界元数据（名称、大小、难度、邪恶类型、创建时间、surface/rockLayer/underworld 层位）、方块/墙/液体/背景逐格数据；支持 1.4.5.x 与 1.4.6（后者只是版本号 +3，头布局不变）。
- **手机 `.map` 读写**：header + 64×64 zlib 区块，`ushort Type / byte Light / byte Color`。
- **PC `.map` 写出**：单条 raw deflate、行主序、b3 位域层号（1 tile / 2 wall / 3–5 液体 / 6 sky / 7 dirt-rock），tile/wall 存 `Base(id)+option-1`（wall 再减 `TileTotal`）。
- **点亮整世界**：逐格按「方块 > 液体（存量 > 32）> 墙 > 深度背景」决定颜色。
- **按「世界 × 角色」写**：地图文件名 = 世界内部 GUID（`Players/<角色>/<世界GUID>.map`）。
- **备份轮换与撤销**：写前把原 `.map` 存为 `.map.bak`，再写则 `.bak → .bak.1 → .bak.2`（上限 2 份）；「撤销本次」把刚写的几份还原。
- **删除地图（全黑）**：把地图删回未探索（游戏会重新生成全黑图）。
- **Android 端 Shizuku 直读直写游戏目录**；无 Shizuku 时可用 `Download/TerrariaSaves/`、`Documents/TerrariaSaves/` 便携目录。
- **检查更新**（Android，rc.17 起）：读 GitHub releases 列表取首条（`/releases/latest` 对全 prerelease 恒 404，已改），与 `BuildConfig.VERSION_NAME` 比对。
- **Windows 图形界面**：世界列表（自适应栅格 + 悬浮搜索）→ 角色列表 → 点亮/撤销/删除地图、备份恢复页、批量点亮（`Ctrl+B`）、右键菜单、深浅色与 OLED 变体、四语言、主题预览缩略图。

### 2.2 已实现但仍有隐患

- **Windows 端被 AGENTS.md 标为「未获准进 rc/0.1.0」**：功能可用，但里程碑归属需维护者拍板（待确认）。
- **Kotlin 端没有 PC `.map` 写出实现**（只有手机格式 + 世界解析 + `SelfTest`）：所以 Android 端无法处理 PC 存档的地图；跨平台转码（A3）排在 0.1.1。
- **地图缩略图**（`docs/assets/shots/*.png`、Windows `Assets/theme_preview_*.png`）由程序渲染生成，字体用了 `G:\terramap\.local-fonts\endfield_by_butan.ttf`（`.gitignore` 已忽略该目录）——**换机器后若不重新渲染，图不会自己更新**。
- **真机验证未完成**：`0.1.0-rc.18` 还没装到维护者真机（V2505A，需新的无线调试端口）；模拟器（MuMu 12，Android 15 / API 35）上已装 rc.18 并启动过。

### 2.3 正在做 / 被暂停

- **0.1.0 正式版收尾**：Windows 版本号并入 `rc` 线已改完（`0.1.0-rc.18`），发布形态改为「每版只有 setup 与 singlefile 两个文件」；Release 资产已重排。
- **待办**：README 小横幅与双端「检查更新」目前仍会把预发布版算进版本比较，正式版发布前要改成跳过预发布版（按版本字符串含 `-` 判断，**不能靠 `release.prerelease` 字段**——现有 Release `v0.1.0-rc.18` 的 `prerelease` 实际是 `false`）。
- **视频宣传片**：人类明确要求等 `0.1.0` 正式版发出去之后再开始；素材与创意方向已备（`docs/promo/`）。

### 2.4 计划中

- **A3 跨平台地图转码**（PC ↔ 手机）：排在 0.1.1。
- ~~`docs/ARCHITECTURE.md` 中 Windows 章节重写；根 `VERSION` 文件更新~~ → 均已完成（2026-11-30，`VERSION` = `0.1.0-rc.18`）。
- 模拟器上的「检查更新」三态（有新版本 / 已最新 / 失败）实测。

### 2.5 尚未实现（明确没有）

- iOS / macOS / Linux 壳。
- 图形界面的「批量世界 + 角色矩阵」编辑（现在只能世界级勾选后进角色页）。
- 任何对世界文件（`.wld`）的写操作——**设计上永远不做**。

---

## 3. 各平台状态

| 平台 / 语言 | 角色 | 完成度 | 入口 |
|---|---|---|---|
| **L1 Python** | 最早的参考实现、脚本化批处理 | 完整（读世界、写手机 `.map`、写 PC `.map`? 见备注） | 根目录 `worldfmt.py`、`mapfmt.py`、`reveal.py`、`deploy.py`、`players.py`、`selftest.py` |
| **L1 C#**（`csharp\TerraXaleid.Core`） | **Windows 与 CLI 的公共底座**，net10.0、零 NuGet | 最完整：世界解析 + 手机 `.map` + **PC `.map` 写出/校验** | 见 §5.3 public API 表 |
| **L1 Kotlin**（`kotlin\src\main\kotlin\io\terraxaleid\core`） | Android 的公共底座，纯 JVM 无 `android.*` | 世界解析 + 手机 `.map` + `SelfTest`；**无 PC `.map` 写出** | 同上 |
| **Android 壳** | Compose + Material 3 完整应用 | 可用（`0.1.0-rc.18`） | `android\app\src\main\kotlin\io\terraxaleid\android\`，包名 `io.terraxaleid.android` |
| **Windows 壳** | WPF（.NET 10）桌面应用 + `terraxaleid-cli` | 可用（`0.1.0-rc.18`，与 Android 同号） | `windows\TerraXaleid.App`、`windows\TerraXaleid.Cli` |
| **脚本** | 自检聚合、APK 打包、推送、图标生成 | 稳定 | `scripts\*.ps1`、`scripts\make-app-icon.py` |

> Python 是否具备 PC `.map` 写出能力：`_demo_meta_pc.py` 存在，但主流程以手机格式为主；**待确认**（以 `python selftest.py` 覆盖范围为准）。

> 「跨平台统一 Material Design」的实际状态：**并不是同一套代码**。Android 用真正的 Material 3（Compose）；Windows 是 WPF + 自绘的一套 MD 风格资源（`App.xaml` 里自定义 Palette / 字体阶梯 / 按钮与卡片样式），视觉上刻意向 Android 靠，但实现完全独立。改 Windows 视觉不要期待它自动跟随 Android。

---

## 4. 项目架构（改东西去哪找）

```
G:\terramap\
├─ worldfmt.py / mapfmt.py / reveal.py / deploy.py / players.py / selftest.py   L1 Python
├─ csharp\TerraXaleid.Core\        L1 C#（唯一被 Windows/CLI 共用的核心）
├─ csharp\TerraXaleid.SelfTest\    C# 自检（RESULT: PASS 才能发版）
├─ kotlin\src\main\kotlin\io\terraxaleid\core\   L1 Kotlin（Android 底座）
├─ android\app\                    Android 壳（Compose M3 + Shizuku）
├─ windows\TerraXaleid.App\        WPF 桌面端（MainWindow 是大头）
├─ windows\TerraXaleid.Cli\        命令行 terraxaleid-cli
├─ windows\TerraXaleid.Core.Win\   Windows 专用薄适配（路径、文件、备份等）
├─ windows\installer\              Inno Setup 脚本（TerraXaleid.iss）
├─ scripts\                        verify-all / package-apk / push-github / selftest-pc / verify-dotnet / verify-kotlin
├─ tools\                          辅助（含 i18n 生成等，见 §9）
├─ samples\                        样本（黄金样本相关）
├─ docs\                           开发者文档 + 截图资源
└─ dist\                           构建产物（不提交二进制，只作为发布暂存）
```

**按「我要改 X」定位：**

| 想改的东西 | 先看这里 |
|---|---|
| 地图颜色/优先级、某格显示不对 | `csharp\TerraXaleid.Core\Reveal.cs`（背景带、优先级都在这里）；同步改 `kotlin\...\Reveal.kt` 与 `reveal.py` |
| PC `.map` 写坏了/游戏拒收 | `csharp\TerraXaleid.Core\MapWriter.cs`（头部借用）+ `MapFile.cs`（zlib、chunk 布局、回读）。`PcMapFormat` 已在 0.1.1-alpha1 删除 |
| 手机 `.map` 读写 | `MapFile.cs` / `MapHeader.cs`（C#）与 `MapFile.kt` / `MapHeader.kt`（Kotlin） |
| 世界解析（`.wld` 头、RLE、层位） | `WorldFile.cs`（C#，17 KB，最大）、`WorldFile.kt`、`worldfmt.py` |
| Android 界面/交互 | `android\...\ui\AppRoot.kt`（56 KB，世界页+角色页+主壳）、`SettingsScreen.kt`、`RestoreScreen.kt`、`Theme.kt` |
| Android 读写游戏目录 / Shizuku | `android\...\data\TerraMirror.kt`、`ShizukuShell.kt`、`TerraPaths.kt`、`perms\StorageAccess.kt` |
| Android 备份与撤销 | `android\...\data\Backups.kt`、`RevealJob.kt` |
| Windows 界面 | `windows\TerraXaleid.App\MainWindow.xaml`（42 KB）+ `MainWindow.xaml.cs`（51 KB）；样式在 `App.xaml`（36 KB） |
| Windows 主题缩略图 | `windows\TerraXaleid.App\PreviewRenderer.cs`（`--render-previews`） |
| 命令行行为 | `windows\TerraXaleid.Cli\Program.cs`（参数见 §6.7） |
| 版本号 | `windows\TerraXaleid.App\TerraXaleid.App.csproj`、`windows\installer\TerraXaleid.iss`、`android\app\build.gradle.kts`、`README*.md`、`CHANGELOG.md`（**根 `VERSION` 已过期，别以它为准**） |

---

## 5. 核心数据 / 业务逻辑（最容易被改坏的部分）

### 5.1 三层划分

- **L1**：纯数据（字节 → 字节）。**不允许**文件系统、时钟、随机、平台 API。三语言同名同义。
- **L2**：适配（找存档、Shizuku/adb、备份轮换、路径、权限）。
- **L3**：界面。

### 5.2 两种 `.map` 格式（不要混！）

| | 手机版 | PC 版 |
|---|---|---|
| fileVersion | 1.4.5.x = `33094`；1.4.6 = `33097` | 1.4.5.x = `326`；1.4.6 = `329` |
| 结构 | header + 64×64 zlib 区块 | 单条 raw deflate、行主序 |
| 每格 | `ushort Type; byte Light; byte Color` | b3 位域层号 + option |
| 层号 | 无 | `1` tile / `2` wall / `3–5` 液体 / `6` sky / `7` dirt-rock |

世界文件 `.wld`：1.4.5.x = `326`，1.4.6 = `329`；`SaveWorldFlags` 仍是 **9 个 bool**（试 10 会让后续读偏、surface 变 `1.83e-307`）；1.4.6 新增四个 seed（`dualDungeonsSeed>=304`、`moreLightningSeed>=323`、`noLightningSeed>=323`、`noSpiderSeed>=328`）写在 flags 之后，**偏移不变**。

### 5.3 C# 核心 public API（改码先认这些名字）

```csharp
MapFile.Read(ReadOnlySpan<byte>) → MapData
MapFile.Write(MapHeader, MapData, int level = 9) → byte[]
MapHeader.Parse(ReadOnlySpan<byte>, out int consumed); MapHeader.Create(...);
MapHeader.IsSupportedVersion(int); MapHeader.ChunkGrid(w, h)
MapWriter.Write(World world, IEnumerable<string>? templates, RevealOptions? options, out MapHeader header, out string? template, int maxTileId = 754, int maxWallId = 367);
CellLayer（`Reveal` 内部枚举）
PlayerMaps.MapFileNameForWorld(guid) / GuidFromMapFileName(name) / PlayerNameFromDirectory(dir)
Reveal.Build(header, world, RevealOptions?) / Reveal.Write(...)
TileOptions.FromMapHeader(bytes) / FromFile(path) / FromFirstReadable(paths, out source)
WorldFile.ParseMeta(bytes) / Load(bytes) / ReadLayers(bytes, section1) / SeedFlagCount(format) → 9
WorldMeta.SizeLabel(width) / DifficultyLabel(gameMode, forTheWorthy)
Zlib.Decompress(payload) / Compress(data, level)
```

### 5.4 八条不变量（AGENTS.md 里写死，改前必读）

1. `Type` 是 **1-based**（0 = 空）。
2. 天空渐变 = `(int)(255.0 * y / worldSurface) & 0xFF`。
3. 区块 64×64、**列主序**（`x = cx*64 + n % 64`）。
4. 块前缀 `int32 length <= 0` 表示「整块空」，不是数据。
5. `.wld` 的 RLE **不跨列**，每列恰好 H 格，`run + 1` 解码。
6. `surface` / `rockLayer` 在固定偏移读取（不要用启发式）。
7. 每格优先级：**方块 > 液体（存量 > 32）> 墙 > 深度背景**。
8. option 位图长度 = `ceil(maxId / 8)`，位序 **LSB-first**（`1 << (id % 8)`）。

### 5.5 跨语言一致性怎么保证

- 三份自检必须同时绿：`powershell -ExecutionPolicy Bypass -File .\scripts\verify-all.ps1`（Python / C# / Kotlin 各自子进程，缺工具链算 UNAVAILABLE 也算失败）。
- 判定「等价」靠**解码后网格的 sha256**（黄金样本哈希与 `GridDigest` 说明见 `docs/L1-STATUS.md`）。
- 加 `-WithSamples -WorldPath <wld> -MapPath <map>` 可让 C#/Kotlin 拿真实样本对拍。

### 5.6 写回链路（L2，安卓与 Windows 各自实现，语义必须一致）

1. 目标：`Players/<角色>/<世界GUID>.map`。
2. 备份轮换 `.map → .map.bak → .bak.1 → .bak.2`（**上限 2 份**，超出丢弃最旧）。
3. 写临时文件后原子替换（Android 通过 Shizuku `cp`/`mv`，Windows 用 `File.Move(overwrite:true)`）。
4. 撤销 = 删新图 + 备份逐级前移。
5. Android 额外要求：保留 `uid:gid` 与 `mode`、`chmod` 默认 `660`、**以 `cp` 退出码判成功**（不要看输出文本）。

### 5.7 参考：最近一次「容易改坏」的真实教训

`BackgroundFor` 曾经把「无 tile 无墙」的格子一律写成 **layer 7（dirt/rock 背景表，下标 0）**，结果地狱带和洞穴带同色、没有分界线。游戏自己的规则是：

- 地表以上：留空（不写）；
- **地表以下的无墙空格：写 layer 6（Sky）、下标 0**，由游戏按行挑选背景带（地表棕 / 洞穴灰 / 地狱暗棕黑）。

改成 layer 6 后实机取色：洞穴 `121,121,121`、地狱 `50,45,39`（目标 `#312821` = `49,40,33`），天空恢复游戏自绘蓝。

**另一个坑**：`TileOptions` 在「无模板」时计数为 0，旧代码用 `count != 1` 判「多变体」，会写出全 1 位图并把 deflate 起点推到 1332（正常约 211）。现在只把 `count > 1` 当多变体。

---

## 6. 最近的重要变更（只留长期价值）

### 6.1 PC 地图地狱带背景（`9fd5b03`，0.1.0-rc.18）

- **改了什么**：当时改的是 `PcMapFormat.BackgroundFor`（layer 7 → layer 6）。0.1.1-alpha1 起这条函数随 `PcMapFormat` 一起删除，背景带由 `Reveal` 按行计算。
- **为什么**：Terraria 的 PC 地图把「深度背景」交给游戏按行选带；工具硬写 layer 7 等于替游戏做了错误决定，地狱因此显示成洞穴色。
- **影响**：PC 端点亮图与手机端观感一致；天空、地表、洞穴、地狱四段背景全部由游戏正确渲染，不再需要工具猜颜色。
- **顺带**：`TileOptions` 的 `count > 1` 判据 + 读取侧 LSB-first，修掉了「无模板时数据起点后移」这一类隐性损坏。
- **遗留**：仓库里 `_demo_meta_pc.py`、`ROADMAP.local.md` 等辅助文件未随本次改动复核；根 `VERSION` 已于 2026-11-30 更新为 `0.1.0-rc.18`，`docs/ARCHITECTURE.md` 的 Windows 章节同时改正。

### 6.2 Android 检查更新（`7f9140b` / `5b9563f`，rc.17）

- **改了什么**：设置页新增「更新」卡，`data\UpdateCheck.kt` 读 `releases?per_page=4` 取首条非 draft；`INTERNET` 权限全应用只此一次联网。
- **为什么**：`/releases/latest` 在所有版本都是 prerelease 时恒 404，必须读列表。
- **影响**：Android 端可以自己发现新版本并跳转 Release 页。

### 6.3 Windows 端并入 rc 线（`0.1.0-rc.18`，2026-11-30）

- **改了什么**：Windows 版本号从 `0.1.0-beta.5` 改为 `0.1.0-rc.18`，与 Android **同号**；`FileVersion` 统一 `0.1.0.18`。
  新增 `scripts\build-windows.ps1` 一条命令出「安装包 + 单文件版」。
- **发布形态**：Windows 侧每版**只有两个文件** —— `TerraXaleid-<versionName>-win-x64-setup.exe`（Inno Setup 逐用户安装，不需要管理员）与
  `TerraXaleid-<versionName>-win-x64-singlefile.exe`（自包含单文件，免运行时，双击即用）。
  多文件版 `-win-x64.zip` 与自包含文件夹版 `-standalone.zip` 不再产出，旧 Release 里的这两类资产已删除。
- **影响**：发布流程不再需要处理两个版本串；`docs\GITHUB.md` 的正文模板同步改为双端同号 + 两个产物。

---

## 7. 未完成事项与优先级

| 优先级 | 事项 | 说明 |
|---|---|---|
| P0 | **0.1.0 正式版收尾** | ①README 小横幅与双端「检查更新」跳过预发布版（按版本字符串含 `-` 判断，别信 `prerelease` 字段）；②打出 `0.1.0` 正式版 |
| P0 | **0.1.0 正式版宣传视频** | 本文件 §12；**人类要求等正式版发布之后再开始**，素材与方向已备（`docs/promo/`） |
| P1 | 真机 V2505A 装 `0.1.0-rc.18` 实测 | 需要新的无线调试端口；确认地图点亮与检查更新都正常 |
| P1 | 模拟器「检查更新」三态实测 | 有新版本 / 已最新 / 失败（含无 Release 的 404 分支） |
| ~~P2~~ | ~~`docs/ARCHITECTURE.md` 的 Windows 章节重写~~ | **已完成**（2026-11-30，Windows 章节改为 WPF 已实现、版本号同号、打包形态两个文件） |
| ~~P2~~ | ~~根 `VERSION` 更新或删除~~ | **已完成**（2026-11-30，改为 `0.1.0-rc.18`） |
| P2 | **存档名 / 角色名里的富文本标记渲染** | 世界名和角色名常带 Terraria 的富文本标记，例如 `[C/FF2619:言寺全物品（大师）]`，现在三端都把整串原样显示。纯展示层（L1 不动），按 `[tag:params:text]` 解析：`[c/RRGGBB:text]` 上色（必做，纯文本即可实现）；`[i:netID]` / `[i/sN:netID]` 内联物品图标（依赖贴图集，可先降级成「物品 #ID」文本）；`[n:]` `[g:]` `[a:]` `[d:]` `[p:]` `[m:]` `[s:]` 按类型降级为纯文本；未知标签原样保留，不要吞字符。截断省略号要把图标宽度算进去；搜索与排序仍用原始字符串。三端各自实现（WPF `TextBlock`+`Run` / Compose `AnnotatedString`），语义对齐。 |
| P2 | A3 跨平台地图转码（PC ↔ 手机） | 排在 0.1.1；Kotlin 现在没有 PC 写出能力 |
| ~~P3~~ | ~~Windows 端是否并入 `rc/0.1.0` 里程碑~~ | **已定**：维护者 2026-11-30 确认并入，Windows 改为 `0.1.0-rc.18` |
| P3 | 技术债：`AppRoot.kt`(56 KB)、`MainWindow.xaml.cs`(51 KB) 单体过大 | 不要为了「整洁」擅自拆分，见 §10 |

---

## 8. 前端 / UI 现状

### 8.1 Android（Compose + Material 3，真正的 M3）

- 结构：`MainActivity` → `AppRoot()`（世界页/角色页/结果弹层）→ `RestoreScreen`、`SettingsScreen`、`AboutBlock`。
- 主题：`ui\Theme.kt` + `ui\ThemeController.kt`，支持 跟随系统 / 浅色 / 深色；深色下还有 **标准深色 / OLED 全黑**两个变体。
- 语言：跟随系统 / 简体中文 / 繁體中文 / 日本語 / English，切换立即生效（`ui\Localization.kt` + `ProvideAppLanguage`）。
- 布局：世界卡片按屏幕宽度自适应 1–4 列；搜索框支持过滤 + 命中高亮。
- 已知粗糙处：`AppRoot.kt` 单文件 1400+ 行，世界页/角色页/弹层都塞在一起；新增页面容易继续膨胀（**不要顺手大重构**，见 §10）。

### 8.2 Windows（WPF，自绘 MD 风格）

- `App.xaml` 定义调色板（浅/深/OLED）、字体阶梯（12/14/18/28）、按钮与卡片样式、细滚动条；`MainWindow.xaml` 是自绘标题栏 + 左侧栏（世界/备份/刷新 + 底部设置）+ 悬浮搜索胶囊 + 自适应栅格。
- 主题缩略图不是截图，而是 `PreviewRenderer.cs` 用程序渲染（600×400 → 显示 132×88）；「跟随系统」是斜切拼贴（约 65°）。
- 已知粗糙处：右键菜单/焦点环在极窄窗口下仍会挤压；`MainWindow.xaml.cs` 51 KB，事件与业务混在一起。
- **不要轻易动的约束**：自绘标题栏的拖拽区域、`MinWidth/MinHeight`（520×380）、悬浮搜索的 `Panel.ZIndex`、缩略图三张同尺寸同位（改尺寸会连带影响设置页三段式布局）。

### 8.3 三端视觉一致性

同源的是**语义与文案**（四语言 key 一致、同一套交互顺序），不是组件。改 Android 视觉不会传导到 Windows，反之亦然；两侧都要改时请分别验证。

---

## 9. 开发约定（仓库实际执行的）

1. **架构约定**：L1 不得出现 `File` / `Directory` / `Environment` / 时钟 / 随机；Android 侧不得用 `su` / `Runtime.exec` / `ProcessBuilder`（一律走 Shizuku API）。
2. **三语言同步**：任何解析规则的改动，Python / C# / Kotlin 三份都要改，并且 `scripts\verify-all.ps1` 全绿。
3. **自检**：C# `dotnet run --project csharp\TerraXaleid.SelfTest -c Release` 必须 `RESULT: PASS`；Kotlin 有 `SelfTest.kt`；Python `python selftest.py`。
4. **构建**：
   - Android：`powershell -ExecutionPolicy Bypass -File scripts\package-apk.ps1`（gradle `F:\Android\gradle\gradle-8.9\bin\gradle.bat`，`JAVA_HOME=C:\Program Files\Java\jdk-21`，签名 `android\keystore\terramap-release.jks`，产物 `dist\TerraXaleid-<versionName>.apk`）。
   - Windows：`dotnet publish`（framework 版 + self-contained 单文件版）+ `scripts`…（Inno Setup 脚本 `windows\installer\TerraXaleid.iss`，输出 `dist\TerraXaleid-<ver>-win-x64-setup.exe`）。
5. **版本与产物**：`dist/` 文件名**只带 versionName**（`TerraXaleid-0.1.0-rc.18.apk`），不带 `-release`、`-shizuku` 这类定语；单文件产物**不再套 zip**；tag 带 `v`（`v0.1.0-rc.18`），Release 标题**不带** `v`。
6. **提交流程**：`type(scope): summary`（如 `fix(core): …`、`feat(android): …`、`docs: …`）；一次提交聚焦一件事；不提交 `dist/` 二进制。
7. **发布流程**：push（必须带代理）→ 建 Release（`target_commitish=main`、rc 阶段 `prerelease=false`，与 rc.17 保持一致）→ 上传资产 → `GET /releases/<id>` 核对 5 个资产 `state=uploaded`。
8. **测试方式**：以自检 + 真实存档对拍为主；真实存档**只读副本**，绝不拿维护者的原档做写测试。
9. **i18n**：Android 文案以 `values/strings.xml`（SC）为唯一来源，其他语言由 `tools\gen_strings.py` 生成（`keys 128 fallbacks 0` 之类的校验）；Windows 侧是 `Strings\{sc,tc,ja,en}.xaml` 四份，需同时改。
10. **文档**：改动涉及架构/不变量/发布规则时，同步 `AGENTS.md` 或 `docs/ARCHITECTURE.md`；`CHANGELOG.md` 顶部加条目。

---

## 10. AI 开发协作约定（给下一个 AI）

**动手前**
1. 先读 `AGENTS.md` + 本文件 §5，确认你要改的模块属于 L1 还是 L2/L3。
2. 先跑 `scripts\verify-all.ps1` 建立「基线是绿的」这一前提，否则分不清是自己改坏还是本来就坏。
3. 确认版本号当前值（csproj / build.gradle.kts / iss / README），**不要凭记忆写**。

**可以自主做的**
- 修 bug、补自检、改文案、调 UI 细节、更新文档、跑构建与打包、写脚本。
- 在 `docs/` 里加新文档（但要更新 `docs/INDEX.md`）。

**必须先问人**
- 任何**解析规则/格式**的改动（会影响三平台兼容与已发布的图）。
- 任何**版本号跳变**（Windows 并入 `rc` 线已于 2026-11-30 获确认；再往上推进 `0.1.0` 正式版仍要先问）。
- 任何**大范围重构**（拆 `AppRoot.kt` / `MainWindow.xaml.cs`、换 UI 框架、改主题系统）。
- 改动**发布形态**（资产命名、是否加回 zip、`prerelease` 标记）。

**最容易因 AI「看起来完成」而出错的地方**
- 只看 `dotnet build` 成功就宣布修好 —— 必须跑 SelfTest，PC 地图改动还必须进游戏 `M` 看效果。
- 用 `.map` 生成的字节数变化当「成功」证据 —— 游戏可能拒收（生成 `.map.bad`、全黑）。
- 以为改了 Android 视觉就同步了 Windows（反之亦然）。
- 在 `docs`/`README` 里把「计划中」写成「已实现」。
- 忘记版本号三处同步（csproj + iss + README + CHANGELOG）。

**验证清单（改完自查）**
- [ ] `scripts\verify-all.ps1` → `RESULT: PASS`
- [ ] C#/Kotlin 用真实存档对拍（`-WithSamples`）无差异
- [ ] PC 地图改动：进游戏 `M` 整图正常、四段背景正确、无 `.map.bad`
- [ ] Android 改动：装机实测（至少模拟器）点亮 + 撤销 + 恢复页
- [ ] 版本号/CHANGELOG/README 三处一致

---

## 11. 踩坑记录（长期有效）

### 11.1 数据/格式

- **layer 7 的 option 只能 0..255**；写 256/512 会被加载器整图拒收（生成 `.map.bad`，游戏内全黑）。
- 空气格写 **layer 0** 不行：天空/地表/洞穴背景**全部变纯黑**（已实测否掉）。要背景就写 layer 6。
- `SaveWorldFlags` 是 **9 个 bool**；改成 10 会让后续字段错位（surface 读出 `1.83e-307`）。
- 1.4.6 相对 1.4.5 只是版本号 +3（world 329 / mobile map 33097 / PC map 329）+ flags 后多四个 seed，**头布局不变**。
- `TileOptions` 无模板时计数为 0：判据必须是 `count > 1`，否则全 1 位图 + deflate 起点后移。
- option 位序 **LSB-first**（`1 << (id % 8)`），读取侧历史上有过 MSB 实现，已统一。
- PC map 的 tile/wall 存 `Base(id) + option - 1`，wall 还要再减 `TileTotal`；层 6（sky）不带 type。
- CLI 的 `--out` 指向不存在的目录会直接报 `Could not find a part of the path`（不自建目录）。
- CLI 会把输出目录里已有的 `.map` 当 options 模板（日志 `options from …`）；想测「无模板」路径必须给干净目录。

### 11.2 游戏侧时序

- **改地图前必须退出世界并关闭游戏**：游戏退出时用内存地图回写磁盘，会把工具成果覆盖掉（实测曾把 1.87 MB 写成 2.3 KB）。
- 换签名/换包名重装 Android 端必须 `adb uninstall`，而游戏设置与存档同处应用数据目录 → 用户会**觉得设置全丢**（这是卸载的必然结果，不是 bug）。

### 11.3 环境/工具

- **push 与 GitHub API 都必须走代理**：`-Proxy http://127.0.0.1:7890`；实测 7891/7897/10808/10809/1080/8080 均未监听，7890 才是通的。
- 本机**没有 `gh` CLI**；凭据在 Windows 凭据管理器，用 `("protocol=https`nhost=github.com`n`n" | git credential fill)` 能取到 `username=Dragrowl` 与 40 字符 `gho_` token。
- PowerShell 里 **`[IO.File]` 一律绝对路径**：相对路径会解析到 `F:\DSH_Workspace\` 而不是仓库。
- **双引号 here-string `@"…"@` 写 Markdown 会产生 NUL 字节**（`git diff --stat` 显示 `Bin`）；一律用单引号 `@'…'@` 或字符串数组，写完 `ReadAllBytes` 数 NUL/CR。
- **把 `[IO.File]::WriteAllText(...)` 包进双引号会变成字符串输出、静默不写文件** —— 别用 `"$(...)"` 包裹 IO 调用。
- `Get-Content` 在 PS 5.1 下按 ANSI 解码会把中文变乱码：读内容优先用编辑器/`read` 工具或 `[IO.File]::ReadAllText`（绝对路径）。
- Inno Setup 需要显式调用：`& 'C:\Users\l686l\AppData\Local\Programs\Inno Setup 6\ISCC.exe' windows\installer\TerraXaleid.iss`。
- 打包前先 `Get-Process TerraXaleid | Stop-Process -Force`，否则 `MSB3027`（文件被占用）。

### 11.4 安卓专属

- Android 11 起普通应用**无法**列出别的应用的 `Android/data`，连「所有文件访问」也不行 → 必须 Shizuku（或便携目录）。
- 主题字体/缩略图字体依赖 `.local-fonts\endfield_by_butan.ttf`（已 gitignore）：换机器要重新渲染。
- `AndroidManifest` 里 `INTERNET` 只因检查更新而加，别顺手扩用途。

---

## 12. 发布视频任务交接（0.1.0 正式版宣传片）

### 12.1 目标

给第一次接触 TerraXaleid 的人，用 60–90 秒讲清三件事：**它是什么 → 它能干什么 → 为什么值得用**。
不是代码演示，也不是技术架构讲解。

### 12.2 硬性技术限制

- **不使用扩散式视频生成模型**，明确不用 Seedance / Sora。
- 视频必须**由 LLM 写代码、运行代码渲染**得到；最终成品可一键（或一条命令）重新渲染。
- **不以人工剪辑为主要制作流程**：剪辑、字幕、转场、音画同步都应由代码完成（时间轴即数据）。
- 允许使用：程序化绘图（Pillow / Skia / cairo / ffmpeg 滤镜）、真实截屏素材、真实 UI 渲染、程序化生成音乐/音效（待确认可用素材与许可）。

### 12.3 工作方式（顺序不要跳）

1. 读本文件、`README.md`、`CHANGELOG.md` 顶部与 `docs/ARCHITECTURE.md`。
2. 实际跑一遍产品（至少 Windows 端：世界列表 → 点亮 → 撤销；Android 端如无设备就只看代码与已有截图）。
3. 梳理**真实卖点清单**（见 12.4），标注每条的证据来源。
4. 提出 **3–5 个创意方向**（例如：黑图消失的对比冲击 / 「一格一格点亮」的延时感 / 玩家视角的一天 / 极简数据流）——每个方向给出时长、节奏、需要的素材、实现难度。
5. **与人类确认方向**（只在这一步等人类，不要自己拍板）。
6. 写完整分镜：镜号、时长、画面、字幕文案、旁白、音效、转场、渲染实现要点。
7. 再写渲染代码（建议：Python + Pillow/ffmpeg，或纯 HTML/Canvas + 无头浏览器，时间轴用数据描述）。
8. 自己跑、自己看、自己迭代（抽帧检查、音画对齐、字体缺字、中文标点）。
9. 交付：成品 mp4 + 渲染脚本 + 分镜文档 + 素材清单。

### 12.4 卖点原则（不得虚构）

可以用（有代码/实测支撑）：
- 整张世界地图一次点亮，**世界文件一个字节不动**（只写 `.map`）。
- 手机端**不需要电脑、不需要 adb**，Shizuku 授权后直接在设备上读写。
- 写前自动备份、可一键撤销、可把地图删回全黑重新探索。
- 三语言核心对同一存档给出**逐格一致**的结果（有 golden sample 对拍）。
- 四语言界面、深浅色 + OLED 变体、世界多选批量点亮、搜索过滤。
- 支持 1.4.5.x 与 1.4.6 存档。

不可以用（当前是计划或不存在）：
- 跨平台地图转码（A3，排在 0.1.1）。
- iOS / macOS / Linux 版本。
- 「编辑世界/改物品/改进度」——**永久不做**。
- 任何云同步、账号系统、在线服务。
- Windows 端「已是正式版」——它是 `0.1.0-rc.18`，和 Android 同号同阶段（除非人类明确要求这样表述）。

### 12.5 素材来源

- 真实截图：`docs/assets/shots/{light,dark,auto}-3x2.png`；Windows `Assets/theme_preview_*.png`（程序渲染）。
- 真实地图对比图：可从 PC 存档生成（注意：**只在副本上操作**，见 §11.2）。
- 品牌素材：`docs/assets/mark.svg`、`docs/assets/brand/{github,bilibili}.svg`、`Assets/app.ico`。

---

## 13. 后续长期维护

**视频做完后，你就是这个项目的长期维护者**，不是「视频 Agent」。

- **先做**：`0.1.0` 正式版收尾（README 小横幅 + 双端检查更新跳过预发布版）→ 打 `0.1.0` → 再开始宣传片；并行做 §7 的 P1（真机实测 rc.18、检查更新三态）。
- **近期方向**：A3 跨平台地图转码（0.1.1 的主角）→ 端口/设备实测补齐。
- **不要随便改**：L1 的八条不变量、`.map` 层号与 option 语义、备份轮换顺序与上限、发布命名规则、Android 的 Shizuku 读写路径。
- **发布 0.1.0 之后可能立刻要处理**：文档与代码对齐、`dist/` 产物清理策略、Issue/PR 响应（仓库是公开的）。
- **维护这个项目最需要注意的一件事**：它的正确性**只能靠实机验证**。字节数对得上、单元测试全绿，都不等于游戏会接受这份 `.map`；每次碰地图格式，都要真正打开游戏按 `M` 看一眼。
