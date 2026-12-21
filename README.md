<h1 align="center">Spire Terminal</h1>

<p align="center"><strong>在终端里玩《杀戮尖塔 2》。自己选路、组牌，先看战斗方案，再决定是否执行。</strong></p>

<p align="center">
  <a href="https://github.com/Xp-speit2018/SpireTerminal/releases/latest"><img alt="Release v0.1.3" src="https://img.shields.io/badge/release-v0.1.3-91dfb8?style=flat-square"></a>
  <img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-85bafa?style=flat-square">
  <img alt="Slay the Spire 2 v0.115.0" src="https://img.shields.io/badge/STS2-v0.115.0-ffcb81?style=flat-square">
  <a href="https://textual.textualize.io/"><img alt="Python 3.11 and Textual" src="https://img.shields.io/badge/Python_3.11-Textual-b9a1ed?style=flat-square"></a>
</p>

<p align="center"><b>简体中文</b>　/　<a href="README.en.md">English</a></p>

![铁甲战士从休息处、选牌、药水事件和商店到女王战与结算](docs/assets/queen-zhs.gif)

*第 49 层，铁甲战士用 7 回合击败女王。全场只掉了 1 点血，燃烧之血正好补满。最终得分 5,478。*

## 快速开始

需要 **Windows x64** 和本机安装的 **Steam 版《杀戮尖塔 2》v0.115.0**。推荐使用 Windows Terminal。主程序自带 Python 和战斗求解器。

1. 从 [Releases](https://github.com/Xp-speit2018/SpireTerminal/releases/latest) 下载 `SpireTerminal-win-x64.zip`。解压到可写目录，保留 `_internal`，运行 `SpireTerminal.exe`。
2. 在「设置」中选择简体中文、繁體中文或 English。游戏文本和终端界面会一起切换。
3. 选择「开始新游戏」，从铁甲战士 A0 逐步解锁角色与进阶。想直接试阵容，可在「存档位」切到终端自由档。

已有原版进度？在「存档位 → 从原版导入」选择本机三个档位之一。终端会复制解锁进度与当前单人对局，之后独立保存，不会写回原版。

## 从选路到结算

- **地图与牌组**　查看走过的路线和每层的生命、金币、卡牌变化。删牌、升级或变化时直接在牌组里选牌，不能选的牌会变淡并留在原位。
- **战斗**　求解器持续更新当前最佳方案。先看损血、回血和用药，再冻结方案。只有「采用并执行」才会出牌。战后按实际结算列出回血来源。搜索预算、药水和遗物策略均可调，有限时间内的结果不保证最优。
- **事件与奖励**　鼠标悬停或键盘聚焦都能查看详情。开启事件预测后，受支持的选项会显示预测结果。推荐高亮不会移动键盘焦点。

## 鼠标、键盘与指令

![用鼠标、方向键和编号分别选头槌和走第 1 条路线](docs/assets/controls-zhs.gif)

| 目标 | 鼠标 | 键盘 | 输入后按 Enter |
| --- | --- | --- | --- |
| 选第 3 组的头槌 | 悬停查看，点击选牌 | ↓ ↓ Enter | `3.2` |
| 走第 1 条路线 | 点击地图上的问号 | → ← 比较两条路线，Enter 确认 | `1` |

首页动图里，输入 `232` 会在水晶球第 2 行、第 3 列进行范围揭示。最后一位用 `1` 揭开单格，用 `2` 揭开范围。商店示例从左上角按 ↓ ↓ → 选中鲜血药水，按 Enter 花 38 金币购买。

### 快捷键

| 操作 | 按键 |
| --- | --- |
| 移动焦点并确认 | 方向键，`Enter` |
| 切换选项、药水、牌组、遗物和地图 | `Tab` / `Shift+Tab`，或 `Shift` + 方向键 |
| 对比卡牌升级效果 | 浏览牌组时按 `Enter` |
| 回看其他幕 | 在地图浏览区按 `PgUp` / `PgDn` |
| 直接选择编号 | 输入 `3.2` 再按 `Enter`，选择第 3 组奖励的第 2 张牌 |
| 浏览当前可用指令 | 输入 `/`，上下选择，`Tab` 补全，`Enter` 执行，`Esc` 返回导航 |

试试 `/menu`、`/settings` 或 `/sl`。有可用自动存档时，`/sl` 会恢复最近的保存点。

## 可选的 SpireNet 插件

从 [v0.1.3 发布页](https://github.com/Xp-speit2018/SpireTerminal/releases/tag/v0.1.3) 下载 `SpireNet-win-x64.zip`，解压后按下方结构放置，重启并在设置里启用。没有插件也能使用战斗求解器。

```text
SpireTerminal.exe
_internal/
SpireNet/
├── manifest.json
└── …
```

六个角色的模型经过 ONNX 转换和 权重量化，在本机 CPU 上推理，无需显卡或 PyTorch。选项旁的百分比是模型选择该项的倾向，顶部胜率是整局获胜概率的估计。多组卡牌奖励分别推理，建议仅供参考。

## 更新与排错

- **升级前**　先用旧版打完缺少房间快照的对局。关闭终端，备份旧目录。将新版解压到新目录，再复制 `terminal-saves/`、`phone115*.json` 和可选的 `SpireNet/`。
- **找不到游戏**　检查游戏版本，或将 `STS2_RUNTIME` 指向游戏的 `data_sts2_windows_x86_64` 目录。首次启动会从本机游戏读取文本，按语言生成说明，缓存在 `%LOCALAPPDATA%\SpireTerminal\resources`。
- **校验与反馈**　用发布页的 `SHA256SUMS.txt` 校验下载。运行 `Diagnostics.cmd` 可在本机生成诊断包，分享前请检查是否含私人信息。

## 技术说明

Textual 负责界面，SpireHost 驱动本机游戏引擎。CombatSolver 搜索战斗行动序列，Random Foreseer 提供事件预测，SpireNet 独立提供非战斗建议。参见[开发与构建](docs/DEVELOPMENT.md)。

非官方玩家项目，与 Mega Crit 无隶属关系。游戏及其内容归 Mega Crit 所有。

[CombatSolver](https://github.com/Torch1230/CombatSolver) · [Random Foreseer](https://github.com/hotwords123/StS2.RandomForeseer) · [RitsuLib](https://github.com/BAKAOLC/STS2-RitsuLib) · [SpireNet](https://github.com/YuuLuo/spirenet) · [SpireAdvisor](https://github.com/YuuLuo/spire-advisor) · [Textual](https://github.com/Textualize/textual)

[第三方声明](notices/README.txt) · [求解器来源与授权](solver/THIRD_PARTY_NOTICES.md)
