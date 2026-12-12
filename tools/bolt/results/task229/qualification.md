# LLVM PGO and BOLT profile qualification

LLVM 22.1.8. Manifest SHA256 `840c15e927efd3bd89a4ddb562e1496ab7ff82e2370302a33096559fd2b6a129`.

## Released assets

| Pair | Compressed file | Raw bytes | Raw SHA256 | XZ bytes | XZ SHA256 |
| --- | --- | ---: | --- | ---: | --- |
| T | `T-clang.profdata.xz` | 52,530,416 | `39171c4a5fcb6166ac86d6d47ad16c7890527a73e66c26f035fb910288f496aa` | 6,344,928 | `e5a76509871f9f97bfd3f58e23f7d542e4d221dde72b97d164e4699614c03673` |
| T | `T-clang.fdata.xz` | 190,924,537 | `ca204830fa20c451ea9ebec6f50eb31c40f0be1b13445e9be6f90ab253b5f99a` | 12,062,836 | `25ef3f1cfd9f42ce3e7643643591e0e48c1f0a7d514db745dabd3a10cf49fe0f` |
| D | `D-clang.profdata.xz` | 52,530,384 | `0c44aff4a54b07716e1946da621c8ccb635b28f4c21cc4e88c86648bbe5fe32b` | 6,344,988 | `c951112884461ed7bc5b7333e61fb9fd2e75a94d8e5498ef5f841be98e54c8bd` |
| D | `D-clang.fdata.xz` | 190,871,634 | `30a056428480779fe05212b0a63cdc5ad1481ca876692eaa5cda90a71e6e34a0` | 12,057,912 | `ac90b294ba517a166f29891d535e6c4307dcbd0523246faa3cdef2ed0ec7bdf7` |

## Ordered training inputs

Each project has 23 single-file compiles for IR training and the same ordered inputs for BOLT.
The workload uses ten preprocessed LLVM sources for each of ARMv7 and AArch64, plus three synthetic sources.

| # | Target | Input | Bytes | SHA256 |
| ---: | --- | --- | ---: | --- |
| 1 | armv7l | `A.cpp` | 17,608 | `6d4da4ce707bf9973e87c3f3810aefbfc1948572675e603bbae9483c628ce46a` |
| 2 | armv7l | `B.cpp` | 460,740 | `7629320d6eb4a64e72d79ce0e62a187fdff200c1ff6e9b090127e75778618fb8` |
| 3 | armv7l | `C.cpp` | 425,604 | `914929eb11a5012046d6fc3464c056f1af2f7c0bcbd5afae7c44e9e891dbd0f4` |
| 4 | armv7l | `llvm_arm_ARMISelLowering.ii` | 8,219,975 | `7925eea21ef52b6119e288fe3ac18d28ee7396af131fd2c7da636d163c6e5d79` |
| 5 | armv7l | `llvm_arm_ARMTargetTransformInfo.ii` | 7,607,820 | `543e13c33c84558f583eeffefc1d4d519eb57bf114556733b50a322bbd6f7843` |
| 6 | armv7l | `llvm_codegen_MachinePipeliner.ii` | 6,557,196 | `ca4fc38ed546c6f80063bf6fae3d5b77f53c475f2df4c1feb696e0b2a18133ac` |
| 7 | armv7l | `llvm_codegen_SelectionDAG.ii` | 6,641,252 | `68a05c0780780c3cb31298f0b39a78adc2eb6bd7e5c8d9c9d0e28a2569eac027` |
| 8 | armv7l | `llvm_mc_AsmParser.ii` | 4,012,457 | `8738c245d51bfc7e94c0de216d027b2d0d8ddbd77f0147bf76ac52665d0f9b55` |
| 9 | armv7l | `llvm_mc_MasmParser.ii` | 3,888,311 | `3951585891114c25ba4fb08e17d2cc203c00ffb65c85465ec268d32d438cc95b` |
| 10 | armv7l | `llvm_sema_SemaExprCXX.ii` | 10,179,680 | `c98e3891fdcc47e18244501de4bddea44c1ac73e9c923b764cd53251ce34209d` |
| 11 | armv7l | `llvm_sema_SemaStmt.ii` | 9,090,106 | `6fb42a463b9cec5337665f495094cf29da94bad5fe63d966c165de62be393341` |
| 12 | armv7l | `llvm_transforms_Attributor.ii` | 5,485,078 | `cd127657e329281f609418f13a2803f68f0b1b9bccb6dfca65476b6c18662684` |
| 13 | armv7l | `llvm_transforms_WholeProgramDevirt.ii` | 5,658,860 | `dd90502c3fb4d6600efba059b36c4c3d1ec0723204e668667ecfa3f19af4db3a` |
| 14 | aarch64 | `llvm_arm_ARMISelLowering.ii` | 8,218,513 | `607cdc02caa0d60e609ef484009eec36934f8571e1bd3f716b65a7cf54d0d880` |
| 15 | aarch64 | `llvm_arm_ARMTargetTransformInfo.ii` | 7,606,360 | `6e24b90e3d215d66afe40777370412789f2c510860cb89cf9fae140aceda9414` |
| 16 | aarch64 | `llvm_codegen_MachinePipeliner.ii` | 6,554,330 | `c527c1fdba6d5fbda4c9d5f05977eeab72f57f08ecbf0dc03a88dc5283bac97e` |
| 17 | aarch64 | `llvm_codegen_SelectionDAG.ii` | 6,639,918 | `9a6284c2a607318eb15d5f6eac2045dea17ee8a0337af3afc8a6ddeb2d8e8ef9` |
| 18 | aarch64 | `llvm_mc_AsmParser.ii` | 4,011,311 | `065b0315c147b477df749c30774a2c56db37aeba4a61450e0c51e0205ccf4cd4` |
| 19 | aarch64 | `llvm_mc_MasmParser.ii` | 3,887,337 | `8fecbaf28238e7f1fc994c4b15f1963ee856b83362ad6bd5172fc1df082f50ac` |
| 20 | aarch64 | `llvm_sema_SemaExprCXX.ii` | 10,178,219 | `b0e3072b0ba360c94c13fc444aedfa34b42a09f8906e243c74483ac1387b7eac` |
| 21 | aarch64 | `llvm_sema_SemaStmt.ii` | 9,088,683 | `b6573be55442a2e3cb6d164a8a3c429eb31ad5c2f26fb22032747567c05f62e6` |
| 22 | aarch64 | `llvm_transforms_Attributor.ii` | 5,483,967 | `5d8197c27f485685feb34e725618d6ac8fba2ba96905f425be84dabdef2f4e85` |
| 23 | aarch64 | `llvm_transforms_WholeProgramDevirt.ii` | 5,700,401 | `c683df3c5dc31263fafc6a6bdd8605e476d01ea8c79948e013417e5015218ee5` |

## Generation receipts

G1 builds the instrumented compiler. G2 trains it and G3 merges the raw profiles. G4 builds the PGO compiler. G5 relinks it for BOLT and G6 instruments and trains it. G7 checks BOLT matching and G8 compresses the assets and writes the manifest.

| Pair | Stage | Receipt status | Seconds | Receipt SHA256 |
| --- | --- | --- | ---: | --- |
| T | G1 | stopped at initial handoff, retained compiler recorded | pending | `8e688a8a50875eaad9547a1f16c9733b78572805bafb66f59a2249122e049019` |
| T | G2 | pass | 239.723 | `aaeccb0f9975adb81a514b72e977178fc25d959547e3e35cc1c9fc62cbab791f` |
| T | G3 | pass | 13.129 | `b9d26a502432579e798d13ce78b202f95cf16b91e2665df3673e2347b4560937` |
| T | G4 | recorded | pending | `f42f6e8ae5b7fc3ab39092e514c35a836ea26cdaecad4ffd3d9ea24baf43c084` |
| T | G5 | recorded | pending | `89f24c40651a38ba598bbcf722dba3b5972714d18ab83774e9e87de5c1ac41e9` |
| T | G6 | pass | 370.086 | `c543a8027673e20eda499b0c69dd77d79dbc131677ae409e9a8c5a38f182e0e5` |
| T | G7 | recorded | pending | `fc688854d54cbf249aeb3b6b8dfa70f51471d062980c8add2381424de8b790ed` |
| T | G8 | pass | 50.021 | `3b87167b005d33b186934bd05f7d51a16aec481cd75b12985ec39008f90b8801` |
| D | G1 | verified reuse | pending | `214242789e83f7aaa651fd616d61f784034f362755fae12ee041fcfcb5173d24` |
| D | G2 | recorded | pending | `db5a447ceefe81f3e42dcb21e9f93d0cb0d97014e4a739ac490c911ed28d753f` |
| D | G3 | recorded | pending | `90c728b0a24b9f3eb360aa3ff28081357e5f60caded4e331f65941d36360d4f6` |
| D | G4 | pass | 4474.481 | `a161ef5f0a35ca26a00ae3d49161cedc12b9da9190d9a3e80b2b247f431e19f2` |
| D | G5 | recorded | pending | `79b953aace24ca53fe90070351a98402f920a8d1bf536e5cfe71fca4ee3d5480` |
| D | G6 | recorded | pending | `680c9248ad9ee5fc43acfe92d1dccbd09dc24ea483bc0368d7c637b59ff90d6d` |
| D | G7 | recorded | pending | `660f972b73b99e085675f4c769a4a10fdb8407018f19b33a88e348ab41cba71e` |
| D | G8 | pass | 106.159 | `5abf9143b59822f596ddd12245c26dad67c27b479f8e407e8764af5d851c2f1b` |

Toolchain static-counter warnings: 826 during the instrumented build and 0 during training. The merge used 23 training profiles.

## Qualification builds

- Tizen-Base-Toolchain at `67192b4ef0f409fe1853cb4f503f40ac4acebda0`: x86_64 pass, aarch64 pass, armv7l pass. Profile pair T. Version check pass. [Build results](https://quickbuild.tizen.org/build/1255392)
  - Ninja 1: 52.406 s, budget 300 s, 4 workers, 60 calls, 0 violations.
  - Ninja 2: 74.661 s, budget 300 s, 4 workers, 60 calls, 0 violations.
  - Runtime audit: 405 files (pass). Strip: pass. Archive member retries: 1.
- Tizen-Base-Dev at `67192b4ef0f409fe1853cb4f503f40ac4acebda0`: x86_64 pass, aarch64 pass, armv7l pass. Profile pair D. Version check pass. [Build results](https://quickbuild.tizen.org/build/1255391)
  - Ninja 1: 49.498 s, budget 300 s, 4 workers, 60 calls, 0 violations.
  - Ninja 2: 43.455 s, budget 300 s, 4 workers, 60 calls, 0 violations.
  - Runtime audit: 405 files (pass). Strip: pass. Archive member retries: 0.

## First official builds after merge

- Tizen-Base: pending.
- Tizen-Base-ASAN: pending.
- Tizen-Base-Dev: x86_64 pass, aarch64 pass, armv7l pass. Profile pair D. Version check pass. [Build results](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Dev/tizen-base-dev_20261211.091752/)
  - Ninja 1: 45.296 s, budget 300 s, 4 workers, 60 calls, 0 violations.
  - Ninja 2: 43.971 s, budget 300 s, 4 workers, 60 calls, 0 violations.
  - Runtime audit: 405 files (pass). Strip: pass.
- Tizen-Base-SC: pending.
- Tizen-Base-Test: pending.
- Tizen-Base-Toolchain: x86_64 pass, aarch64 pass, armv7l pass. Profile pair T. Version check pass. [Build results](https://download.tizen.org/RBS/TIZEN/Tizen/Tizen-Base-Toolchain/tizen-base-toolchain_20261211.091714/)
  - Ninja 1: 54.155 s, budget 300 s, 4 workers, 60 calls, 0 violations.
  - Ninja 2: 79.805 s, budget 300 s, 4 workers, 60 calls, 0 violations.
  - Runtime audit: 405 files (pass). Strip: pass.
- Tizen-Base-X: pending.
- Tizen-Base-X-ASAN: pending.

## BOLT matching

BOLT uses `-stale-threshold=5`. Both R and S/N must be at most 5%.

| Measurement | N | M | S | U | Q | R | S/N |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| T generation | 19,654 | 164,403 | 0 | 1 | 600 | 0.005088% | 0.000000% |
| D generation | 19,655 | 164,410 | 0 | 1 | 601 | 0.005088% | 0.000000% |
| T qualification build | 19,654 | 164,410 | 1 | 1 | 600 | 0.010176% | 0.005088% |
| D qualification build | 19,655 | 164,410 | 0 | 1 | 601 | 0.005088% | 0.000000% |
| Tizen-Base-Dev official build | 19,655 | 164,410 | 0 | 1 | 601 | 0.005088% | 0.000000% |
| Tizen-Base-Toolchain official build | 19,654 | 164,410 | 1 | 1 | 600 | 0.010176% | 0.005088% |

## Compiler benchmarks

CPU ratios use the geometric mean of paired translation-unit ratios. Median round totals summarize aggregate CPU time per round.

### Tizen-Base-Toolchain

Earlier controlled run. The results apply to the compiler inputs tested in that run.

| Run | TUs | Rounds | PGO+BOLT / unoptimized [95% CI] | PGO+BOLT / BOLT only [95% CI] |
| --- | ---: | ---: | --- | --- |
| Multi-thread | 177 | 10 | 0.8294 [0.8219, 0.8370] | 0.9637 [0.9611, 0.9663] |
| Single-thread | 30 | 5 | 0.8037 [0.7922, 0.8165] | 0.9610 [0.9571, 0.9643] |

Paired CPU time reductions versus unoptimized / BOLT only: multi-thread 17.1% / 3.6%, single-thread 19.6% / 3.9%.

- Multi-thread median CPU seconds (unoptimized / BOLT only / PGO+BOLT): 101.347 / 86.649 / 85.004. Formal object comparisons: 10,620 identical, 0 other.
- Single-thread median CPU seconds (unoptimized / BOLT only / PGO+BOLT): 72.436 / 62.211 / 59.663. Formal object comparisons: 900 identical, 0 other.

### Tizen-Base-Dev

| Compiler | Bytes | SHA256 | BOLT sections |
| --- | ---: | --- | --- |
| Unoptimized | 140,108,704 | 58de7f8a48c8bd6af8f615a603566517e7c53369efe003055e3d65019669d636 | no |
| BOLT only | 152,530,880 | 858aedbf38e001063c1b53bc46c551951f375367c7c25ad9cc59d573bbf12a35 | yes |
| PGO+BOLT | 221,382,048 | 3c15d43df33d78ef452779497bc650d3d145da6f898e7d2ad2de22468bbf636b | yes |

| Run | TUs | Rounds | PGO+BOLT / unoptimized [95% CI] | PGO+BOLT / BOLT only [95% CI] |
| --- | ---: | ---: | --- | --- |
| Multi-thread | 177 | 10 | 0.8170 [0.8092, 0.8248] | 0.9732 [0.9699, 0.9767] |
| Single-thread | 30 | 5 | 0.8045 [0.7928, 0.8176] | 0.9580 [0.9542, 0.9614] |

Paired CPU time reductions versus unoptimized / BOLT only: multi-thread 18.3% / 2.7%, single-thread 19.5% / 4.2%.

- Multi-thread median CPU seconds (unoptimized / BOLT only / PGO+BOLT): 100.813 / 86.048 / 83.039. Formal object comparisons: 5,310 identical, 0 other.
- Single-thread median CPU seconds (unoptimized / BOLT only / PGO+BOLT): 73.772 / 63.384 / 60.759. Formal object comparisons: 450 identical, 0 other.
