# 246r 复现入口

在本次任务使用的 task246 目录运行。需要现有 data/gcc、data/upstream、data/e/fix-s1、data/S0/root 和 report。只用任务内的 r-codex-work 做中间目录，建议在独立的任务副本重放。脚本会刷新本目录中的同名输出。未提供 RPM 或 GCC 构建步骤。

```bash
nice -n 19 ionice -c3 bash
set -eu
ulimit -c 0
export LC_ALL=C GIT_NO_LAZY_FETCH=1
R=report/tools/bolt/results/task246/r-codex
mkdir -p r-codex-work/tmp
export TMPDIR="$PWD/r-codex-work/tmp"
python3 "$R/setup.py" > "$R/setup.log"
python3 "$R/identity.py" > "$R/identity.log"
python3 "$R/compare.py"
python3 "$R/compare.py" --original
python3 "$R/scan.py" > "$R/scan.log"
python3 "$R/candidates.py"
git -C data/e/fix-s1 apply --check "$PWD/$R/proposals.diff"
for name in point run legacy cache rehash live extra verify
do
  bash "$R/$name.sh" > "$R/$name.log" 2>&1
done
python3 "$R/headers.py"
python3 "$R/headers.py" --extra
python3 "$R/suite.py" > "$R/suite.log" 2>&1
python3 "$R/suite.py" --candidate > "$R/candidate-suite.log" 2>&1
python3 "$R/summary.py" > "$R/summary.log"
```

- `setup.py` 对三棵完整源码的 include 做 git archive，按安装位置覆盖 Tizen 14.2 的配置头环境。base、s0、s1 分别指 S0、S0F、S1F。point1–5 是五个 S0 补丁各自的累积树。stagepre5 只将 S1F 的 ranges_base.h 换回第 4 个补丁后的版本，pre5 是 S0F 的同类对照。cand 由 `candidates.py` 生成。代码副本与编译产物不入库。
- `box` 用 bwrap 将 Tizen 运行库、驱动、testsuite 和测试源只读挂载，输出写入工作目录。ASan 运行用 -no-pie 和 detect_leaks=1。仅语法检查也使用同一 Tizen 驱动，宿主直接调用时指定 --sysroot。未把 RPM 内原有 C++ 头当成 S0 源码。
- `identity.log` 验证 64 个补丁的 From ID 与 diff 正文，忽略 index 缩写长度和邮件尾。`original.tsv` 和 `ports.tsv` 分别记录原 S1、重排后 S1F 每项对上游的逐文件增删行比较，按原顺序保留空白与重复行，不统计 hunk 坐标、上下文、元数据或提交说明。完整差异可在临时目录 hunks-original 和 hunks 查看。
- `unique.tsv` 为文件、行、原文。`diag.tsv` 为文件、push 行、pop 行。`family.tsv` 列出复制、填充、展开及相关 helper 的词法命中。`legacy.tsv` 列 C++98 条件块中的文件、行、候选名和原文，含定义、宏和嵌套分支。`members.tsv` 为文件、行、表达式和首个非限定同名词的索引，public 表示未按内部符号筛查。它不能单独证明作用域、重载或基类解析正确。异常项逐类核对见报告。`independent.txt` 是对照原报告前的独立记录。
- `headers.tsv` 包含标准头和受改动影响的内部头，`extra-headers.tsv` 补充 S1F 已装头的保守反向 include 闭包，包括条件未启用的边。每格两个独立 TU。保留退出码，按去路径前缀与行列号后的诊断多重集计算增减。不能独立包含的头也保留。`extra.log` 含原始警告示例。
- `suite.py` 选 S0 到 S1F 所改正向 .cc，排除名称含 _neg. 的负例，读取 dg-do 目标语言，无指定时用 C++23。把两个 vector 编译测试提升到运行，失败保留首段和错误摘要。`--candidate` 只换临时头和两个已改 vector 测试。不是 DejaGNU 全套运行。
- `run.log` 等包含故意触发的负例，脚本退出码不能代替每条的 rc。diag.cc 的修复后预期是编译失败。`verify.log` 的候选验证在补加唯一键 RAII 建议之前运行，最终全套 46 项、rehash、legacy、cache 用包含该建议的副本。`proposals.diff` 只供评审，含既有问题的独立修法，未应用到产品分支。
