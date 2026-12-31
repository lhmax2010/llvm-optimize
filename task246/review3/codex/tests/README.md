# 复跑

在本地 task246/review3/codex 目录执行。相对路径按本轮工作目录设置，依赖 task246/data/R、task246/data/l/L1F4、task246/data/l/headers/L1F4 和 task246/r-work/S0。若从提交中恢复，先将随附 zip 解压到当前目录。原始补丁只读。

```sh
mkdir -p logs
export TMPDIR="$PWD/logs" PYTHONDONTWRITEBYTECODE=1
nice -n 19 ionice -c3 python3 tests/baseline.py > logs/baseline.txt 2>&1
nice -n 19 ionice -c3 python3 tests/run.py > logs/suite.txt 2>&1
nice -n 19 ionice -c3 python3 tests/probes.py > logs/probes.txt 2>&1
nice -n 19 ionice -c3 python3 tests/controls.py > logs/controls.txt 2>&1
nice -n 19 ionice -c3 python3 tests/legacy.py > logs/legacy.txt 2>&1
```

按顺序运行，单个脚本最多两个编译进程。脚本在编译或混合链接之前检查 TIMING_ACTIVE。基线使用 S0 的目标配置，在私有目录覆盖两个提交之间有差异的 45 个头文件。controls.py 只在 logs 下生成实验用头文件。

记录中的 compiled 表示只编译，pass 表示运行成功。compile 和 run 后的数字为编译器或可执行文件的返回码，负数表示信号编号取负。脚本保留对照实验的失败结果，不以脚本自身退出码代替逐项结果。mix 开头的记录按调用方、实现方、语言版本和字符串 ABI 命名。
