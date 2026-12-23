# 244 以 Tizen 编译负载配比训练集

Chromium 等待时可先准备 E6。E6 使用原 23 个 Tizen 输入、原 15 个 Chromium 输入和按负载选出的非 Chromium 输入。

准备阶段上限 60 GB 和六小时。逐包锁定构建源码与预处理参数，保留 generated-header 来源，只运行必需的生成步骤。相对 L3b 超过 0.5% 的回退进入逐 TU 归因。


[负载、语料、门禁及性能数据](../../tools/bolt/results/task244/)
