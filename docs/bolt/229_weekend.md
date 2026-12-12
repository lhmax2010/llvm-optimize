# 229 · Base-Dev 受控基准与 G1/G4 参数一致性

## 一、Base-Dev 基准与 Toolchain 对比

受控基准尚在等待准入或运行。

## 二、G1/G4 参数一致性

历史 G1 的插桩命令含 -m64、-O3 和 -flto=thin，缺 -march=nehalem、-msse4.2 和 -mfpmath=sse。2026-10-30 Toolchain 快照和两个 G4 快照的 build.conf 都声明了三个目标参数。Tizen RPM 4.14.1 的默认 rpmrc 复现旧 G1 的目标参数，加载项目 rpmrc 后三个参数均出现。T、D 的 spec 展开证实配方从进入 %build 的 flags 继承目标参数。历史 G1 的 worker rpmrc 和启动环境未保留，无法区分当时漏加载项目配置还是环境覆盖了 flags。 [RPM 求值和 spec 展开](../../tools/bolt/results/task229/rpm-flag-attribution.json)

两个本地阶段都从同一 GBS 项目的 RPM 优化参数初始化 CFLAGS/CXXFLAGS。G1 用实际 RPM 环境和 G4 原始 spec 生成仅配置的 Ninja 预览图。G1 完成后按输出逐项对照主 C/C++ 编译的目标、ISA、优化、代码生成、宏和 ThinLTO 选项。debug 差异单独记录。实质差异、缺少快照参数或预期编译边都会阻止 G2。仅配置夹具还发现未安装 bootstrap compiler-rt 会让插桩版的 CMake 特性探针误判。私有 G1 配方因此加入该依赖。本次没有重新生成 profile，C7 已登记。 [门禁](../../tools/skills/tizen-llvm-offline-profile/references/gates.md) · [C7](224_commitments_plan.md)

技能测试通过。Ran 144 tests in 3.219s，较任务 225 新增 8 项。 [测试原文](../../tools/bolt/results/task229/skill-tests.txt)

PS2 原始源码的 configure-only 夹具比较了 5,357 个 G1 和 5,357 个 G4 编译边，结论为 PASS。 [夹具](../../tools/bolt/results/task229/configure-fixture.json)

## 三、其余六个工程的首轮正式构建

查询时间为 2026-12-12T06:53:07-08:00，以合入时间和公开 LLVM manifest 提交确认首轮。

| 工程 | RBS 最新 | snapshots 最新 | 核对结果 |
|---|---|---|---|
| Tizen-Base | [tizen-base_20261209.074413](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base/) | [tizen-base_20261209.074413](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base/) | 待构建 |
| Tizen-Base-X | [tizen-base-x_20261210.021107](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-X/) | [tizen-base-x_20261210.021107](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-X/) | 待构建 |
| Tizen-Base-SC | [tizen-base-sc_20261007.051001](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-SC/) | [tizen-base-sc_20261007.051001](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-SC/) | 待构建 |
| Tizen-Base-ASAN | [tizen-base-asan_20241028.001948](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-ASAN/) | [tizen-base-asan_20241028.001948](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-ASAN/) | 待构建 |
| Tizen-Base-X-ASAN | [tizen-base-x-asan_20250924.111414](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-X-ASAN/) | [tizen-base-x-asan_20250924.111414](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-X-ASAN/) | 待构建 |
| Tizen-Base-Test | [索引无版本目录](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Test/) | [tizen-base-test_20230914.120613](https://download.tizen.org/snapshots/TIZEN/Tizen/Tizen-Base-Test/) | 待构建 |

[manifest 与构建日志核对](../../tools/bolt/results/task229/official-builds.json)
