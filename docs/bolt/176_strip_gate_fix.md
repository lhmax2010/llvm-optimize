# 176 · BOLT strip 加载布局门禁

**PASS**。修正门禁，V3 和 V1 的复演及推送前静态检查全部通过。
验证分支 `sandbox/lhmax2025/llvm-pgo-bolt-20261127-2` 的新头已由 ls-remote 核对为 `f048dbf831b3ccb3b46ca3bd57c43d517aa7137b`。
QB 只使用 Tizen-Base-Toolchain。本次使用保留产物复演。

- R 从 `8a927a7a6d6f938bf0bcedd7c3631a4ffc4f1664` 更新为 `a0e679a31bb39bd7fd7e4f9c4521129a7f18b6b6`。
- 变基后集成提交为 `ee57d952ebe9e85ec2672dd923765f23415e4871`，QB 测试树为 `43406e22919c79c78aaa4f45e1d3ca243f73da40`。
- [门禁 diff](../../tools/bolt/results/task176/strip-gate.diff) · [静态核对](../../tools/bolt/results/task176/candidate.json) · [推送输出](../../tools/bolt/results/task176/lease-push.stdout.txt) · [远端核对](../../tools/bolt/results/task176/remote-after.stdout.txt)

## 加载等价

逐个核对程序头的非偏移字段和 PT_LOAD 的加载内容。检查文件范围互不相交、范围在文件内、LOAD 偏移与虚拟地址同余、PT_PHDR 对应 e_phoff 且映射到同一虚拟地址。保留入口和可分配节的地址、大小、内容。
V3 的 ELF 头及程序头表本身位于 LOAD。内容摘要只归一化已单独验证的 ELF 文件定位字段和程序头 p_offset 槽位。其余加载字节严格一致。两种 BOLT 模式共用一个门禁。

| V3 段号与类型 | strip 前偏移 | strip 后偏移 |
| --- | --- | --- |
| 0 PHDR | `0x7a00000` | `0x7800000` |
| 7 LOAD（R E） | `0x7a00000` | `0x7800000` |
| 10 GNU_EH_FRAME | `0xd3cb3a0` | `0xd1cb3a0` |

V3 其余 10 个段头偏移不变，36 个可分配节一致。V1 的 13 个段头偏移及 36 个可分配节一致。

## 正反例与打包前复演

| 核对 | V3（PGO+BOLT） | V1（仅 BOLT） |
| --- | --- | --- |
| `llvm-strip --strip-all` 与布局门禁 | PASS | PASS，旧门禁也通过，整文件字节一致 |
| 分离调试符号及 debuglink | 313,216 个符号，24 个查址，CRC32 `4dde0073` | 使用 QB 实际 debuginfo，CRC32 `e7ee6328`；在副本重加链接后通过布局与 CRC 校验 |
| RPATH 和 ELF 安全属性 | CMake RPATH_CHANGE 恢复 G4 已安装 RUNPATH，安全属性通过 | 已安装 RUNPATH 与安全属性一致 |
| 打包前编译和安装根核对 | 3 个 tiny、8 个实际输入对象逐字节一致；本地安装根未变 | 3 个 tiny、8 个实际输入对象逐字节一致 |

V1 输入是 QB 1232863 已打包的 clang，调试符号使用配套 RPM。V3 使用 G7 资格化输出、G5 重链得到的重写输入和 G4 安装后 RUNPATH；安装根核对以从 G4 保留的普通 clang 与别名组成的本地夹具执行。Tizen 工具用匹配加载器，编译器在只读挂载的 Tizen 树中执行，产品 argv 原样记录。未启动 LLVM 构建。

[产品命令原文](../../tools/bolt/results/task176/replay/product-commands.txt) · [执行 argv](../../tools/bolt/results/task176/replay/commands.jsonl) · [V3 完整结果](../../tools/bolt/results/task176/replay/V3/packaging-replay.json) · [V1 完整结果](../../tools/bolt/results/task176/replay/V1/packaging-replay.json) · [本地产物清单](../../tools/bolt/results/task176/local-artifacts.json)

以下是六个反例的拒绝原文。

```text
REJECTED: strip-all changed LOAD 2 content
REJECTED: strip-all changed program header 2 attributes
REJECTED: strip-all changed program header 3 attributes
REJECTED: LOAD segment 2 violates offset/address alignment
REJECTED: LOAD file ranges overlap
REJECTED: strip-all changed the ELF entry address
```

[门禁夹具 9/9](../../tools/bolt/results/task176/test-strip-layout.txt) · [技能单测 71/71](../../tools/bolt/results/task176/skill-tests.txt)。技能增加了 QB 提交前必做的 post-rewrite replay，直接执行候选助手。

## 候选门禁与租约

- RPM 4.14.1 三架构和 T/D 八组合参数分词通过。x86_64 实际绑定成对 profile，BOLT stale 阈值为 5；两个 ARM 展开与默认集成逐字节一致。
- 集成保持 PGO 默认关闭并拒绝 UNQUALIFIED；测试提交启用 PGO，只放宽 manifest 状态检查。T 的压缩及解压身份通过核对。D 的参数分词通过，选择 profile 时按预期报告缺少 D 映射。
- STATUS 文本门禁覆盖修正及测试代码、相对已发布头的新增行及新提交说明，零命中。两个 Source 和 manifest 的 Git blob 与远端原候选相同。
- 首次扫描把重放的既有 manifest 全文当成新内容，命中了旧路径；改按原远端至新候选的新增行核查，保留初次原文。初次本机工具探针超时。首次隔离执行的只读根无法创建挂载目标，改用命名空间内的临时 /home 后复演通过。

远端租约期望值 `a752ddf8e826ab70bffe2354619a7f9977513764`，推送前后均用 ls-remote 核对。
Gerrit 接受更新并报告部分提交说明超长的非阻断提示。推送与提示原文均保留。
