# 战斗求解的端到端基准

在 SpireTerminal 仓库根目录用随附的 Python 运行。把配套的 ironclad-bench.json 放在仓库外，下面用 $save 表示路径。也可换成能完整重放的其他存档，同时将 steps 改成相应战斗起始步数。脚本只读输入，结果文件会被覆盖。

```powershell
$save = (Resolve-Path ..\ironclad-bench.json).Path
runtime/python.exe -B -X utf8 benchmarks/bench_solver.py $save --steps 207 474 712 --mask 0x550 --seconds 3 --repeat 3 --out main.jsonl
runtime/python.exe -B -X utf8 benchmarks/bench_solver.py $save --steps 207 474 712 --mask 0x550 --seconds 3 --repeat 1 --modes snapshot --out snapshot.jsonl
runtime/python.exe -B -X utf8 benchmarks/summarize_solver.py main.jsonl snapshot.jsonl | Set-Content summary.csv -Encoding utf8
runtime/python.exe -B -X utf8 tests/test_solver.py $save 0x550
```

## 口径

- 测试机 i5-10400F 的同核线程为 0/1、2/3、4/5、6/7、8/9、10/11。掩码 0x550 限定在逻辑 CPU 4、6、8、10，固定搜索并行度 4。Windows 在四个核心间调度。未独占核心，未修改其他进程。换机器时按拓扑指定掩码。日常使用可在启动终端前设置 $env:SPIRE_SOLVER_MASK='0x550'，仅限制求解进程。未配置时遵循系统调度。
- baseline 复现原始协议，每战冷启动、逐步验签重放，并行启动备用复演进程。snapshot 冷启动后直接恢复当前房间。resident 在已有预热求解器和备用复演进程上恢复快照。各组均在同一个 Python 基准驱动内调用实际游戏宿主及 CombatSolver。计时从请求开始，包含通信和搜索，不含 UI 刷新、准备测试样本和后台预热。
- 主测试交替顺序，每战每组 3 次。额外 snapshot 每战只测 1 次。启动求解器后首次预热实测 4.456 秒，不含启动系统调用。复演备用进程就绪也需要时间，主测试未单独记录。二者可以在游戏期间提前准备。若直接读档进入战斗或后台尚未准备好，需计入等待。后续运行会将 prime 和 spare 分别写入原始数据。
- root 是可开始搜索的时间。points 每项依次为收到候选胜线的秒数、预计战损、用药数量。first_win_s 允许任意用药。end 为搜索完成，verified_s 为最终方案通过复演。搜索预算 3 秒由求解器内部执行，墙钟时间还包括初始化、返回计划与校验。
- 每战先固定通过复演的最终方案中的最少用药瓶数，再取该瓶数下的最小战损作为样本参考值，最大战损作为共同目标。共同目标与 TT+0/1/3 分别取达到相应战损上限的首次候选时间。中位数只在命中者中计算，hits 给出命中次数。中间候选未逐条复演。药水类型、成长与遗物价值未折算。样本最佳不能证明全局最优。
- 生产路径下，开场选牌依赖进程启动配置，仍走完整重放。普通战斗同时验证入口、增量操作和根局面。恢复失败回退重放，复演失败则重试原求解路径。提前冻结会中止仍在搜索的进程，随后补充预热。主局只在明确执行后切换。
- tests/test_solver.py 使用配套样本前两步，测试冷启动复用、后台预热、签名错误回退、复演进程接管与清理，不写玩家存档。基准没有加载 ONNX 推理服务。

## 本机结果

以下为秒数。每行的三个时间依次为旧路径、仅快照、快照加常驻。主测试 18 次和快照补测 3 次均通过最终复演。

| 战斗 | 共同目标 | 到达目标 | 完成最终复演 | 主测试最终战损中位数 |
|---|---|---|---|---|
| 乐加维林族母 | 1 瓶，损失不超过 40 | 6.488 / 4.948 / 0.163 | 8.716 / 7.361 / 3.505 | 40 → 35 |
| 无厌沙虫 | 1 瓶，损失不超过 5 | 10.439 / 6.205 / 0.519 | 11.490 / 7.489 / 3.578 | 5 → 0 |
| 实验体 #C8 | 0 瓶，损失不超过 10 | 14.006 / 7.028 / 0.689 | 14.896 / 7.931 / 3.883 | 10 → 4 |

只覆盖同一局铁甲战士的三场战斗。建议扩展不同角色、开场选择、事件嵌套战斗和长局样本之后再推断整体分布。

## 随附求解器

solver/CombatSolver.dll 基于 CombatSolver v1.1.1 (4b70ef5ff87470330bbbf91f0f97975ac019c5eb)。在上游源码根目录用 git apply 应用 patches/power-scan.patch。使用与离线宿主一致的 sts2 公开化引用和运行时访问配置，引用 solver/compat/0.114.0 和 solver/shared 的分拆依赖，Release 构建。升级时需核对 HotPower 前三个字节的字段布局，重新验证监听顺序与最终复演。未启用实验缓存、存在性索引或搜索策略调整。
