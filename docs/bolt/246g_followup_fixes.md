# 246g 后续修复与验收

## A 复现

使用 R 的 x86_64 Tizen GCC 14.2、运行库和独立命名空间。S0F、S1F 为 246e 已导出补丁对应的 SYNTHETIC 头文件。独立最小用例见 g-cases，G7、G12 直接编译和运行被审查的测试。统一加 ASan、UBSan 和 -no-pie。g-before.tsv 记录语言模式及结果，olda、oldb 分别为原序列的 1a0d7778803 和 7c231e4c19b。表中 a 表示上游已有修复，b 表示所查上游仍存在，c 表示回移引入，d 表示 R 已有，e 表示测试或说明。

|项|结论|来源|范围及现象|
|---|---|---|---|
|G1|CONFIRMED|a/c|新 C++23 vector，抛出后重复释放。此树先置 finish，未复现销毁未构造对象，实际重复所有者为分配守卫和基类。|
|G2|CONFIRMED|a/d|新 C++23 位向量长度越界，旧计数构造在 R 的 98、23 同样失败。|
|G3|CONFIRMED|a|新 C++23 空插入清空内层向量。|
|G4|CONFIRMED|a|新 C++23 自引用 span 扩容后读取失效。|
|G5|CONFIRMED|a|新 C++23 join 常量求值、无序多键插入宽差值均拒编。|
|G6|CONFIRMED|a|S0F 新 C++23 位向量返回位置错误，已有 C++11 起 emplace 系列右值拒编，S1F 已通过。|
|G7|CONFIRMED|e|C++23 两个自带测试拒编。|
|G8|CONFIRMED|b|已有 C++11 起唯一键赋值扩桶失败后节点未回收，R 通过。|
|G9|CONFIRMED|c|已有 C++11 起诊断栈被弹出，C++17 警告升级为错误，R 通过。|
|G10|CONFIRMED|c/d|C++20、23、26，S0 抑制调用方零长度数组警告，S0F 恢复警告并暴露与 R 同样的五处扩展警告。|
|G11|CONFIRMED|c|已有容器头从 C++11 起泄漏特性宏及内部请求宏。|
|G12|CONFIRMED|e|C++23 强制执行两个测试均失败。旧补丁固定标准且常量求值漏调。|
|G13|CONFIRMED|e|静态核对原提交说明，缺少兼容性说明及准确出处。|
|H1|CONFIRMED|a|已有 C++20、23 无缓冲区递归溢栈，R 通过。g-mixed-S1F.tsv 中两个 TU 均能链接，-O0 新对象在前时无缓冲区执行失败，旧对象在前通过。|
|H2|CONFIRMED|a|已有 C++20、23 非 sized 哨兵拒编，R 通过。|
|H3|CONFIRMED|a|新 C++23 mdspan 右值转换拒编。|
|H4|CONFIRMED|a|已有 ranges 移动算法及新 C++23 flat_map，对 zip 代理及只移动值拒编。|
|H5|CONFIRMED|a/d|已有无序容器迭代器加分配器构造在 R、S0F、S1F 的 17、20 均拒编。|
|H6|CONFIRMED|c|新 C++23 unsigned char 索引搭配字符步长拒编。|
|H7|CONFIRMED|c|中间版本 C++23 mdspan、已有 C++17 stable_partition 拒编，末端通过。|
|H8|CONFIRMED|c|已有扩展 requested_size 在 S1F C++17 拒编。|
|H9|CONFIRMED|a|新 C++23 flat 容器特性宏没有达到 P3567R2 的 202511。|
|H10|CONFIRMED|e|C++23 宏未启用，死分支及说明问题，无运行影响。|

上游 15、16、master 的头文件在 R 配置下使用空的新版属性兼容宏，两个无序容器测试都编译成功并在执行时失败，见 g-upstream.tsv。R7 属 d，保留原状。最终补丁及验收尚为 UNVERIFIED。
