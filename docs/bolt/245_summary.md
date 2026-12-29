# 245 Chromium Clang 对标收尾

当前阶段为diag-ablation-chromium、queue。L3b 已有 Chromium 单核对 G 1.0252、Tizen 177 对 L0 0.9756、Clang 129,980,760 B 的数据。 B/E 达到 1% 条件，建议上线候选 E。 当前顺序为 E 门禁与基准、D、B/L3b 诊断、E6、Chromium 完整编译。A、C、D 的门禁失败作为诊断记录。 重启后 CPU 1–7 均为 performance，Linger=yes，启动前可用磁盘为 278,431,621,120 B。源码和运行日志确认 `hfsort+` 在当前版本映射到 `cdsort`。 Chromium 主目标结果待测。


| 阶段 | 状态 | 原因 |
| --- | --- | --- |
| bolt-C | EXPECTED_FAIL | C PT_GNU_STACK gate requires one non-executable RW stack: clang |
| chromium-p01j6-01-G | INVALID | Old main-target run compiled four objects and omitted libchromium-impl.so |
| chromium-p01j6-02-B | INVALID | Old main-target run compiled four objects and omitted libchromium-impl.so |
| object-C | BLOCKED | bolt-C failed |

| 变体 | Chromium 对 G | Tizen 177 对 L0 | Tizen 30 对 L0 | Clang B |
| --- | --- | --- | --- | --- |
| L0 | 1.0841 | 1.0000 | 1.0000 | 221382048 |
| L3 | 1.0423 | 1.0143 | 1.0018 | 223987376 |
| L3b | 1.0252 | 0.9756 | 0.9926 | 129980760 |
| L6 | 待实测 | 待实测 | 待实测 | 待实测 |
| B | 1.0351 | 1.0077 | 待实测 | 129981656 |
| E | 1.0368 | 1.0007 | 待实测 | 129981688 |

[BOLT 消融](243_bolt_ablation.md) · [E6 实验](244_e6_workload.md) · [Chromium 主目标结果](241_parity2.md)

上线时先根据实测确认训练集和 BOLT 参数，再在 Native Server 用完整产品流程分别刷新 T、D 成对 profile。核对两个 Base 工程、下游 Unified 和 ARM 加速包，完成整包构建对比，再准备新的 llvm Gerrit 变更。

全部实验结束后，请把 CPU governor 恢复为 `powersave`。
