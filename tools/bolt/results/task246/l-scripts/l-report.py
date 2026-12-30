from pathlib import Path
from collections import Counter as C
import csv,json,os
from acquire import OUT,DATA,git
def rows(name,ext='tsv'):
 with (OUT/f'l-{name}.{ext}').open() as f:return list(csv.DictReader(f,delimiter='\t' if ext=='tsv' else ','))
def data(k):return json.loads((OUT/f'l-{k}.json').read_text())
def table(cols,records):
 def line(r):return '| '+' | '.join(str(v).replace('|','\\|') for v in r)+' |'
 return '\n'.join([line(cols),line(['---']*len(cols))]+[line(r) for r in records])+'\n\n'
tags=['L1F4','L1F4opt','L2F4','L2F4opt']
def focus():
 f=rows('focus')
 def get(g,t,name=None):
  return [x for x in f if x['tree']==t and x['group']==g and (name is None or x['test']==name)]
 def cnt(g,t,name=None):
  a=get(g,t,name);return str(sum(x['result']=='PASS' for x in a))+'/'+str(len(a))
 def require(g,t,n,ok,name=None):
  z=get(g,t,name);assert len(z)==n and sum(x['result']=='PASS' for x in z)==ok,(g,t,n,ok,name)
 for g,t,n,ok in [('string','v4',24,24),('string','preString',20,0),('string','v3',20,0),('string','R',20,4),('deduction','pre4',12,0),('deduction','map4',12,12),('deduction','v4',12,12),('macro','v4',60,60),('macro','macros9',60,60),('hash','v4',24,24),('hash','S0',12,0),('hash','pre7',12,0),('fill','S0',2,0),('fill','v4',2,2),('vector','v4',5,5)]:require(g,t,n,ok)
 for t in ['R','preString','v3','v4']:
  if t=='R':require('string',t,4,4,'to')
 for t in ['R','v3','withString','v4']:require('deque',t,3,3 if t=='v4' else 0,'two empty insertions')
 for t in ['pre3','pre4','v4']:require('deque',t,1,0 if t=='pre3' else 1,'overloads')
 for t,name in [('pre18','debug-append'),('v3','ASan capacity')]:
  require('vector',t,1,0,name)
  assert get('vector',t,name)[0]['compile_rc']=='0'
  require('vector','vec18',1,1,name)
  require('vector','v4',1,1,name)
 diag=[]
 for h in ['unordered_map','unordered_set']:
  for m in ['11','14']:
   def val(t):
    x,=[x for x in get('diagnostics',t,h) if x['mode']==m];assert x['result']=='PASS';return x['cxx17_warnings']
   assert val('R')==val('v4')
   diag.append([h,m,*map(val,('R','v3','pre8','v4'))])
 text="""## 修订和针对性验证

以下编号均指 L1 v4。除特别标明 v3、R 或 S0 的比较外，补丁前后使用从导出邮件依次应用得到的中间树。l-focus.tsv 按测试、树、模式和标志记录编译、运行退出码及日志索引。表中分数为通过数 / 总数。

### 字符串右值与空区间

**0024** 保留 Jonathan Wakely 的原标题和署名，取 05d3aebe24b（PR119748）中 basic_string.h 的 `_S_copy_range` 和 cow_string.h 的 `from_range` 两处。连续 range 的快速路径还须满足转发后的 `ranges::data` 表达式有效且指针可转为 `const _CharT*`。其余情况遍历具名 range，显式转成字符类型。GCC 14.2 没有 648d5c26e25 引入的迭代器优化，未引入该优化或修改普通迭代器构造。

以下均为 C++23，分别设置 `_GLIBCXX_USE_CXX11_ABI=0/1`，每种 ABI 各跑普通及 `_GLIBCXX_DEBUG`。R 能编译且运行向量转字符串的用例，另四个接口在 R 上不存在。v3 和 0024 前均实际编译失败，v4 全通过。组合测试另有四次通过。

"""
 text+=table(['接口','R','L1 v3','0024 前','L1F4'],[[name,*[cnt('string',t,k) for t in ['R','v3','preString','v4']]] for k,name in [('to','`vector<char> 右值 → ranges::to<string>()`'),('append','`append_range(string("x"))`'),('insert','insert_range'),('assign','assign_range'),('replace','replace_with_range')]])
 text+="""**0025** 从原 L1-opt 0001 移入 b273e25e11c（PR118035），保留原题。前向迭代器距离为零时在搬移元素前返回。`deque<vector<int>>` 在两个不同的中间位置插入空区间，每次比较全部内容。C++11、17、23 在 R、v3 和 0024 之后均为 0/3，在 L1F4 为 3/3。

### 诊断、特性宏与语言模式

**0008** 依照 0935d0d6e6c，删除 emplace_hint 后过早结束作用域的 pop，保留 erase 前的 pop。为初始化列表赋值中的 if constexpr 单独配对 push/pop，正文已更正根因。各头单独使用 `-Wsystem-headers -Wc++17-extensions`，下表为 C++17 扩展警告条数。

"""
 text+=table(['头','C++','R','L1 v3','0008 前','L1F4'],diag)
 text+=f"""**0009** 保留七个容器已有的分配器宏请求，给 vector 和 string 补上同一请求。仅删除 deque、forward_list 和 list 中未消费的 `__glibcxx_want_algorithm_default_value_type`。九个容器头和 memory 各自独立检查 `__cpp_lib_allocator_traits_is_always_equal == 201411L` 且不存在残留请求。覆盖 C++11、14、17、20、23、26。v3 为 {cnt('macro','v3')}，0009 前为 {cnt('macro','pre9')}，0009 后与 L1F4 均为 60/60。旧 G11 要求公共宏不存在，与本轮要求相反。保留原文件，前后对照统一改用随补丁交付的 range-macros.cc。

**0002** 在 120931.cc 恢复 `dg-options "-std=gnu++98"`。普通与调试头在 S0 为 0/2，在 L1F4 为 2/2。

### 推导、向量和哈希表

**0004** 纳入 GCC 16 分支四个 map 的 cons/deduction.cc。两份无序容器测试还需要 LWG 2713 的迭代器对加 allocator 构造，所以从 0022 提前取出 unordered_map、unordered_multimap 及其调试包装的构造重载。0022 保留集合部分及其余分配器测试。四个文件按 C++17、20、23 逐一编译，0004 前 0/12，0004 后及最终 12/12。C++17/20 下显式传旧 pair 分配器可能失配，推导的 mapped 引用变为值。

**0011、0016** 分别说明只采用 e320846fec0 的部分改动。0016 补齐 GCC 15 分支普通和位向量的 assign_range.cc、位向量的 cons/from_range.cc，三个都是 `dg-do run`，C++23 在 v3、v4 均为 3/3。l-upstream-tests.tsv 记录这三份及上述四份推导测试的上游 blob，七份均与固定分支版本一致。

**0018** 在扩容交接旧存储之前加 `_GLIBCXX_ASAN_ANNOTATE_REINIT;`，删除正文中孤立的提交号。以 `-D_GLIBCXX_SANITIZE_VECTOR -fsanitize=address` 运行 asan-append.cc，检查最后一个元素可访问、尾后空闲容量被标毒以及 push_back 后新元素可访问。v3 运行失败，0018 后和 L1F4 通过。debug-append.cc 通过元素上的搬移标记观察拷贝顺序，按下标读取，避免访问失效指针。无 sanitizer 时 0018 之前运行失败，之后通过。v3 已含重叠追加的主体修复，故用该修复之前的中间提交验证这个回归用例。

**0001、0007** 的两份测试均覆盖 unordered_set、unordered_multiset、unordered_map、unordered_multimap。分别验证碰撞键分组及去重、抛出 bad_alloc 后的分配计数。C++11/14/17/20/23/26，含普通和调试模式。前者在 S0 为 0/12，后者在 0007 前为 0/12，最终合计 24/24。**0006** 只补测试。该测试在 0003 之前失败，0003 之后即通过，已在正文解释。

"""
 return text
def profile():
 replay=rows('replay','csv')
 pair={(x['baseline'],x['group']):x for x in replay}
 for a,b in [('S0','L1F4'),('preString','withString'),('withString','L1F4')]:
  x=pair[a,b];assert x['tus']=='60' and all(int(x[k])==0 for k in ['changed_functions','changed_weight','unpaired_functions','pgo_new','pgo_lost'])
 base=pair['S0','L1F4']
 text=f"""## llvm profile 重放

复用 246 的 60 个翻译单元、Clang 22.1.8-3.1 和 D clang.profdata，重放原构建参数。驱动、profile、命令计划均核对 SHA-256。R 用安装头，其余为 SYNTHETIC 替换头。对 0023 后（preString）、0024 后（withString）和 0025 后（L1F4）逐步比较，分离 string 和 deque 的影响。重放期间曾修改随附 ASan 测试的条件编译，复核两轮应用所得的全部候选头相同，专项验收以最终邮件为准。

按翻译单元及规范化函数名取交集，比较 fat ThinLTO 原生对象内屏蔽重定位的函数机器码哈希集合。同名跨翻译单元分别计数。分支权重按 tu-weighted-functions.tsv 关联，两个百分比分别使用共同可评分权重和 D 全部 {int(base['full_D_weight']):,} 的权重作分母。PGO 列为右侧一组的失配唯一函数名数。

"""
 def line(a,b):
  r=pair[a,b]
  return [a,b,*[f"{int(r[k]):,}" for k in ('common_functions','changed_functions','unpaired_functions','comparable_weight','changed_weight')],*[f"{float(r[k]):.6%}" for k in ('changed_share_comparable','changed_share_full_D')],r['pgo_unique']]
 text+=table(['基线','候选','可比函数','变化函数','单边函数','可比权重','变化权重','占可比','占全 D','PGO'],[line(*p) for p in [('R','S0'),('R','L1F4'),('S0','S0F'),('S0','preString'),('preString','withString'),('withString','L1F4'),('S0','L1F4'),('L1F4','L1F4opt')]])
 text+="""主系列对 S0 的变化函数、单边函数、变化权重和失配名增删均为零。两处新增修改分开比较也均为零。可选层仍含改变内联 string 机器码的写入顺序优化，不能把主系列结论外推到可选层。抽样对象不能替代链接后 BOLT profile 匹配检查。详见 l-replay.csv、l-replay-detail.csv 和 l-replay-inputs.json。

"""
 return text

def real():
 h=data('h-comparison')
 u=h['L1F4']
 assert u['abi_same_as_R'] and u['parents_order_equal'] and not any(any(x.values()) for x in u['deltas'].values())
 assert u['abi']['make_check_abi']==u['abi']['compare']==0 and u['abi']['uses_built_lib']
 text="""## 真实构建与 ABI

只构建 L1F4，复用 246h 的 R 动态库和 h-R-{abi,symbols}.json。两边都复核了提交与库文件 SHA-256。沿用 246h 的 x86_64-tizen-linux-gnu 宿主、目标及构建三元组、打包的数学库和 spec 配置，C/C++、非 bootstrap、禁用 multilib，目标为 all-gcc 和 all-target-libstdc++-v3。沿用宿主 glibc、zlib 及 -O2，完整 RPM 环境为 UNVERIFIED。探针经 ldd 确认实际加载新库。

"""
 text+=table(['构建','导出名','带版本条目','版本名','版本节点','make check-abi 退出码','直接检查退出码'],[(k,*[x['counts'][q] for q in ['exports','versioned','versions','nodes']],x['abi']['make_check_abi'],x['abi']['compare']) for k,x in h.items()])
 text+=f"""readelf 读取已定义且可见的动态符号。裸名、含 @ 或 @@ 的条目、类型、绑定、可见性、版本名和版本节点的增加及删除均为 0，父节点顺序一致。结果见 l-h-comparison.json。runtest 状态为 {u['abi']['runtest']}。make 规则可忽略缺少 runtest 的错误，另运行 extract_symvers 并用新编译的 testsuite_abi_check --check-verbose 对照 x86_64 历史基线，退出码与 R 均为 0。没有据此认定完整 DejaGnu 通过。

"""
 return text
def validation():
 tags=['L1F4','L1F4opt','L2F4','L2F4opt']
 res={}; checks={}
 def count(tag,items):
  checks[tag]=C('PASS' if i else 'FAIL' for i in items)
 for t in tags:
  cases=[r for r in rows('case-pairs') if r['tree']==t and r['case']!='H10-source']
  suite=rows('testsuite-'+t)
  sym=data('symbols')['delta'][t]
  res[t]=dict(cases=C(r['after'] for r in cases),transitions=C(r['transition'] for r in cases),outstanding=[r['case']+' C++'+r['mode'] for r in cases if r['after']!='PASS'],E3=C(r['status'] for r in suite),new_failures=[r['path'] for r in suite if r['status']=='FAIL'],export_delta=[len(sym[x]) for x in ('exports_added','exports_removed')])
  count(t+' 稳定排序混合链接',(r['link']==r['run']=='PASS' for r in rows('mixed-'+t)))
 for t in ['L1F4','L2F4']:
  count(t+' 已有专项',(r['status']=='PASS' for r in data('existing-focused') if r['group']==t))
  count(t+' 语言模式与双向混合 ASan',(r['run'] and r['run']['rc']==0 for r in data('modes-and-asan') if r['group']==t))
  count(t+' 新增回归及预期负例',(r['pass']==r['expected'] for r in data('added-regressions') if r['group']==t))
 for k in ['features-L2F4','flat-range-moves']:
  count('L2F4 '+k,(r['run'] and not r['run']['rc'] for r in data(k) if r.get('group','L2F4')=='L2F4'))
 lay=data('layouts')
 count('布局对照',lay['checks'].values())
 count('L2F4opt 新增类型与 S1',(lay['layouts'][f'{arch}-L2F4opt-gnu++23']==lay['layouts'][f'{arch}-S1-gnu++23'] for arch in ('x86_64','armv7l')))
 for t in tags[:3]:
  tests={r['test']:r['result'] for r in rows('regress-'+t) if r['tree']==t}
  tests.update({r['test']:r['result'] for r in rows('retry-regress-'+t)})
  count(t+' 本层回归文件',(v=='PASS' for v in tests.values()))
 text="""## 用例和 E3

L1F4opt 表示 L1F4 加可选系列，L2F4 表示直接在 L1F4 上应用 L2，L2F4opt 表示依次应用 L1、可选系列和 L2。l-before.tsv 与 l-final.tsv 按树记录结果，l-case-pairs.tsv 给出逐项对照。默认基线为 S0F、S1F，G8multi 取 S0，H7 用原损坏中间态。G7、G12 取各树随附测试。另测 R 和 S0 作为对照。H10 的编译探针与源码检查分列，单独检查确认 S1F 中的休眠宏引用在 L2F4 已删除。G13 无独立源码及基线，单独复现为 UNVERIFIED。

"""
 text+=table(['树','用例 PASS','FAIL → PASS','原已 PASS','仍 FAIL','未通过项'],[(t,z['cases']['PASS'],z['transitions']['FIXED'],z['transitions']['CONTROL'],z['cases']['FAIL'],'、'.join(z['outstanding']) or '无') for t,z in res.items()])
 text+="G6b 在 R 已失败。G6b 与 G12b 均需要 v2 0015 的右值转发，完整与精简路径都覆盖了它。G6a 的插入返回值由主系列修复。H5 的分配器构造已随 0004 提供。\n\n"
 text+=table(['树','E3 PASS','R-FAIL','MISSING','新增 FAIL','导出增 / 删'],[(t,*[z['E3'][k] for k in ['PASS','R-FAIL','MISSING','FAIL']],' / '.join(map(str,z['export_delta']))) for t,z in res.items()])
 sym=data('symbols')
 text+=f"""E3 沿用 246e 的直接编译运行集合及本树扩展。R-FAIL 表示 R 也失败，MISSING 表示目标或测试前提不可用。逐文件结果见 l-testsuite-*.tsv。246d 方法固定 R 编译器和打包命令，重放 {sym['comparably_compiled']}/{sym['selected']} 个源文件，再用 GNU ld 施加版本脚本，详见 l-symbols.json。x86_64 与 qemu-arm 下的 armv7l 均从 C++17、23 的 DWARF 读取 18 项既有类型。L2 的 5 项新增类型在 C++23 与 S1 对照，详见 l-layouts.json。

"""
 text+=table(['检查','PASS','FAIL'],[(k,v['PASS'],v['FAIL']) for k,v in checks.items()])
 text+="""各层回归以该层相对父层增改的测试文件为单位，E3 选取可运行文件，其他测试按自身指令编译。混合链接覆盖两个对象顺序、有无临时缓冲区及 C++20/23。R 系列探针退出状态见 l-probes-*.json。R7 是 R 同样存在的 experimental/socket 接口问题，R5 预期编译拒绝，R9 使用旧 pair 分配器会受到推导变化影响。第一层没有第二层的直接 ranges 算法实现。负例精确诊断匹配为 UNVERIFIED。

"""
 inter={x:C(r['result'] for r in rows('intermediate-'+x)) for x in ['l1','l1-opt','l2']}
 gate=rows('legacy-gates')
 text+='### 编译检查\n\n'+table(['系列','中间编译成功','拒绝','R 同样按语言版本拒绝'],[(k,v['PASS'],v['FAIL'],sum(r['layer']==k and r['result']=='PASS' for r in gate)) for k,v in inter.items()])
 text+='逐提交检查改动所对应的公开入口，采用 GNU++98/11/17/20/23。初次脚本把内部实现 bits/cow_string.h 当作独立入口，C++98/11/17/20/23 直接包含时均失败（l-raw-intermediate-l1.tsv）。已按其公开入口 &lt;string&gt; 分别用默认 ABI 和 _GLIBCXX_USE_CXX11_ABI=0 重跑。严格独立包含的原始结果另列，不把私有头直接包含的失败计为公开入口成功。C++98 对 C++11 专有头的拒绝逐项与 R 对照，见 l-legacy-gates.tsv。严格 C++20/23/26 下另以 -Wall -Wextra -Wpedantic -Wsystem-headers 检查独立包含，诊断逐条见 l-new-diagnostics.tsv。既有失败包括依赖包含顺序的内部头。\n\n'
 head=rows('headers')
 old={(r['header'],r['mode']) for r in head if r['tree']=='R' and r['result']=='FAIL'}
 hh=[]
 for t in ['L1F4','L2F4']:
  failed={(r['header'],r['mode']) for r in head if r['tree']==t and r['result']=='FAIL'}
  hh.append([t,len(failed),len(failed-old),sum(int(r['count']) for r in rows('new-diagnostics') if r['tree']==t and 'warning:' in r['diagnostic']),sum(int(r['new_errors']) for r in head if r['tree']==t)])
 text+=table(['树','独立包含失败','新增失败','新增警告次数','错误诊断增量'],hh)
 text+='### 上游发布分支选测\n\n'
 rel=[]
 for b,t in [('gcc15','L1F4'),('gcc15','L2F4'),('gcc16','L2F4')]:
  v=[r for r in rows('release-comparison') if r['branch']==b and r['tree']==t]
  rel.append([b,t,sum(r['initial']=='PASS' for r in v),sum(r['result']=='PASS' for r in v),sum(r['result']=='FAIL' for r in v)])
 text+=table(['分支','树','首轮 PASS','含测试工具适配 PASS','仍 FAIL'],rel)
 text+='沿用 246g2 固定分支快照与选测集合。l-release-comparison.tsv 区分原样、本地测试工具、兼容头、旧层对照和调整预期，调整预期不计入 PASS。gcc-16 仍有失败，尚未逐个归因。flat 容器的特性宏为 202511L，要求恰好 202207L 的旧测试不匹配。C++26 constexpr flat 容器、padded layouts、submdspan 和 mdspan::at 未纳入。发布分支结果与 E3 分开统计。\n\n'
 z=dict(trees=res,checks=checks,headers=hh,intermediate=inter,release=rel,full_QB='UNVERIFIED',full_DejaGnu='UNVERIFIED')
 (OUT/'l-acceptance.json').write_text(json.dumps(z,indent=2,ensure_ascii=False)+'\n')
 assert all(not x['new_failures'] and not any(x['export_delta']) for x in res.values())
 assert all(not v['FAIL'] for v in checks.values())
 assert all(not h[2] for h in hh)
 assert all(r['result']=='PASS' for r in gate)
 assert all(not res[t]['outstanding'] for t in tags)
 assert rel[-1][-1]==38
 return text

def application():
 am=data('am')
 assert [am[t]['count'] for t in tags]==[25,30,102,107]
 text="""## 补丁及应用顺序

英文说明和邮件分别位于 `tools/bolt/results/task246/g4-patches/{l1,l1-opt,l2}/`。每层只应用编号的 *.patch，0000-cover-letter.txt 单独阅读。l-series.tsv 记录 v3 编号、提交、作者和 v4 对应关系。l-audit.tsv 给出各邮件摘要和涉及文件。L1 的前 23 个编号保持不变。0013 是内联修复，所有使用 `std::vector<bool>` 的包都要用新头重新编译。跨标准运行测试需设置 GLIBCXX_TESTSUITE_STDS。这两项均已加入 L1 的英文说明。

- L1-opt 删除原 0001，原 0002–0006 依次改为 0001–0005，保留对 llvm 等 BOLT profile 使用方的提醒。
- L2 0009 与前移的四份 deduction.cc 重叠。重放时排除已在 0004 落地的四份测试，仅保留 flat_map 和 flat_multimap 的两个测试改动，更新说明。最终这四份文件与 v3 的 L2 相同。其他 L2 提交无需人工解冲突。
- 在两个全新工作树中都从 0d24f8c06f5 起，关闭三方合并，直接 git am 导出邮件。要求的完整路径共 107 个补丁，不选可选层的路径共 102 个补丁。两条均无冲突。逐项核对作者、时间和完整提交说明，另从 L2F4 叠加可选差异，确认与 L2F4opt 树相同。详见 l-am.json 和 l-am-trees.tsv。

"""
 text+=table(['端点','顺序','累计提交','树对象','应用'],[(k,' → '.join(v['stack']),v['count'],'`'+v['tree']+'`',v['apply']) for k,v in am.items()])
 return text
if __name__=='__main__':
 intro="""# GCC 14.2 libstdc++ v4 维护修订

## 结论

L1 共 25 个补丁，L1-opt 5 个，L2 77 个。两条应用路径无冲突。四个端点的用例均通过，E3 没有新增失败。导出及两架构布局对照一致。真实构建的 L1F4 与 R 在动态导出、版本和 ABI 基线检查上相同。

**llvm 的 60 个翻译单元中，L1F4 相对 S0 变化函数 0，变化分支权重 0。** 单独加入 string 和 deque 修复也都没有观察到变化。该结论限于本次样本和主系列。

发布分支选测仍存在未通过项，详见下文。三个架构上含 llvm 的 Base、Unified 全量 QB 和完整 DejaGnu make check 均为 UNVERIFIED。

"""
 doc=intro+application()+focus()+profile()+real()+validation()
 doc+="""## 证据与复核

数据表和脚本在 `tools/bolt/results/task246/` 下，以 `l-` 为前缀。l-logs/ 中保存构建和其他命令的压缩日志。l-focus.tsv 的日志列按 focus/ 子目录索引。l-scripts/ 保存生成、应用、重放与验收代码。编译与测试使用低优先级，最多四个并发作业。
"""
 (OUT.parents[3]/'docs/bolt/246l_v4.md').write_text(doc)
