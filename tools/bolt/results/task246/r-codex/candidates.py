from pathlib import Path as P
import shutil,re,difflib
w=P('r-codex-work')
src=w/'s1';d=w/'cand'
shutil.copytree(src,d,dirs_exist_ok=True)
out=open(P(__file__).parent/'proposals.diff','w')
def patch(f,fn):
 a=(src/f).read_text()
 b=fn(a)
 assert a!=b
 (d/f).write_text(b)
 path='libstdc++-v3/include/'+('std/' if '/' not in f else '')+f
 out.writelines(difflib.unified_diff(a.splitlines(True),b.splitlines(True),'a/'+path,'b/'+path))
patch('bits/hashtable.h',lambda a:a.replace('_M_insert_unique_node(__bkt, __code, __roan(__e));','_Scoped_node __node { __roan(__e), this };\n\t\t_M_insert_unique_node(__bkt, __code, __node._M_node);\n\t\t__node._M_node = nullptr;').replace('#pragma GCC diagnostic pop\n\n      // Insert','\n      // Insert'))
patch('bits/ranges_algobase.h',lambda a:re.sub(r'std::move\(\*(__first|__tail)\)',r'ranges::iter_move(\1)',a))
patch('bits/ranges_base.h',lambda a:a.replace('    constexpr unsigned __int128\n    __to_unsigned_like(__int128', '#pragma GCC diagnostic push\n#pragma GCC diagnostic ignored "-Wpedantic"\n    constexpr unsigned __int128\n    __to_unsigned_like(__int128').replace('    { return __t; }\n#endif\n\n    template<typename _Tp>\n      using __make_unsigned_like_t','    { return __t; }\n#pragma GCC diagnostic pop\n#endif\n\n    template<typename _Tp>\n      using __make_unsigned_like_t').replace('return static_cast<__int128>(__size);','return __extension__ static_cast<__int128>(__size);'))
patch('mdspan',lambda a:a.replace('cmp_less_equal(__other, __index_type_max)','cmp_less_equal(+__other, __index_type_max)'))
patch('experimental/socket',lambda a:a.replace('__base::_close(__ec)','__base::close(__ec)'))
def ctors(a):
 for k in ['unordered_map','unordered_multimap']:
  pos=a.index('      template<typename _InputIterator>\n\t'+k+'(_InputIterator __first',a.index('      '+k+'(size_type __n, const hasher& __hf,'))
  a=a[:pos]+f'''      template<typename _InputIterator>
	{k}(_InputIterator __first, _InputIterator __last,
		      const allocator_type& __a)
	: {k}(__first, __last, 0, hasher(), key_equal(), __a)
	{{ }}

'''+a[pos:]
 return a
patch('bits/unordered_map.h',ctors)
for x in ['','bool/']:
 path='23_containers/vector/'+x+'modifiers/insert/insert_range.cc'
 a=P('data/e/fix-s1/libstdc++-v3/testsuite',path).read_text()
 b=re.sub(r'(do_test<std::span<.*>>);',r'\1();',a.replace('Range(a, a+5)','Range(a+4, a+9)').replace('dg-do compile','dg-do run'))
 (w/('vector-'+('bool' if x else 'int')+'.cc')).write_text(b)
 out.writelines(difflib.unified_diff(a.splitlines(True),b.splitlines(True),'a/libstdc++-v3/testsuite/'+path,'b/libstdc++-v3/testsuite/'+path))
patch('bits/ranges_algo.h',lambda a:a.replace('*++__dest = std::move(*__first);','*++__dest = ranges::iter_move(__first);'))
def seed(s):
 a=s.index('std::_Construct(std::__addressof(*__first),')
 b=s.index(';',a)+1
 return s[:a]+'''// Proxy iterators can have a distinct iter_move result.
#if __cplusplus >= 202002L
	      if constexpr (!is_constructible_v<
			      typename iterator_traits<_Pointer>::value_type,
			      decltype(std::move(*__seed))>)
		std::_Construct(std::__addressof(*__first),
				ranges::iter_move(__seed));
	      else
#endif
		std::_Construct(std::__addressof(*__first),
				_GLIBCXX_MOVE(*__seed));'''+s[b:]
patch('bits/stl_tempbuf.h',lambda a:seed(a).replace('#include <new>','#include <new>\n#if __cplusplus >= 202002L\n# include <bits/iterator_concepts.h>\n#endif'))
