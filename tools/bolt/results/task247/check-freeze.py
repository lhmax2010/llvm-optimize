import json,os,csv,subprocess as sp,re
from pathlib import Path
o=Path(os.environ['O']); repo=Path(os.environ['R']);q=Path(os.environ['ROOT'])/'task246/report/tools/bolt/results/task246'
def read(p):return json.loads(p.read_text())
rev=(o/'freeze-revision.txt').read_text().strip()
previous=sp.check_output(['git','rev-parse',rev+'^'],cwd=repo,text=True).strip()
assert previous=='a7d41c9a0dfeabfb9fce955d9f86f5460e9af4fe'
assert len(list((q/'g4-patches').glob('*/*.patch')))==107
assert all(row.endswith(' 0') for row in (q/'l-steps.txt').read_text().splitlines())
assert read(q/'l-h-comparison.json')['L1F4']['abi_same_as_R']
p=q.relative_to(q.parents[3])/'state.json'
state=read(repo/p)
state['246l']={'status':'done','commit':previous,'evidence':'l-steps.txt, l-acceptance.json, l-h-comparison.json'}
(repo/p).write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n')
r=read(o/'header-precheck.json')['results']
before=read(q/'replay-summary.json')
orig={a['group']:a for a in csv.DictReader((q/'l-replay.csv').open()) if a['baseline']=='R'}
for k,group in [('R','R'),('S0','candidate1'),('S2','candidate2')]:
 x=r[group]
 if k!='S2':
  assert all(x[f]==int(orig[k][f]) for f in ['common_functions','changed_functions','changed_weight','comparable_weight','full_D_weight'])
  assert x['pgo_mismatch_unique']==int(orig[k]['pgo_unique'])
 else:
  assert x['common_functions']==before['common_machine_names_by_TU'] and x['changed_weight']==before['changing_branch_weight'] and x['changed_functions']==before['changed_functions_by_TU'] and x['comparable_weight']==before['scored_branch_weight']
  assert x['pgo_mismatch_unique']==before['results'][k]['mismatch_unique'] and x['changed_share_full_D']==before['changed_share_full_D_fdata']
 assert x['tus']==60
log=(o/'logs/tests-final.log').read_text()
assert re.search('Ran 163 tests',log) and log.rstrip().endswith('OK')
body=f"""# LLVM PGO/BOLT 维护流程冻结

冻结提交 `{rev}`。以已合入的 Batch 2 为发布基线，保留 23 行训练输入顺序、T/D 独立配对、BOLT 优化参数和 5% 上限。没有切换 ICF 或替换发布 profile。同期从前序交付 {previous} 及已完成的验收记录补记 246l 的 done 状态。

## 改动与测试

- 快照校验加入 libstdc++-devel.x86_64。根据固定 primary 元数据取 NVR，逐个文件计算提取后的头目录 SHA-256。即使 NVR 未变，头内容或相对路径改变仍触发刷新。旧缓存需重新准备完整的宿主头。
- G7 在原重写调用中启用 -report-stale 诊断。工具退出失败或比值不合格时，同一构建日志打印 N、S、U、R、S/N 和最多 200 个函数。保留 rewrite.txt 和 bolt-failure.log。诊断不放宽门禁。缺少可信计数时标为 UNKNOWN。
- 新增 scripts/header_precheck.py。GCC 或 libstdc++ 有变化时，先按 [维护说明](../workflow/llvm-pgo-bolt-refresh.md) 在 QB 前用新目录或可信任的本地 RPM 执行。变化占可比权重超过 5% 建议刷新。该检查不替代身份和正式门禁。
- skill 原 150 项及新增 13 项全部通过。见 [测试记录](../../tools/bolt/results/task247/logs/tests-final.log)。覆盖固定快照身份、同版本头变化、两种 BOLT 失败路径、清单截断及预检口径。命令示例也通过解析测试。

## 60 个 LLVM 翻译单元复核

三组各重新编译 60 次。R 与 S0 对照 task246/l-replay.csv，S2 对照 task246/replay-summary.json。下列统计逐项一致。S0 用目录，S2 用 libstdc++-devel RPM。详见 [复核结果](../../tools/bolt/results/task247/header-precheck.json)。

| 头文件 | 可比函数 | 变化函数 | 变化分支权重 | 占可比 | 占全 D | PGO 失配唯一名 |
|---|---:|---:|---:|---:|---:|---:|
"""
for k,g in [('R','R'),('S0','candidate1'),('S2','candidate2')]:
 x=r[g]
 body+=f"| {k} | {x['common_functions']} | {x['changed_functions']} | {x['changed_weight']} | {x['changed_share_comparable']:.5%} | {x['changed_share_full_D']:.5%} | {x['pgo_mismatch_unique']} |\n"
body+="""
## 1 月产品化待办

1. 结合 245 的 B/E 对照与 247 的 E6 验收选定候选，更新训练集和 BOLT 选项。候选范围见工作流的 Pending candidate (January)。
2. 先修好 lhmax2025 的 SSH 密钥，再在 Native Server 分别生成 T、D 两套 PGO 和 BOLT profile。
3. 完成 Base、Unified、ARM accel 的 QB 和包构建对比，再准备新的 llvm Gerrit 改动。
4. GCC from_range 层合入后，在新 libstdc++ 环境重跑预检并重新生成两对 profile。

## 需要用户处理的事项

- 所有实验结束后，确认其他项目也已停止计时，再用 `sudo cpupower frequency-set -g powersave` 恢复 CPU governor。可用 `cat /sys/devices/system/cpu/cpufreq/policy*/scaling_governor` 复核。
- 删除 Gerrit 上的 `sandbox/lhmax2025/chromium-timing-20261215` 分支。本任务未在 Gerrit 执行写操作。
"""
(repo/'docs/bolt/247_workflow_freeze.md').write_text(body)
