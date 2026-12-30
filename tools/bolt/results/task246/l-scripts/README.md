# v4 复核脚本

脚本以 task246 为当前目录，保留 scripts/ 下的相对位置。依赖既有 GCC 对象库及 refs/g3、上游 refs/g2 分支快照、246 的 RPM 根与 LLVM 原始输入、246g2 测试目录和 246h 的 R 实际构建。快照不含大体积编译输入或系统根。

在全新的验证目录中使用 `source scripts/l-env`，准备 `$L` 和 `$D/run`。以下步骤按顺序执行。使用 scripts/g2-nice 包装各命令，标准输出和标准错误写入 `$L`，最多四个并发作业。源树、目标补丁目录及结果缓存须与其他轮次隔离。

1. l-series.py 根据 v3 邮件的提交标识重放源码，l-src/ 存放本轮新增测试和片段。l-cover.py 写三封英文说明。
2. bash scripts/l-am 从 S0 建立两棵新工作树，按两个顺序应用邮件，并调用 l-verify.py 生成对照头。l-audit.py 核对作者、标题、正文结构、上游测试及邮件摘要。
3. l-focus.py 重建必要的中间头，执行专项验证。l-replay.py R S0 S0F 运行固定对照。复现实验应使用没有 l- 前缀缓存的新 artifacts 目录。
4. bash scripts/l-h-host 将构建所需工具解到私有目录。bash scripts/l-queue 运行候选头重放、真实构建及其余检查。队列使用已经生成的 preString、withString 头。各步骤退出码见 l-steps.txt。
5. l-abi.py 对照实际库和 246h 的 R 结果。l-report.py 汇总验收与报告。无需推送 GCC 引用。
