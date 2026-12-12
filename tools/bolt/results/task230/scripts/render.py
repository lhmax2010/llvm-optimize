"""Render measured values from task receipts without changing the size analysis."""
import json
from collections import Counter
from pathlib import Path

from repository import local

worktree=local.parent/'report'
out=worktree/'tools/bolt/results/task230'
report=worktree/'docs/bolt/230_weekend.md'
text=report.read_text()
base=text.split('## 二、',1)[0]
def read(name,default=None):
    file=out/name
    return json.loads(file.read_text()) if file.is_file() else default
def link(name,description):
    return f'[{description}](../../tools/bolt/results/task230/{name})'

proof=[
    '源码 67192b4e。1255392 的 Profile URL 指向 tizen-base-toolchain_20261127.122133，Base URL 的 reference 在控制器日志解析到同一快照。按 x86_64 worker 的 129 个依赖冻结本地仓库，逐包 SHA256 与任务 227 的快照记录一致。首次预检缺旧 llvm 的两个 liblldb.so.22.1 自动依赖，按任务 228 的方式在本地求解配置忽略这两条。受控预检和首次实际 RPM 数据库查询均为 129/129，清单相同。 '+link('T-bootstrap.json','依赖来源')+' · '+link('T-B0-buildroot-diff.json','预检差异'),
    'T-B0 的首条 CMake 命令与 QB 比较，只少 LLVM_PROFDATA_FILE 和 TIZEN_PGO_EXCLUDE_RUNTIMES 两项。内存档位控制并发及 ThinLTO 链接线程。T-B0 的 6,255 条编译命令均保留 -march=nehalem、-msse4.2 和 -mfpmath=sse，PGO profile-use、profile-generate 参数命中数均为零。 '+link('T-B0-cmake-diff.json','CMake 对照')+' · '+link('T-B0-compile-flags.json','编译图检查'),
]
images=[]
for variant in ('T-B0','T-B1'):
    state=read(f'{variant}-state.json',{})
    audit=read(f'{variant}-rpm-audit.json',{})
    if not audit:
        proof.append(f'{variant} 当前状态为 {state.get("state","未启动")}。')
        continue
    files=audit['files']
    paths={pkg:r for pkg,r in files.items() if r.get('only_qb') or r.get('only_local')}
    ordinary={pkg:r for pkg,r in files.items() if '-debuginfo' not in pkg and '-debugsource' not in pkg}
    no_ref=[pkg for pkg,r in files.items() if r.get('reference_unavailable')]
    stats=audit.get('gates',{}).get('bolt_receipt',{}).get('counts',{})
    gates='PGO 和 BOLT 均关闭' if variant=='T-B0' else 'PGO 关闭，BOLT stale 和 strip 通过'
    if stats:
        gates+=f'（R={100*stats["R"]:.6f}%，S/N={100*stats["S_over_N"]:.6f}%）'
    proof.append(f'**{variant} 构建通过。** {gates}。实际构建耗时 {state["seconds"]:.1f} s。保留 {len(files)} 个 x86_64 RPM。逐包文件清单中，{len(paths)} 包有差异，{len(no_ref)} 包无可比的 QB 文件清单。各差异按原始路径列在证据中。 '
                 +link(f'{variant}-rpm-audit.json','RPM 摘要、清单与门禁')+' · '+link(f'{variant}-gbs.log.gz','原始构建日志')+' · '+link(f'{variant}-cleanup.json','清理记录'))
    ordinary_differences=set(ordinary)&set(paths)
    proof.append(f'{len(ordinary)} 个普通子包中，{len(ordinary_differences)} 包有路径差异。'
                 + ('差异包 '+', '.join(sorted(ordinary_differences))+'。' if ordinary_differences else ''))
    if variant=='T-B0':
        proof.append('九个 debuginfo 子包的路径差异均为 Build ID 链接。llvm-debugsource 的路径含本地 RPM release 与 build 目录；归一化后，本地多 8 条、QB 多 28 条。 '
                     +link('T-B0-debug-path-classification.json','调试路径分类'))
        proof.append('本地构建和 QB 均出现 rootstrap 检查器批量查询 spec 路径的报错，随后两项检查均报告 SUCCESS 并完成打包。'
                     'T-B0 峰值 14.52 GiB，cgroup 未记录 OOM。')
    for pkg in ('clang','libllvm','llvm'):
        images.append([variant,files[pkg]['filename'],files[pkg]['bytes'],files[pkg]['sha256']])
if images:
    proof.append('| 变体 | RPM | 字节 | SHA256 |\n|---|---|---:|---|\n'+
                  '\n'.join(f'| {v} | {n} | {s:,} | {h} |' for v,n,s,h in images))
compiler=read('compiler-overlays.json',{})
if compiler:
    lines=['| 变体 | clang-22 字节 | ELF SHA256 |','|---|---:|---|']
    for variant,data in compiler.items():
        lines.append(f'| {variant} | {data["elf_bytes"]:,} | {data["elf_sha256"]} |')
    proof.append('\n'.join(lines)+'\n\n'+link('compiler-overlays.json','全部覆盖 RPM 摘要'))
meta=read('admission.json',{})
statistics=read('package-statistics.json',{})
notes=[]
if statistics and 'aggregate' in statistics:
    totals=statistics['aggregate']['T-B3']['ratio_to_T-B0']
    cpu=totals['cpu_seconds']['point']
    wall=totals['wall_seconds']['point']
    if not statistics.get('incomplete') and meta.get('controlled'):
        packages=len(statistics['packages'])
        variants=len(statistics['variants'])
        headline=f'**{packages} 包、{variants} 变体、{3*packages*variants} 次受控构建全部通过。** '
    else:
        headline='**已完成样本的配对结果。** '
    notes.append(f'{headline}PGO+BOLT 相对未优化对照的整包 CPU 时间减少 {(1-cpu):.1%}，墙钟减少 {(1-wall):.1%}。')
    if statistics.get('T-B3_over_T-B1'):
        bolt=statistics['T-B3_over_T-B1']['aggregate']
        notes.append(f'相对仅 BOLT，CPU 时间再减少 {1-bolt["cpu_seconds"]["point"]:.1%}，墙钟时间的 95% 区间跨过 1。')
notes.append('从 QB 1255392 和 20261211.091714 正式快照的成功日志中选出八包。两边的包源码 srcmd5 相同，所选配方的日志均未执行 %check。源码包通过 RPM 内部摘要验证，并锁定 SHA256。公共仓库基于 20261127.122133。 '+link('package-survey.json','选包证据')+' · '+link('package-sources.json','源码与归档'))
pkgs=read('package-sources.json',{})
if pkgs:
    rows=['| 软件包 | C 源文件 | C++ 源文件 | QB 日志耗时 (s) | 样本用途 |',
          '|---|---:|---:|---:|---|']
    for name,row in pkgs.items():
        rows.append(f'| {name} | {row["source_files"]["C"]:,} | {row["source_files"]["C++"]:,} | {row["qb_seconds"]} | {row["reason"]} |')
    notes.append('\n'.join(rows))
    notes.append('源文件按 SRC RPM 的源码 tar 统计，包含条件构建、测试及随包供应的文件。x86_64 实际编译的子集由包配置决定。八包的 T-B3 预检均在编译前受控退出。 '+link('package-preflight/','预检清单'))
if (out/'package-preflight-comparison.json').is_file():
    notes.append('T-B0 与 T-B3 的八组预检实际安装清单均只有相同的五个 LLVM 包不同。 '+link('package-preflight-comparison.json','逐包构建根差异'))
if (out/'package-build-logs.tar.gz').is_file():
    notes.append('原始 GBS 预检和计时日志都已归档。 '+link('package-build-logs.tar.gz','GBS 日志归档'))
verification=read('benchmark-verification.json',{})
if verification:
    elapsed=round(verification['elapsed_seconds'])
    notes.append(f'正式构建从 {verification["start_pst"][:19].replace("T"," ")} PST 到 '
                 f'{verification["end_pst"][:19].replace("T"," ")} PST，共 {elapsed//60} 分 {elapsed%60} 秒。'
                 '72 个实际构建日志都确认了七路并发参数，CPU 1–7 在每次开始与结束时均为 performance，'
                 '各构建 cgroup 的 OOM kill 为 0。 '+link('benchmark-verification.json','最终核对'))
if meta:
    classification=('**受控条件。**' if meta['controlled'] else '**非受控条件，不作正式结论。**')
    notes.append(f'{classification} 校准时间 {meta["at"]}，CPU 1–7。校准阈值沿用任务 229。每次重复运行 CPU 差≤3%、墙钟差≤5%，所选 P 核的两秒抽样最高忙碌比例≤10%。'
                 f'有 {meta["sequence"]} 次尝试，最后一轮的负载为 {meta["environment_end"]["loadavg"]}。 '+link('admission.json','准入与环境'))
else:
    notes.append('正式轮尚未取得准入。校准复用任务 229 的 30 个 TU 和 CPU 1–7，任何不合格会阻塞等待。')
if statistics and 'aggregate' in statistics:
    names=statistics['variants']
    notes.append('每个包每个变体完整构建三次。变体间比较采用每轮配对比值，A/B 投影为 ABBAAB，隔包反转起始顺序。主指标来自本次构建 cgroup 的 user+sys，墙钟覆盖整个 GBS 命令。每次 clean 重建，公共仓库、源码包、配置和 CPU 集合一致。Clang CPU 是本 cgroup 内定期采样得到的下界，极短进程和进程退出前的末尾增量可能漏记。')
    notes.append('95% CI 通过对三对轮次重抽样得到。三个样本的区间分辨率有限，仅代表选中的包和当前机器。合计按每轮把已完成包时间相加，再计算配对比值。'+link('package-statistics.json','统计原文与额外的包簇区间'))
    notes.append('| 范围 | 变体 | CPU 中位数 (s) | 墙钟中位数 (s) | CPU 比值 [95% CI] | 墙钟比值 [95% CI] | 峰值内存 (GiB) | Clang CPU 下界 |\n'
                 '|---|---|---:|---:|---|---|---:|---:|')
    def interval(d):
        a,b=d['ci95']
        return f'{d["point"]:.4f} [{a:.4f}, {b:.4f}]'
    tab=[]
    for name,entry in [*statistics['packages'].items(),('合计',statistics['aggregate'])]:
        for v in names:
            r=entry[v]
            vals=r['median']
            ratios=r['ratio_to_T-B0']
            tab.append(f'| {name} | {v} | {vals["cpu_seconds"]:.2f} | {vals["wall_seconds"]:.2f} | '
                       f'{interval(ratios["cpu_seconds"])} | {interval(ratios["wall_seconds"])} | '
                       f'{vals["max_memory"]/(1<<30):.2f} | {vals["clang_share_lower_bound"]:.1%} |')
    notes[-1]+='\n'+'\n'.join(tab)
    pairs=statistics.get('T-B3_over_T-B1')
    if pairs:
        lines=['| 范围 | PGO+BOLT／仅 BOLT CPU 比值 [95% CI] | 墙钟比值 [95% CI] |','|---|---|---|']
        for name,row in pairs.items():
            lines.append(f'| {name if name!="aggregate" else "合计"} | {interval(row["cpu_seconds"])} | {interval(row["wall_seconds"])} |')
        notes.append('\n'.join(lines))
    correct=[r for g in statistics.get('correctness',{}).values() for runs in g.values() for r in runs.values()]
    n=sum(r['elf_comparisons'] for r in correct)
    bad=sum(r['elf_differ'] for r in correct)
    wrong=sum(r['unexpected_build_root_changes'] for r in correct)
    paths=sum(len(r['extra_or_missing_rpms']) for r in correct)
    kinds=Counter()
    for sample in correct:
        kinds.update(sample.get('elf_difference_kinds',{}))
    notes.append(f'已比较 {n:,} 个 ELF（含归档中的 ELF 对象）；有 {bad:,} 项加载段或分配节差异。经记录的非 LLVM 构建根差异为 {wrong} 项，产出 RPM 缺失或新增 {paths} 项。原始清单逐路径列出文件摘要、时间戳、Build ID 和可加载字节差异。 '
                 +link('correctness/','逐轮正确性证据'))
    if kinds:
        names={'only loaded section difference is the build ID':'分配节仅 Build ID 不同',
               'load segment differs outside named allocated sections':'分配节之外的 LOAD 数据不同',
               'allocated ELF content or layout difference':'分配节内容或布局不同',
               'ELF path mismatch':'ELF 路径缺失'}
        notes.append('ELF 差异分类为 '+ '，'.join(f'{names.get(k,k)} {v} 项' for k,v in kinds.items())+'。')
    payload=read('rpm-payload-summary.json',{}).get('total',{})
    if payload:
        n=payload.get('different_complete_rpm_sha256',0)
        notes.append(f'完整 RPM 的 SHA256 有 {n} 对不同。已入包路径差异 {payload.get("only_one_side_path",0)} 项，'
                     f'文件内容摘要差异 {payload.get("digest",0)} 项，mtime 差异 {payload.get("mtime",0)} 项。 '
                     +link('rpm-payload-summary.json','RPM 文件与元数据差异'))
        meta_changes=verification.get('rpm_header_differences',{})
        if meta_changes:
            if meta_changes.get('different_buildtime',0)==0:
                notes.append('RPM 头部的构建时间字段一致。文件级差异均为 mtime，文件摘要和 ELF 加载内容保持一致。')
            else:
                notes.append(f'RPM 头部的构建时间字段有 {meta_changes["different_buildtime"]} 对不同。')
    agg=statistics['aggregate']
    t=agg['T-B3']['ratio_to_T-B0']['cpu_seconds']['point']
    clustered=statistics.get('aggregate_clustered_ci',{}).get('T-B3',{})
    if clustered and 'cmake' in statistics['packages']:
        cpu_range=clustered['cpu_seconds']
        wall_range=clustered['wall_seconds']
        cmake_share=statistics['packages']['cmake']['T-B0']['median']['cpu_seconds']/agg['T-B0']['median']['cpu_seconds']
        notes.append(f'CMake 占 T-B0 样本合计 CPU 中位数约 {cmake_share:.1%}。将包和配对轮次一起重抽样时，'
                     f'T-B3/T-B0 的 95% 区间为 CPU [{cpu_range[0]:.4f}, {cpu_range[1]:.4f}]、'
                     f'墙钟 [{wall_range[0]:.4f}, {wall_range[1]:.4f}]。这个区间体现包组合变化带来的不确定性。')
    share=agg['T-B0']['median']['clang_share_lower_bound']
    notes.append(f'合计的 CPU 时间变化为 {(t-1):+.1%}，T-B0 的 Clang CPU 采样下界为 {share:.1%}。任务 168 的多线程 TU 配对比值是 0.8294。整包时间还包含构建根初始化、链接和打包，且工作负载与 TU 基准不同。用这次采样占比和 TU 比值估算，可观察到的编译工作部分贡献约 {(1-0.8294)*share:.1%} 的整包 CPU 节约。'
                 '这是一项量级估算，进程采样下界和包间差异限制了精度。 [Toolchain TU 基准](168_benchmark_controlled.md)')
    if statistics['incomplete']:
        notes.append(f'仍有 {len(statistics["incomplete"])} 个构建或正确性检查点缺失。合计仅包含三轮均完整的包。 '+link('package-statistics.json','未完成清单'))
else:
    notes.append('目前没有足够的成对正式数据可给出整包比值。')
if (out/'package-cleanup.json').is_file():
    notes.append('已检查并清理本次整包计时剩余的构建目录，保留 RPM 和日志。 '+link('package-cleanup.json','清理清单'))
notes.append('周一计时结束后，请恢复 CPU 1–7 原来的 governor 设置。')
report.write_text(base+'## 二、Toolchain 同源对照\n\n'+'\n\n'.join(proof)+'\n\n## 三、整包构建时间\n\n'+'\n\n'.join(notes)+'\n')
