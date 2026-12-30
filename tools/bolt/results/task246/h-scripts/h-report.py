import os,csv,json,sys,collections,shutil
from acquire import OUT,DATA,digest,git
from pathlib import Path
b=DATA.parent/'gccbuild'
tags=sys.argv[1:]
def load(t,n):return json.loads((OUT/f'h-{t}-{n}.json').read_text())
def index(t):
 syms=load(t,'symbols')
 return {key:set(val) for key,val in {
 'exports':[n.split('@')[0] for n,*_ in syms['symbols']],
 'versions':[n for n,*_ in syms['symbols']],
 'bindings':[tuple(r) for r in syms['symbols']],
 'version_names':syms['versions'],'nodes':syms['nodes']}.items()}
def tests(t):
 f=OUT/f'h-{t}-tests.tsv'
 if f.is_file():return {row['path']:row['result'] for row in csv.DictReader(f.open(),delimiter='\t')}
 return {l.split(': ',1)[1].strip():l.split(': ',1)[0] for l in (OUT/f'h-{t}.sum').read_text().splitlines() if l.startswith(('PASS: ','FAIL: ','UNSUPPORTED: ','XFAIL: ','XPASS: '))}
result={}
ref=index('R'); rt=tests('R')
for t in tags:
 a=index(t);test=tests(t);abi=load(t,'abi')
 assert (OUT/f'h-{t}.revision').read_text().strip()==git('rev-parse',{'R':'base','L1F':'refs/verify/g2-l1','L2F':'refs/verify/g2-l2'}[t]).strip()
 assert digest(b/t/'libstdc++.so')==load(t,'symbols')['sha256']
 result[t]=dict(counts={k:len(v) for k,v in a.items()},abi=abi,deltas={k:{'added':sorted(v-ref[k]),'removed':sorted(ref[k]-v)} for k,v in a.items()},tests=collections.Counter(test.values()),new_failures=[n for n in test if test[n]=='FAIL' and rt.get(n)!='FAIL'],resolved=[n for n in test if test[n]=='PASS' and rt.get(n)=='FAIL'],missing=sorted(rt.keys()-test.keys()),inheritance_equal=load(t,'symbols')['inheritance']==load('R','symbols')['inheritance'])
(OUT/'h-comparison.json').write_text(json.dumps(result,indent=2)+'\n')
with (OUT/'h-new-failures.tsv').open('w') as f:
 print('tree\ttest\tR\tresult',file=f)
 for t,z in result.items():
  for n in z['new_failures']:print(t,n,rt.get(n,'MISSING'),'FAIL',sep='\t',file=f)
body='''# GCC 14.2 真实构建 ABI 与测试

## 构建范围

在 x86_64 本机从已核对的源码提交分别配置、编译 GCC 和目标 libstdc++。R 为 49c5060508c，后两层使用从导出邮件应用得到的树。构建前可用空间为 %.1f GiB。各树配置参数、源码提交及动态符号清单在 h- 文件中。编译期间最多四个任务，使用低优先级和空闲 I/O，配方开始前检查可用内存。

原生目标、宿主和构建三元组均采用 x86_64-tizen-linux-gnu。以 packaging/gcc.spec 的本机选项为基础，选择 C、C++，关闭 bootstrap 与 multilib，将 prefix 放在本地构建目录。使用打包的 GMP、MPFR、MPC 和 ISL。宿主为 Ubuntu，使用宿主 glibc、zlib 与多架构头文件目录。缺少实际 RPM_OPT_FLAGS，取 -O2、spec 的 fortify 与 sanitizer 设置。使用私有目录解包的 m4、flex、bison 和 ccache。make 目标为 all-gcc 与 all-target-libstdc++-v3，跳过文档生成。未安装系统软件包。首次尝试的环境变量 U 与 libiberty 的构建变量重名，取消导出并从干净目录重新配置。R 的首次直接执行遗漏了部分 xfail 标注和 21 个沿用源码，改用完整的 E3 输入集合、统一负例规则后全量重跑，以重跑为准。

## 验证

'''%(int((OUT/'h-free-bytes').read_text())/2**30)
body+='| 树 | 导出名 | 增 / 删 | 版本化符号增 / 删 | 版本节点增 / 删 | check-abi 命令退出码 | 直接基线比较退出码 | PASS | FAIL | MISSING | 新增 FAIL |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n'
for t,z in result.items():
 def delta(k):return ' / '.join(str(len(x)) for x in z['deltas'][k].values())
 body+=f"| {t} | {z['counts']['exports']} | {delta('exports')} | {delta('versions')} | {delta('nodes')} | {z['abi']['make_check_abi']} | {z['abi'].get('compare','UNVERIFIED')} | {z['tests']['PASS']} | {z['tests']['FAIL']} | {z['tests']['MISSING']} | {len(z['new_failures'])} |\n"
body+='''
readelf 对每棵树直接读取 libstdc++.so 的已定义可见 GLOBAL、WEAK、UNIQUE 符号，分别核对去版本名称、含 @ 或 @@ 的名称、类型、绑定、可见性、版本定义及父节点。完整差异见 h-comparison.json。对照使用实际构建的 R。发行版 ABI 历史基线另行比较。

runtest 为 MISSING。已调用 make check-abi，规则允许忽略缺失的 runtest，所以单独记录命令状态。另按 abi.exp 的方法运行 extract_symvers 并编译 testsuite_abi_check 对照本树 x86_64 基线。DejaGnu 的完整 check-target-libstdc++-v3 和正式 .sum 比较为 UNVERIFIED。

直接执行采用一致的第一层 E3 子集源码及第二层 E3 的 24_iterators、25_algorithms 和 std/ranges 附加路径、各树实际的 xg++、生成头和动态库。运行前用 ldd 确认探针加载新库。按测试路径对比，h-new-failures.tsv 逐项列出新增 FAIL。R 缺少较新的范围接口，基线 FAIL 不作为新增失败。各树本地仅保留 libstdc++.so、配置和日志、测试结果。完整多架构 Base / Unified QB 含 llvm 仍为 UNVERIFIED。
'''
if len(result)>1:
 unchanged=all(not any(x['added'] or x['removed'] for x in z['deltas'].values()) and z['inheritance_equal'] for z in result.values())
 ok=all(not z['new_failures'] and not z['missing'] and z['abi'].get('compare')==0 for z in result.values())
 body=body.replace('## 构建范围', '## 结论\n\n'+('已完成树的导出名、符号版本、绑定及版本定义与 R 相同。' if unchanged else '存在差异，详见 h-comparison.json。')+('直接 ABI 基线比较通过，子集相对 R 无新增 FAIL。' if ok else '需检查直接比较差异，详见 h-comparison.json。')+'已有 FAIL 仍计入表中，未作为通过处理。\n\n## 构建范围')
if 'L2F' not in tags:body+='\nL2F 真实构建尚未计入，状态为 UNVERIFIED。\n'
(OUT.parents[3]/'docs/bolt/246h_real_build_check.md').write_text(body)
