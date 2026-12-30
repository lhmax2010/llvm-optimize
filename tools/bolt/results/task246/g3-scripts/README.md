# 246i 复核入口

脚本以 task246 为当前目录，使用已有的私有 GCC 对象库、上游镜像、RPM 根、原始 TU 计划和 D profile。需沿用 246 的目录与依赖。快照不包含系统根、源码或二进制构建目录。

- 先执行 `source scripts/g3-env`，在新验证目录内准备 `$D/run` 和 `$L`。各命令通过 `scripts/g2-nice` 运行，日志重定向到 `$L`。各阶段依次执行，最多 4 个并发作业。生成与应用要求目标路径为空，重放前需使用没有 g3 结果缓存的 artifacts 目录。
- `i-series.py` 用 v2 引用生成邮件并核对上游 Subject。它从 `i-index.py` 导入 Git 操作。再运行 `i-scope.py`、`i-audit.py`、`i-prereq.py`。依赖试排时另用 21 项与 22 项版本，历史失败对照保存在 g3-dependency.tsv 和 g3-forwarding.tsv。
- `bash scripts/i-am` 从 S0 新建两条工作树，检查邮件及端点，构造替换头。`i-am-trees.py` 逐提交核对两条链。全量加可选层时 L2 各步的树与 v2 比较，邮件元数据始终与 v3 比较。
- `i-replay.py R S0 S0F` 重编三个固定对照。`i-replay.py L1F3 L1F3opt` 重编两个候选。无参数时做输入摘要核对并汇总，计算方式见报告。五组以同一套编译命令、固定 D profile 和重定位屏蔽方法执行。早期试排缓存不参与最终汇总。
- `bash scripts/i-h-host` 只在私有目录准备工具。`bash scripts/i-queue` 依次执行两个候选的重放、汇总、构建、用例、E3、逐提交与发布分支检查。各步骤退出码在 `$D/status`，生成的表保留每个用例状态。使用 246g2 固定的 gcc15、gcc16 和 expect15 测试目录。真实构建只需 L1F3，复用 246h 已存档的 R 结果。
- `i-abi.py` 核验 ELF 及 ABI 对照。`i-release.py done` 复核验收结果并生成报告。所有的检查均应在清理本地中间产物前完成。
