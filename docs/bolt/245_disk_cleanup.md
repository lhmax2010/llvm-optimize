# 245 Chromium 准入磁盘清理

清理前 /home 可用 120,954,900,480 B。当前可用 120,953,081,856 B。已登记清单，逐项核对后执行。

Chromium 磁盘准入线为 137,438,953,472 B。当前还差 16,485,871,616 B。245 后台队列保持运行。

保留 240 的 Chromium 源码库和 245 的全部输入与队列。保留 G、T3、L0、L3、L3b，冻结的 L3 BOLT 前 ELF 和 E3 成对 profile，留出 TU、训练输入、T/D 发布资产与收据、技能、维护文档和 qemu-accel 补丁。237 原路径中的编译器警告配置文件仍供基准使用。 [保留 SHA256](../../tools/bolt/results/task245/disk-cleanup/protected-before.json)

## 清理清单

scratch-plan.json 已登记 163 项，盘点 23,480,700,928 B。 [逐项大小](../../tools/bolt/results/task245/disk-cleanup/scratch-plan.json)

## 需要 root 权限的已完成构建根

权限残留核对尚未完成。
