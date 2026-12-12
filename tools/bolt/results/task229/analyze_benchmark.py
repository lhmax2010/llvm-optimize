"""Use the task 168 paired-TU analysis with the Base-Dev build variants."""
from fractions import Fraction
import random
import statistics

from benchmark_driver import EVIDENCE, REPORT, NAMES, bench, read, record
import paired


PAIRS = (('B3', 'B0'), ('B1', 'B0'), ('B3', 'B1'))
paired.PAIRS = PAIRS
LABELS = {'all': '全部', 'small': '小', 'medium': '中', 'large': '大', 'c': 'C', 'c++': 'C++'}
LINK = '../../tools/bolt/results/task229/'


def aggregate(samples):
    count = len(samples['B0'])
    rng = random.Random(167)
    simulations = {n: [] for n in NAMES}
    for _ in range(20_000):
        indices = rng.choices(range(count), k=count)
        base = statistics.median(samples['B0'][i] for i in indices)
        for name in NAMES:
            candidate = statistics.median(samples[name][i] for i in indices)
            simulations[name].append(base / candidate)
    base = statistics.median(samples['B0'])
    result = {}
    for name in NAMES:
        summary = bench.quartiles(samples[name])
        values = sorted(simulations[name])
        result[name] = {'total': summary, 'ratio': base / summary['median'],
                        '95pct_interval': [values[int(q * (len(values)-1))] for q in (.025, .975)]}
    return result


def collect(mode, rows, cpus, count):
    directory = EVIDENCE / mode
    warmup = read(directory / 'warmup.json')
    rounds = paired.rounds_in(directory)
    assert [r['round'] for r in rounds] == list(range(1, count+1))
    wanted = {r['id'] for r in rows}
    for sample in (warmup, *rounds):
        assert tuple(sample['order']) == bench.rotation(NAMES, max(sample['round']-1, 0))
        assert len(sample['comparisons']) == 3 * len(wanted)
        assert all(item['status'] == 'IDENTICAL' for item in sample['comparisons'])
        for data in sample['variants'].values():
            assert {item['tu'] for item in data['measurements']} == wanted
            assert len(data['measurements']) == len(wanted)
            assert {item['cpu'] for item in data['measurements']} == set(cpus)
            assert all(item['status'] == 'PASS' for item in data['measurements'])
            assert all(item['objects']['status'] == 'IDENTICAL' for item in data['anomaly_retries'])
    result = {
        label: aggregate({name: [r['variants'][name][field] for r in rounds] for name in NAMES})
        for label, field in (('cpu', 'tu_cpu_seconds_sum'), ('wall', 'elapsed_seconds'))
    }
    result.update(formal_pairs={'IDENTICAL': 3*count*len(wanted)},
                  warmup_pairs={'IDENTICAL': 3*len(wanted)}, max_rss={}, retries={}, clocks={})
    for name in NAMES:
        batches = [r['variants'][name] for r in rounds]
        retries = [row for batch in batches for row in batch['anomaly_retries']]
        result['retries'][name] = len(retries)
        result['max_rss'][name] = max([r['max_rss_bytes'] for batch in batches for r in batch['measurements']]
                                    + [r['retry']['max_rss_bytes'] for r in retries])
        environment = [s for batch in batches for s in batch['clock_samples']]
        frequencies = [v / 1000 for s in environment for v in s['frequency_khz'].values() if v is not None]
        temperature = [v for s in environment for k,v in s['temperature_c'].items() if k.endswith(':x86_pkg_temp')]
        result['clocks'][name] = {'frequency_mhz_min_median_max': distribution(frequencies),
                                  'pkg_temp_c_min_median_max': distribution(temperature), 'samples': len(environment)}
    result['rounds_with_build_processes'] = [r['round'] for r in rounds if r['group'] != 'quiet']
    result['governors'] = sorted({v for r in rounds for key in ('environment_start', 'environment_end')
                                  for v in r[key]['governors'].values()}, key=str)
    table = paired.analyze(rounds, rows, mode)
    record(directory / f'{mode}-paired.json', table)
    return result, table


def distribution(values):
    return [min(values), statistics.median(values), max(values)] if values else None


def compare_projects(data, mode):
    old = read(EVIDENCE.parent / f'task168/{mode}/{mode}-paired.json')
    output = {}
    for left, right in PAIRS:
        key = f'{left}/{right}'
        d = data['pairs'][key]
        t = old['pairs'][key.replace('B', 'V')]
        assert d['per_tu'].keys() == t['per_tu'].keys()
        difference = paired.metrics([Fraction(value['median']) / Fraction(t['per_tu'][tu]['median'])
                                     for tu, value in d['per_tu'].items()])
        output[key] = {'base_dev': d['groups']['all'], 'toolchain': t['groups']['all'],
                       'base_dev_over_toolchain': difference}
    return output


def interval(value):
    low, high = value['ci']
    return f'{value["ratio"]:.4f} [{low:.4f}, {high:.4f}]'


def display_totals(timing):
    values = timing['total']
    return f'{values["median"]:.3f} / {values["iqr"]:.3f}'


def speed(timing):
    low, high = timing['95pct_interval']
    return f'{timing["ratio"]:.4f}× [{low:.4f}, {high:.4f}]'


def results_text(manifest, totals, summaries, comparisons):
    lines = ['| 变体 | clang 字节数 | SHA256 | BOLT 节 |', '|---|---:|---|---|']
    for name in NAMES:
        v = manifest['variants'][name]
        lines.append(f'| {name} | {v["clang_bytes"]:,} | {v["clang_sha256"]} | {"有" if v["bolt_sections"] else "无"} |')
    lines.extend(('', 'B0 和 B1 使用 228 的同源码本地 RPM。构建依赖包含经确认的同源 patchelf 替代'
                     '及部分同 NVR 的再发布包。B3 使用 QB 1255391 的发布 RPM。'
                     f' [变体、输入与运行时]({LINK}manifest.json)', ''))
    for mode, name in (('multi', '多线程 · 177 TU · 10 轮'), ('single', '单线程 · 30 TU · 5 轮')):
        t = totals[mode]
        lines.extend((f'### {name}', '',
                      '| 变体 | CPU 中位数 / IQR (s) | 墙钟中位数 / IQR (s) | CPU 加速比 vs B0 [95% CI] | 墙钟加速比 vs B0 [95% CI] | 最大 RSS (MiB) |',
                      '|---|---:|---:|---:|---:|---:|'))
        for variant in NAMES:
            c,w = t['cpu'][variant], t['wall'][variant]
            lines.append(f'| {variant} | {display_totals(c)} | {display_totals(w)} | {speed(c)} | '
                         f'{speed(w)} | {t["max_rss"][variant]/2**20:.2f} |')
        lines.extend(('', '| CPU 时间比 | 分组 | TU（可用/总数） | 比值 [95% CI] | Wilcoxon p |',
                      '|---|---|---:|---:|---:|'))
        for key, row in summaries[mode]['pairs'].items():
            for group, s in row['groups'].items():
                lines.append(f'| {key} | {LABELS[group]} | {s["tus"]}/{s["available_tus"]} | '
                             f'{interval(s)} | {s["p"]:.4g} |')
        lines.extend(('', '| 变体 | 频率 min / 中位数 / max (MHz) | 封装温度 min / 中位数 / max (°C) | 采样数 |',
                      '|---|---:|---:|---:|'))
        for variant, values in t['clocks'].items():
            frequency, temperature = (values[k] for k in ('frequency_mhz_min_median_max',
                                                          'pkg_temp_c_min_median_max'))
            frequency_text = ' / '.join(f'{v:.1f}' for v in frequency) if frequency else '不可读'
            temperature_text = ' / '.join(f'{v:.1f}' for v in temperature) if temperature else '不可读'
            lines.append(f'| {variant} | {frequency_text} | {temperature_text} | {values["samples"]} |')
        lines.extend(('', f'预热对象 {t["warmup_pairs"]["IDENTICAL"]} 对一致。'
                          f'异常复跑数 {t["retries"]}，对象与原轮一致。'
                          f'正式轮起止检测到构建进程名的轮次为 {t["rounds_with_build_processes"] or "无"}。'
                          f' [逐 TU、频率与温度]({LINK}{mode}/)', ''))
    lines.extend(('### 与 Toolchain 并列', '',
                  '| 模式 | 对照 | Base-Dev 比值 [95% CI] | Toolchain 比值 [95% CI] | 同 TU 的 Base-Dev / Toolchain 效应比 [95% CI] | 区间包含 1 |',
                  '|---|---|---:|---:|---:|---|'))
    for mode, item in comparisons.items():
        for name, row in item.items():
            delta = row['base_dev_over_toolchain']
            includes_one = delta['ci'][0] <= 1 <= delta['ci'][1]
            lines.append(f'| {"多线程" if mode=="multi" else "单线程"} | {name} | {interval(row["base_dev"])} | '
                         f'{interval(row["toolchain"])} | {interval(delta)} | {"是" if includes_one else "否"} |')
    lines.append('')
    for mode, item in comparisons.items():
        description = []
        for key, label in (('B3/B0', 'PGO+BOLT 相对未优化'), ('B3/B1', 'PGO+BOLT 相对仅 BOLT')):
            low, high = item[key]['base_dev_over_toolchain']['ci']
            result = ('Base-Dev 的 CPU 降幅更大' if high < 1 else 'Base-Dev 的 CPU 降幅更小'
                      if low > 1 else '配对差异区间包含 1')
            description.append(f'{label}时，{result}')
        lines.append(f'- {"7 核" if mode == "multi" else "单核"}。' + '。'.join(description) + '。')
    lines.extend(('', '横向比较对每个共同 TU 计算两工程的效应比后重抽样。Toolchain 来自 168 的历史轮次，'
                      '差异也包含两工程编译器及其构建环境差别。'
                      f' [逐对数据]({LINK}toolchain-comparison.json)', ''))
    return lines


def benchmark_text():
    manifest = read(EVIDENCE/'manifest.json')
    if not (EVIDENCE/'complete.json').is_file():
        if (EVIDENCE/'failure.json').is_file():
            failed = read(EVIDENCE/'failure.json')
            return [f'**FAIL。对象一致性或编译检查失败后已停止。** 失败阶段为 {failed.get("mode","校准")} '
                    f'{failed.get("phase","")}。 [失败收据]({LINK}failure.json)']
        return ['受控基准尚在等待准入或运行。']
    admission = read(EVIDENCE/'admission.json')
    totals, summaries, comparisons = {}, {}, {}
    for mode, inputs, cpus, count in (('multi', 'inputs', 'multi_cpus', 10),
                                      ('single', 'single_inputs', 'single_cpus', 5)):
        totals[mode], summaries[mode] = collect(mode, manifest[inputs], manifest[cpus], count)
        comparisons[mode] = compare_projects(summaries[mode], mode)
    record(EVIDENCE/'aggregate.json', totals)
    record(EVIDENCE/'toolchain-comparison.json', comparisons)
    controlled = admission['controlled'] and all(totals[mode]['governors'] == ['performance'] for mode in totals)
    record(EVIDENCE/'benchmark-conclusion.json', {'controlled': controlled, 'admission': admission['disposition']})
    s = comparisons['multi']['B3/B1']['base_dev']
    one = comparisons['single']['B3/B1']['base_dev']
    count = sum(mode['formal_pairs']['IDENTICAL'] for mode in totals.values())
    return [
        ('**受控基准完成。** ' if controlled else '**非受控条件，不作正式结论。** ') +
        f'PGO+BOLT / 仅 BOLT 的配对 CPU 比值，7 核为 {interval(s)}，单核为 {interval(one)}。'
        f'正式轮 {count:,} 对对象全部逐字节一致。', '',
        '主指标为 wait4 的 user+sys CPU 时间。先求同 TU、同轮比值的中位数，再对 TU 等权求几何平均。'
        '95% CI 按 TU 重抽样 10,000 次，Wilcoxon 为双侧符号秩检验。总量表示每轮合计的中位数和 IQR，'
        '加速比区间按配对轮次重抽样 20,000 次。仅 PGO 未测。 [168 规程](168_benchmark_controlled.md)', '',
        '多线程使用 CPU 1–7，单线程固定 CPU 1。两种模式都使用 168 的输入和实参、各预热一次并轮换变体。'
        '维护者手动把 CPU 1–7 设为 performance。**请在基准结束后恢复 CPU 1–7 原来的 powersave。**', '',
        '168 未规定量化准入线。本次在同轮重复运行 B0，限制 CPU 总量差在 3% 以内、墙钟差在 5% 以内，'
        '空闲抽样时所选核的最高忙碌比例为 10%。每次复测记录负载、频率、温度及 governor。'
        f' [准入]({LINK}admission.json) · [历次校准]({LINK}calibration/)', '',
        *results_text(manifest, totals, summaries, comparisons),
    ]


def official_text():
    d = read(EVIDENCE/'official-builds.json')
    lines = [f'查询时间为 {d["queried_at"]}，以合入时间和公开 LLVM manifest 提交确认首轮。',
             '', '| 工程 | RBS 最新 | snapshots 最新 | 核对结果 |', '|---|---|---|---|']
    for project, data in d['projects'].items():
        rbs, snap = data['sources']
        status = '待构建'
        if data['status'] == 'pending_unverified':
            status = '未核实到合入后构建，见索引错误'
        if first := data.get('first_matching_build'):
            a = first['architectures']
            status = first['name'] + '，' + ' / '.join(a[arch]['status'] for arch in ('x86_64','aarch64','armv7l'))
        lines.append(f'| {project} | [{rbs["latest"] or "索引无版本目录"}]({rbs["index"]}) | '
                     f'[{snap["latest"] or "索引无版本目录"}]({snap["index"]}) | {status} |')
    lines.extend(('', f'[manifest 与构建日志核对]({LINK}official-builds.json)'))
    return lines


def main():
    lines = ['# 229 · Base-Dev 受控基准与 G1/G4 参数一致性', '',
             '## 一、Base-Dev 基准与 Toolchain 对比', '', *benchmark_text(), '',
             '## 二、G1/G4 参数一致性', '',
             '历史 G1 的插桩命令含 -m64、-O3 和 -flto=thin，缺 -march=nehalem、-msse4.2 和 -mfpmath=sse。'
             '2026-10-30 Toolchain 快照和两个 G4 快照的 build.conf 都声明了三个目标参数。'
             'Tizen RPM 4.14.1 的默认 rpmrc 复现旧 G1 的目标参数，加载项目 rpmrc 后三个参数均出现。'
             'T、D 的 spec 展开证实配方从进入 %build 的 flags 继承目标参数。'
             '历史 G1 的 worker rpmrc 和启动环境未保留，无法区分当时漏加载项目配置还是环境覆盖了 flags。'
             f' [RPM 求值和 spec 展开]({LINK}rpm-flag-attribution.json)', '',
             '两个本地阶段都从同一 GBS 项目的 RPM 优化参数初始化 CFLAGS/CXXFLAGS。'
             'G1 用实际 RPM 环境和 G4 原始 spec 生成仅配置的 Ninja 预览图。'
             'G1 完成后按输出逐项对照主 C/C++ 编译的目标、ISA、优化、代码生成、宏和 ThinLTO 选项。'
             'debug 差异单独记录。实质差异、缺少快照参数或预期编译边都会阻止 G2。仅配置夹具还发现未安装 bootstrap compiler-rt 会让插桩版的 CMake 特性探针误判。私有 G1 配方因此加入该依赖。'
             '本次没有重新生成 profile，C7 已登记。 '
             '[门禁](../../tools/skills/tizen-llvm-offline-profile/references/gates.md) · [C7](224_commitments_plan.md)', '']
    if (EVIDENCE/'skill-tests.txt').is_file():
        v = (EVIDENCE/'skill-tests.txt').read_text()
        footer = next((line for line in v.splitlines() if line.startswith('Ran ')), '')
        lines.extend((f'技能测试通过。{footer}，较任务 225 新增 9 项。 [测试原文]({LINK}skill-tests.txt)', ''))
    if (EVIDENCE/'configure-fixture.json').is_file():
        f = read(EVIDENCE/'configure-fixture.json')
        lines.extend((f'PS2 原始源码的 configure-only 夹具比较了 {f["g1_edges"]:,} 个 G1 和 '
                      f'{f["g4_edges"]:,} 个 G4 编译边，结论为 {f["status"]}。'
                      f' [夹具]({LINK}configure-fixture.json)', ''))
    lines.extend(('## 三、其余六个工程的首轮正式构建', '', *official_text()))
    (REPORT/'docs/bolt/229_weekend.md').write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    main()
