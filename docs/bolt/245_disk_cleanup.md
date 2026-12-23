# 245 Chromium 准入磁盘清理

清理前 /home 可用 120,954,900,480 B。当前可用 167,059,869,696 B。已登记清单，逐项核对后执行。

Chromium 磁盘准入线为 137,438,953,472 B。当前高于该线 29,620,916,224 B。内存准入继续由原后台队列复测。

保留 240 的 Chromium 源码库和 245 的全部输入与队列。保留 G、T3、L0、L3、L3b，冻结的 L3 BOLT 前 ELF 和 E3 成对 profile，留出 TU、训练输入、T/D 发布资产与收据、技能、维护文档和 qemu-accel 补丁。237 原路径中的编译器警告配置文件仍供基准使用。 [保留 SHA256](../../tools/bolt/results/task245/disk-cleanup/protected-before.json)

## 清理清单

scratch-plan.json 已登记 163 项，盘点 23,480,700,928 B。 [逐项大小](../../tools/bolt/results/task245/disk-cleanup/scratch-plan.json)
repository-plan.json 已登记 13 项，盘点 26,556,096,512 B。 [逐项大小](../../tools/bolt/results/task245/disk-cleanup/repository-plan.json)
cache-plan.json 已登记 128 项，盘点 322,748,416 B。 [逐项大小](../../tools/bolt/results/task245/disk-cleanup/cache-plan.json)

已删除 176 项。存在硬链接或共享主机写入时，占用量和实际 df 增量可能不同。 [逐项执行记录](../../tools/bolt/results/task245/disk-cleanup/deleted.jsonl)

Git 副本审计记录远端项目可达性、提交保存位置、以及因依赖或修改保留的目录。 [仓库审计](../../tools/bolt/results/task245/disk-cleanup/repository-audit.json)

## 需要 root 权限的已完成构建根

盘点大小是普通账号可读部分的下界。路径经过工作区和挂载点核对。

| 任务 | 属主 | 可读占用 B | 路径 |
| --- | --- | ---: | --- |
| 230 | root | 1,342,754,816 | `/home/linhao/Toolchain/development/llvm-optimize/archive/task230/local/T-B0/gbs-root/local/BUILD-ROOTS` |
| 230 | root | 1,342,754,816 | `/home/linhao/Toolchain/development/llvm-optimize/archive/task230/local/T-B1/gbs-root/local/BUILD-ROOTS` |
| 232 | root | 1,727,344,640 | `/home/linhao/Toolchain/development/llvm-optimize/archive/task232/local/gbs/root/local/BUILD-ROOTS` |
| 228 | root | 1,319,661,568 | `/home/linhao/Toolchain/development/llvm-optimize/archive/task228/local/only-bolt/gbs-root/local/BUILD-ROOTS` |
| 228 | root | 1,319,641,088 | `/home/linhao/Toolchain/development/llvm-optimize/archive/task228/local/unoptimized/gbs-root/local/BUILD-ROOTS` |
| 230 | root | 1,202,962,432 | `/home/linhao/Toolchain/development/llvm-optimize/archive/task230/local/packages/build/gbs-root/local/BUILD-ROOTS` |

```bash
sudo rm -rf /home/linhao/Toolchain/development/llvm-optimize/archive/task230/local/T-B0/gbs-root/local/BUILD-ROOTS /home/linhao/Toolchain/development/llvm-optimize/archive/task230/local/T-B1/gbs-root/local/BUILD-ROOTS /home/linhao/Toolchain/development/llvm-optimize/archive/task232/local/gbs/root/local/BUILD-ROOTS /home/linhao/Toolchain/development/llvm-optimize/archive/task228/local/only-bolt/gbs-root/local/BUILD-ROOTS /home/linhao/Toolchain/development/llvm-optimize/archive/task228/local/unoptimized/gbs-root/local/BUILD-ROOTS /home/linhao/Toolchain/development/llvm-optimize/archive/task230/local/packages/build/gbs-root/local/BUILD-ROOTS
```
