"""Render the task report from atomic evidence receipts."""
from pathlib import Path
import gzip
import re
import shlex
import statistics

from prepare import evidence, work
from weekend import read

labels={
    "l0":"L0 精简构建及 BOLT、strip",
    "l0-chromium":"L0/T3 Chromium 40 TU",
    "l0-tizen":"L0/T3 Tizen 30 TU",
    "l0-gate":"L0 同等性门禁",
    "chromium-training":"Chromium 15 个训练输入",
    "g1":"G1 插桩及 G1/G4 参数门禁",
    "g2-g3":"G2 计数器门禁与 G3 合并",
    "g4-g5":"G4 PGO 构建及 G5 重链接",
    "g6-g7":"G6 BOLT 训练、G7 过期与 strip 门禁",
    "chromium-single":"Chromium 40 TU，单核",
    "chromium-dual":"Chromium 40 TU，双核",
    "tizen30":"Tizen 30 TU，单核",
    "tizen177":"Tizen 177 TU，七核",
    "trace":"Blink 单个 TU 的阶段跟踪",
    "e3-summary":"E3 基准汇总",
}

def perf_rows():
    for path in sorted(evidence.glob("*/summary.json")):
        stats=read(f"{path.parent.name}/summary.json")
        for name,values in stats["stats"].items():
            yield path.parent.name,name,values,stats["governor_affected"]

def full_stats(records):
    # Ninja timing's cumulative elapsed time describes independent edges.
    table={}
    for serial,name,record in records:
        text=(evidence/f"full-{serial}-{name}-timing.txt").read_text()
        number=lambda key,line: int(re.search(rf"\b{key}=(\d+)",line)[1])
        cpu_line=next(line for line in text.splitlines() if "TYPE COMPILE_O " in line)
        links={}
        for line in text.splitlines():
            if " TOP_LINK " in line and "output=" in line:
                output=shlex.split(line.partition('output=')[2])[0]
                links[Path(output).name]=number("duration_ms",line)/1000
        table.setdefault(name,[]).append(dict(wall=record["wall_seconds"],steps=number("steps",cpu_line),
            compile_sum=number("total_ms",cpu_line)/1000,
            compile_span=number("coverage_ms",cpu_line)/1000,**links))
    return table

def failure_detail(stage, row):
    candidates = {
        "g1": ("build-g1-instrumented-clang", "build-g1-configure"),
        "g2-g3": ("G2-first-failure", "ir-first-failure"),
        "g4-g5": ("build-l3-ninja-gate-bolt", "build-l3-ninja-gate", "build-l3-ninja-clang",
                  "build-l3-ninja-bolt", "build-l3-replay"),
        "g6-g7": ("bolt-first-failure", "build-l3-rewrite", "build-l3-bolt", "build-l3-strip-gate"),
    }
    for stem in candidates.get(stage, ()) + (f"{stage}.service",):
        file = evidence / (stem + ".log.gz")
        if not file.is_file():
            continue
        with gzip.open(file, "rt", errors="replace") as stream:
            for line in stream:
                if any(word in line for word in
                       ("BOLT_GATE_FAILED", "fatal error:", "error:", "ValueError:", "RuntimeError:")):
                    return line.strip()[:400], file.name
    return row.get("reason"), None


def render(state):
    gate=read("L0-parity-gate.json")
    e3=read("E3-result.json")
    order=(("01","G"),("02","T"),("03","T"),("04","G"))
    full=[(serial,name,read(f"full-{serial}-{name}.json")) for serial,name in order]
    completed=[row for row in full if row[2] and row[2]["status"]=="PASS"]
    admission=state.get("full-admission",{}).get("reason","待 E3 结束后准入")
    if e3:
        g=e3["ratios"]["chromium-single-L3/G"]
        l0=e3["ratios"]["chromium-single-L3/L0"]
        head=(f"Chromium 单核 L3/G 配对 CPU 比值为 {g['geomean']:.4f} "
              f"[{g['ci95'][0]:.4f}, {g['ci95'][1]:.4f}]，L3/L0 为 {l0['geomean']:.4f}。")
    elif gate and gate["status"]=="FAIL":
        head="L0 未达到与 T3 的同等性门槛。E3 已停止，尚无 L3 性能结论。"
    elif any(x.get("status")=="FAIL" for x in state.values()):
        head="实验在下表的首个失败阶段停止，检查点已保存。尚无 E3 性能结论。"
    else:
        schedule=state.get("scheduler",{}).get("status")
        current="周末编排已启动。" if schedule=="RUNNING" else "周末重任务尚待运行。"
        head="已准备 Base-Dev 20261214.053025 私有构建根并完成 L0 的 CMake 与 Ninja 门禁预检。"+current
    lines=["# Chromium 训练覆盖与整包对比","",
           head+f" Chromium 整包成功完成 {len(completed)} 次。{admission}。","",
           "## 配置与预算","",
           "以 67192b4e、Base-Dev 20261214.053025 及正式 QB 的 CMake 项目、代码生成和 MLGO 参数为准。"
           "私有根按指定快照校验并提取 128 个 RPM，94 个 NEVR 与 T3 构建日志不同。正式 T3 的 bootstrap 为"
           "22.1.8-1.8，本地私有根为 22.1.8-1.9，实际 Clang SHA256 为 be80264cbefde5ec14e6c765683e8a245c0ab4e5a64d241529976b251fe83857。"
           "构建只请求 Clang、strip、BOLT 等必要目标，编译和链接调度可随内存选择。原 D profdata 和 fdata，以及三套基准输入已复核摘要。"
           "G1 加入指定快照的 compiler-rt，私有资源根将它提供的 profiling 归档链接到驱动查找的目标目录。"
           "补齐后 G1/G4 的 5,357 条主编译边参数全部一致。"
           " [G1/G4 参数检查](../../tools/bolt/results/task240/G1-G4-flags.json) · [G1 专用运行库](../../tools/bolt/results/task240/instrumentation-runtime.json)。"
           "Ninja 配置预检审计 23,342 条边，5,357 条编译使用 profile，违规数为零，62.811 秒、4 个 worker、60 次 Ninja 调用。"
           " [根依赖](../../tools/bolt/results/task240/llvm-root-packages.json) · [工具和 CMake](../../tools/bolt/results/task240/llvm-root-tools.json)"
           " · [D profile 与留出集](../../tools/bolt/results/task240/inputs-verified.json)"
           " · [Ninja 门禁原文](../../tools/bolt/results/task240/ninja-preflight.txt)","",
           "用快照的 ARM libstdc++ 和 Linux UAPI 头，bootstrap Clang 已通过原训练 A.cpp 的 armv7l 冒烟编译。L0 的原始 clang 链接边已通过产品重放解析。两项均为轻量预检。 [ARM 冒烟](../../tools/bolt/results/task240/cross-preflight.json) · [重链接检查](../../tools/bolt/results/task240/L0-relink-preflight.json)","",
           "239 记录可用 227,076,886,528 B。12 月 18 日初测为 164,668,784,640 B，以阶段实测为准。"
           "L0 启动前源码、构建根和配置已落盘。参照 228 整包构建约 21.0 GB 的磁盘余量振幅，精简构建估计追加 50 GiB 工作空间，另保留 40 GiB 看门狗空间。"
           "Chromium 训练选源估算 34 GB，参照 237 的 30.5 GB 峰值。完整编译单次预留 128 GiB 工作空间，包括源码、导出压缩包、"
           "约 4.1 万对象、ThinLTO 和打包。预估全套至少 14 小时，参照 QB x86_64 单轮 9,298 秒（-j20）和本机的 -j6。"
           "各重阶段以 systemd 用户单元串行，MemoryMax 为 MemAvailable 减 4 GiB，无 CPUQuota，40 GiB 磁盘看门狗只停止本单元。"
           "12 月 19 日直接启动，取消周一截止和单阶段运行时限。资源不足时仍按磁盘和内存准入条件处理。"
           " [阶段状态](../../tools/bolt/results/task240/state.json) · [启动方式](../../tools/bolt/results/task240/manual-start.txt)","",
           "## E3 检查点","",
           "L0 首次启动时，重复传入裸编译器名使 CMakeCache 保存了相对值，产品 Ninja 门禁无法为两个尚未生成的 ORC 测试编译器调用选用 bootstrap 驱动。已把同一个快照驱动显式写成 /usr/bin/clang 和 /usr/bin/clang++，重新执行同一门禁。 [首次错误原文](../../tools/bolt/results/task240/l0-first-ninja-gate.log.gz)","",
           "| 阶段 | 状态 | 秒数或日志 |","| --- | --- | --- |"]
    for key,label in labels.items():
        row=state.get(key,{})
        fact=f"{row['seconds']:.1f}" if "seconds" in row else "—"
        if row.get("status")=="FAIL":
            fact=f"[{fact}](../../tools/bolt/results/task240/{key}.service.log.gz)"
        lines.append(f"| {label} | {row.get('status','待运行')} | {fact} |")
    handoff=read("g4-g5-manifest-handoff.json")
    dry=read("resume-static-preflight.json")
    progress=read("g4-g5-live.json")
    if handoff:
        lines+=["","G4 上次在创建 experiment-manifest 时缺少 build-l3 父目录，Ninja 尚未启动。"
                   "G4 现在先创建父目录，再根据已通过的 G1 和 38 个 G2/G3 输入收据生成私有清单。"
                   f" G3 profdata SHA256 为 {handoff['profdata']['sha256']}，"
                   f"清单 SHA256 为 {handoff['manifest']['sha256']}。"
                   " [产物来源与摘要](../../tools/bolt/results/task240/g4-g5-manifest-handoff.json)"]
    if dry:
        lines+=["",f"静态预演核对 {len(dry['checks'])} 项文件或目录交接，未执行构建。"
                   " [逐阶段生产者和当前状态](../../tools/bolt/results/task240/resume-handoffs.tsv)"]
    if progress:
        lines+=["",f"G4 续跑在 {progress['at']} 核对 systemd 单元仍在运行，"
                   f"Ninja 实际进度为 {progress['completed']} / {progress['total']}。"
                   " [启动采样](../../tools/bolt/results/task240/g4-g5-live.json)"]
    verification=read("chromium-training-verification.json")
    cleanup=read("chromium-training-cleanup.json")
    if verification:
        lines+=["",f"12 月 20 日续跑复用 L0，核对 {verification['training_count']} 份训练 .ii "
                    f"和 {verification['holdout_count']} 份留出 .ii 的摘要、源路径和对象路径后，从 G1 接续。"
                    " [训练输入核对](../../tools/bolt/results/task240/chromium-training-verification.json)"]
    if cleanup:
        lines+=["",f"Chromium 稀疏检出保留 {len(cleanup['residual'])} 项有本地变动的路径，"
                    "作为清理警告记录。 [清理记录](../../tools/bolt/results/task240/chromium-training-cleanup.json)"]
    for key,label in labels.items():
        row=state.get(key,{})
        if row.get("status") in {"FAIL","WARN"}:
            reason, filename=failure_detail(key,row)
            if reason:
                reference=f" [原始日志](../../tools/bolt/results/task240/{filename})" if filename else ""
                lines+=["",f"{label}（{row['status']}）"+' `'+reason.replace('`', "'")+'`。'+reference]
        for warning in row.get("warnings",[]):
            lines+=["",f"{label}的非关键步骤警告。"+warning]
    lines+=["","E3 各时段每种模式先用同一 L0 在所选 P 核上重复编译 30 个校准 TU。"
               "两轮的 CPU 和墙钟相对差分别须不超过 3% 和 5%，空闲窗口的各选定核心最高忙碌比须不超过 10%。"
               "正式轮前后也复核 governor 和空闲忙碌比例，未达标的轮次保留在校准目录。"
               "未达标时等待 15 分钟再试。选定 P 核发现 glibc 探测时，不接受该轮，记录后复测。"]
    glibc_events = []
    for path in sorted(evidence.glob("*/calibration/*.json")):
        event = read(str(path.relative_to(evidence)))
        for scope in ("glibc_before", "glibc_during", "glibc_after"):
            if event and event.get(scope):
                glibc_events.append((path, scope, event[scope]))
    if glibc_events:
        lines+=["",f"已记录 {len(glibc_events)} 次选定核心上的 glibc 探测活动。"]
        for path, scope, tasks in glibc_events:
            rel = path.relative_to(evidence)
            cpus = sorted({cpu for task in tasks for cpu in task["selected_cpus"]})
            lines.append(f"- {rel.parent.parent.name}，{scope}，P 核 {cpus}。"
                         f" [准入原文](../../tools/bolt/results/task240/{rel})")
    if gate or e3:
        lines+=["","| 语料与对比 | 配对 CPU 比值 | 95% CI |","| --- | ---: | --- |"]
        for name,r in [*(gate or {}).get("ratios",{}).items(),*(e3 or {}).get("ratios",{}).items()]:
            lines.append(f"| {name} | {r['geomean']:.4f} | [{r['ci95'][0]:.4f}, {r['ci95'][1]:.4f}] |")
    if e3:
        lines+=["",f"Tizen +1% 检查{'失败' if e3['tizen_regression'] else '通过'}。"]
    metrics=list(perf_rows())
    if metrics:
        lines+=["","| 套件 | 变体 | CPU 中位数（IQR），秒 | 墙钟中位数（IQR），秒 | 最大 RSS，MiB |",
                "| --- | --- | ---: | ---: | ---: |"]
        for name,v,r,affected in metrics:
            lines.append(f"| {name} | {v} | {r['cpu_median_s']:.2f} ({r['cpu_iqr_s']:.2f}) | "
                         f"{r['wall_median_s']:.2f} ({r['wall_iqr_s']:.2f}) | {r['max_rss_kib']/1024:.1f} |")
        bad=sorted({f"{name} 第 {entry['round']} 轮 {entry['variant']}"
                    for name,_,_,affected in metrics for entry in affected})
        lines+=["",("以下轮次的开始或结束采样出现 governor 非 performance。"+ "、".join(bad)) if bad
                else "已完成的各轮次，开始和结束采样均为 performance。逐核频率和负载保存在原始数据中。"]
    traces=read("blink-time-trace.json")
    if traces:
        lines+=["","| Blink 阶段 | 237 G | 237 T3 | 本轮 G | L0 | L3 |","| --- | ---: | ---: | ---: | ---: | ---: |"]
        prior={"ExecuteCompiler":(16.545,18.842),"Frontend":(15.644,17.937),"Backend":(.799,.810),
               "ParseClass":(8.529,9.754),"InstantiateClass":(5.506,6.317),"InstantiateFunction":(6.961,8.196)}
        for key,(g,t) in prior.items():
            row=[traces["medians_s"][v].get(key) for v in ("G","L0","L3")]
            shown=[f"{x:.3f}" if x is not None else "—" for x in (g,t,*row)]
            lines.append(f"| {key} | "+" | ".join(shown)+" |")
        lines+=["","单位为秒。237 的 governor 为 powersave。"]
    lines+=["","## Chromium 完整编译","",admission+"。",""]
    if state.get("full-variant",{}).get("reason"):
        lines+=[state["full-variant"]["reason"]+"。",""]
    lines+=["两边使用相同 Unified-Dev Profile、Base-Dev 快照、x86_64、-j6 和独立 GBS 根。QB 的累计步长、"
             "整包墙钟与 40 TU 的进程 CPU 分别报告。",""]
    if completed:
        for serial,name,record in completed:
            affected = {cpu for observation in record.get("environment", {}).values()
                        for cpu,reading in observation["cpus"].items()
                        if reading["scaling_governor"] != "performance"}
            if affected:
                lines.append(f"- 完整构建 {serial}（{name}）采样发现非 performance 的 CPU 编号为 " + ", ".join(sorted(affected)) + "。")
        parsed=full_stats(completed)
        for name,rows in parsed.items():
            lines.append(f"- {name} 共 {len(rows)} 次。"+ "；".join(
                f"轮次 {i} "+", ".join(f"{key} {value:.3f}" for key,value in row.items())
                for i,row in enumerate(rows,1)))
        if set(parsed)=={"G","T"}:
            lines+=["","| 指标 | T/G | T−G，秒 |","| --- | ---: | ---: |"]
            common=set.intersection(*(set(row) for rows in parsed.values() for row in rows))
            for key in sorted(common-{"steps"}):
                g=statistics.median(row[key] for row in parsed["G"])
                t=statistics.median(row[key] for row in parsed["T"])
                if g>0:
                    lines.append(f"| {key} | {t/g:.4f} | {t-g:+.3f} |")
            if (len({row["steps"] for rows in parsed.values() for row in rows})!=1
                    or len({row[2]["ninja_argv"] for row in completed})!=1):
                lines+=["","编译步数或 Ninja 目标存在差异，时长差只能作为观察。"]
    lines+=["","## 下一步",""]
    if e3 and e3["close_candidate"]:
        lines.append("若进一步评审确认收益，建议将独立的 Chromium 训练输入纳入正式语料，按维护流程刷新 T/D 双对并重新资格化。")
    elif e3:
        lines.append("下一项可固定输入，分别测 BOLT 原代码段布局和 Clang 版本差异。")
    else:
        lines.append("先完成 E3 对照和各项门禁，再决定扩展训练集是否适合发布。")
    lines+=["","周末测试全部结束后，请把 governor 恢复为 powersave。",""]
    (work.parent/"report/docs/bolt/240_weekend.md").write_text("\n".join(lines))
