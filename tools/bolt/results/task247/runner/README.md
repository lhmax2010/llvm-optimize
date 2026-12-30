# 247 本地实验入口

本目录保存工作目录 task247/local 中使用的脚本。需要同一工作区的 task229、232、233、237、239、240、241、245 和 keep-196 存档。保留这些输入的原位置，在独立的 task247 下将本目录的 Python 文件复制到 local，chain 放到 scripts，另建 tmp 和 report。report 是 bolt-v4 工作副本。T 指向 task247，O 指向 report/tools/bolt/results/task247，L 指向 O/logs，TMPDIR 指向 task247/tmp。所有入口均从 T 调用，命令输出重定向至 L。实验时启用 PYTHONDONTWRITEBYTECODE，避免写入历史工作区。

1. 复用 245 的 worker-logs、fluoride 已检出版本和 workload.json。将原 task243 的编译器凭据置于 O/task243，ablation 目录映射到本地固定编译器。输入、ELF 与二进制 profile 只保留在本机。
2. 用 repo247.py 取得 RPM 元数据。exact247.py 接受按顺序列出的四个包名，获取固定版本并构造隔离根。graphs247.py 调用 corpus_e6 的取样逻辑和 screen247 的编译筛选。verify247.py 校验身份与分组。不要用 corpus_e6.py 的旧入口重建这些输入。
3. 用 `python3 -B local/admit.py g1 train_e6.py g1 E @jobs` 启动 G1。确认 G1 和语料准备成功后，执行 `bash scripts/chain settle g2-g3 g4-g5 settle g6-g7 settle chromium tizen177`。settle 留出负载回落时间，admit.py 按 15 分钟间隔重试资源准入。运行单元使用内存上限和 MemorySwapMax=0。validate247.py 复核本地门禁与训练交接。
4. timed247.py 调用原始基准控制逻辑。严格 governor 准入失败时，临时申请用户级 performance 电源配置，以独立的 epp-diagnostic 目录记录补充实验。诊断目录的每次 calibration 仅代表该电源配置内的噪声合格，不能替代严格结果。进程退出时配置自动释放。

245 收尾沿用 `timing.py --defer-on-noise 243 tizen177 L3 A D`。严格准入受限时，`bash scripts/chain diag` 单列补充诊断。`bash scripts/chain settle full` 是本次 G 的完整构建入口。full_verify247.py 复核结果和缺件处理。下一轮运行之前，必须使用最新实测峰值重新评估资源，单元上限不足时不要启动。
