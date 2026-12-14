# 232 · ARM 加速包门禁、发布流程和 BOLT 体积核对

## 一、qemu-accel 本地候选

**已生成本地补丁，旧加速包的四份坏样本全部拒绝，两份修复样本全部通过。** 基线是只读确认的 `platform/upstream/qemu-accel/tizen_base` `a4cfdb4d38138afd40411db244027f772347c5c9`，候选为 `fa782c79ec975751237dad64b9b52062f2a0939c`。本地 GBS 的 aarch64 baselibs 构建通过，共 293 次 PHDR 检查通过、0 次拒绝。。候选留在本地供评审，未上传或新建远端分支。[补丁](../../tools/bolt/results/task232/qemu-accel-phdr.patch) · [英文提交说明](../../tools/bolt/results/task232/qemu-commit-message.txt)

spec 在 `patchelf --set-interpreter` 后调用已有 BuildRequires 中的 Python 3，验证程序头表完整地落在可加载段内，并核对 `PT_PHDR.p_vaddr = PT_LOAD.p_vaddr + e_phoff − PT_LOAD.p_offset`。若后续重写 RUNPATH，对此前改过解释器的文件再检查一次。打包循环先对输入路径去重，再逐个等待后台子进程，记录失败路径和退出码。真实 spec 循环的夹具用两份实测 ELF 的头布局验证，重复输入只校验一次，正确文件到达下一步，错误文件返回 1。模板和三个目标 spec 均更新，BuildRequires 保持原样。[失败传播夹具](../../tools/bolt/results/task232/qemu-worker-propagation.txt)

| 产物 | aarch64 | armv7l | 地址诊断 |
| --- | --- | --- | --- |
| 1256651，旧 patchelf | 拒绝 | 拒绝 | 实际 `0x200040`，应为 `0x40` |
| 1256650，旧 patchelf | 拒绝 | 拒绝 | 实际 `0x200040`，应为 `0x40` |
| 1255391，已修复 patchelf | 通过 | 未取样 | 实际及预期均为 `0x7a00000` |
| 1256259，已修复 patchelf | 通过 | 未取样 | 实际及预期均为 `0x7a00000` |

实测输出和对照文件在 231 已核对的 ELF SHA256 随收据保存。[六份实测原文](../../tools/bolt/results/task232/published-phdr-controls.json)

使用 Tizen-Base `20261211.090641` 的公开成果库和经过摘要核对的 build.conf。目标 spec 是 `qemu-accel-aarch64.spec`，执行架构为 x86_64，这是将本机 x86_64 编译器封入 ARM 加速包的构建方式。仓库的 patchelf `0.16.1-3.6` VCS 为修复提交 `3839c407`。系统服务限内存 6 GiB、禁 swap、CPUQuota 400%、Nice 10、idle I/O。[GBS 输入](../../tools/bolt/results/task232/qemu-gbs-input.json) · [patchelf RPM VCS](../../tools/bolt/results/task231/patchelf-rpm-identities.json) · [实际命令](../../tools/bolt/results/task232/qemu-gbs-launch.txt) · [最终 GBS 日志](../../tools/bolt/results/task232/qemu-gbs-baselibs.log)

重用构建根的早期尝试在 `%install` 返回 1，未记录 PHDR 拒绝。最终候选对同一路径去重并加子进程诊断，以干净根和 `--baselibs` 完成构建。最终 worker 用时 655 秒，内存峰值 5,758,726,144 B。生成的 `qemu-accel-x86_64-aarch64` 和 `clang-accel-x86_64-aarch64` 均为 `0.4-0.aarch64`。从最终 clang-accel RPM 提取的 clang 再次通过 PHDR 检查（`0x7a00000`），ELF SHA256 与 1256259 的已修复样本一致。[早期失败片段](../../tools/bolt/results/task232/qemu-gbs-noinit-first-error.txt) · [GBS 核对统计](../../tools/bolt/results/task232/qemu-gbs-results.json) · [成品 RPM 和 ELF 摘要](../../tools/bolt/results/task232/qemu-aarch64-rpms.json)

## 二、维护流程补漏

**发布流程已加入外部依赖声明，主机验证新增两架构 PHDR 审计。** 提交说明和发布记录须说明其他包的必要修复，合入前核对两个 Base 的快照及 Unified 消费者实际使用的 Base URL。打包时的 patchelf 版本从 worker 安装记录查证。合入后对 aarch64 和 armv7l 加速 RPM 各验证 PHDR，再进实际 ARM 构建根运行 `clang --version` 和最小 C 编译，并检查目标文件的 ELF machine。本次执行了 PHDR 检查，真实 ARM 构建根冒烟作为发布后步骤保留。[维护工作流](../workflow/llvm-pgo-bolt-refresh.md#declare-external-fixes-before-release) · [C8](224_commitments_plan.md#承诺清单)

`host_verify.py audit-accel` 分别检查 workspace 内的两份 ELF，遇到一份失败仍记录另一份，最终以非零返回。结果写入主机验证报告。五个新增单测覆盖正确和错误布局、截断、ELF32 大端及 CLI 的双架构通过和失败。全部技能测试 150/150 通过（含新增 5 项）。。[技能测试](../../tools/bolt/results/task232/skill-tests.log)

## 三、BOLT `-use-old-text` 体积实验

**现行 T-B3 已经使用 `-use-old-text`；再次添加同一开关不会形成新的优化方案。不建议在下次刷新把它当作新增减积措施。** 本次未找到可复演的 T pre-BOLT 重链件，没有执行备用选项，也没有新的体积、速度或 .o 一致性数据。现行 B3 的旧、新 patchelf 对照仍可用发布二进制完成。[实际发布 BOLT argv 和输入 SHA256](../../tools/bolt/results/task232/bolt-published-receipt.json) · [178 原布局复演](178_accel_compat.md)

发布日志保留 `reference-relocs-clang-22` 的 SHA256 `cd80509d31f093b1dc799b8531dc74d56f57db6eb1be3bd171ddb9013e0e9b57`。178 用过的较早本地重链件原在 `archive/task160/run/G-profiles/clang-with-relocs`，其目录和工具目录均列在 206 的已删除清单。保留的 T fdata 为 190,924,537 B，SHA256 `ca204830fa20c451ea9ebec6f50eb31c40f0be1b13445e9be6f90ab253b5f99a`，与发布日志一致。仅 PGO 成品 RPM 或已经 BOLT 重写的 B3 都不能验证原始重链布局。完整构建恢复精确输入需按 336,578,967,135 B 准入，本次工作区可用约 146 GB。[删除收据](../../tools/bolt/results/task206/deleted.tsv) · [发布输入和门禁](../../tools/bolt/results/task232/bolt-published-receipt.json)

178 在相同产品选项的早期 T 本地重链件上已测得，BOLT 新代码占 81,490,190 B，旧 `.text` 只有 80,773,998 B，差 716,192 B。LLVM 22.1.8 源码在空间不足时关闭对旧 `.text` 的复用并改为在新位置分配。现行 T-B3 的新增 R E LOAD 和仍存在的 `.bolt.org.text` 与该回退一致，716,192 B 是历史本地测值。当前发布 B3 大小为 221,381,024 B，`.bolt.org.text` 为 80,727,182 B、`.text` 为 20,025,233 B、`.text.cold` 为 61,145,550 B。发布日志的 BOLT stale 为 R 0.010176%、S/N 0.005088%，strip 加载等价通过。[历史字节差](178_accel_compat.md#bolt-单参数试验) · [当前 B3 节表](../../tools/bolt/results/task232/published-T-B3.sections.txt) · [发布 strip 门禁](../../tools/bolt/results/task231/base-build-log-evidence.json)

对现行 T-B3 的两个副本运行产品的 `patchelf --set-interpreter /emul/usr/lib64/ld-linux-x86-64.so.2`。旧版 0.16.1-1.13 把 `e_phoff` 从 `0x7800000` 移到 `0x40`，`PT_PHDR.p_vaddr` 错写为 `0x200040`。含 364303 的 0.16.1-2.2 保留 `e_phoff=0x7800000`，`PT_PHDR=0x7a00000` 与 LOAD 映射一致。现行布局仍需要修复版工具。[命令与原文](../../tools/bolt/results/task232/b3-patchelf-replay.json) · [旧版 readelf](../../tools/bolt/results/task232/T-after-replayed-B3.readelf.txt) · [修复版 readelf](../../tools/bolt/results/task232/D-fixed-QB-replayed-B3.readelf.txt)

若恢复精确的 T G5 产物，先核对其摘要并以原 `-use-old-text` argv 重放，确认基线。只试一个相关选项，记录 stale、strip、旧与修复 patchelf 的 PHDR 结果和体积，再跑 168 的固定性能核、30 TU、预热一轮和正式五轮，要求原始对象逐字节一致。若恢复时 governor 为 powersave，应将速度数据标为非受控。当前体积和速度均无新收益证据；ARM 加速发布继续依赖修复版 patchelf。[168 单线程规程](168_benchmark_controlled.md)
