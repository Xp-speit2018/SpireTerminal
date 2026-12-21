# SpireNet CPU 插件

在仓库根目录运行。更新权重时，在配置了 SpireAdvisor 的转换环境运行 export_all.py，按参数传入角色英文大写名。每个角色需要 build/<角色>.frame。脚本按角色执行导出、图修正、量化、校验和 G32 打包。重新导出后要核对 patchdyn.py 依赖的节点名称。模型、样本和转换环境不随源码提供。

## G32 分发验证

只加载可信本地模型。构建时使用 ONNX，运行时仅使用 NumPy、ONNX Runtime 和标准库。在项目根目录执行以下 PowerShell 命令，保留已有的依赖搜索路径。

    $env:PYTHONPATH="src;experiments/spire_int8;$env:PYTHONPATH"
    python experiments/spire_int8/pack_g32.py build/dcompact.onnx build/defect.g32
    python -c "from precision import candidate; candidate(4,32)"
    Copy-Item build/precision.onnx build/reference4.onnx
    python experiments/spire_int8/test_g32.py

只压缩原方案选中的二维 INT8 权重。每组 32 个权重占 16 字节，另存最小值与最大值各一字节。剩余 ONNX 字节统一 zlib 压缩。解码后检查完整 ONNX 的 SHA-256。校验只用于检测损坏。此接口接受已编码帧，独立于正式终端插件。

## 独立 NumPy 编码器

在仓库根目录运行。构建机使用原版 Advisor 环境，并将其 server 加入 PYTHONPATH。运行 build_encoder.py 传入 SpireAdvisor 根目录，从本地安装提取 NumPy 路径和角色配置，写入 build/tokenizer/spire_cpu。模型更新后需重新构建和对照。生成的第三方代码与数据未入库。

运行机把 build/tokenizer 加入 PYTHONPATH，使用 encoder.Encoder(hero) 为每局创建实例。encode(frame_bytes, prev_action) 接受原始二进制帧与上一帧的零基动作行，返回 NumPy 字典，直接交给 cpu_model.Model.predict。预览传 peek=True，重开或读档时 reset()。同一个实例应串行使用。

test_encoder.py 默认需要 build/frame0 至 frame2 和 d0.npz 至 d2.npz。分别运行以下测试参数。

- --runtime 使用 defect.g32 运行编码、预览、重复请求与推理测试，不加载原版服务端。
- --reference 使用原版环境对照 history.jsonl 的独立预览帧。
- --heroes 使用原版环境和 build/角色英文大写名.frame 对照六个角色开局帧。

## 转换与离线打包

从仓库根目录执行。只在更新模型时用转换环境生成 build/tokenizer 和各角色 G32。将同一版资源冻结到一个可独立保存的构建输入，参数为以角色英文名命名的权重文件。

    runtime/python.exe -I -B experiments/spire_int8/freeze_assets.py build/defect.g32

离线构建机只需要仓库、可信的 build/spire-assets.zip 和预先准备的 Windows x64 CPython 3.11 依赖目录。目录包含 numpy 1.26.4、onnxruntime 1.22.1 以及 packaging 26.4。例如在外部环境用 pip install --target build/deps --no-deps numpy==1.26.4 onnxruntime==1.22.1 packaging==26.4 准备依赖。构建本身无需 pip、游戏、原版模组或 PyTorch。

    runtime/python.exe -I -B tools/package_spirenet.py build/spire-assets.zip build/deps --partial
    runtime/python.exe -I -B experiments/spire_int8/smoke_package.py dist/SpireNet-DEFECT.zip

测试额外读取 build/frame0 至 frame2。正式全角色构建去掉 --partial，缺权重时失败。插件单独打包，主程序仍由 tools/package.py 构建。正式终端通过 src/cpu_bridge.py 加载独立插件。生成资源未提交，保存转换产物时应保留其对应版本及授权信息。

## 有状态回归

重新运行 build_encoder.py 和 freeze_assets.py 导入匹配版本的 UXGuard 与各角色诅咒牌目录。旧资产需要重新生成。以下命令在仓库根目录按顺序运行，advisor-python 指配置了原版 server 路径的参考环境。存档目录只读，选择每个种子最大的记录并逐步校验签名。回放保留非战斗帧及上一步操作，战斗由求解器处理。测试文件含本地对局信息，仅留在 build 下。

    runtime/python.exe -I -B experiments/spire_int8/test_release.py
    runtime/python.exe -I -B experiments/spire_int8/sequence.py <存档目录>
    advisor-python experiments/spire_int8/sequence_eval.py ref
    runtime/python.exe -I -B experiments/spire_int8/sequence_eval.py
    runtime/python.exe -I -B experiments/spire_int8/sequence_stats.py

test_release.py 需要预先生成 hero_refs.py 的 build/refs.json 和 sample_frames.py 的各角色帧。更换模型或规则版本后，旧 batch_compare.py 的缓存也应另存再重跑。
