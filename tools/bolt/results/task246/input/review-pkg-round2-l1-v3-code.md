# libstdc++ patch series code review (GCC 14.2 base)

## Context
A Linux distribution maintains GCC 14.2.0 and backports C++23 library features from newer upstream GCC releases into its libstdc++ headers. The base tree already contains a backport of the P1206R7 "ranges to containers" members for all standard containers (from_range constructors, insert_range, append_range, assign_range), plus the upstream refactors it depends on.

The diffs below are a maintenance series on top of that tree. Most are cherry-picks of later upstream GCC maintenance commits; a few are local adaptations. One patch of the series (a std::vector<bool> constructor change taken unchanged from upstream) is reviewed separately and is not included here.

Requirements: exported symbols of libstdc++.so and class layouts must stay the same; behavior in C++98 to C++20 modes must not change except for upstream defect-report resolutions; code built with old and new headers must work together.

## Please check
1. Functional correctness of each diff on a GCC 14.2 base, especially where it is a local adaptation.
2. Later upstream commits that would still be needed for the same code.
3. ABI and ODR effects (exported symbols, layout, inline functions with different behavior between old and new headers).
4. Preprocessor guards and feature-test macros in older -std modes; _GLIBCXX_DEBUG mode.
5. Exception handling and allocator propagation in the changed functions.
6. Whether each added test exercises the change and runs in the intended language modes.

## Output format
A table: ID | Severity (Blocker / Major / Minor / Nit) | Location (patch, file, line) | Problem | Reasoning | Suggested fix | Confidence.
Then: items checked and found correct; items you could not verify.

## Diffs

### [PATCH v3 01/23] libstdc++: Keep equivalent keys together on list assignment

```diff
diff --git a/libstdc++-v3/include/bits/hashtable.h b/libstdc++-v3/include/bits/hashtable.h
index b391eb50c..90e1c5a32 100644
--- a/libstdc++-v3/include/bits/hashtable.h
+++ b/libstdc++-v3/include/bits/hashtable.h
@@ -622,13 +622,19 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 		}
 
 	    __hash_code __code = this->_M_hash_code(__k);
-	    size_type __bkt = _M_bucket_index(__code);
-
 	    if constexpr (__unique_keys::value)
-	      if (_M_find_node(__bkt, __k, __code))
-		continue; // Found existing element with equivalent key
-
-	    _M_insert_unique_node(__bkt, __code, __roan(__e));
+	      {
+		size_type __bkt = _M_bucket_index(__code);
+		if (_M_find_node(__bkt, __k, __code))
+		  continue; // Found existing element with equivalent key
+		_M_insert_unique_node(__bkt, __code, __roan(__e));
+	      }
+	    else
+	      {
+		_Scoped_node __node { __roan(__e), this };
+		_M_insert_multi_node(nullptr, __code, __node._M_node);
+		__node._M_node = nullptr;
+	      }
 	  }
 
 	return *this;
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_multimap/modifiers/initializer-list-key-groups.cc b/libstdc++-v3/testsuite/23_containers/unordered_multimap/modifiers/initializer-list-key-groups.cc
new file mode 100644
index 000000000..aaf5cb80e
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/unordered_multimap/modifiers/initializer-list-key-groups.cc
@@ -0,0 +1,61 @@
+// { dg-do run { target c++11 } }
+
+#include <iterator>
+#include <unordered_map>
+#include <unordered_set>
+#include <testsuite_hooks.h>
+
+struct collide
+{
+  unsigned operator()(int) const { return 0; }
+};
+
+int key(int x) { return x; }
+int key(const std::pair<const int, int>& x) { return x.first; }
+
+template<typename C>
+void
+check(C& c, std::initializer_list<typename C::value_type> values)
+{
+  c = values;
+  VERIFY( c.size() == values.size() );
+  for (int k : {0, 1, 2, 3, 4})
+    {
+      unsigned n = 0;
+      for (const auto& v : values)
+	if (key(v) == k)
+	  ++n;
+
+      VERIFY( c.count(k) == n );
+      const auto r = c.equal_range(k);
+      VERIFY( std::distance(r.first, r.second) == n );
+      for (auto i = r.first; i != r.second; ++i)
+	VERIFY( key(*i) == k );
+
+      bool seen = false;
+      bool ended = false;
+      for (const auto& v : c)
+	if (key(v) == k)
+	  {
+	    VERIFY( !ended );
+	    seen = true;
+	  }
+	else if (seen)
+	  ended = true;
+    }
+}
+
+int main()
+{
+  std::unordered_multiset<int, collide> s;
+  check(s, {1, 2, 1});
+  check(s, {2, 2, 2});
+  check(s, {1, 2, 3});
+  check(s, {});
+
+  std::unordered_multimap<int, int, collide> m;
+  check(m, {{1, 10}, {2, 20}, {1, 11}});
+  check(m, {{2, 10}, {2, 20}, {2, 30}});
+  check(m, {{1, 10}, {2, 20}, {3, 30}});
+  check(m, {});
+}

```

### [PATCH v3 02/23] libstdc++: Fix regression in std::uninitialized_fill for C++98 [PR120931]

```diff
diff --git a/libstdc++-v3/include/bits/stl_uninitialized.h b/libstdc++-v3/include/bits/stl_uninitialized.h
index 219026113..38cc81749 100644
--- a/libstdc++-v3/include/bits/stl_uninitialized.h
+++ b/libstdc++-v3/include/bits/stl_uninitialized.h
@@ -61,6 +61,8 @@
 # include <bits/ptr_traits.h>      // to_address
 # include <bits/stl_pair.h>        // pair
 # include <bits/stl_algobase.h>    // fill, fill_n
+#else
+# include <bits/stl_algobase.h>    // generic __niter_base
 #endif
 
 #include <bits/cpp_type_traits.h> // __is_pointer
@@ -351,7 +353,7 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 			  std::__niter_base(__last),
 			  __x);
 	  else
-	    std::__do_uninit_copy(__first, __last, __x);
+	    std::__do_uninit_fill(__first, __last, __x);
 	}
 
       // Overload for pointers.
diff --git a/libstdc++-v3/testsuite/20_util/specialized_algorithms/uninitialized_fill/120931.cc b/libstdc++-v3/testsuite/20_util/specialized_algorithms/uninitialized_fill/120931.cc
new file mode 100644
index 000000000..b91ec8308
--- /dev/null
+++ b/libstdc++-v3/testsuite/20_util/specialized_algorithms/uninitialized_fill/120931.cc
@@ -0,0 +1,15 @@
+// { dg-do compile { target c++98_only } }
+// std::deque<character types>::resize() method fails with -std=c++98
+
+#include <memory>
+#include <testsuite_iterators.h>
+
+void
+test_pr120931()
+{
+  using __gnu_test::test_container;
+  using __gnu_test::forward_iterator_wrapper;
+  unsigned char c[1];
+  test_container<unsigned char, forward_iterator_wrapper> f(c, c + 1);
+  std::uninitialized_fill(f.begin(), f.end(), 0);
+}

```

### [PATCH v3 03/23] libstdc++: Fix std::deque::emplace calling wrong _M_insert_aux [PR90389]

```diff
diff --git a/libstdc++-v3/include/bits/deque.tcc b/libstdc++-v3/include/bits/deque.tcc
index 17e49ec77..247e8e7a3 100644
--- a/libstdc++-v3/include/bits/deque.tcc
+++ b/libstdc++-v3/include/bits/deque.tcc
@@ -200,8 +200,8 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	    return __tmp;
 	  }
 	else
-	  return _M_insert_aux(__position._M_const_cast(),
-			       std::forward<_Args>(__args)...);
+	  return _M_emplace_aux(__position._M_const_cast(),
+				std::forward<_Args>(__args)...);
       }
 #endif
 
@@ -659,7 +659,7 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
     template<typename... _Args>
       typename deque<_Tp, _Alloc>::iterator
       deque<_Tp, _Alloc>::
-      _M_insert_aux(iterator __pos, _Args&&... __args)
+      _M_emplace_aux(iterator __pos, _Args&&... __args)
       {
 	value_type __x_copy(std::forward<_Args>(__args)...); // XXX copy
 #else
diff --git a/libstdc++-v3/include/bits/stl_deque.h b/libstdc++-v3/include/bits/stl_deque.h
index 7f490a8a9..5a7e3ed13 100644
--- a/libstdc++-v3/include/bits/stl_deque.h
+++ b/libstdc++-v3/include/bits/stl_deque.h
@@ -2158,9 +2158,13 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
       iterator
       _M_insert_aux(iterator __pos, const value_type& __x);
 #else
+      iterator
+      _M_insert_aux(iterator __pos, const value_type& __x)
+      { return _M_emplace_aux(__pos, __x); }
+
       template<typename... _Args>
 	iterator
-	_M_insert_aux(iterator __pos, _Args&&... __args);
+	_M_emplace_aux(iterator __pos, _Args&&... __args);
 #endif
 
       // called by insert(p,n,x) via fill_insert
diff --git a/libstdc++-v3/testsuite/23_containers/deque/modifiers/emplace/90389.cc b/libstdc++-v3/testsuite/23_containers/deque/modifiers/emplace/90389.cc
new file mode 100644
index 000000000..b49324987
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/deque/modifiers/emplace/90389.cc
@@ -0,0 +1,43 @@
+// { dg-do run { target c++11 } }
+
+// Bug 90389 - std::deque::emplace tries to call wrong overload internally
+
+#include <deque>
+#include <testsuite_hooks.h>
+
+struct X
+{
+  X() = default;
+  X(void*, void*, std::size_t) { }
+};
+
+void
+test_pr90389()
+{
+  const int n = 3;
+  std::deque<X> d(n);
+  d.emplace(d.begin(), nullptr, nullptr, d.size());
+  VERIFY( d.size() == n+1 );
+}
+
+struct Y
+{
+  Y() = default;
+  Y(std::size_t, const Y&) { }
+};
+
+void
+test_pr118079()
+{
+  const int n = 3;
+  std::deque<Y> d(n);
+  const Y y{};
+  d.emplace(d.begin(), d.size(), y);
+  VERIFY( d.size() == n+1 );
+}
+
+int main()
+{
+  test_pr90389();
+  test_pr118079();
+}

```

### [PATCH v3 04/23] libstdc++: Support maps deduction from_range of tuples.

```diff
diff --git a/libstdc++-v3/include/bits/ranges_base.h b/libstdc++-v3/include/bits/ranges_base.h
index bbd82278d..dda7925fd 100644
--- a/libstdc++-v3/include/bits/ranges_base.h
+++ b/libstdc++-v3/include/bits/ranges_base.h
@@ -1091,11 +1091,11 @@ namespace __detail
 
   template<ranges::input_range _Range>
     using __range_key_type
-      = remove_const_t<typename ranges::range_value_t<_Range>::first_type>;
+      = remove_cvref_t<tuple_element_t<0, ranges::range_value_t<_Range>>>;
 
   template<ranges::input_range _Range>
     using __range_mapped_type
-      = typename ranges::range_value_t<_Range>::second_type;
+      = remove_cvref_t<tuple_element_t<1, ranges::range_value_t<_Range>>>;
 
   // The allocator's value_type for map-like containers.
   template<ranges::input_range _Range>
diff --git a/libstdc++-v3/include/bits/stl_iterator.h b/libstdc++-v3/include/bits/stl_iterator.h
index 560a10a7a..4f11f5767 100644
--- a/libstdc++-v3/include/bits/stl_iterator.h
+++ b/libstdc++-v3/include/bits/stl_iterator.h
@@ -2981,20 +2981,23 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 #if __cpp_deduction_guides >= 201606
   // These helper traits are used for deduction guides
   // of associative containers.
+
+  // _GLIBCXX_RESOLVE_LIB_DEFECTS
+  // 4223. Deduction guides for maps are mishandling tuples and references
   template<typename _InputIterator>
-    using __iter_key_t = remove_const_t<
-#if __glibcxx_tuple_like // >= C++23
+    using __iter_key_t = __remove_cvref_t<
+#ifdef __glibcxx_tuple_like // >= C++23
       tuple_element_t<0, typename iterator_traits<_InputIterator>::value_type>>;
 #else
       typename iterator_traits<_InputIterator>::value_type::first_type>;
 #endif
 
   template<typename _InputIterator>
-    using __iter_val_t
-#if __glibcxx_tuple_like // >= C++23
-      = tuple_element_t<1, typename iterator_traits<_InputIterator>::value_type>;
+    using __iter_val_t = __remove_cvref_t<
+#ifdef __glibcxx_tuple_like // >= C++23
+      tuple_element_t<1, typename iterator_traits<_InputIterator>::value_type>>;
 #else
-      = typename iterator_traits<_InputIterator>::value_type::second_type;
+      typename iterator_traits<_InputIterator>::value_type::second_type>;
 #endif
 
   template<typename _T1, typename _T2>
diff --git a/libstdc++-v3/testsuite/23_containers/map/cons/from_range.cc b/libstdc++-v3/testsuite/23_containers/map/cons/from_range.cc
index 389e4061e..3a9fede04 100644
--- a/libstdc++-v3/testsuite/23_containers/map/cons/from_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/map/cons/from_range.cc
@@ -43,15 +43,17 @@ test_deduction_guide()
 
   __gnu_test::test_input_range<std::pair<const long, const float>> r2(0, 0);
   std::map m5(std::from_range, r2);
-  static_assert(std::is_same_v<decltype(m5), std::map<long, const float>>);
+  static_assert(std::is_same_v<decltype(m5), std::map<long, float>>);
 
-  // LWG4223: deduces map<const long&, float&>
-  //__gnu_test::test_input_range<std::pair<const long&, float&>> r3(0, 0);
-  // std::map m6(std::from_range, r3);
+  __gnu_test::test_input_range<std::pair<const long&, float&>> r3(0, 0);
+  std::map m6(std::from_range, r3);
+  static_assert(std::is_same_v<decltype(m6), std::map<long, float>>);
 
-  // LWG4223: no deduction guide
-  // __gnu_test::test_input_range<std::tuple<long, float>> r4(0, 0);
-  // std::map m7(std::from_range, r4);
+  __gnu_test::test_input_range<std::tuple<long, float>> r4(0, 0);
+  std::map m7(std::from_range, r4);
+  static_assert(std::is_same_v<decltype(m7), std::map<long, float>>);
+  std::map it7(r4.begin(), r4.begin());
+  static_assert(std::is_same_v<decltype(it7), std::map<long, float>>);
 }
 
 template<typename T, typename U>
diff --git a/libstdc++-v3/testsuite/23_containers/map/cons/from_range_cvref.cc b/libstdc++-v3/testsuite/23_containers/map/cons/from_range_cvref.cc
new file mode 100644
index 000000000..3150bc1e8
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/map/cons/from_range_cvref.cc
@@ -0,0 +1,23 @@
+// { dg-do compile { target c++23 } }
+
+#include <map>
+#include <tuple>
+#include <type_traits>
+#include <unordered_map>
+#include <utility>
+
+int main()
+{
+  std::pair<const long, const float> values[] = {{1, 2.0}};
+  std::map m(std::from_range, values);
+  std::multimap mm(std::from_range, values);
+  std::unordered_map um(std::from_range, values);
+  std::unordered_multimap umm(std::from_range, values);
+  static_assert(std::is_same_v<decltype(m), std::map<long, float>>);
+  static_assert(std::is_same_v<decltype(mm), std::multimap<long, float>>);
+  static_assert(std::is_same_v<decltype(um), std::unordered_map<long, float>>);
+  static_assert(std::is_same_v<decltype(umm), std::unordered_multimap<long, float>>);
+  std::tuple<long, float> tuples[] = {{1, 2.0}};
+  std::map tm(std::from_range, tuples);
+  static_assert(std::is_same_v<decltype(tm), std::map<long, float>>);
+}
diff --git a/libstdc++-v3/testsuite/23_containers/multimap/cons/from_range.cc b/libstdc++-v3/testsuite/23_containers/multimap/cons/from_range.cc
index 3b7cde578..5907bab98 100644
--- a/libstdc++-v3/testsuite/23_containers/multimap/cons/from_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/multimap/cons/from_range.cc
@@ -43,15 +43,17 @@ test_deduction_guide()
 
   __gnu_test::test_input_range<std::pair<const long, const float>> r2(0, 0);
   std::multimap m5(std::from_range, r2);
-  static_assert(std::is_same_v<decltype(m5), std::multimap<long, const float>>);
+  static_assert(std::is_same_v<decltype(m5), std::multimap<long, float>>);
 
-  // LWG4223: deduces multimap<const long&, float&>
-  //__gnu_test::test_input_range<std::pair<const long&, float&>> r3(0, 0);
-  // std::multimap m6(std::from_range, r3);
+  __gnu_test::test_input_range<std::pair<const long&, float&>> r3(0, 0);
+  std::multimap m6(std::from_range, r3);
+  static_assert(std::is_same_v<decltype(m6), std::multimap<long, float>>);
 
-  // LWG4223: no deduction guide
-  // __gnu_test::test_input_range<std::tuple<long, float>> r4(0, 0);
-  // std::multimap m7(std::from_range, r4);
+  __gnu_test::test_input_range<std::tuple<long, float>> r4(0, 0);
+  std::multimap m7(std::from_range, r4);
+  static_assert(std::is_same_v<decltype(m7), std::multimap<long, float>>);
+  std::multimap it7(r4.begin(), r4.begin());
+  static_assert(std::is_same_v<decltype(it7), std::multimap<long, float>>);
 }
 
 template<typename T, typename U>
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_map/cons/from_range.cc b/libstdc++-v3/testsuite/23_containers/unordered_map/cons/from_range.cc
index b12ba991a..04479a5e5 100644
--- a/libstdc++-v3/testsuite/23_containers/unordered_map/cons/from_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/unordered_map/cons/from_range.cc
@@ -78,17 +78,17 @@ test_deduction_guide()
 
   __gnu_test::test_input_range<std::pair<const long, const float>> r2(0, 0);
   std::unordered_map m9(std::from_range, r2);
-  static_assert(std::is_same_v<
-    decltype(m9),
-    std::unordered_map<long, const float>>);
+  static_assert(std::is_same_v<decltype(m9), std::unordered_map<long, float>>);
 
-  // LWG4223: deduces map<const long&, float&>
-  // __gnu_test::test_input_range<std::pair<const long&, float&>> r3(0, 0);
-  // std::unordered_map m10(std::from_range, r3);
+  __gnu_test::test_input_range<std::pair<const long&, float&>> r3(0, 0);
+  std::unordered_map m10(std::from_range, r3);
+  static_assert(std::is_same_v<decltype(m10), std::unordered_map<long, float>>);
 
-  // LWG4223: no deduction guide
-  // __gnu_test::test_input_range<std::tuple<long, float>> r4(0, 0);
-  // std::unordered_map m11(std::from_range, r4);
+  __gnu_test::test_input_range<std::tuple<long, float>> r4(0, 0);
+  std::unordered_map m11(std::from_range, r4);
+  static_assert(std::is_same_v<decltype(m11), std::unordered_map<long, float>>);
+  std::unordered_map it11(r4.begin(), r4.begin());
+  static_assert(std::is_same_v<decltype(it11), std::unordered_map<long, float>>);
 }
 
 template<typename T, typename U>
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/from_range.cc b/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/from_range.cc
index d893acb62..60c42519f 100644
--- a/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/from_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/from_range.cc
@@ -86,15 +86,23 @@ test_deduction_guide()
   std::unordered_multimap m9(std::from_range, r2);
   static_assert(std::is_same_v<
     decltype(m9),
-    std::unordered_multimap<long, const float>>);
+    std::unordered_multimap<long, float>>);
 
-  // LWG4223: deduces map<const long&, float&>
-  // __gnu_test::test_input_range<std::pair<const long&, float&>> r3(0, 0);
-  // std::unordered_multimap m10(std::from_range, r3);
+  __gnu_test::test_input_range<std::pair<const long&, float&>> r3(0, 0);
+  std::unordered_multimap m10(std::from_range, r3);
+  static_assert(std::is_same_v<
+    decltype(m10),
+    std::unordered_multimap<long, float>>);
 
-  // LWG4223: no deduction guide
-  // __gnu_test::test_input_range<std::tuple<long, float>> r4(0, 0);
-  // std::unordered_multimap m11(std::from_range, r4);
+  __gnu_test::test_input_range<std::tuple<long, float>> r4(0, 0);
+  std::unordered_multimap m11(std::from_range, r4);
+  static_assert(std::is_same_v<
+    decltype(m11),
+    std::unordered_multimap<long, float>>);
+  std::unordered_multimap it11(r4.begin(), r4.begin());
+  static_assert(std::is_same_v<
+    decltype(it11),
+    std::unordered_multimap<long, float>>);
 }
 
 template<typename T, typename U>

```

### [PATCH v3 05/23] libstdc++: Preserve the including file's pedantic diagnostics

```diff
diff --git a/libstdc++-v3/include/bits/ranges_base.h b/libstdc++-v3/include/bits/ranges_base.h
index dda7925fd..0b2ed976a 100644
--- a/libstdc++-v3/include/bits/ranges_base.h
+++ b/libstdc++-v3/include/bits/ranges_base.h
@@ -43,15 +43,6 @@
 # include <bits/utility.h> // for tuple_element_t
 #endif
 
-#pragma GCC diagnostic push
-#pragma GCC diagnostic ignored "-Wpedantic" // __int128
-
-#if __glibcxx_algorithm_default_value_type // C++ >= 26
-# define _GLIBCXX26_RANGE_ALGO_DEF_VAL_T(_I, _P) = projected_value_t<_I, _P>
-#else
-# define _GLIBCXX26_RANGE_ALGO_DEF_VAL_T(_I, _P)
-#endif
-
 #ifdef __cpp_lib_concepts
 namespace std _GLIBCXX_VISIBILITY(default)
 {
@@ -80,11 +71,11 @@ namespace ranges
       { return static_cast<make_unsigned_t<_Tp>>(__t); }
 
 #if defined __STRICT_ANSI__ && defined __SIZEOF_INT128__
-    constexpr unsigned __int128
+    __extension__ constexpr unsigned __int128
     __to_unsigned_like(__int128 __t) noexcept
     { return __t; }
 
-    constexpr unsigned __int128
+    __extension__ constexpr unsigned __int128
     __to_unsigned_like(unsigned __int128 __t) noexcept
     { return __t; }
 #endif
@@ -399,7 +390,7 @@ namespace ranges
 #if defined __STRICT_ANSI__ && defined __SIZEOF_INT128__
 	  // For strict-ansi modes integral<__int128> is false
 	  else if constexpr (__detail::__is_int128<__size_type>)
-	    return static_cast<__int128>(__size);
+	    return __extension__ static_cast<__int128>(__size);
 #endif
 	  else // Must be one of __max_diff_type or __max_size_type.
 	    return __detail::__max_diff_type(__size);
diff --git a/libstdc++-v3/testsuite/std/ranges/diagnostic-scope.cc b/libstdc++-v3/testsuite/std/ranges/diagnostic-scope.cc
new file mode 100644
index 000000000..4adaccaca
--- /dev/null
+++ b/libstdc++-v3/testsuite/std/ranges/diagnostic-scope.cc
@@ -0,0 +1,5 @@
+// { dg-do compile { target c++20 } }
+// { dg-options "-Wpedantic" }
+
+#include <ranges>
+int z[0]; // { dg-warning "zero-size array" }

```

### [PATCH v3 06/23] libstdc++: Exercise both deque range insertion paths

```diff
diff --git a/libstdc++-v3/testsuite/23_containers/deque/modifiers/insert/insert_range_overloads.cc b/libstdc++-v3/testsuite/23_containers/deque/modifiers/insert/insert_range_overloads.cc
new file mode 100644
index 000000000..2ceee3368
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/deque/modifiers/insert/insert_range_overloads.cc
@@ -0,0 +1,22 @@
+// { dg-do run { target c++23 } }
+
+#include <deque>
+#include <ranges>
+#include <sstream>
+#include <testsuite_hooks.h>
+
+int main()
+{
+  std::deque<int> a{1, 4};
+  int values[] = {2, 3};
+  const auto i = a.insert_range(a.begin() + 1, values);
+  VERIFY( *i == 2 );
+  VERIFY( (a == std::deque<int>{1, 2, 3, 4}) );
+
+  std::istringstream stream("2 3");
+  auto input = std::views::istream<int>(stream);
+  std::deque<int> b{1, 4};
+  const auto j = b.insert_range(b.begin() + 1, input);
+  VERIFY( *j == 2 );
+  VERIFY( b == a );
+}

```

### [PATCH v3 07/23] libstdc++: Guard reused nodes during unique-key list assignment

```diff
diff --git a/libstdc++-v3/include/bits/hashtable.h b/libstdc++-v3/include/bits/hashtable.h
index 90e1c5a32..3db8ba646 100644
--- a/libstdc++-v3/include/bits/hashtable.h
+++ b/libstdc++-v3/include/bits/hashtable.h
@@ -627,7 +627,9 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 		size_type __bkt = _M_bucket_index(__code);
 		if (_M_find_node(__bkt, __k, __code))
 		  continue; // Found existing element with equivalent key
-		_M_insert_unique_node(__bkt, __code, __roan(__e));
+		_Scoped_node __node { __roan(__e), this };
+		_M_insert_unique_node(__bkt, __code, __node._M_node);
+		__node._M_node = nullptr;
 	      }
 	    else
 	      {
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_set/modifiers/assign-throw.cc b/libstdc++-v3/testsuite/23_containers/unordered_set/modifiers/assign-throw.cc
new file mode 100644
index 000000000..ad3e4657b
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/unordered_set/modifiers/assign-throw.cc
@@ -0,0 +1,28 @@
+// { dg-do run { target c++11 } }
+// { dg-require-effective-target exceptions_enabled }
+
+#include <unordered_set>
+#include <new>
+int live;
+template<class T> struct counted : std::allocator<T> {
+  counted() = default;
+  template<class U> counted(const counted<U>&) {}
+  template<class U> struct rebind { using other = counted<U>; };
+  T* allocate(std::size_t n) {
+    if (n > 1) throw std::bad_alloc();
+    auto p = std::allocator<T>::allocate(n);
+    ++live;
+    return p;
+  }
+  void deallocate(T* p, std::size_t n) {
+    --live;
+    std::allocator<T>::deallocate(p,n);
+  }
+};
+int main() {
+  try {
+    std::unordered_set<int,std::hash<int>,std::equal_to<int>,counted<int>> s;
+    s = {9};
+  } catch (const std::bad_alloc&) { return live != 0; }
+  return 2;
+}

```

### [PATCH v3 08/23] libstdc++: Balance diagnostic state in hashtable.h

```diff
diff --git a/libstdc++-v3/include/bits/hashtable.h b/libstdc++-v3/include/bits/hashtable.h
index 3db8ba646..e5c119ea2 100644
--- a/libstdc++-v3/include/bits/hashtable.h
+++ b/libstdc++-v3/include/bits/hashtable.h
@@ -1083,7 +1083,6 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 	  else
 	    return _M_emplace_multi(__hint, std::forward<_Pair>(__v));
 	}
-#pragma GCC diagnostic pop
 
       // Erase
       iterator
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_set/diagnostic-scope.cc b/libstdc++-v3/testsuite/23_containers/unordered_set/diagnostic-scope.cc
new file mode 100644
index 000000000..a8a29b525
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/unordered_set/diagnostic-scope.cc
@@ -0,0 +1,9 @@
+// { dg-do run { target c++17 } }
+// { dg-options "-Werror=deprecated-declarations" }
+
+#pragma GCC diagnostic push
+#pragma GCC diagnostic ignored "-Wdeprecated-declarations"
+#include <unordered_set>
+[[deprecated]] void retired() {}
+int main(){ retired(); }
+#pragma GCC diagnostic pop

```

### [PATCH v3 09/23] libstdc++: Limit container header requests to intended features

```diff
diff --git a/libstdc++-v3/include/std/deque b/libstdc++-v3/include/std/deque
index 5d59915a3..6687f6139 100644
--- a/libstdc++-v3/include/std/deque
+++ b/libstdc++-v3/include/std/deque
@@ -68,8 +68,6 @@
 #include <bits/range_access.h>
 #include <bits/deque.tcc>
 
-#define __glibcxx_want_algorithm_default_value_type
-#define __glibcxx_want_allocator_traits_is_always_equal
 #define __glibcxx_want_containers_ranges
 #define __glibcxx_want_erase_if
 #define __glibcxx_want_nonmember_container_access
diff --git a/libstdc++-v3/include/std/forward_list b/libstdc++-v3/include/std/forward_list
index f3b90681d..e57460136 100644
--- a/libstdc++-v3/include/std/forward_list
+++ b/libstdc++-v3/include/std/forward_list
@@ -45,8 +45,6 @@
 # include <debug/forward_list>
 #endif
 
-#define __glibcxx_want_algorithm_default_value_type
-#define __glibcxx_want_allocator_traits_is_always_equal
 #define __glibcxx_want_containers_ranges
 #define __glibcxx_want_erase_if
 #define __glibcxx_want_incomplete_container_elements
diff --git a/libstdc++-v3/include/std/list b/libstdc++-v3/include/std/list
index 37cc3c83f..0b8edc383 100644
--- a/libstdc++-v3/include/std/list
+++ b/libstdc++-v3/include/std/list
@@ -69,8 +69,6 @@
 # include <debug/list>
 #endif
 
-#define __glibcxx_want_algorithm_default_value_type
-#define __glibcxx_want_allocator_traits_is_always_equal
 #define __glibcxx_want_containers_ranges
 #define __glibcxx_want_erase_if
 #define __glibcxx_want_incomplete_container_elements
diff --git a/libstdc++-v3/include/std/map b/libstdc++-v3/include/std/map
index dcb8605a5..7bdcf9428 100644
--- a/libstdc++-v3/include/std/map
+++ b/libstdc++-v3/include/std/map
@@ -69,7 +69,6 @@
 # include <debug/map>
 #endif
 
-#define __glibcxx_want_allocator_traits_is_always_equal
 #define __glibcxx_want_containers_ranges
 #define __glibcxx_want_erase_if
 #define __glibcxx_want_generic_associative_lookup
diff --git a/libstdc++-v3/include/std/set b/libstdc++-v3/include/std/set
index ce72f8147..2a8718291 100644
--- a/libstdc++-v3/include/std/set
+++ b/libstdc++-v3/include/std/set
@@ -69,7 +69,6 @@
 # include <debug/set>
 #endif
 
-#define __glibcxx_want_allocator_traits_is_always_equal
 #define __glibcxx_want_containers_ranges
 #define __glibcxx_want_erase_if
 #define __glibcxx_want_generic_associative_lookup
diff --git a/libstdc++-v3/include/std/unordered_map b/libstdc++-v3/include/std/unordered_map
index e9fb8f504..84ac476c4 100644
--- a/libstdc++-v3/include/std/unordered_map
+++ b/libstdc++-v3/include/std/unordered_map
@@ -46,7 +46,6 @@
 # include <debug/unordered_map>
 #endif
 
-#define __glibcxx_want_allocator_traits_is_always_equal
 #define __glibcxx_want_containers_ranges
 #define __glibcxx_want_erase_if
 #define __glibcxx_want_generic_unordered_lookup
diff --git a/libstdc++-v3/include/std/unordered_set b/libstdc++-v3/include/std/unordered_set
index 5fe82bd11..be0d5df4d 100644
--- a/libstdc++-v3/include/std/unordered_set
+++ b/libstdc++-v3/include/std/unordered_set
@@ -46,7 +46,6 @@
 # include <debug/unordered_set>
 #endif
 
-#define __glibcxx_want_allocator_traits_is_always_equal
 #define __glibcxx_want_containers_ranges
 #define __glibcxx_want_erase_if
 #define __glibcxx_want_generic_unordered_lookup
diff --git a/libstdc++-v3/testsuite/23_containers/headers/range-macros.cc b/libstdc++-v3/testsuite/23_containers/headers/range-macros.cc
new file mode 100644
index 000000000..0ab65c11c
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/headers/range-macros.cc
@@ -0,0 +1,13 @@
+// { dg-do run { target c++11 } }
+
+#include <deque>
+#include <list>
+#include <forward_list>
+#include <map>
+#include <set>
+#include <unordered_map>
+#include <unordered_set>
+#if defined __cpp_lib_allocator_traits_is_always_equal || defined __glibcxx_want_algorithm_default_value_type
+#error unrelated feature
+#endif
+int main(){}

```

### [PATCH v3 10/23] libstdc++: Missing 'constexpr' in vector's from_range ctor [PR119282]

```diff
diff --git a/libstdc++-v3/include/bits/stl_vector.h b/libstdc++-v3/include/bits/stl_vector.h
index d03bab6fb..aa0a9b3b2 100644
--- a/libstdc++-v3/include/bits/stl_vector.h
+++ b/libstdc++-v3/include/bits/stl_vector.h
@@ -781,7 +781,7 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	      // but will not destroy elements. This RAII type destroys them.
 	      struct _Clear
 	      {
-		~_Clear() { if (_M_this) _M_this->clear(); }
+		constexpr ~_Clear() { if (_M_this) _M_this->clear(); }
 		vector* _M_this;
 	      } __guard{this};
 
diff --git a/libstdc++-v3/testsuite/std/ranges/conv/1.cc b/libstdc++-v3/testsuite/std/ranges/conv/1.cc
index 4d331faa4..872258f7e 100644
--- a/libstdc++-v3/testsuite/std/ranges/conv/1.cc
+++ b/libstdc++-v3/testsuite/std/ranges/conv/1.cc
@@ -487,6 +487,18 @@ test_lwg2713()
   VERIFY( m4.get_allocator() == alloc );
 }
 
+constexpr bool
+test_pr119282()
+{
+  // PR libstdc++/119282
+  auto v = std::array{1, 2, 3}
+    | std::views::transform([](auto x) { return std::array{x}; })
+    | std::views::join
+    | std::ranges::to<std::vector>();
+  VERIFY( std::ranges::size(v) == 3 );
+  return true;
+}
+
 int main()
 {
   test_p1206r7_examples();
@@ -502,4 +514,5 @@ int main()
   test_constexpr();
   test_sfinae();
   test_composition();
+  static_assert(test_pr119282());
 }

```

### [PATCH v3 11/23] libstdc++: Fix vector(from_range_t, R&&) for exceptions [PR120367]

```diff
diff --git a/libstdc++-v3/include/bits/stl_vector.h b/libstdc++-v3/include/bits/stl_vector.h
index aa0a9b3b2..d04bc7c4a 100644
--- a/libstdc++-v3/include/bits/stl_vector.h
+++ b/libstdc++-v3/include/bits/stl_vector.h
@@ -761,7 +761,7 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
       template<__detail::__container_compatible_range<_Tp> _Rg>
 	constexpr
 	vector(from_range_t, _Rg&& __rg, const _Alloc& __a = _Alloc())
-	: _Base(__a)
+	: vector(__a)
 	{
 	  if constexpr (ranges::forward_range<_Rg> || ranges::sized_range<_Rg>)
 	    {
@@ -769,27 +769,16 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	      pointer __start =
 		this->_M_allocate(_S_check_init_len(__n,
 						    _M_get_Tp_allocator()));
-	      _Guard_alloc __guard(__start, __n, *this);
 	      this->_M_impl._M_finish = this->_M_impl._M_start = __start;
 	      this->_M_impl._M_end_of_storage = __start + __n;
 	      _Base::_M_append_range(__rg);
-	      (void) __guard._M_release();
 	    }
 	  else
 	    {
-	      // If an exception is thrown ~_Base() will deallocate storage,
-	      // but will not destroy elements. This RAII type destroys them.
-	      struct _Clear
-	      {
-		constexpr ~_Clear() { if (_M_this) _M_this->clear(); }
-		vector* _M_this;
-	      } __guard{this};
-
 	      auto __first = ranges::begin(__rg);
 	      const auto __last = ranges::end(__rg);
 	      for (; __first != __last; ++__first)
 		emplace_back(*__first);
-	      __guard._M_this = nullptr;
 	    }
 	}
 #endif
diff --git a/libstdc++-v3/testsuite/23_containers/vector/cons/from_range.cc b/libstdc++-v3/testsuite/23_containers/vector/cons/from_range.cc
index 5645be21e..3784b9cd6 100644
--- a/libstdc++-v3/testsuite/23_containers/vector/cons/from_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/vector/cons/from_range.cc
@@ -1,4 +1,4 @@
-// { dg-do compile { target c++23 } }
+// { dg-do run { target c++23 } }
 
 #include <vector>
 
@@ -85,7 +85,7 @@ test_ranges()
   do_test_a<test_forward_range<short>>();
   do_test_a<test_input_range<short>>();
 
-  // Not lvalue-convertible to bool
+  // Not lvalue-convertible to int
   struct C {
     C(int v) : val(v) { }
     operator int() && { return val; }
@@ -93,7 +93,7 @@ test_ranges()
     int val;
   };
   using rvalue_input_range = test_range<C, input_iterator_wrapper_rval>;
-  do_test<rvalue_input_range, std::allocator<int>>();
+  do_test<rvalue_input_range>(std::allocator<int>());
 
   return true;
 }
@@ -102,12 +102,34 @@ constexpr bool
 test_constexpr()
 {
   // XXX: this doesn't test the non-forward_range code paths are constexpr.
-  do_test<std::span<short>, std::allocator<int>>;
+  do_test<std::span<short>>(std::allocator<int>());
   return true;
 }
 
+void
+test_pr120367()
+{
+#ifdef __cpp_exceptions
+  struct X
+  {
+    X(int) { throw 1; }     // Cannot successfully construct an X.
+    ~X() { VERIFY(false); } // So should never need to destroy one.
+  };
+
+  try
+  {
+    int i[1]{};
+    std::vector<X> v(std::from_range, i);
+  }
+  catch (int)
+  {
+  }
+#endif
+}
+
 int main()
 {
   test_ranges();
   static_assert( test_constexpr() );
+  test_pr120367();
 }

```

### [PATCH v3 12/23] libstdc++: Include missing algorithm header in priority_queue tests.

```diff
diff --git a/libstdc++-v3/testsuite/23_containers/priority_queue/members/push_range.cc b/libstdc++-v3/testsuite/23_containers/priority_queue/members/push_range.cc
index 7ab7ad199..2f7765231 100644
--- a/libstdc++-v3/testsuite/23_containers/priority_queue/members/push_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/priority_queue/members/push_range.cc
@@ -1,5 +1,6 @@
 // { dg-do run { target c++23 } }
 
+#include <algorithm>
 #include <queue>
 #include <ranges>
 #include <span>

```

### [PATCH v3 14/23] libstdc++: Cast difference_type for insert_range unordered non-unique containers [PR119358]

```diff
diff --git a/libstdc++-v3/include/bits/unordered_map.h b/libstdc++-v3/include/bits/unordered_map.h
index ecb6320e5..0b385d1cd 100644
--- a/libstdc++-v3/include/bits/unordered_map.h
+++ b/libstdc++-v3/include/bits/unordered_map.h
@@ -1812,7 +1812,7 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	    return;
 
 	  if constexpr (ranges::forward_range<_Rg> || ranges::sized_range<_Rg>)
-	    _M_h._M_rehash_insert(ranges::distance(__rg));
+	    _M_h._M_rehash_insert(size_type(ranges::distance(__rg)));
 	  else
 	    _M_h._M_rehash_insert(1);
 
diff --git a/libstdc++-v3/include/bits/unordered_set.h b/libstdc++-v3/include/bits/unordered_set.h
index 7f356bec4..0e3cfcd3b 100644
--- a/libstdc++-v3/include/bits/unordered_set.h
+++ b/libstdc++-v3/include/bits/unordered_set.h
@@ -1493,7 +1493,7 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	    return;
 
 	  if constexpr (ranges::forward_range<_Rg> || ranges::sized_range<_Rg>)
-	    _M_h._M_rehash_insert(ranges::distance(__rg));
+	    _M_h._M_rehash_insert(size_type(ranges::distance(__rg)));
 	  else
 	    _M_h._M_rehash_insert(1);
 
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/from_range.cc b/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/from_range.cc
index 60c42519f..4567bd8aa 100644
--- a/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/from_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/from_range.cc
@@ -244,7 +244,18 @@ test_ranges()
   return true;
 }
 
+void test_PR119358() {
+#ifdef __SIZEOF_INT128__
+  auto r = std::views::iota(__int128(0))
+	 | std::views::take(5);
+  auto z = std::views::zip(r, r);
+  std::unordered_multimap<__int128, __int128> m(std::from_range, z);
+  VERIFY( std::ranges::is_permutation(m, z) );
+#endif
+}
+
 int main()
 {
   test_ranges();
+  test_PR119358();
 }
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_multiset/cons/from_range.cc b/libstdc++-v3/testsuite/23_containers/unordered_multiset/cons/from_range.cc
index f1fbe54a5..d44598d7d 100644
--- a/libstdc++-v3/testsuite/23_containers/unordered_multiset/cons/from_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/unordered_multiset/cons/from_range.cc
@@ -199,7 +199,17 @@ test_ranges()
   return true;
 }
 
+void test_PR119358() {
+#ifdef __SIZEOF_INT128__
+  auto r = std::views::iota(__int128(0))
+	 | std::views::take(5);
+  std::unordered_multiset<__int128> s(std::from_range, r);
+  VERIFY( std::ranges::is_permutation(s, r) );
+#endif
+}
+
 int main()
 {
   test_ranges();
+  test_PR119358();
 }

```

### [PATCH v3 15/23] libstdc++: Fix std::vector<bool>::emplace to forward parameter

```diff
diff --git a/libstdc++-v3/include/bits/stl_bvector.h b/libstdc++-v3/include/bits/stl_bvector.h
index 0436b8a4d..7eaadd4ab 100644
--- a/libstdc++-v3/include/bits/stl_bvector.h
+++ b/libstdc++-v3/include/bits/stl_bvector.h
@@ -1440,7 +1440,7 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 #endif
 	emplace_back(_Args&&... __args)
 	{
-	  push_back(bool(__args...));
+	  push_back(bool(std::forward<_Args>(__args)...));
 #if __cplusplus > 201402L
 	  return back();
 #endif
@@ -1450,7 +1450,7 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	_GLIBCXX20_CONSTEXPR
 	iterator
 	emplace(const_iterator __pos, _Args&&... __args)
-	{ return insert(__pos, bool(__args...)); }
+	{ return insert(__pos, bool(std::forward<_Args>(__args)...)); }
 #endif
 
     protected:
diff --git a/libstdc++-v3/testsuite/23_containers/vector/bool/emplace_rvalue.cc b/libstdc++-v3/testsuite/23_containers/vector/bool/emplace_rvalue.cc
new file mode 100644
index 000000000..5dea2426d
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/vector/bool/emplace_rvalue.cc
@@ -0,0 +1,24 @@
+// { dg-do compile { target c++11 } }
+
+#include <vector>
+
+struct S
+{
+  explicit operator bool() &&;
+};
+
+void
+test_emplace_back()
+{
+  S s;
+  std::vector<bool> v;
+  v.emplace_back(std::move(s));
+}
+
+void
+test_emplace()
+{
+  S s;
+  std::vector<bool> v;
+  v.emplace(v.begin(), std::move(s));
+}

```

### [PATCH v3 16/23] libstdc++: Fix return value of vector::insert_range

```diff
diff --git a/libstdc++-v3/include/bits/stl_bvector.h b/libstdc++-v3/include/bits/stl_bvector.h
index 7eaadd4ab..54dc8ce42 100644
--- a/libstdc++-v3/include/bits/stl_bvector.h
+++ b/libstdc++-v3/include/bits/stl_bvector.h
@@ -1314,9 +1314,9 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 		      std::copy_backward(__pos._M_const_cast(), end(),
 					 this->_M_impl._M_finish
 					   + difference_type(__n));
-		      auto __i = ranges::copy(__rg, __pos._M_const_cast()).out;
+		      ranges::copy(__rg, __pos._M_const_cast());
 		      this->_M_impl._M_finish += difference_type(__n);
-		      return __i;
+		      return __pos._M_const_cast();
 		    }
 		  else
 		    {
@@ -1328,9 +1328,9 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 		      iterator __i = _M_copy_aligned(__begin,
 						     __pos._M_const_cast(),
 						     __start);
-		      __i = ranges::copy(__rg, __i).out;
+		      iterator __j = ranges::copy(__rg, __i).out;
 		      iterator __finish = std::copy(__pos._M_const_cast(),
-						    __end, __i);
+						    __end, __j);
 		      this->_M_deallocate();
 		      this->_M_impl._M_end_of_storage = __q + _S_nword(__len);
 		      this->_M_impl._M_start = __start;
diff --git a/libstdc++-v3/include/bits/vector.tcc b/libstdc++-v3/include/bits/vector.tcc
index c53c37589..f4b5400cf 100644
--- a/libstdc++-v3/include/bits/vector.tcc
+++ b/libstdc++-v3/include/bits/vector.tcc
@@ -984,8 +984,9 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
       {
 	if (__pos == cend())
 	  {
+	    const auto __ins_idx = size();
 	    append_range(std::forward<_Rg>(__rg));
-	    return end();
+	    return begin() + __ins_idx;
 	  }
 
 	if constexpr (ranges::forward_range<_Rg>)
diff --git a/libstdc++-v3/testsuite/23_containers/vector/bool/modifiers/insert/insert_range.cc b/libstdc++-v3/testsuite/23_containers/vector/bool/modifiers/insert/insert_range.cc
index 82b67cdb8..913cb38a8 100644
--- a/libstdc++-v3/testsuite/23_containers/vector/bool/modifiers/insert/insert_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/vector/bool/modifiers/insert/insert_range.cc
@@ -1,4 +1,4 @@
-// { dg-do compile { target c++23 } }
+// { dg-do run { target c++23 } }
 
 #include <vector>
 #include <span>
@@ -29,22 +29,28 @@ do_test()
   v.insert_range(v.begin(), Range(a, a+4));
   VERIFY( eq(v, {a, a+4}) );
   v.clear();
-  v.insert_range(v.begin(), Range(a, a+5));
+  v.insert_range(v.begin(), Range(a+4, a+9));
   VERIFY( eq(v, {a+4, a+9}) );
   v.insert_range(v.begin(), Range(a, a+4));
   VERIFY( eq(v, a) );
   v.clear();
   v.shrink_to_fit();
-  v.insert_range(v.begin(), Range(a, a+3));
-  v.insert_range(v.end(), Range(a+6, a+9));
-  v.insert_range(v.begin()+3, Range(a+3, a+6));
+  auto it = v.insert_range(v.begin(), Range(a, a+3));
+  VERIFY( it == v.begin() );
+  it = v.insert_range(v.end(), Range(a+6, a+9));
+  VERIFY( it == v.begin()+3 );
+  it = v.insert_range(v.begin()+3, Range(a+3, a+6));
+  VERIFY( it == v.begin()+3 );
   VERIFY( eq(v, a) );
   v.resize(3);
-  v.insert_range(v.begin()+1, Range(a+4, a+9));
-  v.insert_range(v.begin()+1, Range(a+1, a+3));
+  it = v.insert_range(v.begin()+1, Range(a+4, a+9));
+  VERIFY( it == v.begin()+1 );
+  it = v.insert_range(v.begin()+1, Range(a+1, a+4));
+  VERIFY( it == v.begin()+1 );
   v.resize(9);
   VERIFY( eq(v, a) );
-  v.insert_range(v.begin(), Range(a, a));
+  it = v.insert_range(v.begin(), Range(a, a));
+  VERIFY( it == v.begin() );
   VERIFY( eq(v, a) );
 }
 
@@ -93,7 +99,7 @@ constexpr bool
 test_constexpr()
 {
   // XXX: this doesn't test the non-forward_range code paths are constexpr.
-  do_test<std::span<bool>, std::allocator<bool>>;
+  do_test<std::span<bool>, std::allocator<bool>>();
   return true;
 }
 
diff --git a/libstdc++-v3/testsuite/23_containers/vector/modifiers/insert/insert_range.cc b/libstdc++-v3/testsuite/23_containers/vector/modifiers/insert/insert_range.cc
index 4cfab10eb..4b98b6c4c 100644
--- a/libstdc++-v3/testsuite/23_containers/vector/modifiers/insert/insert_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/vector/modifiers/insert/insert_range.cc
@@ -1,4 +1,4 @@
-// { dg-do compile { target c++23 } }
+// { dg-do run { target c++23 } }
 
 #include <vector>
 #include <span>
@@ -33,22 +33,28 @@ do_test()
   v.insert_range(v.begin(), Range(a, a+4));
   VERIFY( eq(v, {a, a+4}) );
   v.clear();
-  v.insert_range(v.begin(), Range(a, a+5));
+  v.insert_range(v.begin(), Range(a+4, a+9));
   VERIFY( eq(v, {a+4, a+9}) );
   v.insert_range(v.begin(), Range(a, a+4));
   VERIFY( eq(v, a) );
   v.clear();
   v.shrink_to_fit();
-  v.insert_range(v.begin(), Range(a, a+3));
-  v.insert_range(v.end(), Range(a+6, a+9));
-  v.insert_range(v.begin()+3, Range(a+3, a+6));
+  auto it = v.insert_range(v.begin(), Range(a, a+3));
+  VERIFY( it == v.begin() );
+  it = v.insert_range(v.end(), Range(a+6, a+9));
+  VERIFY( it == v.begin()+3 );
+  it = v.insert_range(v.begin()+3, Range(a+3, a+6));
+  VERIFY( it == v.begin()+3 );
   VERIFY( eq(v, a) );
   v.resize(3);
-  v.insert_range(v.begin()+1, Range(a+4, a+9));
-  v.insert_range(v.begin()+1, Range(a+1, a+3));
+  it = v.insert_range(v.begin()+1, Range(a+4, a+9));
+  VERIFY( it == v.begin()+1 );
+  it = v.insert_range(v.begin()+1, Range(a+1, a+4));
+  VERIFY( it == v.begin()+1 );
   v.resize(9);
   VERIFY( eq(v, a) );
-  v.insert_range(v.begin() + 6, Range(a, a));
+  it = v.insert_range(v.begin() + 6, Range(a, a));
+  VERIFY( it == v.begin() + 6 );
   VERIFY( eq(v, a) );
 }
 
@@ -97,7 +103,7 @@ constexpr bool
 test_constexpr()
 {
   // XXX: this doesn't test the non-forward_range code paths are constexpr.
-  do_test<std::span<short>, std::allocator<int>>;
+  do_test<std::span<short>, std::allocator<int>>();
   return true;
 }
 

```

### [PATCH v3 17/23] libstdc++: Fix-self element self-assigments when inserting an empty range [PR121313]

```diff
diff --git a/libstdc++-v3/include/bits/vector.tcc b/libstdc++-v3/include/bits/vector.tcc
index f4b5400cf..c9576e8c7 100644
--- a/libstdc++-v3/include/bits/vector.tcc
+++ b/libstdc++-v3/include/bits/vector.tcc
@@ -991,15 +991,18 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 
 	if constexpr (ranges::forward_range<_Rg>)
 	  {
+	    const auto __ins_idx = __pos - cbegin();
+	    // Number of new elements to insert:
+	    const auto __n = size_type(ranges::distance(__rg));
+	    if (__n == 0)
+	      return begin() + __ins_idx;
+
 	    // Start of existing elements:
 	    pointer __old_start = this->_M_impl._M_start;
 	    // End of existing elements:
 	    pointer __old_finish = this->_M_impl._M_finish;
 	    // Insertion point:
-	    const auto __ins_idx = __pos - cbegin();
 	    pointer __ins = __old_start + __ins_idx;
-	    // Number of new elements to insert:
-	    const auto __n = size_type(ranges::distance(__rg));
 	    // Number of elements that can fit in unused capacity:
 	    const auto __cap = this->_M_impl._M_end_of_storage - __old_finish;
 	    if (__cap >= __n)
diff --git a/libstdc++-v3/testsuite/23_containers/vector/modifiers/insert/insert_range.cc b/libstdc++-v3/testsuite/23_containers/vector/modifiers/insert/insert_range.cc
index 4b98b6c4c..14fd0ff34 100644
--- a/libstdc++-v3/testsuite/23_containers/vector/modifiers/insert/insert_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/vector/modifiers/insert/insert_range.cc
@@ -86,7 +86,7 @@ test_ranges()
   do_test_a<test_forward_range<short>>();
   do_test_a<test_input_range<short>>();
 
-  // Not lvalue-convertible to bool
+  // Not lvalue-convertible to int
   struct C {
     C(int v) : val(v) { }
     operator int() && { return val; }
@@ -99,16 +99,67 @@ test_ranges()
   return true;
 }
 
+struct SelfAssignChecker {
+  static int moveCounter;
+  static int copyCounter;
+
+  SelfAssignChecker() = default;
+  constexpr SelfAssignChecker(int v) : val(v) { }
+  SelfAssignChecker(const SelfAssignChecker&) = default;
+  SelfAssignChecker(SelfAssignChecker&&) = default;
+
+  SelfAssignChecker operator=(const SelfAssignChecker& rhs)
+  {
+    if (this == &rhs)
+      ++copyCounter;
+    this->val = rhs.val;
+    return *this;
+  }
+
+  SelfAssignChecker operator=(SelfAssignChecker&& rhs)
+  {
+    if (this == &rhs)
+      ++moveCounter;
+    this->val = rhs.val;
+    return *this;
+  }
+
+  int val;
+
+  friend bool operator==(SelfAssignChecker, SelfAssignChecker) = default;
+};
+
+int SelfAssignChecker::moveCounter = 0;
+int SelfAssignChecker::copyCounter = 0;
+
+void
+test_pr121313()
+{
+  using namespace __gnu_test;
+
+  SelfAssignChecker::copyCounter = SelfAssignChecker::moveCounter = 0;
+  do_test<test_forward_range<int>, std::allocator<SelfAssignChecker>>();
+  VERIFY( SelfAssignChecker::moveCounter == 0 );
+  VERIFY( SelfAssignChecker::copyCounter == 0 );
+
+  SelfAssignChecker::copyCounter = SelfAssignChecker::moveCounter = 0;
+  do_test<test_input_range<int>, std::allocator<SelfAssignChecker>>();
+  VERIFY( SelfAssignChecker::moveCounter == 0 );
+  VERIFY( SelfAssignChecker::copyCounter == 0 );
+}
+
 constexpr bool
 test_constexpr()
 {
   // XXX: this doesn't test the non-forward_range code paths are constexpr.
   do_test<std::span<short>, std::allocator<int>>();
   return true;
+
 }
 
 int main()
 {
   test_ranges();
+  test_pr121313();
   static_assert( test_constexpr() );
 }

```

### [PATCH v3 18/23] libstdc++: Fix std::vector::append_range for overlapping ranges

```diff
diff --git a/libstdc++-v3/include/bits/stl_bvector.h b/libstdc++-v3/include/bits/stl_bvector.h
index 54dc8ce42..0a5ab0784 100644
--- a/libstdc++-v3/include/bits/stl_bvector.h
+++ b/libstdc++-v3/include/bits/stl_bvector.h
@@ -1026,8 +1026,25 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	assign_range(_Rg&& __rg)
 	{
 	  static_assert(assignable_from<bool&, ranges::range_reference_t<_Rg>>);
-	  clear();
-	  append_range(std::forward<_Rg>(__rg));
+	  if constexpr (ranges::forward_range<_Rg> || ranges::sized_range<_Rg>)
+	    {
+	      if (auto __n = size_type(ranges::distance(__rg)))
+		{
+		  reserve(__n);
+		  this->_M_impl._M_finish
+		      = ranges::copy(std::forward<_Rg>(__rg), begin()).out;
+		}
+	      else
+		clear();
+	    }
+	  else
+	    {
+	      clear();
+	      auto __first = ranges::begin(__rg);
+	      const auto __last = ranges::end(__rg);
+	      for (; __first != __last; ++__first)
+		emplace_back(*__first);
+	    }
 	}
 #endif
 
@@ -1354,24 +1371,53 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	constexpr void
 	append_range(_Rg&& __rg)
 	{
+	  // N.B. __rg may overlap with *this, so we must copy from __rg before
+	  // existing elements or iterators referring to *this are invalidated.
+	  // e.g. in v.append_range(views::concat(v, foo)) rg overlaps v.
 	  if constexpr (ranges::forward_range<_Rg> || ranges::sized_range<_Rg>)
 	    {
-	      reserve(size() + size_type(ranges::distance(__rg)));
-	      this->_M_impl._M_finish = ranges::copy(__rg, end()).out;
+	      const auto __n = size_type(ranges::distance(__rg));
+
+	      // If there is no existing storage, there are no iterators that
+	      // can be referring to our storage, so it's safe to allocate now.
+	      if (capacity() == 0)
+		reserve(__n);
+
+	      const auto __sz = size();
+	      const auto __capacity = capacity();
+	      if ((__capacity - __sz) >= __n)
+		{
+		  this->_M_impl._M_finish
+		      = ranges::copy(std::forward<_Rg>(__rg), end()).out;
+		  return;
+		}
+
+	      vector __tmp(get_allocator());
+	      __tmp.reserve(_M_check_len(__n, "vector::append_range"));
+	      __tmp._M_impl._M_finish
+		   = _M_copy_aligned(cbegin(), cend(), __tmp.begin());
+	      __tmp._M_impl._M_finish
+		   = ranges::copy(std::forward<_Rg>(__rg), __tmp.end()).out;
+	      swap(__tmp);
 	    }
 	  else
 	    {
 	      auto __first = ranges::begin(__rg);
 	      const auto __last = ranges::end(__rg);
-	      size_type __n = size();
-	      const size_type __cap = capacity();
-	      for (; __first != __last && __n < __cap; ++__first, (void)++__n)
+
+	      // Fill up to the end of current capacity.
+	      for (auto __free = capacity() - size();
+		   __first != __last && __free > 0;
+		   ++__first, (void) --__free)
 		emplace_back(*__first);
-	      if (__first != __last)
-		{
-		  ranges::subrange __rest(std::move(__first), __last);
-		  append_range(vector(from_range, __rest, get_allocator()));
-		}
+
+	      if (__first == __last)
+		return;
+
+	      // Copy the rest of the range to a new vector.
+	      ranges::subrange __rest(std::move(__first), __last);
+	      vector __tmp(from_range, __rest, get_allocator());
+	      insert(end(), __tmp.begin(), __tmp.end());
 	    }
 	}
 #endif // containers_ranges
diff --git a/libstdc++-v3/include/bits/stl_vector.h b/libstdc++-v3/include/bits/stl_vector.h
index d04bc7c4a..fbdf0fc47 100644
--- a/libstdc++-v3/include/bits/stl_vector.h
+++ b/libstdc++-v3/include/bits/stl_vector.h
@@ -1648,20 +1648,103 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	constexpr void
 	append_range(_Rg&& __rg)
 	{
+	  // N.B. __rg may overlap with *this, so we must copy from __rg before
+	  // existing elements or iterators referring to *this are invalidated.
+	  // e.g. in v.append_range(views::concat(v, foo)) rg overlaps v.
 	  if constexpr (ranges::forward_range<_Rg> || ranges::sized_range<_Rg>)
 	    {
 	      const auto __n = size_type(ranges::distance(__rg));
-	      reserve(size() + __n);
-	      _GLIBCXX_ASAN_ANNOTATE_GROW(__n);
-	      _Base::_M_append_range(__rg);
-	      _GLIBCXX_ASAN_ANNOTATE_GREW(__n);
+
+	      // If there is no existing storage, there are no iterators that
+	      // can be referring to our storage, so it's safe to allocate now.
+	      if (capacity() == 0)
+		reserve(__n);
+
+	      const auto __sz = size();
+	      const auto __capacity = capacity();
+	      if ((__capacity - __sz) >= __n)
+		{
+		  _GLIBCXX_ASAN_ANNOTATE_GROW(__n);
+		  _Base::_M_append_range(__rg);
+		  _GLIBCXX_ASAN_ANNOTATE_GREW(__n);
+		  return;
+		}
+
+	      const size_type __len = _M_check_len(__n, "vector::append_range");
+
+	      pointer __old_start = this->_M_impl._M_start;
+	      pointer __old_finish = this->_M_impl._M_finish;
+
+	      _Tp_alloc_type& __a = _M_get_Tp_allocator();
+	      const pointer __start = this->_M_allocate(__len);
+	      const pointer __mid = __start + __sz;
+	      const pointer __back = __mid + __n;
+	      _Guard_alloc __guard(__start, __len, *this);
+	      std::__uninitialized_copy_a(ranges::begin(__rg),
+					  ranges::end(__rg),
+					  __mid, __a);
+
+	      if constexpr (_S_use_relocate())
+		_S_relocate(__old_start, __old_finish, __start, __a);
+	      else
+		{
+		  // RAII type to destroy initialized elements.
+		  struct _Guard_elts
+		  {
+		    pointer _M_first, _M_last;  // Elements to destroy
+		    _Tp_alloc_type& _M_alloc;
+
+		    constexpr
+		    _Guard_elts(pointer __f, pointer __l, _Tp_alloc_type& __a)
+		    : _M_first(__f), _M_last(__l), _M_alloc(__a)
+		    { }
+
+		    constexpr
+		    ~_Guard_elts()
+		    { std::_Destroy(_M_first, _M_last, _M_alloc); }
+
+		    _Guard_elts(_Guard_elts&&) = delete;
+		  };
+		  _Guard_elts __guard_elts{__mid, __back, __a};
+
+		  std::__uninitialized_move_if_noexcept_a(__old_start, __old_finish,
+					      __start, __a);
+
+		  // Let old elements get destroyed by __guard_elts:
+		  __guard_elts._M_first = __old_start;
+		  __guard_elts._M_last = __old_finish;
+		}
+
+	      // Now give ownership of old storage to __guard:
+	      __guard._M_storage = __old_start;
+	      __guard._M_len = __capacity;
+	      // Finally, take ownership of new storage:
+	      this->_M_impl._M_start = __start;
+	      this->_M_impl._M_finish = __back;
+	      this->_M_impl._M_end_of_storage = __start + __len;
 	    }
 	  else
 	    {
 	      auto __first = ranges::begin(__rg);
 	      const auto __last = ranges::end(__rg);
-	      for (; __first != __last; ++__first)
+
+	      // Fill up to the end of current capacity.
+	      for (auto __free = capacity() - size();
+		   __first != __last && __free > 0;
+		   ++__first, (void) --__free)
 		emplace_back(*__first);
+
+	      if (__first == __last)
+		return;
+
+	      // Copy the rest of the range to a new vector.
+	      vector __tmp(_M_get_Tp_allocator());
+	      for (; __first != __last; ++__first)
+		__tmp.emplace_back(*__first);
+	      reserve(_M_check_len(__tmp.size(), "vector::append_range"));
+	      ranges::subrange __r(std::make_move_iterator(__tmp.begin()),
+				   std::make_move_iterator(__tmp.end()));
+	      append_range(__r); // This will take the fast path above.
 	    }
 	}
 #endif // containers_ranges
diff --git a/libstdc++-v3/include/bits/vector.tcc b/libstdc++-v3/include/bits/vector.tcc
index c9576e8c7..965062d56 100644
--- a/libstdc++-v3/include/bits/vector.tcc
+++ b/libstdc++-v3/include/bits/vector.tcc
@@ -1097,7 +1097,7 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	    return begin() + __ins_idx;
 	  }
 	else
-	  return insert_range(__pos, vector(from_range, std::move(__rg),
+	  return insert_range(__pos, vector(from_range, std::forward<_Rg>(__rg),
 					    _M_get_Tp_allocator()));
       }
 #endif // containers_ranges
diff --git a/libstdc++-v3/include/debug/vector b/libstdc++-v3/include/debug/vector
index 180e08e4d..6a2c7a18c 100644
--- a/libstdc++-v3/include/debug/vector
+++ b/libstdc++-v3/include/debug/vector
@@ -874,12 +874,12 @@ namespace __debug
 	constexpr void
 	assign_range(_Rg&& __rg)
 	{
-	  auto __old_begin = _Base::begin();
+	  auto __old_capacity = _Base::capacity();
 	  auto __old_size = _Base::size();
 	  _Base::assign_range(__rg);
 	  if (!std::__is_constant_evaluated())
 	    {
-	      if (_Base::begin() != __old_begin)
+	      if (_Base::capacity() != __old_capacity)
 		this->_M_invalidate_all();
 	      else if (_Base::size() < __old_size)
 		this->_M_invalidate_after_nth(_Base::size());
@@ -891,12 +891,11 @@ namespace __debug
 	constexpr iterator
 	insert_range(const_iterator __pos, _Rg&& __rg)
 	{
-	  auto __old_begin = _Base::begin();
-	  auto __old_size = _Base::size();
+	  auto __old_capacity = _Base::capacity();
 	  auto __res = _Base::insert_range(__pos.base(), __rg);
 	  if (!std::__is_constant_evaluated())
 	    {
-	      if (_Base::begin() != __old_begin)
+	      if (_Base::capacity() != __old_capacity)
 		this->_M_invalidate_all();
 	      this->_M_update_guaranteed_capacity();
 	    }
@@ -907,12 +906,11 @@ namespace __debug
 	constexpr void
 	append_range(_Rg&& __rg)
 	{
-	  auto __old_begin = _Base::begin();
-	  auto __old_size = _Base::size();
+	  auto __old_capacity = _Base::capacity();
 	  _Base::append_range(__rg);
 	  if (!std::__is_constant_evaluated())
 	    {
-	      if (_Base::begin() != __old_begin)
+	      if (_Base::capacity() != __old_capacity)
 		this->_M_invalidate_all();
 	      this->_M_update_guaranteed_capacity();
 	    }
diff --git a/libstdc++-v3/testsuite/23_containers/vector/bool/modifiers/insert/append_range.cc b/libstdc++-v3/testsuite/23_containers/vector/bool/modifiers/insert/append_range.cc
index e811a1697..43a698f65 100644
--- a/libstdc++-v3/testsuite/23_containers/vector/bool/modifiers/insert/append_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/vector/bool/modifiers/insert/append_range.cc
@@ -1,4 +1,4 @@
-// { dg-do compile { target c++23 } }
+// { dg-do run { target c++23 } }
 
 #include <vector>
 #include <span>
@@ -73,7 +73,7 @@ test_ranges()
     bool val;
   };
   using rvalue_input_range = test_range<C, input_iterator_wrapper_rval>;
-  do_test_a<rvalue_input_range>();
+  do_test<rvalue_input_range, std::allocator<bool>>();
 
   return true;
 }
@@ -82,7 +82,58 @@ constexpr bool
 test_constexpr()
 {
   // XXX: this doesn't test the non-forward_range code paths are constexpr.
-  do_test<std::span<short>, std::allocator<bool>>;
+  do_test<std::span<short>, std::allocator<bool>>();
+
+  // Some basic tests for overlapping ranges in constant expressions.
+  using I = std::vector<bool>::iterator;
+
+  struct InputRange
+  {
+    struct Sent { I end; };
+
+    struct Iter
+    {
+      using value_type = bool;
+      using difference_type = int;
+      constexpr explicit Iter(I i) : i(i) { }
+      constexpr Iter& operator++() { ++i; return *this; }
+      constexpr Iter operator++(int) { auto i = *this; ++i; return i; }
+      constexpr int operator*() const { return *i; }
+      constexpr bool operator==(const Iter&) const = default;
+      constexpr bool operator==(const Sent& s) const { return i == s.end; }
+      I i;
+    };
+
+    Iter iter;
+    Sent sent;
+
+    constexpr InputRange(I f, I l) : iter{f}, sent{l} { }
+    constexpr Iter begin() const { return iter; }
+    constexpr Sent end() const { return sent; }
+  };
+  static_assert( std::ranges::input_range<InputRange> );
+  static_assert( ! std::ranges::forward_range<InputRange> );
+
+  std::vector<bool> vec(5);
+
+  // Test overlapping input ranges
+  vec.resize(vec.capacity());
+  vec.append_range(InputRange(vec.begin(), vec.begin() + 3)); // no capacity
+  vec.reserve(vec.capacity() + 2);
+  vec.append_range(InputRange(vec.begin(), vec.begin() + 4)); // some capacity
+  vec.reserve(vec.capacity() + 6);
+  vec.append_range(InputRange(vec.begin(), vec.begin() + 5)); // enough capacity
+
+  using R = std::ranges::subrange<I>;
+
+  // Test overlapping forward ranges
+  vec.resize(vec.capacity());
+  vec.append_range(R(vec.begin(), vec.begin() + 3)); // no capacity
+  vec.reserve(vec.size() + 2);
+  vec.append_range(R(vec.begin(), vec.begin() + 4)); // some capacity
+  vec.reserve(vec.size() + 6);
+  vec.append_range(R(vec.begin(), vec.begin() + 5)); // enough capacity
+
   return true;
 }
 
diff --git a/libstdc++-v3/testsuite/23_containers/vector/modifiers/append_range.cc b/libstdc++-v3/testsuite/23_containers/vector/modifiers/append_range.cc
index ff86cb745..be097e2b1 100644
--- a/libstdc++-v3/testsuite/23_containers/vector/modifiers/append_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/vector/modifiers/append_range.cc
@@ -1,4 +1,4 @@
-// { dg-do compile { target c++23 } }
+// { dg-do run { target c++23 } }
 
 #include <vector>
 #include <span>
@@ -69,7 +69,7 @@ test_ranges()
   do_test_a<test_forward_range<short>>();
   do_test_a<test_input_range<short>>();
 
-  // Not lvalue-convertible to bool
+  // Not lvalue-convertible to int
   struct C {
     C(int v) : val(v) { }
     operator int() && { return val; }
@@ -82,16 +82,181 @@ test_ranges()
   return true;
 }
 
+void
+test_overlapping()
+{
+  using __gnu_test::test_input_range;
+  using __gnu_test::test_forward_range;
+
+  struct X {
+    unsigned* p;
+    constexpr X(int i = 0) : p(new unsigned(i)) { }
+    constexpr X(const X& m) : p(new unsigned(*m.p)) { }
+    constexpr X(X&& m) noexcept : p(m.p) { m.p = nullptr; }
+    constexpr ~X() { delete p; }
+  };
+
+  std::vector<X> vec;
+  unsigned size = 5;
+  vec.reserve(size);
+  for (unsigned i = 0; i < size; ++i)
+    vec.emplace_back(i);
+
+  // Append an input range that overlaps with vec.
+  {
+    __gnu_test::test_input_range<X> r(vec.data(), vec.data() + size);
+    vec.append_range(r);
+    VERIFY( vec.size() == 2 * size );
+    for (unsigned i = 0; i < size; ++i)
+    {
+      VERIFY( *vec[i].p == i );
+      VERIFY( *vec[i+size].p == i );
+    }
+  }
+
+  size = vec.size() - 2;
+  vec.resize(size);
+  for (unsigned i = 0; i < size; ++i)
+    *vec[i].p = i;
+
+  // Repeat with unused capacity in the vector.
+  {
+    __gnu_test::test_input_range<X> r(vec.data(), vec.data() + size);
+    vec.append_range(r);
+    VERIFY( vec.size() == 2 * size );
+    for (unsigned i = 0; i < size; ++i)
+    {
+      VERIFY( *vec[i].p == i );
+      VERIFY( *vec[i+size].p == i );
+    }
+  }
+
+  size = vec.size() - 2;
+  vec.resize(size);
+  for (unsigned i = 0; i < size; ++i)
+    *vec[i].p = i;
+
+  // Repeat with input range that doesn't overlap full vector.
+  {
+    __gnu_test::test_input_range<X> r(vec.data() + 1, vec.data() + 4);
+    vec.append_range(r);
+    VERIFY( vec.size() == size + 3 );
+    for (unsigned i = 0; i < size; ++i)
+    {
+      VERIFY( *vec[i].p == i );
+      if (i < 3)
+	VERIFY( *vec[i+size].p == i+1 );
+    }
+  }
+
+  size = 5;
+  vec.resize(size);
+  for (unsigned i = 0; i < size; ++i)
+    *vec[i].p = i;
+
+  // Append a forward range that overlaps with vec.
+  {
+    __gnu_test::test_forward_range<X> r(vec.data(), vec.data() + size);
+    vec.append_range(r);
+    VERIFY( vec.size() == 2 * size );
+    for (unsigned i = 0; i < size; ++i)
+    {
+      VERIFY( *vec[i].p == i );
+      VERIFY( *vec[i+size].p == i );
+    }
+  }
+
+  size = vec.size() - 2;
+  vec.resize(size);
+  for (unsigned i = 0; i < size; ++i)
+    *vec[i].p = i;
+
+  // Repeat with insufficient unused capacity in the vector.
+  {
+    __gnu_test::test_forward_range<X> r(vec.data(), vec.data() + size);
+    vec.append_range(r);
+    VERIFY( vec.size() == 2 * size );
+    for (unsigned i = 0; i < size; ++i)
+    {
+      VERIFY( *vec[i].p == i );
+      VERIFY( *vec[i+size].p == i );
+    }
+  }
+
+  size = vec.size() / 2;
+  vec.resize(size);
+
+  // Repeat with sufficient unused capacity in the vector.
+  {
+    __gnu_test::test_forward_range<X> r(vec.data(), vec.data() + size);
+    vec.append_range(r);
+    VERIFY( vec.size() == 2 * size );
+    for (unsigned i = 0; i < size; ++i)
+    {
+      VERIFY( *vec[i].p == i );
+      VERIFY( *vec[i+size].p == i );
+    }
+  }
+}
+
 constexpr bool
 test_constexpr()
 {
   // XXX: this doesn't test the non-forward_range code paths are constexpr.
-  do_test<std::span<short>, std::allocator<int>>;
+  do_test<std::span<short>, std::allocator<int>>();
+
+  // Some basic tests for overlapping ranges in constant expressions.
+  struct InputRange
+  {
+    struct Sent { const void* end; };
+
+    struct Iter
+    {
+      using value_type = int;
+      using difference_type = int;
+      constexpr explicit Iter(int* p) : ptr(p) { }
+      constexpr Iter& operator++() { ++ptr; return *this; }
+      constexpr Iter operator++(int) { auto i = *this; ++ptr; return i; }
+      constexpr int operator*() const { return *ptr; }
+      constexpr bool operator==(const Iter&) const = default;
+      constexpr bool operator==(const Sent& s) const { return ptr == s.end; }
+      int* ptr;
+    };
+
+    Iter iter;
+    Sent sent;
+
+    constexpr InputRange(int* f, int* l) : iter{f}, sent{l} { }
+    constexpr Iter begin() const { return iter; }
+    constexpr Sent end() const { return sent; }
+  };
+  static_assert( std::ranges::input_range<InputRange> );
+  static_assert( ! std::ranges::forward_range<InputRange> );
+
+  std::vector<int> vec(5);
+
+  // Test overlapping input ranges
+  vec.resize(vec.capacity());
+  vec.append_range(InputRange(vec.data(), vec.data() + 3)); // no capacity
+  vec.reserve(vec.capacity() + 2);
+  vec.append_range(InputRange(vec.data(), vec.data() + 4)); // some capacity
+  vec.reserve(vec.capacity() + 6);
+  vec.append_range(InputRange(vec.data(), vec.data() + 5)); // enough capacity
+
+  // Test overlapping forward ranges
+  vec.resize(vec.capacity());
+  vec.append_range(std::span<int>(vec));               // no capacity
+  vec.reserve(vec.size() + 2);
+  vec.append_range(std::span<int>(vec).subspan(1, 4)); // some capacity
+  vec.reserve(vec.size() + 6);
+  vec.append_range(std::span<int>(vec).subspan(1, 5)); // enough capacity
+
   return true;
 }
 
 int main()
 {
   test_ranges();
+  test_overlapping();
   static_assert( test_constexpr() );
 }
diff --git a/libstdc++-v3/testsuite/23_containers/vector/modifiers/debug-append.cc b/libstdc++-v3/testsuite/23_containers/vector/modifiers/debug-append.cc
new file mode 100644
index 000000000..ea401a781
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/vector/modifiers/debug-append.cc
@@ -0,0 +1,15 @@
+// { dg-do run { target c++23 } }
+
+#include <debug/vector>
+#include <span>
+#include <testsuite_hooks.h>
+int main()
+{
+  __gnu_debug::vector<int> v{1,2,3};
+  v.reserve(8);
+  auto i = v.begin();
+  v.append_range(std::span(v.data(), 2));
+  VERIFY( *i == 1 && v.size() == 5 && v.back() == 2 );
+  v.append_range(std::span(v.data(), 5));
+  VERIFY( v.size() == 10 && v.back() == 2 );
+}

```

### [PATCH v3 19/23] libstdc++: Fix std::unordered_set::emplace optimization [PR117686]

```diff
diff --git a/libstdc++-v3/include/bits/hashtable.h b/libstdc++-v3/include/bits/hashtable.h
index e5c119ea2..305920038 100644
--- a/libstdc++-v3/include/bits/hashtable.h
+++ b/libstdc++-v3/include/bits/hashtable.h
@@ -2226,9 +2226,9 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 	  }
 	else if constexpr (sizeof...(_Args) == 2)
 	  {
-	    pair<const _Args&...> __refs(__args...);
-	    if constexpr (__is_key_type<pair<_Args...>>)
+	    if constexpr (__is_key_type<pair<const _Args&...>>)
 	      {
+		pair<const _Args&...> __refs(__args...);
 		const auto& __key = _ExtractKey{}(__refs);
 		__kp = std::__addressof(__key);
 	      }
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_set/insert/117686.cc b/libstdc++-v3/testsuite/23_containers/unordered_set/insert/117686.cc
new file mode 100644
index 000000000..3baac16c2
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/unordered_set/insert/117686.cc
@@ -0,0 +1,16 @@
+// { dg-do compile { target c++11 } }
+// Bug 117686 - error in unordered_set::emplace
+
+#include <unordered_set>
+#include <utility>
+
+struct H {
+  std::size_t operator()(const std::pair<int, int>&) const { return 0; }
+};
+
+void
+test_117686()
+{
+  std::unordered_set<std::pair<int, int>, H> s;
+  s.emplace(1, 2);
+}

```

### [PATCH v3 20/23] libstdc++: Add missing constraints to vector and deque deduction guides

```diff
diff --git a/libstdc++-v3/include/bits/stl_deque.h b/libstdc++-v3/include/bits/stl_deque.h
index 5a7e3ed13..9cb05bbcb 100644
--- a/libstdc++-v3/include/bits/stl_deque.h
+++ b/libstdc++-v3/include/bits/stl_deque.h
@@ -2383,7 +2383,7 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 
 #if __glibcxx_containers_ranges // C++ >= 23
   template<ranges::input_range _Rg,
-	   typename _Alloc = allocator<ranges::range_value_t<_Rg>>>
+	   __allocator_like _Alloc = allocator<ranges::range_value_t<_Rg>>>
     deque(from_range_t, _Rg&&, _Alloc = _Alloc())
       -> deque<ranges::range_value_t<_Rg>, _Alloc>;
 #endif
diff --git a/libstdc++-v3/include/bits/stl_vector.h b/libstdc++-v3/include/bits/stl_vector.h
index fbdf0fc47..1a1b56a99 100644
--- a/libstdc++-v3/include/bits/stl_vector.h
+++ b/libstdc++-v3/include/bits/stl_vector.h
@@ -2296,7 +2296,7 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 
 #if __glibcxx_containers_ranges // C++ >= 23
   template<ranges::input_range _Rg,
-	   typename _Alloc = allocator<ranges::range_value_t<_Rg>>>
+	   __allocator_like _Alloc = allocator<ranges::range_value_t<_Rg>>>
     vector(from_range_t, _Rg&&, _Alloc = _Alloc())
       -> vector<ranges::range_value_t<_Rg>, _Alloc>;
 #endif
diff --git a/libstdc++-v3/include/debug/deque b/libstdc++-v3/include/debug/deque
index e277c18e6..812ce1a38 100644
--- a/libstdc++-v3/include/debug/deque
+++ b/libstdc++-v3/include/debug/deque
@@ -712,7 +712,7 @@ namespace __debug
 
 #if __glibcxx_containers_ranges // C++ >= 23
   template<ranges::input_range _Rg,
-	   typename _Alloc = allocator<ranges::range_value_t<_Rg>>>
+	   __allocator_like _Alloc = allocator<ranges::range_value_t<_Rg>>>
     deque(from_range_t, _Rg&&, _Alloc = _Alloc())
       -> deque<ranges::range_value_t<_Rg>, _Alloc>;
 #endif
diff --git a/libstdc++-v3/include/debug/vector b/libstdc++-v3/include/debug/vector
index 6a2c7a18c..71a0e75b9 100644
--- a/libstdc++-v3/include/debug/vector
+++ b/libstdc++-v3/include/debug/vector
@@ -999,7 +999,7 @@ namespace __debug
 
 #if __glibcxx_containers_ranges // C++ >= 23
   template<ranges::input_range _Rg,
-	   typename _Alloc = allocator<ranges::range_value_t<_Rg>>>
+	   __allocator_like _Alloc = allocator<ranges::range_value_t<_Rg>>>
     vector(from_range_t, _Rg&&, _Alloc = _Alloc())
       -> vector<ranges::range_value_t<_Rg>, _Alloc>;
 #endif
diff --git a/libstdc++-v3/testsuite/23_containers/deque/cons/deduction_c++23.cc b/libstdc++-v3/testsuite/23_containers/deque/cons/deduction_c++23.cc
new file mode 100644
index 000000000..5893de92d
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/deque/cons/deduction_c++23.cc
@@ -0,0 +1,14 @@
+// { dg-do compile { target c++23 } }
+
+#include <deque>
+#include <testsuite_iterators.h>
+
+using Range = __gnu_test::test_input_range<int>;
+
+template<typename Alloc>
+concept can_deduce_deque = requires(Range r, Alloc a) {
+  std::deque(std::from_range, r, a);
+};
+
+// Deduction should fail because int does not qualify as an allocator.
+static_assert( ! can_deduce_deque<int> );
diff --git a/libstdc++-v3/testsuite/23_containers/vector/cons/deduction_c++23.cc b/libstdc++-v3/testsuite/23_containers/vector/cons/deduction_c++23.cc
new file mode 100644
index 000000000..1a442a8ed
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/vector/cons/deduction_c++23.cc
@@ -0,0 +1,14 @@
+// { dg-do compile { target c++23 } }
+
+#include <vector>
+#include <testsuite_iterators.h>
+
+using Range = __gnu_test::test_input_range<int>;
+
+template<typename Alloc>
+concept can_deduce_vector = requires(Range r, Alloc a) {
+  std::vector(std::from_range, r, a);
+};
+
+// Deduction should fail because int does not qualify as an allocator.
+static_assert( ! can_deduce_vector<int> );

```

### [PATCH v3 21/23] libstdc++: Fix std::uninitialized_value_construct for arrays [PR120397]

```diff
diff --git a/libstdc++-v3/include/bits/stl_uninitialized.h b/libstdc++-v3/include/bits/stl_uninitialized.h
index 38cc81749..bfd6514be 100644
--- a/libstdc++-v3/include/bits/stl_uninitialized.h
+++ b/libstdc++-v3/include/bits/stl_uninitialized.h
@@ -120,7 +120,13 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
       ~_UninitDestroyGuard()
       {
 	if (__builtin_expect(_M_cur != 0, 0))
+#if __cplusplus == 201703L
+	  // std::uninitialized_{value,default}{,_n} can construct array types,
+	  // but std::_Destroy cannot handle them until C++20 (PR 120397).
+	  _S_destroy(_M_first, *_M_cur);
+#else
 	  std::_Destroy(_M_first, *_M_cur);
+#endif
       }
 
       _GLIBCXX20_CONSTEXPR
@@ -131,6 +137,20 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 
     private:
       _UninitDestroyGuard(const _UninitDestroyGuard&);
+
+#if __cplusplus == 201703L
+      template<typename _Iter>
+	static void
+	_S_destroy(_Iter __first, _Iter __last)
+	{
+	  using _ValT = typename iterator_traits<_Iter>::value_type;
+	  if constexpr (is_array<_ValT>::value)
+	    for (; __first != __last; ++__first)
+	      _S_destroy(*__first, *__first + extent<_ValT>::value);
+	  else
+	    std::_Destroy(__first, __last);
+	}
+#endif
     };
 
   // This is the default implementation of std::uninitialized_copy.
diff --git a/libstdc++-v3/testsuite/20_util/specialized_algorithms/uninitialized_default_construct/120397.cc b/libstdc++-v3/testsuite/20_util/specialized_algorithms/uninitialized_default_construct/120397.cc
new file mode 100644
index 000000000..7aa05d7d1
--- /dev/null
+++ b/libstdc++-v3/testsuite/20_util/specialized_algorithms/uninitialized_default_construct/120397.cc
@@ -0,0 +1,19 @@
+// { dg-do compile { target c++17 } }
+
+#include <memory>
+
+// PR libstdc++/120397
+// std::uninitialized_value_construct cannot create arrays of non-trivially
+// destructible types
+
+struct X { X() { } ~X() { } };
+
+void def(X (*x)[1])
+{
+  std::uninitialized_default_construct(x, x+1);
+}
+
+void def_n(X (*x)[1])
+{
+  std::uninitialized_default_construct_n(x, 1);
+}
diff --git a/libstdc++-v3/testsuite/20_util/specialized_algorithms/uninitialized_value_construct/120397.cc b/libstdc++-v3/testsuite/20_util/specialized_algorithms/uninitialized_value_construct/120397.cc
new file mode 100644
index 000000000..f4d9fce20
--- /dev/null
+++ b/libstdc++-v3/testsuite/20_util/specialized_algorithms/uninitialized_value_construct/120397.cc
@@ -0,0 +1,19 @@
+// { dg-do compile { target c++17 } }
+
+#include <memory>
+
+// PR libstdc++/120397
+// std::uninitialized_value_construct cannot create arrays of non-trivially
+// destructible types
+
+struct X { X() { } ~X() { } };
+
+void val(X (*x)[1])
+{
+  std::uninitialized_value_construct(x, x+1);
+}
+
+void val_n(X (*x)[1])
+{
+  std::uninitialized_value_construct_n(x, 1);
+}

```

### [PATCH v3 22/23] libstdc++: Implement missing allocator-aware constructors for unordered containers.

```diff
diff --git a/libstdc++-v3/include/bits/unordered_map.h b/libstdc++-v3/include/bits/unordered_map.h
index 0b385d1cd..d622d7a2a 100644
--- a/libstdc++-v3/include/bits/unordered_map.h
+++ b/libstdc++-v3/include/bits/unordered_map.h
@@ -251,6 +251,14 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
       : unordered_map(__n, __hf, key_equal(), __a)
       { }
 
+      // _GLIBCXX_RESOLVE_LIB_DEFECTS
+      // 2713. More missing allocator-extended constructors for unordered containers
+      template<typename _InputIterator>
+	unordered_map(_InputIterator __first, _InputIterator __last,
+		      const allocator_type& __a)
+	: unordered_map(__first, __last, 0, hasher(), key_equal(), __a)
+	{ }
+
       template<typename _InputIterator>
 	unordered_map(_InputIterator __first, _InputIterator __last,
 		      size_type __n,
@@ -271,6 +279,13 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
       : unordered_map(__l, __n, hasher(), key_equal(), __a)
       { }
 
+      // _GLIBCXX_RESOLVE_LIB_DEFECTS
+      // 2713. More missing allocator-extended constructors for unordered containers
+      unordered_map(initializer_list<value_type> __l,
+		    const allocator_type& __a)
+      : unordered_map(__l, 0, hasher(), key_equal(), __a)
+      { }
+
       unordered_map(initializer_list<value_type> __l,
 		    size_type __n, const hasher& __hf,
 		    const allocator_type& __a)
@@ -1497,6 +1512,14 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
       : unordered_multimap(__n, __hf, key_equal(), __a)
       { }
 
+      // _GLIBCXX_RESOLVE_LIB_DEFECTS
+      // 2713. More missing allocator-extended constructors for unordered containers
+      template<typename _InputIterator>
+	unordered_multimap(_InputIterator __first, _InputIterator __last,
+			   const allocator_type& __a)
+	: unordered_multimap(__first, __last, 0, hasher(), key_equal(), __a)
+	{ }
+
       template<typename _InputIterator>
 	unordered_multimap(_InputIterator __first, _InputIterator __last,
 			   size_type __n,
@@ -1511,6 +1534,13 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	: unordered_multimap(__first, __last, __n, __hf, key_equal(), __a)
 	{ }
 
+      // _GLIBCXX_RESOLVE_LIB_DEFECTS
+      // 2713. More missing allocator-extended constructors for unordered containers
+      unordered_multimap(initializer_list<value_type> __l,
+			 const allocator_type& __a)
+      : unordered_multimap(__l, 0, hasher(), key_equal(), __a)
+      { }
+
       unordered_multimap(initializer_list<value_type> __l,
 			 size_type __n,
 			 const allocator_type& __a)
diff --git a/libstdc++-v3/include/bits/unordered_set.h b/libstdc++-v3/include/bits/unordered_set.h
index 0e3cfcd3b..0d6861259 100644
--- a/libstdc++-v3/include/bits/unordered_set.h
+++ b/libstdc++-v3/include/bits/unordered_set.h
@@ -245,6 +245,14 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
       : unordered_set(__n, __hf, key_equal(), __a)
       { }
 
+      // _GLIBCXX_RESOLVE_LIB_DEFECTS
+      // 2713. More missing allocator-extended constructors for unordered container
+      template<typename _InputIterator>
+	unordered_set(_InputIterator __first, _InputIterator __last,
+		      const allocator_type& __a)
+	: unordered_set(__first, __last, 0, hasher(), key_equal(), __a)
+	{ }
+
       template<typename _InputIterator>
 	unordered_set(_InputIterator __first, _InputIterator __last,
 		      size_type __n,
@@ -259,6 +267,14 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	: unordered_set(__first, __last, __n, __hf, key_equal(), __a)
 	{ }
 
+
+      // _GLIBCXX_RESOLVE_LIB_DEFECTS
+      // 2713. More missing allocator-extended constructors for unordered container
+      unordered_set(initializer_list<value_type> __l,
+		    const allocator_type& __a)
+      : unordered_set(__l, 0, hasher(), key_equal(), __a)
+      { }
+
       unordered_set(initializer_list<value_type> __l,
 		    size_type __n,
 		    const allocator_type& __a)
@@ -980,6 +996,19 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 		       typename iterator_traits<_InputIterator>::value_type>,
 		     _Allocator>;
 
+  // _GLIBCXX_RESOLVE_LIB_DEFECTS
+  // 2713. More missing allocator-extended constructors for unordered container
+  template<typename _InputIterator, typename _Allocator,
+	   typename = _RequireInputIter<_InputIterator>,
+	   typename = _RequireAllocator<_Allocator>>
+    unordered_set(_InputIterator, _InputIterator, _Allocator)
+    -> unordered_set<typename iterator_traits<_InputIterator>::value_type,
+		     hash<
+		       typename iterator_traits<_InputIterator>::value_type>,
+		     equal_to<
+		       typename iterator_traits<_InputIterator>::value_type>,
+		     _Allocator>;
+
   template<typename _InputIterator, typename _Hash, typename _Allocator,
 	   typename = _RequireInputIter<_InputIterator>,
 	   typename = _RequireNotAllocatorOrIntegral<_Hash>,
@@ -999,6 +1028,13 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 		  unordered_set<int>::size_type, _Allocator)
     -> unordered_set<_Tp, hash<_Tp>, equal_to<_Tp>, _Allocator>;
 
+  // _GLIBCXX_RESOLVE_LIB_DEFECTS
+  // 2713. More missing allocator-extended constructors for unordered container
+  template<typename _Tp, typename _Allocator,
+	   typename = _RequireAllocator<_Allocator>>
+    unordered_set(initializer_list<_Tp>, _Allocator)
+    -> unordered_set<_Tp, hash<_Tp>, equal_to<_Tp>, _Allocator>;
+
   template<typename _Tp, typename _Hash, typename _Allocator,
 	   typename = _RequireNotAllocatorOrIntegral<_Hash>,
 	   typename = _RequireAllocator<_Allocator>>
@@ -1216,6 +1252,14 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
       : unordered_multiset(__n, __hf, key_equal(), __a)
       { }
 
+      // _GLIBCXX_RESOLVE_LIB_DEFECTS
+      // 2713. More missing allocator-extended constructors for unordered container
+      template<typename _InputIterator>
+	unordered_multiset(_InputIterator __first, _InputIterator __last,
+			   const allocator_type& __a)
+	: unordered_multiset(__first, __last, 0, hasher(), key_equal(), __a)
+	{ }
+
       template<typename _InputIterator>
 	unordered_multiset(_InputIterator __first, _InputIterator __last,
 			   size_type __n,
@@ -1230,6 +1274,13 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 	: unordered_multiset(__first, __last, __n, __hf, key_equal(), __a)
 	{ }
 
+      // _GLIBCXX_RESOLVE_LIB_DEFECTS
+      // 2713. More missing allocator-extended constructors for unordered container
+      unordered_multiset(initializer_list<value_type> __l,
+			 const allocator_type& __a)
+      : unordered_multiset(__l, 0, hasher(), key_equal(), __a)
+      { }
+
       unordered_multiset(initializer_list<value_type> __l,
 			 size_type __n,
 			 const allocator_type& __a)
@@ -1934,6 +1985,19 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 				   iterator_traits<_InputIterator>::value_type>,
 			  _Allocator>;
 
+  // _GLIBCXX_RESOLVE_LIB_DEFECTS
+  // 2713. More missing allocator-extended constructors for unordered container
+  template<typename _InputIterator, typename _Allocator,
+	   typename = _RequireInputIter<_InputIterator>,
+	   typename = _RequireAllocator<_Allocator>>
+    unordered_multiset(_InputIterator, _InputIterator, _Allocator)
+    -> unordered_multiset<typename iterator_traits<_InputIterator>::value_type,
+			  hash<typename
+			       iterator_traits<_InputIterator>::value_type>,
+			  equal_to<typename
+				   iterator_traits<_InputIterator>::value_type>,
+			  _Allocator>;
+
   template<typename _InputIterator, typename _Hash, typename _Allocator,
 	   typename = _RequireInputIter<_InputIterator>,
 	   typename = _RequireNotAllocatorOrIntegral<_Hash>,
@@ -1955,6 +2019,13 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 		       unordered_multiset<int>::size_type, _Allocator)
     -> unordered_multiset<_Tp, hash<_Tp>, equal_to<_Tp>, _Allocator>;
 
+  // _GLIBCXX_RESOLVE_LIB_DEFECTS
+  // 2713. More missing allocator-extended constructors for unordered container
+  template<typename _Tp, typename _Allocator,
+	   typename = _RequireAllocator<_Allocator>>
+    unordered_multiset(initializer_list<_Tp>, _Allocator)
+    -> unordered_multiset<_Tp, hash<_Tp>, equal_to<_Tp>, _Allocator>;
+
   template<typename _Tp, typename _Hash, typename _Allocator,
 	   typename = _RequireNotAllocatorOrIntegral<_Hash>,
 	   typename = _RequireAllocator<_Allocator>>
diff --git a/libstdc++-v3/include/debug/unordered_map b/libstdc++-v3/include/debug/unordered_map
index e13a4f2bd..0f6862c44 100644
--- a/libstdc++-v3/include/debug/unordered_map
+++ b/libstdc++-v3/include/debug/unordered_map
@@ -171,6 +171,12 @@ namespace __debug
       : unordered_map(__n, __hf, key_equal(), __a)
       { }
 
+      template<typename _InputIterator>
+	unordered_map(_InputIterator __first, _InputIterator __last,
+		      const allocator_type& __a)
+	: unordered_map(__first, __last, 0, hasher(), key_equal(), __a)
+	{ }
+
       template<typename _InputIterator>
 	unordered_map(_InputIterator __first, _InputIterator __last,
 		      size_type __n,
@@ -186,6 +192,11 @@ namespace __debug
 	: unordered_map(__first, __last, __n, __hf, key_equal(), __a)
 	{ }
 
+      unordered_map(initializer_list<value_type> __l,
+		    const allocator_type& __a)
+      : unordered_map(__l, 0, hasher(), key_equal(), __a)
+      { }
+
       unordered_map(initializer_list<value_type> __l,
 		    size_type __n,
 		    const allocator_type& __a)
@@ -1049,6 +1060,12 @@ namespace __debug
       : unordered_multimap(__n, __hf, key_equal(), __a)
       { }
 
+      template<typename _InputIterator>
+	unordered_multimap(_InputIterator __first, _InputIterator __last,
+			   const allocator_type& __a)
+	: unordered_multimap(__first, __last, 0, hasher(), key_equal(), __a)
+	{ }
+
       template<typename _InputIterator>
 	unordered_multimap(_InputIterator __first, _InputIterator __last,
 			   size_type __n,
@@ -1063,6 +1080,11 @@ namespace __debug
 	: unordered_multimap(__first, __last, __n, __hf, key_equal(), __a)
 	{ }
 
+      unordered_multimap(initializer_list<value_type> __l,
+			 const allocator_type& __a)
+      : unordered_multimap(__l, 0, hasher(), key_equal(), __a)
+      { }
+
       unordered_multimap(initializer_list<value_type> __l,
 			 size_type __n,
 			 const allocator_type& __a)
diff --git a/libstdc++-v3/include/debug/unordered_set b/libstdc++-v3/include/debug/unordered_set
index cc625e948..466d366ca 100644
--- a/libstdc++-v3/include/debug/unordered_set
+++ b/libstdc++-v3/include/debug/unordered_set
@@ -166,6 +166,12 @@ namespace __debug
       : unordered_set(__n, __hf, key_equal(), __a)
       { }
 
+      template<typename _InputIterator>
+	unordered_set(_InputIterator __first, _InputIterator __last,
+		      const allocator_type& __a)
+	: unordered_set(__first, __last, 0, hasher(), key_equal(), __a)
+	{ }
+
       template<typename _InputIterator>
 	unordered_set(_InputIterator __first, _InputIterator __last,
 		      size_type __n,
@@ -180,6 +186,11 @@ namespace __debug
 	: unordered_set(__first, __last, __n, __hf, key_equal(), __a)
 	{ }
 
+      unordered_set(initializer_list<value_type> __l,
+		    const allocator_type& __a)
+      : unordered_set(__l, 0, hasher(), key_equal(), __a)
+      { }
+
       unordered_set(initializer_list<value_type> __l,
 		    size_type __n,
 		    const allocator_type& __a)
@@ -711,6 +722,17 @@ namespace __debug
 		       typename iterator_traits<_InputIterator>::value_type>,
 		     _Allocator>;
 
+  template<typename _InputIterator, typename _Allocator,
+	   typename = _RequireInputIter<_InputIterator>,
+	   typename = _RequireAllocator<_Allocator>>
+    unordered_set(_InputIterator, _InputIterator, _Allocator)
+    -> unordered_set<typename iterator_traits<_InputIterator>::value_type,
+		     hash<
+		       typename iterator_traits<_InputIterator>::value_type>,
+		     equal_to<
+		       typename iterator_traits<_InputIterator>::value_type>,
+		     _Allocator>;
+
   template<typename _InputIterator, typename _Hash, typename _Allocator,
 	   typename = _RequireInputIter<_InputIterator>,
 	   typename = _RequireNotAllocatorOrIntegral<_Hash>,
@@ -730,6 +752,11 @@ namespace __debug
 		  unordered_set<int>::size_type, _Allocator)
     -> unordered_set<_Tp, hash<_Tp>, equal_to<_Tp>, _Allocator>;
 
+  template<typename _Tp, typename _Allocator,
+	   typename = _RequireAllocator<_Allocator>>
+    unordered_set(initializer_list<_Tp>, _Allocator)
+    -> unordered_set<_Tp, hash<_Tp>, equal_to<_Tp>, _Allocator>;
+
   template<typename _Tp, typename _Hash, typename _Allocator,
 	   typename = _RequireNotAllocatorOrIntegral<_Hash>,
 	   typename = _RequireAllocator<_Allocator>>
@@ -874,6 +901,12 @@ namespace __debug
       : unordered_multiset(__n, __hf, key_equal(), __a)
       { }
 
+      template<typename _InputIterator>
+	unordered_multiset(_InputIterator __first, _InputIterator __last,
+			   const allocator_type& __a)
+	: unordered_multiset(__first, __last, 0, hasher(), key_equal(), __a)
+	{ }
+
       template<typename _InputIterator>
 	unordered_multiset(_InputIterator __first, _InputIterator __last,
 			   size_type __n,
@@ -888,6 +921,11 @@ namespace __debug
 	: unordered_multiset(__first, __last, __n, __hf, key_equal(), __a)
 	{ }
 
+      unordered_multiset(initializer_list<value_type> __l,
+			 const allocator_type& __a)
+      : unordered_multiset(__l, 0, hasher(), key_equal(), __a)
+      { }
+
       unordered_multiset(initializer_list<value_type> __l,
 			 size_type __n,
 			 const allocator_type& __a)
@@ -1414,6 +1452,17 @@ namespace __debug
 				   iterator_traits<_InputIterator>::value_type>,
 			  _Allocator>;
 
+  template<typename _InputIterator, typename _Allocator,
+	   typename = _RequireInputIter<_InputIterator>,
+	   typename = _RequireAllocator<_Allocator>>
+    unordered_multiset(_InputIterator, _InputIterator, _Allocator)
+    -> unordered_multiset<typename iterator_traits<_InputIterator>::value_type,
+			  hash<typename
+			       iterator_traits<_InputIterator>::value_type>,
+			  equal_to<typename
+				   iterator_traits<_InputIterator>::value_type>,
+			  _Allocator>;
+
   template<typename _InputIterator, typename _Hash, typename _Allocator,
 	   typename = _RequireInputIter<_InputIterator>,
 	   typename = _RequireNotAllocatorOrIntegral<_Hash>,
@@ -1435,6 +1484,11 @@ namespace __debug
 		       unordered_multiset<int>::size_type, _Allocator)
     -> unordered_multiset<_Tp, hash<_Tp>, equal_to<_Tp>, _Allocator>;
 
+  template<typename _Tp, typename _Allocator,
+	   typename = _RequireAllocator<_Allocator>>
+    unordered_multiset(initializer_list<_Tp>, _Allocator)
+    -> unordered_multiset<_Tp, hash<_Tp>, equal_to<_Tp>, _Allocator>;
+
   template<typename _Tp, typename _Hash, typename _Allocator,
 	   typename = _RequireNotAllocatorOrIntegral<_Hash>,
 	   typename = _RequireAllocator<_Allocator>>
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_map/cons/66055.cc b/libstdc++-v3/testsuite/23_containers/unordered_map/cons/66055.cc
index d6754927e..8fe77c62f 100644
--- a/libstdc++-v3/testsuite/23_containers/unordered_map/cons/66055.cc
+++ b/libstdc++-v3/testsuite/23_containers/unordered_map/cons/66055.cc
@@ -27,7 +27,9 @@ using alloc_type = test_type::allocator_type;
 
 test_type h1(10, alloc_type());
 test_type h2(10, hasher_type(), alloc_type());
-test_type h3(h1.begin(), h1.end(), 10, alloc_type());
-test_type h4(h1.begin(), h1.end(), 10, hasher_type(), alloc_type());
-test_type h5({ { 1, 1 } }, 10, alloc_type());
-test_type h6({ { 1, 1 } }, 10, hasher_type(), alloc_type());
+test_type h3(h1.begin(), h1.end(), alloc_type());
+test_type h4(h1.begin(), h1.end(), 10, alloc_type());
+test_type h5(h1.begin(), h1.end(), 10, hasher_type(), alloc_type());
+test_type h6({ { 1, 1 } }, alloc_type());
+test_type h7({ { 1, 1 } }, 10, alloc_type());
+test_type h8({ { 1, 1 } }, 10, hasher_type(), alloc_type());
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_map/cons/deduction.cc b/libstdc++-v3/testsuite/23_containers/unordered_map/cons/deduction.cc
index 8b69af896..fa182f586 100644
--- a/libstdc++-v3/testsuite/23_containers/unordered_map/cons/deduction.cc
+++ b/libstdc++-v3/testsuite/23_containers/unordered_map/cons/deduction.cc
@@ -15,12 +15,28 @@ static_assert(std::is_same_v<
 		      {2, 3.0}, {3, 4.0}}}),
 	      std::unordered_map<int, double>>);
 
+static_assert(std::is_same_v<
+	      decltype(std::unordered_map{{std::pair{1, 2.0},
+		      {2, 3.0}, {3, 4.0}},
+		    SimpleAllocator<std::pair<const int, double>>{}}),
+	      std::unordered_map<int, double, std::hash<int>,
+	      std::equal_to<int>,
+	      SimpleAllocator<std::pair<const int, double>>>>);
+
 static_assert(std::is_same_v<
 	      decltype(std::unordered_map{
 		{std::pair{1, 2.0}, {2, 3.0}, {3, 4.0}},
 		1}),
 	      std::unordered_map<int, double>>);
 
+static_assert(std::is_same_v<
+	      decltype(std::unordered_map{
+		{std::pair{1, 2.0}, {2, 3.0}, {3, 4.0}},
+		1, SimpleAllocator<std::pair<const int, double>>{}}),
+	      std::unordered_map<int, double, std::hash<int>,
+	      std::equal_to<int>,
+	      SimpleAllocator<std::pair<const int, double>>>>);
+
 static_assert(std::is_same_v<
 	      decltype(std::unordered_map{{std::pair{1, 2.0},
 		      {2, 3.0}, {3, 4.0}},
@@ -96,6 +112,18 @@ void f()
 		std::equal_to<int>,
 		SimpleAllocator<std::pair<const int, double>>>>);
 
+  static_assert(std::is_same_v<
+		decltype(std::unordered_map{x.begin(), x.end(),
+		      std::allocator<std::pair<const int, double>>{}}),
+		std::unordered_map<int, double>>);
+
+  static_assert(std::is_same_v<
+		decltype(std::unordered_map{x.begin(), x.end(),
+		      SimpleAllocator<std::pair<const int, double>>{}}),
+		std::unordered_map<int, double, std::hash<int>,
+		std::equal_to<int>,
+		SimpleAllocator<std::pair<const int, double>>>>);
+
   static_assert(std::is_same_v<
 		decltype(std::unordered_map{x.begin(), x.end(),
 		      1, std::hash<int>{},
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/66055.cc b/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/66055.cc
index f1aabf80e..5f4f3db16 100644
--- a/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/66055.cc
+++ b/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/66055.cc
@@ -27,7 +27,9 @@ using alloc_type = test_type::allocator_type;
 
 test_type h1(10, alloc_type());
 test_type h2(10, hasher_type(), alloc_type());
-test_type h3(h1.begin(), h1.end(), 10, alloc_type());
-test_type h4(h1.begin(), h1.end(), 10, hasher_type(), alloc_type());
-test_type h5({ { 1, 1 } }, 10, alloc_type());
-test_type h6({ { 1, 1 } }, 10, hasher_type(), alloc_type());
+test_type h3(h1.begin(), h1.end(), alloc_type());
+test_type h4(h1.begin(), h1.end(), 10, alloc_type());
+test_type h5(h1.begin(), h1.end(), 10, hasher_type(), alloc_type());
+test_type h6({ { 1, 1 } }, alloc_type());
+test_type h7({ { 1, 1 } }, 10, alloc_type());
+test_type h8({ { 1, 1 } }, 10, hasher_type(), alloc_type());
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/deduction.cc b/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/deduction.cc
index e7e535b52..4de23fe3e 100644
--- a/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/deduction.cc
+++ b/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/deduction.cc
@@ -15,6 +15,28 @@ static_assert(std::is_same_v<
 		      {2, 3.0}, {3, 4.0}}}),
 	      std::unordered_multimap<int, double>>);
 
+static_assert(std::is_same_v<
+	      decltype(std::unordered_multimap{
+		{std::pair{1, 2.0}, {2, 3.0}, {3, 4.0}},
+		SimpleAllocator<std::pair<const int, double>>{}}),
+	      std::unordered_multimap<int, double, std::hash<int>,
+	      std::equal_to<int>,
+	      SimpleAllocator<std::pair<const int, double>>>>);
+
+static_assert(std::is_same_v<
+	      decltype(std::unordered_multimap{
+		{std::pair{1, 2.0}, {2, 3.0}, {3, 4.0}},
+		1}),
+	      std::unordered_multimap<int, double>>);
+
+static_assert(std::is_same_v<
+	      decltype(std::unordered_multimap{
+		{std::pair{1, 2.0}, {2, 3.0}, {3, 4.0}},
+		1, SimpleAllocator<std::pair<const int, double>>{}}),
+	      std::unordered_multimap<int, double, std::hash<int>,
+	      std::equal_to<int>,
+	      SimpleAllocator<std::pair<const int, double>>>>);
+
 static_assert(std::is_same_v<
 	      decltype(std::unordered_multimap{{std::pair{1, 2.0},
 		      {2, 3.0}, {3, 4.0}},
@@ -105,6 +127,18 @@ void f()
 		std::equal_to<int>,
 		SimpleAllocator<std::pair<const int, double>>>>);
 
+  static_assert(std::is_same_v<
+		decltype(std::unordered_multimap{x.begin(), x.end(),
+		      std::allocator<std::pair<const int, double>>{}}),
+		std::unordered_multimap<int, double>>);
+
+  static_assert(std::is_same_v<
+		decltype(std::unordered_multimap{x.begin(), x.end(),
+		      SimpleAllocator<std::pair<const int, double>>{}}),
+		std::unordered_multimap<int, double, std::hash<int>,
+		std::equal_to<int>,
+		SimpleAllocator<std::pair<const int, double>>>>);
+
   static_assert(std::is_same_v<
 		decltype(std::unordered_multimap{x.begin(), x.end(),
 		      1, std::hash<int>{},
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_multiset/cons/66055.cc b/libstdc++-v3/testsuite/23_containers/unordered_multiset/cons/66055.cc
index 64060b1d8..ad5ca5e75 100644
--- a/libstdc++-v3/testsuite/23_containers/unordered_multiset/cons/66055.cc
+++ b/libstdc++-v3/testsuite/23_containers/unordered_multiset/cons/66055.cc
@@ -27,7 +27,9 @@ using alloc_type = test_type::allocator_type;
 
 test_type h1(10, alloc_type());
 test_type h2(10, hasher_type(), alloc_type());
-test_type h3(h1.begin(), h1.end(), 10, alloc_type());
-test_type h4(h1.begin(), h1.end(), 10, hasher_type(), alloc_type());
-test_type h5({ 1, 1 }, 10, alloc_type());
-test_type h6({ 1, 1 }, 10, hasher_type(), alloc_type());
+test_type h3(h1.begin(), h1.end(), alloc_type());
+test_type h4(h1.begin(), h1.end(), 10, alloc_type());
+test_type h5(h1.begin(), h1.end(), 10, hasher_type(), alloc_type());
+test_type h6({ 1, 1 }, alloc_type());
+test_type h7({ 1, 1 }, 10, alloc_type());
+test_type h9({ 1, 1 }, 10, hasher_type(), alloc_type());
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_multiset/cons/deduction.cc b/libstdc++-v3/testsuite/23_containers/unordered_multiset/cons/deduction.cc
index 22b729749..46cd2105a 100644
--- a/libstdc++-v3/testsuite/23_containers/unordered_multiset/cons/deduction.cc
+++ b/libstdc++-v3/testsuite/23_containers/unordered_multiset/cons/deduction.cc
@@ -19,6 +19,22 @@ static_assert(std::is_same_v<
 		    0, std::hash<int>{}, std::allocator<int>{}}),
 	      std::unordered_multiset<int>>);
 
+static_assert(std::is_same_v<
+	      decltype(std::unordered_multiset{{1, 2, 3}}),
+	      std::unordered_multiset<int>>);
+
+static_assert(std::is_same_v<
+	      decltype(std::unordered_multiset{{1, 2, 3},
+		    std::allocator<int>{}}),
+	      std::unordered_multiset<int>>);
+
+static_assert(std::is_same_v<
+	      decltype(std::unordered_multiset{{1, 2, 3},
+		    SimpleAllocator<int>{}}),
+	      std::unordered_multiset<int, std::hash<int>,
+	      std::equal_to<int>,
+	      SimpleAllocator<int>>>);
+
 static_assert(std::is_same_v<
 	      decltype(std::unordered_multiset{{1, 2, 3},
 		    {}}),
@@ -86,6 +102,18 @@ void f()
 		      {}, std::hash<int>{}, std::equal_to<int>{}}),
 		std::unordered_multiset<int>>);
 
+  static_assert(std::is_same_v<
+		decltype(std::unordered_multiset{x.begin(), x.end(),
+		      std::allocator<int>{}}),
+		std::unordered_multiset<int>>);
+
+  static_assert(std::is_same_v<
+		decltype(std::unordered_multiset{x.begin(), x.end(),
+		      SimpleAllocator<int>{}}),
+		std::unordered_multiset<int, std::hash<int>,
+		std::equal_to<int>,
+		SimpleAllocator<int>>>);
+
   static_assert(std::is_same_v<
 		decltype(std::unordered_multiset{x.begin(), x.end(),
 		      {}, std::hash<int>{}, std::allocator<int>{}}),
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_set/cons/66055.cc b/libstdc++-v3/testsuite/23_containers/unordered_set/cons/66055.cc
index 6ef863fd6..b7a040cd5 100644
--- a/libstdc++-v3/testsuite/23_containers/unordered_set/cons/66055.cc
+++ b/libstdc++-v3/testsuite/23_containers/unordered_set/cons/66055.cc
@@ -27,7 +27,9 @@ using alloc_type = test_type::allocator_type;
 
 test_type h1(10, alloc_type());
 test_type h2(10, hasher_type(), alloc_type());
-test_type h3(h1.begin(), h1.end(), 10, alloc_type());
-test_type h4(h1.begin(), h1.end(), 10, hasher_type(), alloc_type());
-test_type h5({ 1, 1 }, 10, alloc_type());
-test_type h6({ 1, 1 }, 10, hasher_type(), alloc_type());
+test_type h3(h1.begin(), h1.end(), alloc_type());
+test_type h4(h1.begin(), h1.end(), 10, alloc_type());
+test_type h5(h1.begin(), h1.end(), 10, hasher_type(), alloc_type());
+test_type h6({ 1, 1 }, alloc_type());
+test_type h7({ 1, 1 }, 10, alloc_type());
+test_type h9({ 1, 1 }, 10, hasher_type(), alloc_type());
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_set/cons/deduction.cc b/libstdc++-v3/testsuite/23_containers/unordered_set/cons/deduction.cc
index db5858132..9558d7050 100644
--- a/libstdc++-v3/testsuite/23_containers/unordered_set/cons/deduction.cc
+++ b/libstdc++-v3/testsuite/23_containers/unordered_set/cons/deduction.cc
@@ -19,6 +19,22 @@ static_assert(std::is_same_v<
 		    0, std::hash<int>{}, std::allocator<int>{}}),
 	      std::unordered_set<int>>);
 
+static_assert(std::is_same_v<
+	      decltype(std::unordered_set{{1, 2, 3}}),
+	      std::unordered_set<int>>);
+
+static_assert(std::is_same_v<
+	      decltype(std::unordered_set{{1, 2, 3},
+		    std::allocator<int>{}}),
+	      std::unordered_set<int>>);
+
+static_assert(std::is_same_v<
+	      decltype(std::unordered_set{{1, 2, 3},
+		    SimpleAllocator<int>{}}),
+	      std::unordered_set<int, std::hash<int>,
+	      std::equal_to<int>,
+	      SimpleAllocator<int>>>);
+
 static_assert(std::is_same_v<
 	      decltype(std::unordered_set{{1, 2, 3},
 		    {}}),
@@ -91,6 +107,18 @@ void f()
 		      {})),
 		std::unordered_set<int>>);
 
+  static_assert(std::is_same_v<
+		decltype(std::unordered_set{x.begin(), x.end(),
+		      std::allocator<int>{}}),
+		std::unordered_set<int>>);
+
+  static_assert(std::is_same_v<
+		decltype(std::unordered_set{x.begin(), x.end(),
+		      SimpleAllocator<int>{}}),
+		std::unordered_set<int, std::hash<int>,
+		std::equal_to<int>,
+		SimpleAllocator<int>>>);
+
   static_assert(std::is_same_v<
 		decltype(std::unordered_set{x.begin(), x.end(), 1}),
 		std::unordered_set<int>>);

```

### [PATCH v3 23/23] libstdc++: Suppress -Wclass-memaccess warnings in bits/stl_uninitialized.h

```diff
diff --git a/libstdc++-v3/include/bits/stl_uninitialized.h b/libstdc++-v3/include/bits/stl_uninitialized.h
index bfd6514be..8c6dd2511 100644
--- a/libstdc++-v3/include/bits/stl_uninitialized.h
+++ b/libstdc++-v3/include/bits/stl_uninitialized.h
@@ -238,6 +238,7 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 
 #pragma GCC diagnostic push
 #pragma GCC diagnostic ignored "-Wc++17-extensions"
+#pragma GCC diagnostic ignored "-Wclass-memaccess"
   /**
    *  @brief Copies the range [first,last) into result.
    *  @param  __first  An input iterator.
@@ -422,6 +423,7 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 #if __cplusplus >= 201103L
 #pragma GCC diagnostic push
 #pragma GCC diagnostic ignored "-Wc++17-extensions"
+#pragma GCC diagnostic ignored "-Wclass-memaccess"
       if constexpr (__is_byte<_ValueType>::__value)
 	if constexpr (is_same<_ValueType, _Tp>::value
 			|| is_integral<_Tp>::value)
@@ -519,6 +521,7 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 
 #pragma GCC diagnostic push
 #pragma GCC diagnostic ignored "-Wc++17-extensions"
+#pragma GCC diagnostic ignored "-Wclass-memaccess"
    // _GLIBCXX_RESOLVE_LIB_DEFECTS
    // DR 1339. uninitialized_fill_n should return the end of its range
   /**
diff --git a/libstdc++-v3/testsuite/20_util/specialized_algorithms/raw-copy-diagnostic.cc b/libstdc++-v3/testsuite/20_util/specialized_algorithms/raw-copy-diagnostic.cc
new file mode 100644
index 000000000..06e27ab65
--- /dev/null
+++ b/libstdc++-v3/testsuite/20_util/specialized_algorithms/raw-copy-diagnostic.cc
@@ -0,0 +1,6 @@
+// { dg-do compile { target c++11 } }
+
+// { dg-options "-Wsystem-headers -Werror=class-memaccess" }
+#include <memory>
+struct X { int i; X& operator=(const X&) = delete; };
+void test(X* a, X* b) { std::uninitialized_copy(a, a + 1, b); }

```
