from acquire import DATA,OUT,git
from pathlib import Path
from collections import Counter
import csv,json,runpy,re
lib=runpy.run_path('scripts/g2-summary.py')
rows=lib['rows'];data=lib['data'];stats=lib['stats']()
s=data('symbols');lay=data('layouts');head=rows('headers')
ref={(r['header'],r['mode']):r['result'] for r in head if r['tree']=='R'}
tags=['L1F','L2F']
summary={}
for t in tags:
 h=[r for r in head if r['tree']==t]
 add=[r for r in rows('new-diagnostics') if r['tree']==t]
 m=[r for r in rows('series') if r['layer']==t[:2].lower()]
 v=rows('testsuite-'+t)
 summary[t]=dict(patches=len(m),tree=git('rev-parse','refs/verify/g2-'+t[:2].lower()+'^{tree}').strip(),direct=Counter(r['status'] for r in v),new_failures=[r['path'] for r in v if r['status']=='FAIL'],new_header_failures=[r for r in h if r['result']=='FAIL' and ref.get((r['header'],r['mode']))!='FAIL'],warnings=sum(int(r['count']) for r in add if 'warning:' in r['diagnostic']),internal_error_delta=sum(int(r['new_errors']) for r in h),exports_added=len(s['delta'][t]['exports_added']),exports_removed=len(s['delta'][t]['exports_removed']))
assert all(not v['new_failures'] for v in summary.values())
base=Counter(r['是否适用'] for r in rows('followups'))
g=rows('case-pairs')
r=rows('release-comparison')
doc=f"""# GCC 14.2 libstdc++ 维护回移 v2

## 结论

两个系列共 106 个补丁。分别从干净的 0d24f8c06f5 工作树用 git am 应用第一层及两层串联，逐提交比对树对象和作者均一致。原 stage1 为 b734d4ddaf2。E3 子集、两架构布局和符号检查通过。发布分支整组选测仍有失败，暂不作全量验收通过结论。真实构建独立记录在 246h 报告。

| 项目 | L1F | L2F |
|---|---:|---:|
| 补丁 | 29 | 77 |
| 导出增加 / 删除 | {summary['L1F']['exports_added']} / {summary['L1F']['exports_removed']} | {summary['L2F']['exports_added']} / {summary['L2F']['exports_removed']} |
| g-cases 及集成用例 PASS | 30 | 38 |
| 本层测试文件 PASS | 44 | 79 |
| 已有专项 PASS | 13 | 13 |
| 语言模式与混合 ASan PASS | 14 | 14 |
| 稳定排序混合链接 PASS | 8 | 8 |
"""
for kind in ['PASS','R-FAIL','MISSING','FAIL']:
 doc+=f"| E3 {kind} | "+' | '.join(str(summary[t]['direct'][kind]) for t in tags)+' |\n'
doc+=f"""
## 候选判断

g2-followups.tsv 共 {sum(base.values())} 行，其中 {base['YES']} 项适用，{base['NOT-APPLICABLE']} 项不适用。等价发布分支编号并列。g2-sweep.tsv 记录从 2024 年起在三个固定分支头对相关文件执行 git log -G 的结果，g2-upstream-refs.txt 依次为 gcc-15、gcc-16、master。补扫包括 PR117686、deque 新路径未使用的变量、mdspan 依赖模板名与动态区间等。重复实现按代码核对。PR125981 仅取测试，旧比较器适配器本来就返回 bool。哈希修复限于跨表相等比较，旧 merge 已按仿函数状态判断。

第一层保留前五项的次序。0003 与 5f44b1776e7 的稳定 patch-id 相同并保留作者及 90389.cc，0006 单列范围插入。0004 在 C++17/20 也会改变迭代器推导，原 allocator 可能不再匹配，mapped 引用将推导为值。第二层移除重复 PR90389、位向量转发和插入返回值补丁。0040 把 0bcb57a2294 的调用与辅助函数合在一起，0053 同时更新 stable_partition。0061 为移动代理提供后备构造，0065 单独处理字符步长。0069 包含 P3567R2 及赋值、交换修正。

## 验证和边界

* g2-am-*.tsv、g2-series.tsv 和 g2-overlay-*.json 分别给出应用树、邮件摘要和头文件映射。测试最终采用新工作树。首次发现的 mdspan 重复测试及两个 move 测试的未定义迭代器操作已在导出前后复核，并对修订邮件重跑中间编译、回归、用例与 E3。修订只涉及三个测试文件，库头文件相同。
* 中间态按修改文件对应的公开头逐一编译，私有实现由拥有它的公开头实例化。GNU++98/11/17/20/23 合计 695 次，678 次成功，另 17 次为 C++98 引入 C++11 专有头触发的规定拒绝，R 逐项同样拒绝，见 g2-legacy-gates.tsv。若要求每条编译命令退出零，此条件未满足。
* g2-headers.tsv 用 -Wall -Wextra -Wpedantic -Wsystem-headers 在严格 C++20/23/26 直接包含受影响头及其公开入口。R 和两层各有 59 个既有失败，含依赖包含顺序的私有实现。两层相对 R 新失败均为零。g2-new-diagnostics.tsv 对同一入口及模式按文件名、级别、消息计多重集差异，逐条列出新增警告和已失败私有头内诊断变化。L1F / L2F 新警告分别为 {summary['L1F']['warnings']} / {summary['L2F']['warnings']} 次，已有失败中的额外错误诊断为 {summary['L1F']['internal_error_delta']} / {summary['L2F']['internal_error_delta']} 次，不能据此声称所有私有头独立编译通过。
* g2-symbols.json 以 R 编译器重放 {s['comparably_compiled']}/{s['selected']} 个翻译单元，GNU ld 应用版本脚本。g2-layouts.json 在 x86_64 及 qemu-arm 的 armv7l 下对比 C++17/23 DWARF 的 18 项既有类型，另将 5 个新增类型与 S1 比较，16 组一致。g2-mixed-*.tsv 检查两种链接顺序及有无缓冲区。g2-added-regressions.json 的 108 项包含预期负例。
* g2-case-pairs.tsv 记录 {sum(x['before']=='FAIL' and x['after']=='PASS' for x in g)} 次 FAIL 到 PASS 和 {sum(x['before']=='PASS' for x in g)} 次原已通过的对照。H7 使用原来损坏的中间态，H10 另查死代码。G7、G12 直接取对应源码树测试。G13 没有单独的已交付源码或基线记录，独立复现为 UNVERIFIED。提交元数据、完整上游差异和测试存在性另查，未把原已通过项算成复现。
* R7 属于既有问题。experimental/socket 的 basic_socket_acceptor::close(error_code&) 使用 __base::_close，基类公开方法名是 close。R、L1F、L2F 均拒绝该实例化，该文件没有变动。R5 为应被拒绝的诊断保护探针。R9 显式旧分配器失败符合推导变化。R1 在第一层尚无直接 ranges 实现，第二层含移动型 flat 探针通过。
* E3 是直接编译和执行，R-FAIL 为 R 对照同样失败，MISSING 为目标前提限制。负例仅核对拒绝，DejaGnu 精确诊断 UNVERIFIED。g2-logs 下的压缩包包含原始输出，早期未完成应用时的尝试和修订前记录均不作为最终结果。

## 发布分支测试

| 分支 | 树 | 首跑 PASS | 兼容测试工具后 PASS | 仍 FAIL |
|---|---|---:|---:|---:|
"""
for b,t in [('gcc15','L1F'),('gcc15','L2F'),('gcc16','L2F')]:
 a=[x for x in r if x['branch']==b and x['tree']==t]
 doc+=f"| {b} | {t} | {sum(x['initial']=='PASS' for x in a)} | {sum(x['result']=='PASS' for x in a)} | {sum(x['result']=='FAIL' for x in a)} |\n"
doc+="""
g2-release-comparison.tsv 分列原始执行、替换测试工具头、适配 stdexcept_throw.h 依赖、旧层对照和更改预期后的结果。后者不计入 PASS。gcc-15 四个 map 测试仍要求 const mapped 类型，另有两个 fancy pointer 实例化不受旧链表和树支持。第一层缺四个 flat 容器，第二层两个测试要求 202207L 而 P3567R2 提供 202511L。只替换推导及宏预期的 4 / 6 项均通过。gcc-16 的新测试工具引用本树没有的 bits/stdexcept_throw.h，使用本地 util 或兼容声明重试。仍失败的项目涉及较新标准库设施、mdspan 扩展和算法；逐项归因及完整上游原样兼容性 UNVERIFIED。未将发布分支失败并入 E3 既有失败计数。

两个英文问题草稿仅保存在 g2-draft-*.md。三个架构 Base、Unified 含 llvm 的完整 QB 和完整 libstdc++ make check 均 UNVERIFIED。

## 补丁顺序

| 层 | 序号 | 标题 |
|---|---:|---|
"""
for a in rows('series'):doc+='| '+a['layer'].upper()+' | '+a['index'].zfill(4)+' | '+a['subject'].replace('|','\\|').replace('<','&lt;')+' |\n'
(OUT/'g2-acceptance.json').write_text(json.dumps(dict(results=summary,checks=stats,full_acceptance='UNVERIFIED',release_tests='PARTIAL'),indent=2)+'\n')
(OUT.parents[3]/'docs/bolt/246g2_backports.md').write_text(doc)
