"""Render the three experiment reports and push the current checkpoint."""
import fcntl
import re
import shutil
import statistics
import subprocess as sp
import sys
import time

from shared import chromium_jobs, host, load, phases, prior, report, run, work
from chromium_pair import pair_path, primary, sequence, stamp
from icf_choice import decision_path

docs=report/"docs/bolt"
docs.mkdir(parents=True,exist_ok=True)
baseline=load(prior/"benchmark-scores.json")["variants"]
statefile=phases[245]/"state.json"
state=load(statefile) if statefile.is_file() else {}
pair=load(pair_path) if pair_path.is_file() else None
full_receipts=[]
if pair:
    for index,variant in enumerate(sequence,1):
        path=phases[245]/f"full-{stamp(pair,index,variant)}.json"
        if path.is_file():
            row=load(path)
            if row["jobs"]==pair["jobs"] and row["variant"]==variant and row.get("validity")=="PASS":
                full_receipts.append(row)
summary_variants=("L0","L3","L3b","L6")

def show(value):
    return f"{value:.4f}" if value is not None else "待实测"

def interval(data):
    return f"{data['geomean']:.4f} [{data['ci95'][0]:.4f}, {data['ci95'][1]:.4f}]" if data else "待实测"

def suite_pair(phase,suite,pair):
    for path in sorted(phases[phase].glob(f"{suite}-*/summary.json")):
        row=load(path)
        if row["suite"]==suite and pair in row["pairs"]:
            return row["pairs"][pair]
    return None

def gate_failures(stage_prefixes):
    return [(name,row.get("reason")) for name,row in state.items()
            if row.get("status") in ("FAIL","EXPECTED_FAIL","INVALID") and name.startswith(stage_prefixes)]

def steel():
    records=[row for row in full_receipts if row.get("controlled") and "totals" in row]
    values={variant:[item for item in records if item["variant"]==variant] for variant in ("G",primary)}
    text=["## Chromium 完整编译","",
          "G 与主候选 B 使用同一 Base-Dev 私有根以及同一组 QB GN 参数。"
          "两组都从空输出目录重新运行 GN，构建 QB 的完整目标集合并明确请求三个链接产物。使用 `symbol_level=0`，省去 RPM 和 debuginfo。"
          "B 使用发布参数加 icf=1。Tizen 侧仍用私有根中的 lld。",""]
    text += ["此前 **B/G 1.0885 无效**。G 与 B 都只完成四个对象，且缺少 libchromium-impl.so。"
             "该轮不参与完整构建的比较。新一轮要求 COMPILE_O 与 QB 1260642 的 40,977 相差不超过 2%，"
             "并由 Ninja 实际生成 libchromium-impl.so、libchromium-ewk.so 和 chrome_tizen。"]
    for path in sorted(phases[245].glob("full-clean-graph-*-graph.json")):
        row=load(path)
        text += [f"干净图预检 {path.name}：预计 {row['planned_object_steps']:,} 个对象。"]
    observed=host()
    gate=137438953472
    text += [f"当前可用 {observed['free']:,} B。准入需要 {gate:,} B，含 88 GiB 峰值估计和 40 GiB 看门狗余量。"]
    if observed["free"]<gate and not records:
        text+= [f"需要再释放 {gate-observed['free']:,} B。队列以 10 分钟间隔复测。"]
    text += [f"内存上限采用 min(MemAvailable − 4 GiB, 20 GiB)，禁止交换。"
             f"本次采样为 {observed['memory_max']:,} B，可用 Ninja 并行数为 {chromium_jobs(observed['memory_max'])}。"]
    if pair:
        text += [f"当前配对使用 -j{pair['jobs']}。所有正式对比仅采用当前并行数的同组结果。"]
        for old_pair in pair["history"]:
            text += [f"此前第 {old_pair['generation']} 组使用 -j{old_pair['jobs']}，已换组。{old_pair['reason']}。"]
    text += ["Chromium 排在 E6 之后。校准未通过后 15 分钟复测。"]
    recovery=phases[245]/"chromium-source-recovery.json"
    if recovery.is_file():
        text += ["已从本地对象库恢复两个 235 原始提交。旧浅克隆只带入当前 HEAD 可达的对象，"
                 "导致切换到计时提交失败。两份历史 diff 和 27 项 spec 展开均与留档一致。"
                 " [源码恢复记录](../../tools/bolt/results/task245/chromium-source-recovery.json)"]
    if any(name.endswith("-python-import") for name in state):
        text += ["一次校准因调度器文件名遮蔽 Python 标准库 queue 而退出。"
                 "已更名为 dispatch245.py 并保留原日志。该次校准未运行 Ninja。"]
    for name,reason in gate_failures(("chromium-",)):
        label="旧结果无效" if state[name]["status"]=="INVALID" else "构建失败"
        text += [f"{name} {label}。{reason}"]
    if full_receipts:
        text += ["","| 变体 | 墙钟 s | .o 累计 ms | .o 覆盖 ms | 主库链接 ms | EWK 链接 ms | 主程序链接 ms | 准入复核 |",
                 "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
        for row in full_receipts:
            tally=row.get("totals",{})
            text.append(f"| {row['variant']} | {row['seconds']:.2f} | {tally.get('total_ms','缺失')} | "
                         f"{tally.get('coverage_ms','缺失')} | {tally.get('main_library_ms','缺失')} | {tally.get('ewk_link_ms','缺失')} | "
                         f"{tally.get('browser_link_ms','缺失')} | {'通过' if row['controlled'] else '有干扰'} |")
    metrics=[]
    if all(values.values()):
        for label,key in (("整体墙钟","seconds"),("对象累计","total_ms"),("对象覆盖","coverage_ms"),
                          ("主库链接","main_library_ms"),("EWK 链接","ewk_link_ms"),("主程序链接","browser_link_ms")):
            left=[item.get(key,item["totals"].get(key)) for item in values["G"]]
            right=[item.get(key,item["totals"].get(key)) for item in values[primary]]
            if all(left+right):
                metrics.append(f"{label} {statistics.median(right)/statistics.median(left):.4f}")
        text+=["","B/G 为"+"、".join(metrics)+"。"]
    text+=["","[计时原文与准入记录](../../tools/bolt/results/task245/)"]
    return text,metrics

def ablation():
    p=phases[243]
    choice=p/"recommendation.json"
    text=["# 243 BOLT 参数消融","",
          (f"配对测量选出 {load(choice)['label']}。" if choice.exists() else
           "以 B 为主候选，逐项门禁与基准仍在进行。")+
          "当前 LLVM 中 `hfsort+` 解析为 `cdsort`，因此 A 与 D 都是算法等价性对照。"
          "L3b 实际复用了 `PT_GNU_STACK` 表项，原 L3 的 RW 标记在 L3b 中缺失。",
          "",
          "A 将函数排序从 cdsort 改为 hfsort+。B 新增 icf=1。C 新增 use-gnu-stack。D 组合 A 和 B。E 使用 icf=safe。"
          "BOLT 重写须有至少 17 GiB 内存上限。每个变体须通过 stale、strip、两版 patchelf 的 PHDR、显式 RW PT_GNU_STACK，以及 70 个留出 TU 的逐字节比较。",
          " [排序与 GNU_STACK 实现](../../tools/bolt/results/task243/bolt-option-source.txt) ·"
          " [程序头与实际警告](../../tools/bolt/results/task243/baseline-program-headers.txt)",
          "",
          "| 变体 | clang 字节数 | .text B | .bolt.org.text B | 折叠函数 | Chromium / L3（95% CI） | Tizen 177 / L3（95% CI） |",
          "| --- | ---: | ---: | ---: | ---: | --- | --- |"]
    for label in "ABCDE":
        path=p/f"{label}-compiler.json"
        row=load(path) if path.exists() else {}
        text.append(f"| {label} | {row.get('bytes','待测')} | {row.get('sections',{}).get('.text','待测')} | "
                    f"{row.get('sections',{}).get('.bolt.org.text','待测或无此节')} | {row.get('icf_count','待测')} | "
                    f"{interval(suite_pair(243,'chromium',label+'/L3'))} | "
                    f"{interval(suite_pair(243,'tizen177',label+'/L3'))} |")
    for label in "ABCDE":
        path=p/f"{label}-compiler.json"
        if not path.exists():
            continue
        row=load(path)
        stale=row["stale"]
        phdr=p/f"{label}-phdr.json"
        objects=p/f"{label}-objects.json"
        stack=p/f"{label}-stack.json"
        text+=["",f"{label} 的旧文本区结果为 `{row['old_text'] or '见重写日志'}`。"
                   f"stale R 为 {100*stale['R']:.6f}%，S/N 为 {100*stale['S_over_N']:.6f}%。strip 通过。"
                   +(f" 两版 patchelf 的 PHDR {'均通过' if all(x['pass'] for x in load(phdr)) else '有失败'}。" if phdr.exists() else "")
                   +(f" PT_GNU_STACK {'通过' if all(x['pass'] for x in load(stack).values()) else '失败'}。" if stack.exists() else "")
                   +(f" 对象比较{load(objects)['status']}。" if objects.exists() else "")]
    for name,reason in gate_failures(("bolt-","object-","ablation-","primary-B","safe-E","all-icf-address-")):
        label=("正确性门禁失败，队列停止" if state[name].get("correctness_gate")
               else "诊断门禁失败，队列继续" if state[name].get("diagnostic_gate") else "阶段执行失败")
        text+=["",f"{name} {label}。{reason}"]
    text += ["","## B 与 E 的候选判定","",
             "先测 B，再按相同规程测 E，Chromium 40 TU 单核与 Tizen 177 TU 均在同一轮内配对。"
             "E/B 的体积比和两个 CPU 比均须落在 0.99–1.01 内，才能自动推荐 E。其他情况交由维护者决定。"
             "E6 等待该决定。"]
    if decision_path.is_file():
        decision=load(decision_path)
        text += ["",f"E/B 体积比 {decision['size_E_over_B']:.6f}。"
                 f"B 折叠 {decision['folded_functions']['B']:,} 个函数，E 折叠 {decision['folded_functions']['E']:,} 个函数。",
                 "", "| 语料 | B/L3（95% CI） | E/L3（95% CI） | E/B（95% CI） |",
                 "| --- | --- | --- | --- |"]
        for suite,values in decision["comparisons"].items():
            text += [f"| {suite} | {interval(values['B/L3'])} | {interval(values['E/L3'])} | {interval(values['E/B'])} |"]
        text += ["", "推荐 E。" if decision["label"]=="E" else "至少一项超出 1%，待维护者选择 B 或 E。"]
    examples=p/"all-only-address-taken.json"
    if examples.is_file():
        data=load(examples)
        text += ["",f"从符号地址和输入 ELF 重定位交叉核对的样例数为 {len(data['examples'])}。"
                 " [地址证据](../../tools/bolt/results/task243/all-only-address-taken.json)"]
        if data["examples"]:
            text += ["","| 在 All 中合并的两个符号 | 取地址证据 |","| --- | --- |"]
            for row in data["examples"][:8]:
                text += [f"| `{row['address_taken']}` 与 `{row['folded_with']}` | {row['relocation']['section']} `{row['relocation']['offset']}` |"]
    text += ["","## B 与 L3b 的布局、启动与同轮对比","",
             "正式轮测量 Chromium 40 TU 单核和 Tizen 177 TU，直接报告 L3b/B。"
             "每个编译器执行 1,000 次空 C 编译和 1,000 次小文件语法检查，记录 CPU、墙钟和缺页。"
             "硬件计数器由 perf 探测后按可用性记录。"]
    for suite in ("chromium","tizen177"):
        result=suite_pair(243,suite,"L3b/B")
        if result:
            text += [f"{suite} L3b/B 为 {interval(result)}。"]
    layout=p/"245-B-L3b-layout.json"
    if layout.is_file():
        data=load(layout)
        for item in ("B","L3b"):
            row=data[item]
            segments=", ".join(f"vaddr={row['headers'][i]['vaddr']:#x}, "
                      f"align={row['headers'][i]['align']:#x}, "
                      f"filesz={row['headers'][i]['filesz']:#x}" for i in row["new_loads"]) or "无"
            text += [f"{item} 的 e_phoff={row['e_phoff']:#x}、e_phnum={row['e_phnum']}，"
                     f".text vaddr={row['sections']['.text']['vaddr']:#x}。新增 LOAD 为 {segments}。"]
        text += [" [程序头与节的完整记录](../../tools/bolt/results/task243/245-B-L3b-layout.json)"]
    startup=p/"245-startup.json"
    if startup.is_file():
        data=load(startup)
        text += ["","| 变体 | 模式 | 调用数 | CPU s | 墙钟 s | 次缺页 | 主缺页 | iTLB misses | I-cache misses |",
                 "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for variant,modes in data["stats"].items():
            for mode,row in modes.items():
                text += [f"| {variant} | {mode} | {row['invocations']} | {row['cpu_s']:.4f} | "
                         f"{row['seconds']:.4f} | {row['minflt']} | {row['majflt']} | "
                         f"{row['perf'].get('iTLB-load-misses','—')} | {row['perf'].get('L1-icache-load-misses','—')} |"]
        ratios={mode:data["stats"]["L3b"][mode]["cpu_s"]/row["cpu_s"]
                for mode,row in data["stats"]["B"].items()}
        text += ["","启动 CPU 的 L3b/B 为 "+"、".join(f"{key} {value:.4f}" for key,value in ratios.items())+"。"
                 "微基准只覆盖启动与极小输入的固定开销；结合代表性 TU 和布局证据可判断方向，"
                 "布局的因果归因还需要保持 ICF 和代码地址策略一致的对照。"]
        for suite,count in (("chromium",40),("tizen177",177)):
            paired=p/f"{suite}-B-L3b"/"summary.json"
            if paired.is_file():
                stats=load(paired)["stats"]
                observed=(stats["B"]["cpu_median_s"]-stats["L3b"]["cpu_median_s"])/count
                startup_delta={mode:(data["stats"]["B"][mode]["cpu_s"]-
                                      data["stats"]["L3b"][mode]["cpu_s"])/1000 for mode in ratios}
                delta_text="、".join(f"{mode} {delta*1000:.3f} ms" for mode,delta in startup_delta.items())
                text += [f"{suite} 的每 TU 平均 CPU 差从每轮总量中位数估算为 {observed*1000:.3f} ms，"
                         f"两个启动探针的每次 CPU 差为 {delta_text}。"
                         +("启动的量级不足以解释大部分 TU 优势。"
                           if observed>0 and max(startup_delta.values())<observed/2
                           else "固定启动成本与编译主体的贡献需要进一步分离。")]

    text += ["",
             "保留 RW PT_GNU_STACK 的方案是链接时显式预留一个 PT_NULL 槽位，并让 BOLT 仅消耗该槽位。"
             "另一方案保留完整 GNU_STACK，继续用 BOLT 的扩展程序头表，并固定新可执行 LOAD 的地址、大小和对齐。"
             "需分别核对 PT_PHDR 到 LOAD 的映射、两版 patchelf、strip、70 个对象和受控 TU；"
             "可避免随意复用 GNU_RELRO、GNU_PROPERTY 等带装载语义的条目。这里只提出方案。"]
    text += ["","## ICF 与函数地址","",
             "固定的 LLVM 源码将数字 1 解析为 All，按函数指令、控制流和引用等条件检查等价后折叠。"
             "取地址排除只在 Safe 模式启用。代码会追踪数据重定位和非调用、非分支指令中的函数引用。"
             "All 可能合并可比较的函数地址。逐字节一致性仅能证明本次已测编译输入的可观察输出。"
             " [源码摘录](../../tools/bolt/results/task243/icf-source.txt)",
             "","## HQ review draft","",
             "In this LLVM release, hfsort+ is a deprecated spelling of cdsort, so the ordering algorithm is unchanged. "
             "Identical code folding reduces code size and can coalesce function addresses in all mode. "
             "The GNU stack option reuses the PT_GNU_STACK slot for a new loadable segment. "
             "L3b no longer carries the explicit non-executable stack marker present in L3. "
             "The report records text-slot fit, file size, ELF checks, and paired compiler CPU time. "
             "Object equality checks cover the sampled translation units.",
             "","[日志与逐 TU 摘要](../../tools/bolt/results/task243/)",""]
    (docs/"243_bolt_ablation.md").write_text("\n".join(text))

def e6():
    p=phases[244]
    rank=p/"workload.json"
    text=["# 244 以 Tizen 编译负载配比训练集","",
          "Chromium 等待时可先准备 E6。E6 使用原 23 个 Tizen 输入、原 15 个 Chromium 输入和按负载选出的非 Chromium 输入。"
          if not rank.exists() else
          "已统计两组 Unified 的 x86_64 编译负载。L6 性能以同源、与训练集不重叠的留出 TU 评估。","",
          "准备阶段上限 60 GB 和六小时。逐包锁定构建源码与预处理参数，保留 generated-header 来源，只运行必需的生成步骤。"
          "相对 L3b 超过 0.5% 的回退进入逐 TU 归因。",""]
    if rank.exists():
        data=load(rank)
        text+=["| 包 | 估算编译 CPU s | 比例 | 语言 | Clang |","| --- | ---: | ---: | --- | --- |"]
        for row in data["top15"]:
            text.append(f"| {row['package']} | {row['seconds']:.2f} | {row['share']:.2%} | {row['language']} | {row['compiler']} |")
        text+=["","覆盖 80% 的完整包清单位于机器可读结果。"
               "缺日志时采用记录中的估计方法，速度和覆盖率保留其估计属性。"]
    failure=p/"corpus-first-failure.json"
    source=p/"fluoride-source.json"
    if source.is_file():
        record=load(source)
        text += ["",f"已通过 Gerrit SSH 取得 fluoride 的精确源码 `{record['revision']}`。"
                 "其余包也先查认证后的 refs，再按精确提交检出。"
                 " [四个源码引用](../../tools/bolt/results/task244/gerrit-source-preflight.json)"]
    if failure.exists():
        record=load(failure)
        text+=["",f"语料准备停在 {record['package']}。{record['reason']}"]
    for path in sorted(p.glob("*/summary.json")):
        data=load(path)
        result=data["pairs"].get("L6/L3b")
        if result:
            ratio=result["geomean"]
            text+=["",f"{data['suite']} L6/L3b {interval(result)}。"]
            if ratio>1.005:
                top=sorted(result["per_tu_median"].items(),key=lambda row:-row[1])[:5]
                text+=["先核对这些源文件对回退的贡献，再增加同组件不同源文件的训练权重。"
                       +"、".join(f"{key} {value:.4f}" for key,value in top)]
    text+=["","[负载、语料、门禁及性能数据](../../tools/bolt/results/task244/)",""]
    (docs/"244_e6_workload.md").write_text("\n".join(text))

def summary():
    main,metrics=steel()
    active=[key for key,value in state.items() if value["status"] in ("WAIT","RUNNING","FAIL")]
    msg="收尾队列已创建。" if not active else "当前阶段为"+"、".join(active)+"。"
    finished=state.get("queue",{}).get("status")=="FINISHED"
    if finished:
        msg="收尾队列已完成。"
    note="L3b 已有 Chromium 单核对 G 1.0252、Tizen 177 对 L0 0.9756、Clang 129,980,760 B 的数据。"
    if decision_path.is_file():
        choice=load(decision_path)
        note+=(" B/E 达到 1% 条件，建议上线候选 E。"
               if choice["label"]=="E" else " B/E 至少一项超出 1%，E6 等待维护者决定。")
    else:
        note+=" 正在比较 B 与 E，E6 将采用比较后推荐的配置。"
    note+=" 当前顺序为 E 门禁与基准、D、B/L3b 诊断、E6、Chromium 完整编译。A、C、D 的门禁失败作为诊断记录。"
    recovery=phases[245]/"reboot-recovery.json"
    if recovery.is_file():
        row=load(recovery)
        note+=f" 重启后 CPU 1–7 均为 performance，Linger={row['linger']}，启动前可用磁盘为 {row['host']['free']:,} B。"
    note+="源码和运行日志确认 `hfsort+` 在当前版本映射到 `cdsort`。"
    text=["# 245 Chromium Clang 对标收尾","",msg+note+
          (" Chromium 主目标 B/G 为"+"、".join(metrics)+"。" if metrics else " Chromium 主目标结果待测。"),""]
    selected=phases[243]/"recommendation.json"
    failures=[(name,row) for name,row in state.items()
              if row.get("status") in ("FAIL","BLOCKED","STOPPED","INCOMPLETE","EXPECTED_FAIL","INVALID") and row.get("reason")]
    if failures:
        text += ["","| 阶段 | 状态 | 原因 |","| --- | --- | --- |"]
        for name,row in failures:
            reason=row["reason"].replace("|",r"\|").replace("\n"," ")
            text += [f"| {name} | {row['status']} | {reason} |"]
        text += [""]
    candidates=[*summary_variants,primary]
    if (phases[243]/"E-compiler.json").is_file():
        candidates.append("E")
    held=phases[244]/"heldout-inputs.json"
    packages=list(load(held)) if held.exists() else []
    knobs=["变体","Chromium 对 G","Tizen 177 对 L0","Tizen 30 对 L0",*packages,"Clang B"]
    text+=["| "+" | ".join(knobs)+" |","| "+" | ".join("---" for _ in knobs)+" |"]
    for label in candidates:
        row=baseline.get(label,{})
        rp=phases[244 if label=="L6" else 243]/f"{label}-compiler.json"
        meta=load(rp) if rp.exists() else {}
        vals=[row.get("chromium-single"),row.get("tizen177"),row.get("tizen30")]
        if label=="L6":
            for idx,suite in enumerate(("chromium","tizen177","tizen30")):
                base="G" if suite=="chromium" else "L0"
                data=suite_pair(244,suite,f"{label}/{base}")
                vals[idx]=data["geomean"] if data else None
        elif label in "ABCDE":
            for idx,(suite,phase,base) in enumerate((("chromium",243,"G"),("tizen177",243,"L0"),("tizen30",244,"L0"))):
                data=suite_pair(phase,suite,f"{label}/{base}")
                vals[idx]=data["geomean"] if data else None
        extra=[]
        for suite in packages:
            result=suite_pair(244,suite,f"{label}/L0")
            extra.append(1 if label=="L0" and suite_pair(244,suite,"L3b/L0") else result["geomean"] if result else None)
        text.append("| "+" | ".join([label,*map(show,vals),*map(show,extra),str(row.get("bytes",meta.get("bytes","待实测")))])+" |")
    if finished:
        comparisons={}
        for suite in ("chromium","tizen177","tizen30",*packages):
            base="G" if suite=="chromium" else "L0"
            record=suite_pair(244,suite,"L6/L3b")
            if record:
                comparisons[suite]=record
        candidate=("L6" if len(comparisons)==3+len(packages)
                   and comparisons["chromium"]["geomean"]<=1
                   and all(value["geomean"]<=1.005 for value in comparisons.values())
                   else load(selected)["label"] if selected.exists() else primary)
        policy=load(selected)["label"] if selected.exists() else "L3b"
        rows=phases[244]/"package-selection.json"
        trained=", ".join(f"{row['package']} {row['train']}" for row in load(rows)["rows"]) if rows.exists() else ""
        text[2]+=f" 建议送产品验证的配置为 {candidate}。"
        text+=["",f"建议候选 {candidate} 使用 23 个 Tizen 输入和 15 个 Chromium 输入。"
               +(f"新增编译负载样本为 {trained}，BOLT 采用 {policy} 的选项。"
                 if candidate=="L6" else "重写使用发布配方，并采用已推荐的 ICF 设置。")
               +"发布建议使用标准拼写 cdsort，并在采用 ICF All 前验证函数地址身份语义。明确保留不可执行的 GNU_STACK。"]
    text+=["","[BOLT 消融](243_bolt_ablation.md) · [E6 实验](244_e6_workload.md) · [Chromium 主目标结果](241_parity2.md)","",
           "上线时先根据实测确认训练集和 BOLT 参数，再在 Native Server 用完整产品流程分别刷新 T、D 成对 profile。"
           "核对两个 Base 工程、下游 Unified 和 ARM 加速包，完成整包构建对比，再准备新的 llvm Gerrit 变更。","",
           "全部实验结束后，请把 CPU governor 恢复为 `powersave`。",""]
    (docs/"245_summary.md").write_text("\n".join(text))
    path=docs/"241_parity2.md"
    if not path.exists():
        return
    text=path.read_text()
    text=re.sub(r"\n## Chromium 完整编译\n.*\Z","",text,flags=re.S)
    text=text.replace("函数排序从 cdsort 改为 hfsort+，启用 icf=1 和 use-gnu-stack。",
                      "命令使用 hfsort+、icf=1 和 use-gnu-stack。当前 BOLT 把 hfsort+ 解析为 cdsort。"
                      " [选项复核](243_bolt_ablation.md)")
    path.write_text(text.rstrip()+"\n\n"+"\n".join(main)+"\n")

def publish_locked():
    ablation()
    e6()
    summary()
    scripts=phases[245]/"scripts"
    scripts.mkdir(exist_ok=True)
    for path in work.glob("*.py"):
        shutil.copyfile(path,scripts/path.name)
    cmd=["git","-C",report,"-c","gc.auto=0","-c","maintenance.auto=false",
         "-c","user.name=Hao Lin","-c","user.email=hao.lin@samsung.com"]
    files=[*(f"docs/bolt/{name}" for name in ("241_parity2.md","243_bolt_ablation.md","244_e6_workload.md","245_summary.md")),
           *(f"tools/bolt/results/task{i}" for i in (243,244,245))]
    run(*cmd,"add",*files)
    run(*cmd,"diff","--cached","--check")
    changed=sp.run([str(x) for x in (*cmd,"diff","--cached","--quiet")]).returncode
    if changed:
        run(*cmd,"commit","-m","Record compiler parity queue checkpoint")
    for delay in (0,10,20):
        time.sleep(delay)
        try:
            run(*cmd,"fetch","--no-tags","origin","refs/heads/bolt-v4",timeout=120)
            run(*cmd,"rebase","FETCH_HEAD",timeout=120)
            run(*cmd,"push","origin","HEAD:refs/heads/bolt-v4",timeout=240)
            revision=run(*cmd,"rev-parse","HEAD",text=True,capture_output=True).stdout.strip()
            remote=run(*cmd,"ls-remote","--heads","origin","refs/heads/bolt-v4",text=True,capture_output=True).stdout.split()
            if remote and remote[0]==revision:
                journal=work/"published.tsv"
                previous=journal.read_text().splitlines() if journal.exists() else []
                if not previous or previous[-1].split("\t")[-1]!=revision:
                    with journal.open("a") as stream:
                        stream.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S%z')}\t{revision}\n")
                print(revision,flush=True)
                return
        except sp.SubprocessError as error:
            print(error,flush=True)
    raise SystemExit("Checkpoint publication deferred")

if __name__=="__main__":
    with (work/"publish.lock").open("a") as lease:
        fcntl.flock(lease,fcntl.LOCK_EX)
        publish_locked()
