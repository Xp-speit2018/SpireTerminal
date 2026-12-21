# 开发指南

从仓库根目录运行以下命令。请使用自带的 Python 3.11，模块搜索路径在 `runtime/python311._pth` 中配置。

| 目录 | 用途 |
| --- | --- |
| src | 终端入口 spire_client.py、界面、后端和插件桥接 |
| data、locales | 时间线、模式规则和翻译 |
| runtime、tui_lib | 嵌入式 Python 和界面依赖 |
| host、solver、patches | 游戏宿主、求解器和对应的上游补丁 |
| tests、[benchmarks](../benchmarks/README.md) | 回归测试和性能基准 |
| tools | 启动器源码和主程序、插件打包工具 |
| [progression](../progression/README.md)、[experiments](../experiments/spire_int8/README.md) | 进度适配和 SpireNet 转换验证 |

## 测试

```powershell
./runtime/python.exe -I -B -X utf8 tests/test_commands.py
./runtime/python.exe -I -B -X utf8 tests/test_keyboard_tips.py
```

完整的离线检查列表见 [Windows 工作流](../.github/workflows/release.yml)。生命周期和进度测试需要本机游戏。战斗回放还需要匹配版本的存档，详见基准说明。

## 构建与发布

Windows x64 构建需要 Visual Studio 2022 C++ x64 工具链。运行 `Spire.cmd` 调试，或运行 `runtime\python.exe -B -X utf8 tools/package.py` 生成主包。游戏宿主和求解器随仓库以二进制形式提供。

推送到 main 或提交拉取请求会触发 Windows 离线测试和构建。发布时更新 VERSION，添加对应的 .github/releases/v版本号.md，提交并推送匹配的 v 版本标签。含预发布后缀的标签会标为预发布。可从 main 手动指定标签重试未完成的发布，已发布版本不会被覆盖。

GitHub Runner 使用合成数据运行离线检查。完整的 hover、i18n、relic_views、wax 和游戏集成测试在本机运行。SpireNet 独立打包。发布前将已核验的 SpireNet-win-x64.zip 放入同版本草稿，工作流会将其纳入校验清单。
