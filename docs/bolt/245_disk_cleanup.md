# 245 Chromium 准入磁盘清理

/home 可用空间从 120,954,900,480 B 增至 193,904,943,104 B，净释放 72,950,042,624 B。3,296 项保留资产及固定 Chromium 提交的 SHA256 复核一致。

Chromium 磁盘准入线为 137,438,953,472 B。当前高于该线 56,465,989,632 B。
采样时可用内存为 22,242,455,552 B，按 245 规则可分配 13,652,520,960 B。内存尚未达到 16 GiB。245 后台队列仍按原频率复测。

保留 240 的 Chromium 源码库和 245 的全部输入与队列。保留 G、T3、L0、L3、L3b，冻结的 L3 BOLT 前 ELF 和 E3 成对 profile，留出 TU、训练输入、T/D 发布资产与收据、技能、维护文档和 qemu-accel 补丁。237 原路径中的编译器警告配置文件仍供基准使用。 [保留 SHA256](../../tools/bolt/results/task245/disk-cleanup/protected-before.json)

## 清理清单

scratch-plan.json 已登记 163 项，盘点 23,480,700,928 B。 [逐项大小](../../tools/bolt/results/task245/disk-cleanup/scratch-plan.json)
repository-plan.json 已登记 13 项，盘点 26,556,096,512 B。 [逐项大小](../../tools/bolt/results/task245/disk-cleanup/repository-plan.json)
repository-followon-plan.json 已登记 11 项，盘点 13,901,684,736 B。 [逐项大小](../../tools/bolt/results/task245/disk-cleanup/repository-followon-plan.json)
repository-provider-plan.json 已登记 18 项，盘点 14,814,158,848 B。 [逐项大小](../../tools/bolt/results/task245/disk-cleanup/repository-provider-plan.json)
cache-plan.json 已登记 128 项，盘点 322,748,416 B。 [逐项大小](../../tools/bolt/results/task245/disk-cleanup/cache-plan.json)
materialization-plan.json 已登记 19 项，盘点 14,946,304 B。 [逐项大小](../../tools/bolt/results/task245/disk-cleanup/materialization-plan.json)

已删除 333 项。存在硬链接或共享主机写入时，占用量和实际 df 增量可能不同。 [逐项执行记录](../../tools/bolt/results/task245/disk-cleanup/deleted.jsonl)

Git 副本审计记录远端项目可达性、提交保存位置、以及因依赖或修改保留的目录。 [仓库审计](../../tools/bolt/results/task245/disk-cleanup/repository-audit.json)

[补充仓库审计](../../tools/bolt/results/task245/disk-cleanup/repository-followon-audit.json)

[原共享对象库审计](../../tools/bolt/results/task245/disk-cleanup/repository-provider-audit.json)

已发表的 241 逐轮数据通过稀疏检出移出本地工作树。各组摘要与 245 读取的收据仍可用。 [稀疏检出核对](../../tools/bolt/results/task245/disk-cleanup/materialization-result.json)

[清理后 SHA256](../../tools/bolt/results/task245/disk-cleanup/protected-after.json)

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
