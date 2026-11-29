# GitHub 发布信息

本文件只是**给人复制粘贴用的仓库元信息**，不参与构建。

## 仓库名与描述

- Repository name：`TerraXaleid`（原名 `terramap`，旧地址自动重定向）
- Description（仓库描述，中英双语，一行）：

```
Terraria 地图点亮工具：读取 .wld，生成合法的 .map，进游戏即全图可见，不改动任何一个方块。 / Terraria world-map revealer: reads .wld, writes a valid .map so the in-game map is fully revealed without touching a single tile.
```

- 中文描述（用于中文社区页面或 Issue 模板）：

```
Terraria 地图全点亮工具：读 .wld、算出每格该显示什么、写成合法的 .map —— 打开游戏地图整张亮起，不动一个物块。
```

## Topics（GitHub 仓库标签）

```
terraria
terraria-modding
terraria-map
save-editor
world-map
kotlin
android
jetpack-compose
material-design
csharp
dotnet
python
reverse-engineering
binary-format
open-source
gplv3
```

## 首次推送

仓库已存在，`origin` 指向 `https://github.com/Dragrowl/TerraXaleid.git`（本地目录名仍是 `terramap`，
不影响推送）。换机器或重新克隆后：

```powershell
git clone https://github.com/Dragrowl/TerraXaleid.git
git push origin main --tags
```

推送需要能连上 GitHub；本机直连常常超时，走本地代理：

```powershell
git config --local http.proxy http://127.0.0.1:7890   # 不用时 --unset
```

## 发布（Release）正文模板

标题：`<versionName>`（例如 `0.1.0`）

```markdown
**Windows `<versionName>` / Android `<versionName>`**（双端同号）

- Android：`TerraXaleid-<versionName>.apk`
- Windows（每版只有两个文件，不再出 zip）：
  - `TerraXaleid-<versionName>-win-x64-setup.exe` —— 逐用户安装，不需要管理员
  - `TerraXaleid-<versionName>-win-x64-singlefile.exe` —— 自包含单文件，免运行时，双击即用

- 世界列表直接读游戏目录（手机端走 Shizuku，无需电脑、无需 adb），选世界 → 选角色 → 点亮
- 整张地图一次点亮；世界文件 `.wld` 一字节不动，只写 `.map`
- 写回前自动备份为 `.map.bak`，结果页可一键撤销
- 恢复与备份：恢复 / 只删备份 / 删成完全未探索的全黑
- Material 3 界面（Android）/ WPF 自绘界面（Windows），四语言，主题（跟随系统 / 浅色 / 深色 / OLED 全黑）
- 液体（水 / 岩浆 / 蜂蜜 / 微光）按真实优先级上色，不再留黑区
- 支持 Terraria 1.4.5.x 与 1.4.6 存档

> 尚未提供跨平台地图转码（PC `.map` ↔ 手机），排在 0.1.1。
> 功能冻结，只修显示与稳定性问题。

校验：`sha256 <构建产物算出来的值>`
```

发布形态规则：

- 标题不带 `v`，tag 带 `v`；`dist/` 里的文件名只带 versionName，不带 `v`。
- Windows 侧**只上传 setup 与 singlefile 两个文件**，多文件版 `-win-x64.zip` 与自包含文件夹版 `-standalone.zip` 一律不出。
- 单文件 exe 文件名必须带 `singlefile`，与安装包区分。

## 推送前自检

- [x] 无历史存档：`.gitignore` 覆盖 `*.wld` / `*.plr` / `*.map` / `*.map.bak` / `*.map.bad`
- [x] 无签名材料：`android/keystore/`、`android/keystore.properties`、`*.jks`、`*.keystore`
- [x] 无本机路径：`android/local.properties` 已忽略（模板见 `android/local.properties.example`）
- [x] 无构建产物：`dist/`、`**/build/`、`**/obj/`、`kotlin/.tools/`、`kotlin/.verify/`
- [x] 无截图噪声：根目录与 `android/` 下的调试 `*.png` 已忽略（`docs/assets/` 与 `res/` 里的例外保留）
- [x] 许可证与声明：`LICENSE`（GPL-3.0-or-later）、README 里三条声明、每个源文件带 SPDX 头
- [x] 提交身份：`Dragr0wl <dragr0wl67@gmail.com>`
- [x] 本地路线图（`*.local.md`）不入库
