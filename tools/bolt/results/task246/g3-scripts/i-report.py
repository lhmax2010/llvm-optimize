import json,csv,os,collections
from pathlib import Path
from acquire import OUT,DATA,git
C=collections.Counter
def read(name):return json.loads((OUT/f'g3-{name}.json').read_text())
def rows(name,ext='tsv'):return list(csv.DictReader((OUT/f'g3-{name}.{ext}').open(),delimiter='\t' if ext=='tsv' else ','))
def table(header,data):
 def line(row):return '| '+' | '.join(str(x).replace('|','\\|') for x in row)+' |'
 return '\n'.join([line(header),line(['---']*len(header)),*(line(r) for r in data)])+'\n\n'
def output(s):(OUT.parents[3]/'docs/bolt/246i_release_prep.md').write_text(s)
def pc(x):return f'{100*float(x):.6f}%'
def num(x):return f'{int(x):,}'
def replay():
 raw=rows('replay','csv')
 assert len(raw)==11
 d={(r['baseline'],r['group']):r for r in raw}
 e=d['S0','S0F'];a=d['S0','L1F3']; b=d['L1F3','L1F3opt'];c=d['S0','L1F3opt'];r=d['R','L1F3'];s=d['R','S0']
 def delta(x,y,key):return f"{int(x[key])-int(y[key]):+,}"
 def result(x):
  return f"{num(x['changed_functions'])} 个函数，变化分支权重 {num(x['changed_weight'])}，占可比权重 {pc(x['changed_share_comparable'])}、全 D 权重 {pc(x['changed_share_full_D'])}"
 conclusion='完全相同' if not int(a['changed_functions']) and not int(a['unpaired_functions']) else ('基本不变' if float(a['changed_share_comparable'])<.001 and int(a['changed_functions'])/int(a['common_functions'])<.001 else '存在可测变化')
 para=f"""**llvm 样本。** L1F3 相对 S0 的可比机器码{conclusion}。直接比较，变化 {result(a)}。PGO 失配唯一名从 {s['pgo_unique']} 变为 {a['pgo_unique']}。在 L1F3 上加入 L1-opt，直接比较，变化 {result(b)}，失配名净变化 {delta(b,a,'pgo_unique')}。以 S0 为固定基线，变化函数净增量为 {delta(c,a,'changed_functions')}，变化权重净增量为 {delta(c,a,'changed_weight')}。两种增量分别衡量两树之间的差异和相对同一基线的净变化。

"""
 detail=f"""## llvm profile 重放

使用 246 的 tu-selection.json 和 actual-g4-plan.json 逐项匹配 g4_index，五组各重新编译 60 个翻译单元。Clang 22.1.8-3.1、D clang.profdata 与原命令计划的 SHA-256 已对照 replay-inputs.json，详见 g3-replay-inputs.json。R 为原安装头，S0 为 SYNTHETIC，S0F 取 246e 的 release-headers。L1F3 和 L1F3opt 用实际 git am 结果覆盖 R 安装头，均为 SYNTHETIC。其余源文件、构建路径、sysroot、生成头与参数固定。

按翻译单元和规范化函数名取交集。比较 fat ThinLTO 原生对象中屏蔽重定位字段后的机器码哈希集合。单边出现的函数另计，跨翻译单元同名函数分别计数。权重按 tu-weighted-functions.tsv 关联，可比列以两组共有函数关联的 D 分支权重为分母，全 D 列以全部 {num(a['full_D_weight'])} 为分母。PGO 列为右侧整组 60 个单元中 hash mismatch 函数名的并集。详见 g3-replay.csv 和 g3-replay-detail.csv。

"""
 detail+=table(['基线','头文件','可比函数','变化函数','单边函数','可比权重','变化权重','占可比','占全 D','PGO 唯一名'],[(x['baseline'],x['group'],*[num(x[k]) for k in ['common_functions','changed_functions','unpaired_functions','comparable_weight','changed_weight']],pc(x['changed_share_comparable']),pc(x['changed_share_full_D']),x['pgo_unique']) for x in raw])
 detail+=f"""对照组 S0F 相对 S0 变化 {result(e)}。以 R 为基线，L1F3 与 S0 的变化函数数之差为 {delta(r,s,'changed_functions')}，变化分支权重之差为 {delta(r,s,'changed_weight')}。以上统计反映抽样目标文件的变化。链接、最终地址布局及 BOLT stale 比例仍为 UNVERIFIED。L1-opt 含 v2 0029，交换 std::string 长度和终止符的写入顺序会改变内联机器码。六个补丁一起测量，不能把整组差异全部归因于 0029。对使用 BOLT profile 的 llvm，启用前应复核最终二进制的 profile 匹配情况。

"""
 return para,detail
def series():
 scope=rows('scope');titles=rows('titles');am=read('am')
 assert C(r['class'] for r in scope)==dict(A=21,B=6,C=2)
 assert len(rows('audit'))==len(titles)==106
 assert [x['count'] for x in am.values()]==[23,29,100,106]
 assert len(rows('dependency'))==6 and all(r['without_v2_0023']=='FAIL' and r['with_v2_0023']=='PASS' for r in rows('dependency'))
 text="""## 范围与依赖

R 为 GCC 14.2 的 49c5060508c，S0 为 0d24f8c06f5。A 类修复回移实现或随附测试，B 类在 R 已有，C 类只涉及性能或清理。按问题来源分类，落在哪个系列另列。混合改动保留完整上游修复，例如 v2 0013 同时覆盖旧构造函数与 L1 的 from_range。特性宏和诊断状态回退按可观察的构建问题归 A。v2 0024 即使恢复了回移前的性能，也按纯优化归 C。

两个 B 类依赖留在主线。试排时移除 0003，L2 0043 的 _M_emplace_aux 上下文无法应用。S0 的单遍 insert_range 也已使用这个名字，见 g3-prereq.json。另一项在应用时没有冲突，但 L2 0009 的 unordered_map 与 unordered_multimap 推导测试实际需要 0023。用同一份 L2 测试源码对照初排的精简和完整头，C++17、20、23 共 6 项从 FAIL 转为 PASS。无序容器构造重载由 0023 提供，见 g3-dependency.tsv。因此把它从初排可选组调回主线，再从 S0 重新导出、应用并重放。另一次用例复核暴露了 v2 0015 的范围依赖。它也修复旧 emplace，但 L1 带入的单遍输入构造直接使用该路径，G12b 是随回移交付的用例。按新接口的正确性归 A，详见 g3-forwarding.tsv。调整后重新导出、应用，重跑受影响的 profile 和真实构建。其余 B、C 均在 L1-opt。

"""
 text+=table(['v2','类','v3','依据'],[(r['v2_no'],r['class'],r['series']+' '+r['v3_no'],r['evidence'].replace("<","&lt;")) for r in scope])
 text+='## 应用与邮件核对\n\n在两个全新 S0 工作树中用 git am 直接应用，未启用三方合并。分别验证 L1 → L1-opt → L2 和 L1 → L2。含可选层的两个端点与 v2 对应树逐对象一致。g3-am.json 记录应用提交和树。g3-am-trees.tsv 按两条路径逐项核对 206 个中间树、作者、时间和完整提交说明。\n\n'
 text+=table(['树','顺序','累计提交','Git tree','结果'],[(k,' → '.join(v['stack']),v['count'],'`'+v['tree']+'`',v['message_author_date']) for k,v in am.items()])
 text+='补丁与英文说明位于 tools/bolt/results/task246/g3-patches/{l1,l1-opt,l2}/。每层按编号应用 *.patch，0000-cover-letter.txt 单独阅读。标题及来源见 g3-titles.tsv，邮件 SHA-256 与正文审计见 g3-audit.tsv。\n\n'
 titles_text="""## 标题对照

按 v2 的顺序列出全部邮件。单项和合并项均按本地上游对象的原始 Subject 核对，保留拼写、标点、PR 和 CVE 编号。合并项正文逐个列出来源和标题。v2 L1 0011 的主修复是 ae1c59c8de4，前置简化和测试跟进仍列在正文。署名本地的修复维持原题，包括撤销多余适配的 L1 0005。106 封邮件均保留原正文和六段说明，应用后复核作者、时间、标题及正文。

"""
 def safe(x):return '`'+x.replace('`','ˋ')+'`'
 for layer in ['l1','l2']:
  titles_text+='### '+layer.upper()+'\n\n'+table(['v2','原标题','→ v3','新标题'],[(r['v2_no'],safe(r['v2_subject']),r['v3_layer']+' '+r['v3_no'],safe(r['v3_subject'])) for r in titles if r['v2_layer']==layer])
 return text,titles_text
def real():
 h=read('h-comparison')
 u=h['L1F3']
 assert u['abi_same_as_R'] and u['parents_order_equal'] and not any(any(x.values()) for x in u['deltas'].values())
 assert u['abi']['make_check_abi']==u['abi']['compare']==0 and u['abi']['uses_built_lib']
 text="""## 真实构建与 ABI

只构建 L1F3，复用 246h 的 R 动态库和 h-R-{abi,symbols}.json。两边都复核了提交与库文件 SHA-256。沿用 246h 的 x86_64-tizen-linux-gnu 宿主、目标及构建三元组、打包的数学库和 spec 配置，C/C++、非 bootstrap、禁用 multilib，目标为 all-gcc 和 all-target-libstdc++-v3。沿用宿主 glibc、zlib 及 -O2，完整 RPM 环境为 UNVERIFIED。探针经 ldd 确认实际加载新库。

"""
 text+=table(['构建','导出名','带版本条目','版本名','版本节点','make check-abi 退出码','直接检查退出码'],[(k,*[x['counts'][q] for q in ['exports','versioned','versions','nodes']],x['abi']['make_check_abi'],x['abi']['compare']) for k,x in h.items()])
 text+=f"""readelf 读取已定义且可见的动态符号。裸名、含 @ 或 @@ 的条目、类型、绑定、可见性、版本名和版本节点的增加及删除均为 0，父节点顺序一致。结果见 g3-h-comparison.json。runtest 状态为 {u['abi']['runtest']}。make 规则可忽略缺少 runtest 的错误，另运行 extract_symvers 并用新编译的 testsuite_abi_check --check-verbose 对照 x86_64 历史基线，退出码与 R 均为 0。没有据此认定完整 DejaGnu 通过。

"""
 return text
def validation():
 tags=['L1F3','L1F3opt','L2F3','L2F3opt']
 res={}; checks={}
 def count(tag,items):
  checks[tag]=C('PASS' if i else 'FAIL' for i in items)
 for t in tags:
  cases=[r for r in rows('case-pairs') if r['tree']==t and r['case']!='H10-source']
  suite=rows('testsuite-'+t)
  sym=read('symbols')['delta'][t]
  res[t]=dict(cases=C(r['after'] for r in cases),transitions=C(r['transition'] for r in cases),outstanding=[r['case']+' C++'+r['mode'] for r in cases if r['after']!='PASS'],E3=C(r['status'] for r in suite),new_failures=[r['path'] for r in suite if r['status']=='FAIL'],export_delta=[len(sym[x]) for x in ('exports_added','exports_removed')])
  count(t+' 稳定排序混合链接',(r['link']==r['run']=='PASS' for r in rows('mixed-'+t)))
 for t in ['L1F3','L2F3']:
  count(t+' 已有专项',(r['status']=='PASS' for r in read('existing-focused') if r['group']==t))
  count(t+' 语言模式与双向混合 ASan',(r['run'] and r['run']['rc']==0 for r in read('modes-and-asan') if r['group']==t))
  count(t+' 新增回归及预期负例',(r['pass']==r['expected'] for r in read('added-regressions') if r['group']==t))
 for k in ['features-L2F3','flat-range-moves']:
  count('L2F3 '+k,(r['run'] and not r['run']['rc'] for r in read(k) if r.get('group','L2F3')=='L2F3'))
 lay=read('layouts')
 count('布局对照',lay['checks'].values())
 count('L2F3opt 新增类型与 S1',(lay['layouts'][f'{arch}-L2F3opt-gnu++23']==lay['layouts'][f'{arch}-S1-gnu++23'] for arch in ('x86_64','armv7l')))
 for t in tags[:3]:
  tests={r['test']:r['result'] for r in rows('regress-'+t) if r['tree']==t}
  tests.update({r['test']:r['result'] for r in rows('retry-regress-'+t)})
  count(t+' 本层回归文件',(v=='PASS' for v in tests.values()))
 text="""## 用例和 E3

L1F3opt 表示 L1F3 加可选系列，L2F3 表示直接在 L1F3 上应用 L2，L2F3opt 表示依次应用 L1、可选系列和 L2。g3-before.tsv 与 g3-final.tsv 按树记录结果，g3-case-pairs.tsv 给出逐项对照。默认基线为 S0F、S1F，G8multi 取 S0，H7 用原损坏中间态。G7、G12 取各树随附测试。另测 R 和 S0 作为对照。H10 的编译探针与源码检查分列，单独检查确认 S1F 中的休眠宏引用在 L2F3 已删除。G13 无独立源码及基线，单独复现为 UNVERIFIED。

"""
 text+=table(['树','用例 PASS','FAIL → PASS','原已 PASS','仍 FAIL','未通过项'],[(t,z['cases']['PASS'],z['transitions']['FIXED'],z['transitions']['CONTROL'],z['cases']['FAIL'],'、'.join(z['outstanding']) or '无') for t,z in res.items()])
 text+="G6b 在 R 已失败。G6b 与 G12b 均需要 v2 0015 的右值转发，完整与精简路径都覆盖了它。G6a 的插入返回值由主系列修复。H5 的分配器构造因 L2 依赖随主系列交付。\n\n"
 text+=table(['树','E3 PASS','R-FAIL','MISSING','新增 FAIL','导出增 / 删'],[(t,*[z['E3'][k] for k in ['PASS','R-FAIL','MISSING','FAIL']],' / '.join(map(str,z['export_delta']))) for t,z in res.items()])
 sym=read('symbols')
 text+=f"""E3 沿用 246e 的直接编译运行集合及本树扩展。R-FAIL 表示 R 也失败，MISSING 表示目标或测试前提不可用。逐文件结果见 g3-testsuite-*.tsv。246d 方法固定 R 编译器和打包命令，重放 {sym['comparably_compiled']}/{sym['selected']} 个源文件，再用 GNU ld 施加版本脚本，详见 g3-symbols.json。x86_64 与 qemu-arm 下的 armv7l 均从 C++17、23 的 DWARF 读取 18 项既有类型。L2 的 5 项新增类型在 C++23 与 S1 对照，详见 g3-layouts.json。

"""
 text+=table(['检查','PASS','FAIL'],[(k,v['PASS'],v['FAIL']) for k,v in checks.items()])
 text+="""各层回归以该层相对父层增改的测试文件为单位，三个集合分别为 38、6、79 项。E3 两个可选端点各多执行 5 个可运行文件，其余文件按自身指令编译。混合链接覆盖两个对象顺序、有无临时缓冲区及 C++20/23。R 系列探针退出状态见 g3-probes-*.json。R7 是 R 同样存在的 experimental/socket 接口问题，R5 预期编译拒绝，R9 使用旧 pair 分配器会受到推导变化影响。第一层没有第二层的直接 ranges 算法实现。负例精确诊断匹配为 UNVERIFIED。

"""
 inter={x:C(r['result'] for r in rows('intermediate-'+x)) for x in ['l1','l1-opt','l2']}
 gate=rows('legacy-gates')
 text+='### 编译检查\n\n'+table(['系列','中间编译成功','拒绝','R 同样按语言版本拒绝'],[(k,v['PASS'],v['FAIL'],sum(r['layer']==k and r['result']=='PASS' for r in gate)) for k,v in inter.items()])
 text+='逐提交检查改动所对应的公开入口，采用 GNU++98/11/17/20/23。C++98 对 C++11 专有头的拒绝逐项与 R 对照，见 g3-legacy-gates.tsv。严格 C++20/23/26 下另以 -Wall -Wextra -Wpedantic -Wsystem-headers 检查独立包含，诊断逐条见 g3-new-diagnostics.tsv。既有失败包括依赖包含顺序的内部头。\n\n'
 head=rows('headers')
 old={(r['header'],r['mode']) for r in head if r['tree']=='R' and r['result']=='FAIL'}
 hh=[]
 for t in ['L1F3','L2F3']:
  failed={(r['header'],r['mode']) for r in head if r['tree']==t and r['result']=='FAIL'}
  hh.append([t,len(failed),len(failed-old),sum(int(r['count']) for r in rows('new-diagnostics') if r['tree']==t and 'warning:' in r['diagnostic']),sum(int(r['new_errors']) for r in head if r['tree']==t)])
 text+=table(['树','独立包含失败','新增失败','新增警告次数','错误诊断增量'],hh)
 text+='### 上游发布分支选测\n\n'
 rel=[]
 for b,t in [('gcc15','L1F3'),('gcc15','L2F3'),('gcc16','L2F3')]:
  v=[r for r in rows('release-comparison') if r['branch']==b and r['tree']==t]
  rel.append([b,t,sum(r['initial']=='PASS' for r in v),sum(r['result']=='PASS' for r in v),sum(r['result']=='FAIL' for r in v)])
 text+=table(['分支','树','首轮 PASS','含测试工具适配 PASS','仍 FAIL'],rel)
 text+='沿用 246g2 固定分支快照与选测集合。g3-release-comparison.tsv 区分原样、本地测试工具、兼容头、旧层对照和调整预期，调整预期不计入 PASS。gcc-16 仍有失败，尚未逐个归因。flat 容器的特性宏为 202511L，要求恰好 202207L 的旧测试不匹配。C++26 constexpr flat 容器、padded layouts、submdspan 和 mdspan::at 未纳入。gcc-15 上，调整旧推导和特性宏预期后，L1F3 有 4 项、L2F3 有 6 项通过，这些重试仍列为原预期失败。发布分支结果与 E3 分开统计。\n\n'
 z=dict(trees=res,checks=checks,headers=hh,intermediate=inter,release=rel,full_QB='UNVERIFIED',full_DejaGnu='UNVERIFIED')
 (OUT/'g3-acceptance.json').write_text(json.dumps(z,indent=2,ensure_ascii=False)+'\n')
 assert all(not x['new_failures'] and not any(x['export_delta']) for x in res.values())
 assert all(not v['FAIL'] for v in checks.values())
 assert all(not h[2] for h in hh)
 assert all(r['result']=='PASS' for r in gate)
 assert all(not res[t]['outstanding'] for t in tags if t.endswith('opt'))
 assert rel[-1][-1]==38
 return text
