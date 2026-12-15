# chromium-efl 构建计时对照候选

已在 `platform/framework/web/chromium-efl` 新建并核对 `sandbox/lhmax2025/chromium-timing-20261215`。提交 1 `1724232c54a704e69fbc7e321d81f5cd5deaac23` 记录主 Ninja 的编译、归档与链接；提交 2 `d51652eb47a2e10766135ae5bc6e4e3df2304a34` 在同一源码和计时逻辑上改用 Chromium 自带的 Clang/lld，也是分支头。三架构的 27 次 spec 展开与计时夹具均通过。本地验证只运行了 spec 展开和小型夹具，六组 QB 尚待运行。 [上一轮核查](234_chromium.md) · [分支核对](../../tools/bolt/results/task235/remote-verification.txt)

## 候选与验证

| 用途 | 完整提交 ID | 父提交 |
| --- | --- | --- |
| 基线 | `93b0402cf7960845e1696727c4f23e8eee712a6f` | — |
| A0 / A1，计时并使用 Tizen LLVM | `1724232c54a704e69fbc7e321d81f5cd5deaac23` | `93b0402cf7960845e1696727c4f23e8eee712a6f` |
| B，计时并使用 Chromium 自带 LLVM | `d51652eb47a2e10766135ae5bc6e4e3df2304a34` | `1724232c54a704e69fbc7e321d81f5cd5deaac23` |

两个提交的英文说明均注明仅用于构建计时，均走同一个 sandbox 引用。提交 1 在 spec 里注册 `EXIT` 处理，主 Ninja 前记下日志边界，`%build` 退出时以已有的 `python3` 读取输出目录的 `.ninja_log`。保留原 shell 退出码，GN 或 Ninja 失败时也会输出已有数据或缺失标记。启用额外的单测 Ninja 时，在单测启动前记录主日志的结束位置，避免合并不同调用的时间原点。 [提交 1 diff](../../tools/bolt/results/task235/timing.diff) · [Ninja 1.13.1 日志格式与写入行为](https://github.com/ninja-build/ninja/blob/v1.13.1/src/build_log.cc)

提交 2 只删除一行 `%define _use_gbs_clang 1`。该宏控制 GBS 的 Clang/LLVM BuildRequires、lld 存在性检查及 `use_gbs_clang=true`、`lld_path` 两个 GN 参数。启用时，x86_64 使用 `/usr/bin`，ARM 使用 `/emul/usr/bin`。删除后，GN 的默认值选择 Chromium 树内 `third_party/llvm-build/Release+Asserts` 或 `tizen_src/buildtools/llvm-22`，由对应的 Clang 驱动使用树内 lld。三架构保留同一 Rust 配置、WebView、`use_lld`、ThinLTO 和 Ninja 目标。 [提交 2 diff](../../tools/bolt/results/task235/bundled-only.diff) · [工具链选择的 GN 源码](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/plain/tizen_src/build/config/tizen_features.gni?id=93b0402cf7960845e1696727c4f23e8eee712a6f) · [lld 选项的 GN 源码](https://git.tizen.org/cgit/platform/framework/web/chromium-efl/plain/build/config/compiler/BUILD.gn?id=93b0402cf7960845e1696727c4f23e8eee712a6f)

- 用宿主 `rpmspec 4.18.2 -P` 和从基线取得的配方 include，覆盖 x86_64、aarch64、armv7l，各测默认、显式开启 Rust、开启单测三种组合。移除计时段后提交 1 与基线展开逐字节一致。去掉开关控制的 BuildRequires、lld 检查及两个 GN 参数后，提交 2 与提交 1 只差空行。Rust 在对应组合两边同为 false、true、false。 [展开核对与警告](../../tools/bolt/results/task235/spec-expansion.json) · [默认开关的展开 diff](../../tools/bolt/results/task235/spec-expansion.diff)
- 234 留存的是 worker 文本日志，本次使用构造的 `.ninja_log`。覆盖 v5/v6/v7（1258160 安装 Ninja 1.13.1，日志为 v7）、同一边的多产物、PIE、缺日志、已有历史、多次 Ninja 调用、日志被替换、坏行和失败路径。Bash 与 `/bin/sh -e` 的退出码均保持原值。大夹具输出 192 行，包含真正最慢的 30 个链接，以及落在前 30 之外的两个必列产物。 [夹具原文](../../tools/bolt/results/task235/sample.ninja_log) · [输出示例](../../tools/bolt/results/task235/sample-output.txt) · [测试结果](../../tools/bolt/results/task235/fixture-results.txt)

## 六组 QB 参数

所有提交都使用项目 `Tizen-Unified-Dev`、构建类型 `Full`。Profile URL 填下列地址，每行按顺序用单独的 `package@commit` 和 Base URL 提交。两个 Base 与该 Unified Profile 的 manifest、repodata 已在 234 核实可访问。 [快照可用性](../../tools/bolt/results/task234/qb-snapshot-availability.json)

```text
Project: Tizen-Unified-Dev
Build Type: Full
Profile URL: http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Unified-Dev/tizen-unified-dev_20261127.020800
```

| 顺序 | 组别 | package@commit | Base URL |
| ---: | --- | --- | --- |
| 1 | A0 | `platform/framework/web/chromium-efl@1724232c54a704e69fbc7e321d81f5cd5deaac23` | `http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261210.081126` |
| 2 | A1 | `platform/framework/web/chromium-efl@1724232c54a704e69fbc7e321d81f5cd5deaac23` | `http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261214.053025` |
| 3 | B | `platform/framework/web/chromium-efl@d51652eb47a2e10766135ae5bc6e4e3df2304a34` | `http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261214.053025` |
| 4 | B | `platform/framework/web/chromium-efl@d51652eb47a2e10766135ae5bc6e4e3df2304a34` | `http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261214.053025` |
| 5 | A1 | `platform/framework/web/chromium-efl@1724232c54a704e69fbc7e321d81f5cd5deaac23` | `http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261214.053025` |
| 6 | A0 | `platform/framework/web/chromium-efl@1724232c54a704e69fbc7e321d81f5cd5deaac23` | `http://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261210.081126` |

## 结果判读

1. 每个架构先核对六份日志的提交、工具链路径、worker、主 Ninja `-j20`、目标和步数。使用成功构建里 `CHROMIUM_NINJA_TIMING_BEGIN v1` 与 `CHROMIUM_NINJA_TIMING_END` 之间的完整数据。出现 `LOG missing`、`LOG unavailable` 或必列链接缺失时，该份日志的对应指标不可用于比较。
2. **先比 A1 / B。** 编译用 `TYPE COMPILE_O` 的 `steps`、`total_ms` 与首开始到末结束的 `coverage_ms`。`total_ms` 是并行边的累计经过时间，报告时保留两项编译指标。链接按输出路径配对 `libchromium-impl.so`、`chrome_tizen`、`libchromium-ewk.so` 等，比较每个产物的 `duration_ms`，同时保留 `LINK_SO`、`LINK_EXE` 的覆盖范围。用 `LAST_OBJECT` 和 `TAIL_LINK` 区分最后一个对象完成前已启动的链接、之后才启动的链接，以及整个 Ninja 的尾部。此对照衡量从 Chromium 自带工具链切换到 Tizen 工具链的影响，包含驱动、资源头和 lld。
3. **再比 A1 / A0。** 先按相同输出路径比较链接时长，再看编译区间是否改动链接的起始时间。A0/A1 的 ARM lld RPM 文件摘要分别为 `f8008fb7…`、`eb06acc4…`，对应 84,409,560 与 78,763,480 字节，x86_64 的 `/usr/bin/ld.lld` 指向的 `lld` 文件摘要分别为 `d05bffa1…`、`2508a1f7…`，对应 83,540,808 与 77,891,240 字节。以上为 RPM 头登记的文件摘要。此对照能判断 PGO+BOLT 发布组合的实际链接阶段快慢。若要把时差归因到 PGO 本身，需要固定同一 Base、同一 lld，再对照仅 BOLT 与 PGO+BOLT 的 Clang 所生成的对象，才能区分 lld 二进制变化和 ThinLTO 输入变化。 [三架构 lld 的 RPM 头记录](../../tools/bolt/results/task235/lld-rpm-headers.tsv) · [lld RPM 归属](../../tools/bolt/results/task234/llvm-tool-rpm-owners.json)
4. 对每项逐架构保留两次原值和同组极差，用两次的中点计算比例（A1/B、A1/A0）和绝对时差。组间差需明显大于两个同组极差且两个范围不重叠，才判断方向。两次重复只提供机器波动的粗略估计。日志按产物分类，相邻同一时间和命令哈希的多产物记录合并为一条边，且只记录已完成的命令。出现被截断的尾部清单时以 `LINK_TAIL steps` 为总数，最慢 30 条和两个必列产物仍各有记录。
