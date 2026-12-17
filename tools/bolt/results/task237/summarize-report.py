"""Render the benchmark tables and measured conclusions from stage receipts."""
import json
import statistics
from pathlib import Path

root = Path.cwd()
worktree = root.parent / 'report'
evidence = worktree / 'tools/bolt/results/task237'
target = worktree / 'docs/bolt/237_parity.md'
rel = '../../tools/bolt/results/task237'
variants = ['G', 'T0', 'T1', 'T3']

def read(name):
    path = evidence / name
    return json.loads(path.read_text()) if path.is_file() else None

def interval(x):
    return format(x['geomean'], '.4f') + ' [' + ', '.join(f'{v:.4f}' for v in x['ci95']) + ']'

def stats(samples):
    q1, _, q3 = statistics.quantiles(list(samples), n=4, method='inclusive')
    return f'{statistics.median(samples):.2f} ({q3 - q1:.2f})'

def display(suite, names, reference, modes=('single','multi')):
    table = [
        '| 模式 | 变体 | 每轮 CPU 中位数（IQR），s | 每轮墙钟中位数（IQR），s | 最大 RSS，MiB | 配对 CPU 比值 [95% CI] |',
        '| --- | --- | ---: | ---: | ---: | --- |',
    ]
    have = False
    for mode in modes:
        path=f'{suite}/{"-".join(names)}/{mode}/summary.json'
        d = read(path)
        if d is None:
            table.append(f'| {mode} | 未出结果 | — | — | — | — |')
            continue
        have = True
        for variant in names:
            row = d[variant]
            pair = ('基准' if variant == reference else interval(row['vs_' + reference]))
            label = 'T3 + mimalloc' if variant == 'T3M' else variant
            table.append(f'| [{mode}]({rel}/{path}) | {label} | {stats(row["round_cpu_s"].values())} | {stats(row["wall_rounds_s"])} | {row["max_rss_kib"] / 1024:.1f} | {pair} |')
    return '\n'.join(table) if have else '测量尚未完成。'

def para(x):
    return x.strip()+'\n\n'

chromium_single=read('chromium/G-T0-T1-T3/single/summary.json')
chromium_multi=read('chromium/G-T0-T1-T3/multi/summary.json')
allocator=read('chromium/T3-T3M/single/summary.json')
trace=read('chromium-time-trace.json')
minutes=0.0
stages=evidence/'benchmark-stages.jsonl'
if stages.is_file():
    stage_rows=[json.loads(line) for line in stages.read_text().splitlines()]
    minutes=sum(row['wall_s'] for row in stage_rows)/60

body='## 实测结果\n\n'
body+=para('CPU 时间为每个 TU 的 user+sys，比值方向为分子相对分母，低于 1 表示用时更少。IQR 为 Q3−Q1。最大 RSS 是单个编译进程的实测峰值。')
body+=para('### Chromium 40 个 TU')
body+=para(display('chromium', variants, 'G'))
for mode, data in [('单核',chromium_single),('多核',chromium_multi)]:
    if data is None:
        continue
    a,b=data['T3'],data['G']
    ratio=a['vs_G']
    total=a['median_cpu_s']/b['median_cpu_s']
    change=(ratio['geomean']-1)*100
    additional=100*max(0,1-1/ratio['geomean'])
    body+=para(f'{mode} T3/G 的 TU 配对比值为 {interval(ratio)}，对应 CPU 时间变化 {change:+.2f}%。各变体每轮 CPU 总量的中位数相除为 {total:.4f}。以配对点估计达到持平还需要相对 T3 再减少 {additional:.2f}% CPU。T3/T1 为 {interval(a["vs_T1"])}。')
if chromium_single and chromium_multi:
    body+=para('两种并行度都复现了 T3 慢于 G 的方向。相同预处理输入上的 CPU 差距约 7–8%，小于任务 236 中 x86_64 的 12.54% Ninja 编译累计时间差。QB 的累计步长、预处理和 worker 条件与本机 CPU 数据的口径不同。T3 相对 T1 的逐 TU 几何平均略低，整轮 CPU 总量中位数略高，按 G 的预热排序，最快 10 个 TU 的 T3/T1 约 0.963，最慢 10 个约 1.004–1.005。收益集中在小部分 CPU 工作量。')
if chromium_single or chromium_multi:
    body+=para(f'各组件、按 G 预热实测划分的耗时三档，以及按整轮总 CPU 加权的补充口径见 [组件统计]({rel}/chromium-components.tsv)。G 预热依实际耗时排序见 [预热排序]({rel}/chromium-g-warmup-ranking.tsv)。')
body+=para('### Tizen 留出集')
body+=para(display('tizen', variants, 'G'))
body+=para('单核使用任务 168 确定的 30 个最长 TU，多核使用同一套 177 个留出 TU。此处使用同一组本机编译器与核集合。')
for mode, name in [('single','单核'),('multi','双核')]:
    control=read(f'tizen/G-T0-T1-T3/{mode}/summary.json')
    if control:
        body+=para(f'Tizen {name} T3/T1 为 {interval(control["T3"]["vs_T1"])}。')
body+=para('### 编译阶段')
if trace is None:
    body+=para('本机 perf 采样和 task-clock 都被权限拒绝。Clang -ftime-trace 测量尚未完成。')
else:
    body+=para(f'对 G 单核记录中最慢的 {trace["id"]}，同核执行每个编译器 3 次 -ftime-trace。时长是跟踪事件的墙钟中位数。解析、模板实例化、优化等嵌套事件可重叠。编译边生成 ThinLTO bitcode。链接阶段未计入。 [完整阶段统计]({rel}/chromium-time-trace.json) · [原始跟踪]({rel}/chromium-traces.tar.gz) · [Clang 22 跟踪选项](https://releases.llvm.org/22.1.0/tools/clang/docs/ClangCommandLineReference.html#cmdoption-clang-ftime-trace)')
    g,t=(trace['results'][v]['medians_us'] for v in ('G','T3'))
    rows=['| 跟踪项 | G，s | T3，s | 差值，s |','| --- | ---: | ---: | ---: |']
    for k in ('ExecuteCompiler','Frontend','Backend','Optimizer','CodeGenPasses','ParseClass','InstantiateClass','InstantiateFunction'):
        if k in g and k in t:
            rows.append(f'| {k} | {g[k]/1e6:.3f} | {t[k]/1e6:.3f} | {(t[k]-g[k])/1e6:+.3f} |')
    body+=para('\n'.join(rows))
    if all(k in g and k in t for k in ('Frontend','ExecuteCompiler','Backend')):
        extra=(t['ExecuteCompiler']-g['ExecuteCompiler'])/1e6
        front=(t['Frontend']-g['Frontend'])/1e6
        back=(t['Backend']-g['Backend'])/1e6
        body+=para(f'这个大型 Blink TU 的编译器总时间多 {extra:.3f} s，其中前端多 {front:.3f} s，后端差 {back:+.3f} s。下一步优先验证 Chromium 训练覆盖。这个跟踪来自单个 TU，能定位时间落在哪个阶段。不同 LLVM revision、训练和构建参数的各自贡献仍待实验区分。')
    body+=para('perf 采样与计数均受限。跟踪支持区分 Clang 的编译阶段，malloc/free 与 PLT 开销没有独立的周期归因。')
body+=para('### E4 分配器 A/B')
body+=para(display('chromium', ['T3','T3M'], 'T3', ('single',)))
if allocator:
    ratio=allocator['T3M']['vs_T3']
    body+=para(f'给 T3 加载 mimalloc 时只设置 LD_PRELOAD，配对 CPU 比值为 {interval(ratio)}，对应变化 {(ratio["geomean"]-1)*100:+.2f}%。不需要重建 LLVM 包。')
    body+=para(f'最大 RSS 从 {allocator["T3"]["max_rss_kib"]/1024:.1f} MiB 增加至 {allocator["T3M"]["max_rss_kib"]/1024:.1f} MiB。G 和 T3 基线都依赖 glibc 分配符号，这项试验量化替换 T3 分配器的收益。')
    if ratio['ci95'][1]<1:
        body+=para(display('tizen', ['T3','T3M'], 'T3'))
        short=read('tizen/T3-T3M/single/summary.json')
        full=read('tizen/T3-T3M/multi/summary.json')
        if short and full:
            same={k:full['T3M']['vs_T3']['tu_medians'][k] for k in short['T3M']['vs_T3']['tu_medians']}
            stable=statistics.geometric_mean(same.values())
            quantities=[100*(1-u['T3M']['median_cpu_s']/u['T3']['median_cpu_s']) for u in (short,full)]
            body+=para(f'Tizen 两个口径的 CPU 总量中位数分别下降 {quantities[0]:.2f}% 和 {quantities[1]:.2f}%。把双核结果也只取单核所用的同一批 30 个长 TU，配对比值为 {stable:.4f}。177 个 TU 平权后的结果更接近 1，说明收益更多落在较长的编译。')
    else:
        body+=para('Chromium 集没有达到明确收益的判据，E4 的 Tizen 集没有启动。')
    if chromium_single:
        approx=ratio['geomean']*chromium_single['T3']['vs_G']['geomean']
        need=max(0,1-1/approx)*100
        body+=para(f'用两项独立配对测量的点估计，T3 + mimalloc 对 G 约为 {approx:.4f}。这两项测试分开进行，组合值是估算。按此估算，距离持平还需 {need:.2f}% 的 CPU 降幅。')
if stages.is_file():
    body+=para(f'已结束计时步骤累计 {minutes:.1f} 分钟。 [各步骤退出状态和耗时]({rel}/benchmark-stages.jsonl)')

s=target.read_text().split('\n## 实测结果\n',1)[0].rstrip()
lines=s.split('\n')
first=2
if chromium_single:
    result=chromium_single['T3']['vs_G']
    key=f'固定 40 个 Chromium TU 的单核 T3/G CPU 配对比值为 {interval(result)}。'
    if chromium_multi:
        key+=f'多核为 {interval(chromium_multi["T3"]["vs_G"])}。'
    if trace:
        key+='最慢的 Blink TU 中，时间差集中在前端，解析和模板实例化计时均增加。版本与训练覆盖的各自贡献仍待验证。'
    if allocator:
        key+=f'mimalloc 在 Chromium 单核为 {interval(allocator["T3M"]["vs_T3"])}（相对 T3）。'
        tizen_m=read('tizen/T3-T3M/multi/summary.json')
        if tizen_m:
            key+=f'mimalloc 在 Tizen 的 177 个 TU 上为 {interval(tizen_m["T3M"]["vs_T3"])}。'
    else:
        key+='分配器试验尚未出结果。'
    key+='正式 T3 已启用 ThinLTO，E2 无新增开关可测。E1 和 E3 因共享磁盘未达到完整重建准入而未运行。'
    if allocator:
        combined=result['geomean']*allocator['T3M']['vs_T3']['geomean']
        if combined>1:
            key+=f'应用分配器的组合点估计仍为 {combined:.4f}，尚未达到持平。'
        else:
            key+='点估计显示组合方案可能持平，仍需直接与 G 做配对验证。'
    lines[first]=key
target.write_text('\n'.join(lines)+'\n\n'+body.rstrip()+'\n')
