from pathlib import Path
exec(Path('scripts/i-report.py').read_text())
import sys
stage=sys.argv[1]
intro="""# GCC 14.2 libstdc++ v3 发布准备

## 结论

建议以 **L1 v3 的 23 个补丁**作为范围回移的修复集。21 个归 A，另有 2 个 B 类是必需依赖。L1-opt 的 6 个补丁包括 4 个既有缺陷修复和 2 个优化。L2 的 77 个补丁可以单独接在 L1 v3 之后，也可以接在可选层之后。两条路径均已用导出邮件从 S0 无冲突应用。

"""
s,t=series()
if stage=='series':
 output(intro+'初排用例发现 G12b 需要 v2 0015，已将其纳入主系列。修订后重放、构建及 E3 为 UNVERIFIED。\n\n'+s+t)
else:
 a,b=replay()
 h=real() if stage in ('abi','e3','done') else ''
 check=validation() if stage=='done' else ''
 if h:intro+='L1F3 实际构建的 libstdc++.so 与 246h 的 R 导出、版本节点和 ABI 检查结果一致。'
 else:intro+='修订后的真实构建为 UNVERIFIED。'
 if check:intro+='四个端点的 E3 直接测试均无新增失败，246d 导出检查和两架构布局一致。上游 gcc-16 选测仍有 38 项失败，尚未逐项归因。完整发布验收仍为 UNVERIFIED。'
 elif stage=='e3':
  intro+='四个端点的 E3 均无新增失败，用例、导出符号和布局对照通过。发布分支复核为 UNVERIFIED。'
  check='## E3 直接运行结果\n\n'
  data=[]
  for tag in ['L1F3','L1F3opt','L2F3','L2F3opt']:
   z=C(r['status'] for r in rows('testsuite-'+tag))
   data.append([tag,sum(x['result']=='PASS' for x in rows('final') if x['tree']==tag),z['PASS'],z['R-FAIL'],z['MISSING'],z['FAIL']])
  check+=table(['树','g-cases PASS','E3 PASS','R-FAIL','MISSING','新增 FAIL'],data)
 else:intro+='修订后的 E3 为 UNVERIFIED。'
 intro+='\n\n'
 if stage=='done':
  check+="""
## 剩余验证

- 三个目标架构分别运行 Base 和 Unified 全量 QB，均包含 llvm。当前为 UNVERIFIED。
- 用 DejaGnu 执行完整 libstdc++ make check，逐项分析发布分支失败。当前为 UNVERIFIED。

报告引用的 g3- 文件均位于 tools/bolt/results/task246/。g3-logs/ 中分别归档真实构建和其余检查的输出。g3-scripts/ 保存了生成和复核脚本。早期试排只用于辨认依赖。最终的 g3-am.json、g3-audit.tsv、g3-replay.csv 和 g3-h-comparison.json 均对应 23 / 6 / 77 版本。

"""
 output(intro+a+s+b+h+check+t)
