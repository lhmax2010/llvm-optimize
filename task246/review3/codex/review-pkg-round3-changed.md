# libstdc++ backport review request (round 3, changed patches only)

## Context
A Linux distribution ships GCC 14.2.0 and backports upstream libstdc++ C++23 container range support (P1206R7) into it. A 25-patch correction series is applied on top of that backport. A previous review round led to the changes in the patches below; the rest of the series is unchanged and already reviewed. Please review only these patches.

Changes since the previous round, by patch:
- 0002: test restored to -std=gnu++98.
- 0004: adds the GCC 16 branch deduction tests for the four map types; carries the unordered_map/unordered_multimap allocator overloads that those tests need.
- 0008: now removes the extra diagnostic pop after emplace_hint (as upstream 0935d0d6e6c does) and adds a balanced push/pop around operator=(initializer_list).
- 0009: keeps __cpp_lib_allocator_traits_is_always_equal and adds it to <vector> and <string>; only removes an unused want macro.
- 0016: adds GCC 15 branch run tests for vector and vector<bool> assign_range and vector<bool> from_range construction.
- 0018: adds _GLIBCXX_ASAN_ANNOTATE_REINIT before the storage swap in append_range; the debug test no longer depends on a sanitizer.
- 0022: the unordered_map part moved to 0004.
- 0024 (new): part of upstream 05d3aebe24b (PR119748) for basic_string::_S_copy_range and the COW string from_range constructor, so rvalue ranges work.
- 0025 (new): upstream b273e25e11c (PR118035), empty iterator range inserted in the middle of a deque.

Constraints: exported symbols and class layouts must not change; behavior in C++98 to C++20 must not change except for upstream defect-report resolutions; old-header and new-header objects must interoperate.

## Output format
A table: ID | Severity (Blocker / Major / Minor / Nit) | Location | Problem | Evidence and reasoning | Suggested fix | Confidence. Then items checked and found correct, and items you could not verify. If a patch has no problem, say so.

## Patches

### 0002-libstdc-Fix-regression-in-std-uninitialized_fill-for.patch

```diff
From 78ea16ef9c480845633565483ab79cb5f9a55103 Mon Sep 17 00:00:00 2001
From: Jonathan Wakely <jwakely@redhat.com>
Date: Wed, 2 Jul 2025 21:54:06 +0100
Subject: [PATCH v4 02/25] libstdc++: Fix regression in std::uninitialized_fill
 for C++98 [PR120931]

Problem: C++98 rejects uninitialized_fill for narrow character types
and general forward iterators, including with memory as the only public
library header.

Root cause: The __uninitialized_fill<true> fallback calls
__do_uninit_copy with the fill value as the output iterator. GCC 14
also declares generic __niter_base in stl_algobase.h, so this branch
needs the dependency that was removed by the partial refactor.

Reproducer: 120931.cc compiles uninitialized_fill with an unsigned char
forward iterator and includes memory before the testsuite header.

Fix: Select __do_uninit_fill and restore the GCC 14 dependency in C++98.
Use the two-pointer constructor supplied by the GCC 14 test harness.

Upstream: PR120931. Adaptation (not a cherry-pick) for the include
dependency and the test harness constructor in this branch. The
fallback change uses the original upstream fix.

Adapted from bc3ec8684f7111a06fde433bbe57caa385b178af.

Verification: Compile the regression in GNU++98 with ordinary and
debug headers against the original and corrected trees.

Upstream titles
bc3ec8684f7111a06fde433bbe57caa385b178af libstdc++: Fix regression in std::uninitialized_fill for C++98 [PR120931]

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
index 000000000..e72374ea4
--- /dev/null
+++ b/libstdc++-v3/testsuite/20_util/specialized_algorithms/uninitialized_fill/120931.cc
@@ -0,0 +1,16 @@
+// { dg-do compile }
+// { dg-options "-std=gnu++98" }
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

### 0004-libstdc-Support-maps-deduction-from_range-of-tuples.patch

```diff
From 259b4df2fafbe9b950439d47155b1f36ce2591d5 Mon Sep 17 00:00:00 2001
From: =?UTF-8?q?Tomasz=20Kami=C5=84ski?= <tkaminsk@redhat.com>
Date: Wed, 19 Mar 2025 11:42:50 +0100
Subject: [PATCH v4 04/25] libstdc++: Support maps deduction from_range of
 tuples.

Problem: C++23 from_range map deduction retains cv qualifiers and does not accept tuple-like inputs.

Root cause: The range aliases use pair member typedefs and only strip const from the key. Iterator guides also retain cv/ref qualifiers.

Reproducer: from_range_cvref.cc checks four map types with const pairs and a tuple range.

Fix: Use tuple_element_t and remove_cvref_t for both elements. Apply the corresponding iterator-guide normalization.

In C++17 and C++20 the iterator guides also change. An explicit
allocator for the old pair type can make deduction fail. A reference
mapped type now deduces a value, so later writes need not alias the input.

Upstream: LWG 4223. Adaptation (not a cherry-pick), because the flat-container tests in the upstream changes require the later flat-container implementation. Relevant upstream commits are d50171bc07006dfb56cae487d72913e5d2567716 and 4794340cd257ece0d197f041812c34c5ac5d50a1.

Include the four non-flat deduction tests from the GCC 16 branch.
Their unordered cases require the map overloads from LWG 2713,
so take the unordered map constructors and debug wrappers here.
The corresponding set changes follow separately.

Verification: Compile the new deduction test and the existing ordered and unordered map C++23 range tests.

Combined and adapted by: Hao Lin <hao.lin@samsung.com>

Upstream titles
d50171bc07006dfb56cae487d72913e5d2567716 libstdc++: Support maps deduction from_range of tuples.
4794340cd257ece0d197f041812c34c5ac5d50a1 libstdc++: Strip reference and cv-qual in range deduction guides for maps.
1ecd95ea1e0b36e289061262639460d6dc5fd209 libstdc++: Implement missing allocator-aware constructors for unordered containers.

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
diff --git a/libstdc++-v3/include/bits/unordered_map.h b/libstdc++-v3/include/bits/unordered_map.h
index ecb6320e5..de3f56e6e 100644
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
diff --git a/libstdc++-v3/testsuite/23_containers/map/cons/deduction.cc b/libstdc++-v3/testsuite/23_containers/map/cons/deduction.cc
index f8e6e6e8b..864598879 100644
--- a/libstdc++-v3/testsuite/23_containers/map/cons/deduction.cc
+++ b/libstdc++-v3/testsuite/23_containers/map/cons/deduction.cc
@@ -258,3 +258,49 @@ test_p1518r2()
   std::map s2(std::move(m), p);
   check_type<Map>(s2);
 }
+
+struct MyPred
+{
+  template<typename T, typename U>
+  bool operator()(T const&, U const&) const;
+};
+
+template<typename K, typename V>
+constexpr bool test_lwg4223()
+{
+  using KD = std::remove_cv_t<std::remove_reference_t<K>>;
+  using VD = std::remove_cv_t<std::remove_reference_t<V>>;
+  using Alloc = __gnu_test::SimpleAllocator<std::pair<const KD, VD>>;
+
+  std::initializer_list<std::pair<K, V>> il = {};
+  Alloc a;
+  MyPred p;
+
+  // The remove_cvref_t is not applied here.
+  // static_assert(std::is_same_v<
+  //   decltype(std::map(il)),
+  //   std::map<KD, VD>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::map(il.begin(), il.end())),
+    std::map<KD, VD>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::map(il.begin(), il.end(), p)),
+    std::map<KD, VD, MyPred>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::map(il.begin(), il.end(), a)),
+    std::map<KD, VD, std::less<KD>, Alloc>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::map(il.begin(), il.end(), p, a)),
+    std::map<KD, VD, MyPred, Alloc>>);
+
+  return true;
+}
+
+static_assert(test_lwg4223<const int, const float>());
+static_assert(test_lwg4223<int&, float&>());
+static_assert(test_lwg4223<int&&, float&&>());
+static_assert(test_lwg4223<const int&, const float&>());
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
diff --git a/libstdc++-v3/testsuite/23_containers/multimap/cons/deduction.cc b/libstdc++-v3/testsuite/23_containers/multimap/cons/deduction.cc
index f0699e2ee..de5e6acb4 100644
--- a/libstdc++-v3/testsuite/23_containers/multimap/cons/deduction.cc
+++ b/libstdc++-v3/testsuite/23_containers/multimap/cons/deduction.cc
@@ -210,3 +210,49 @@ test_p1518r2()
   std::multimap s2(std::move(m), p);
   check_type<MMap>(s2);
 }
+
+struct MyPred
+{
+  template<typename T, typename U>
+  bool operator()(T const&, U const&) const;
+};
+
+template<typename K, typename V>
+constexpr bool test_lwg4223()
+{
+  using KD = std::remove_cv_t<std::remove_reference_t<K>>;
+  using VD = std::remove_cv_t<std::remove_reference_t<V>>;
+  using Alloc = __gnu_test::SimpleAllocator<std::pair<const KD, VD>>;
+
+  std::initializer_list<std::pair<K, V>> il = {};
+  Alloc a;
+  MyPred p;
+
+  // The remove_cvref_t is not applied here.
+  // static_assert(std::is_same_v<
+  //   decltype(std::multimap(il)),
+  //   std::multimap<KD, VD>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::multimap(il.begin(), il.end())),
+    std::multimap<KD, VD>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::multimap(il.begin(), il.end(), p)),
+    std::multimap<KD, VD, MyPred>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::multimap(il.begin(), il.end(), a)),
+    std::multimap<KD, VD, std::less<KD>, Alloc>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::multimap(il.begin(), il.end(), p, a)),
+    std::multimap<KD, VD, MyPred, Alloc>>);
+
+  return true;
+}
+
+static_assert(test_lwg4223<const int, const float>());
+static_assert(test_lwg4223<int&, float&>());
+static_assert(test_lwg4223<int&&, float&&>());
+static_assert(test_lwg4223<const int&, const float&>());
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
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_map/cons/deduction.cc b/libstdc++-v3/testsuite/23_containers/unordered_map/cons/deduction.cc
index 8b69af896..26013da15 100644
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
@@ -162,3 +190,72 @@ test_p1518r2()
   std::unordered_map s2(std::move(m), p);
   check_type<UMap>(s2);
 }
+
+struct MyHash
+{
+  template<typename T>
+  std::size_t operator()(T const&) const;
+};
+
+struct MyPred
+{
+  template<typename T, typename U>
+  bool operator()(T const&, U const&) const;
+};
+
+template<typename K, typename V>
+constexpr bool test_lwg4223()
+{
+  using KD = std::remove_cv_t<std::remove_reference_t<K>>;
+  using VD = std::remove_cv_t<std::remove_reference_t<V>>;
+  using Alloc = __gnu_test::SimpleAllocator<std::pair<const KD, VD>>;
+
+  std::initializer_list<std::pair<K, V>> il = {};
+  Alloc a;
+  MyHash h;
+  MyPred p;
+
+  // The remove_cvref_t is not applied here.
+  // static_assert(std::is_same_v<
+  //   decltype(std::unordered_map(il)),
+  //   std::unordered_map<KD, VD>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_map(il.begin(), il.end())),
+    std::unordered_map<KD, VD>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_map(il.begin(), il.end(), 0)),
+    std::unordered_map<KD, VD>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_map(il.begin(), il.end(), 0, h)),
+    std::unordered_map<KD, VD, MyHash>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_map(il.begin(), il.end(), 0, h, p)),
+    std::unordered_map<KD, VD, MyHash, MyPred>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_map(il.begin(), il.end(), a)),
+    std::unordered_map<KD, VD, std::hash<KD>, std::equal_to<KD>, Alloc>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_map(il.begin(), il.end(), 0, a)),
+    std::unordered_map<KD, VD, std::hash<KD>, std::equal_to<KD>, Alloc>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_map(il.begin(), il.end(), 0, h, a)),
+    std::unordered_map<KD, VD, MyHash, std::equal_to<KD>, Alloc>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_map(il.begin(), il.end(), 0, h, p, a)),
+    std::unordered_map<KD, VD, MyHash, MyPred, Alloc>>);
+
+  return true;
+}
+
+static_assert(test_lwg4223<const int, const float>());
+static_assert(test_lwg4223<int&, float&>());
+static_assert(test_lwg4223<int&&, float&&>());
+static_assert(test_lwg4223<const int&, const float&>());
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
diff --git a/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/deduction.cc b/libstdc++-v3/testsuite/23_containers/unordered_multimap/cons/deduction.cc
index e7e535b52..1db58a04a 100644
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
@@ -171,3 +205,72 @@ test_p1518r2()
   std::unordered_multimap s2(std::move(m), p);
   check_type<UMMap>(s2);
 }
+
+struct MyHash
+{
+  template<typename T>
+  std::size_t operator()(T const&) const;
+};
+
+struct MyPred
+{
+  template<typename T, typename U>
+  bool operator()(T const&, U const&) const;
+};
+
+template<typename K, typename V>
+constexpr bool test_lwg4223()
+{
+  using KD = std::remove_cv_t<std::remove_reference_t<K>>;
+  using VD = std::remove_cv_t<std::remove_reference_t<V>>;
+  using Alloc = __gnu_test::SimpleAllocator<std::pair<const KD, VD>>;
+
+  std::initializer_list<std::pair<K, V>> il = {};
+  Alloc a;
+  MyHash h;
+  MyPred p;
+
+  // The remove_cvref_t is not applied here.
+  // static_assert(std::is_same_v<
+  //   decltype(std::unordered_multimap(il)),
+  //   std::unordered_multimap<KD, VD>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_multimap(il.begin(), il.end())),
+    std::unordered_multimap<KD, VD>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_multimap(il.begin(), il.end(), 0)),
+    std::unordered_multimap<KD, VD>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_multimap(il.begin(), il.end(), 0, h)),
+    std::unordered_multimap<KD, VD, MyHash>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_multimap(il.begin(), il.end(), 0, h, p)),
+    std::unordered_multimap<KD, VD, MyHash, MyPred>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_multimap(il.begin(), il.end(), a)),
+    std::unordered_multimap<KD, VD, std::hash<KD>, std::equal_to<KD>, Alloc>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_multimap(il.begin(), il.end(), 0, a)),
+    std::unordered_multimap<KD, VD, std::hash<KD>, std::equal_to<KD>, Alloc>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_multimap(il.begin(), il.end(), 0, h, a)),
+    std::unordered_multimap<KD, VD, MyHash, std::equal_to<KD>, Alloc>>);
+
+  static_assert(std::is_same_v<
+    decltype(std::unordered_multimap(il.begin(), il.end(), 0, h, p, a)),
+    std::unordered_multimap<KD, VD, MyHash, MyPred, Alloc>>);
+
+  return true;
+}
+
+static_assert(test_lwg4223<const int, const float>());
+static_assert(test_lwg4223<int&, float&>());
+static_assert(test_lwg4223<int&&, float&&>());
+static_assert(test_lwg4223<const int&, const float&>());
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

### 0008-libstdc-Balance-diagnostic-state-in-hashtable.h.patch

```diff
From 8881f84b8e1269f1d461b830df255f2fdf5ed34e Mon Sep 17 00:00:00 2001
From: Hao Lin <hao.lin@samsung.com>
Date: Tue, 29 Dec 2026 08:59:21 -0800
Subject: [PATCH v4 08/25] libstdc++: Balance diagnostic state in hashtable.h

Problem: Including unordered_set re-enables a diagnostic disabled by its
caller.

Root cause: A premature pop after emplace_hint ends the insertion
scope early. The intended pop before erase then consumes the caller's
state. Initializer-list assignment also uses if constexpr without
its own diagnostic guard.

Reproducer: diagnostic-scope.cc disables deprecated declarations before
including unordered_set.

Fix: Remove the pop after emplace_hint, retain the pop before erase,
and bracket initializer-list assignment separately.

Upstream: Local correction following the scope boundaries of 0935d0d6e6c.

Check both unordered headers with -Wsystem-headers in C++11 and C++14.

Verification: Compile the scoped diagnostic test in C++17 with deprecations
treated as errors.

diff --git a/libstdc++-v3/include/bits/hashtable.h b/libstdc++-v3/include/bits/hashtable.h
index 3db8ba646..45733df7a 100644
--- a/libstdc++-v3/include/bits/hashtable.h
+++ b/libstdc++-v3/include/bits/hashtable.h
@@ -587,6 +587,8 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 	return *this;
       }
 
+#pragma GCC diagnostic push
+#pragma GCC diagnostic ignored "-Wc++17-extensions" // if constexpr
       _Hashtable&
       operator=(initializer_list<value_type> __l)
       {
@@ -641,6 +643,7 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 
 	return *this;
       }
+#pragma GCC diagnostic pop
 
       ~_Hashtable() noexcept;
 
@@ -982,7 +985,6 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 	  else
 	    return _M_emplace_multi(__hint, std::forward<_Args>(__args)...);
 	}
-#pragma GCC diagnostic pop
 
       // Insert
       __ireturn_type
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

### 0009-libstdc-Limit-container-header-requests-to-intended-.patch

```diff
From 9e0cf2d94d03b5d0ead7beab54a69bb7534934d6 Mon Sep 17 00:00:00 2001
From: Hao Lin <hao.lin@samsung.com>
Date: Tue, 29 Dec 2026 08:59:21 -0800
Subject: [PATCH v4 09/25] libstdc++: Limit container header requests to
 intended features

Problem: The allocator traits feature macro is missing from vector and
string. Some sequence containers leave a feature request defined.

Root cause: The range update requested an unsupported algorithm macro
and did not request the allocator traits macro in every required header.

Reproducer: range-macros.cc checks the allocator traits value and the
absence of the unconsumed request after including each header.

Fix: Preserve existing allocator traits requests, add them to vector
and string, and remove only the unconsumed algorithm request.

Upstream: Local correction for this branch.

Verification: Check each header independently in C++11 and later.

diff --git a/libstdc++-v3/include/std/deque b/libstdc++-v3/include/std/deque
index 5d59915a3..36413e88d 100644
--- a/libstdc++-v3/include/std/deque
+++ b/libstdc++-v3/include/std/deque
@@ -68,7 +68,6 @@
 #include <bits/range_access.h>
 #include <bits/deque.tcc>
 
-#define __glibcxx_want_algorithm_default_value_type
 #define __glibcxx_want_allocator_traits_is_always_equal
 #define __glibcxx_want_containers_ranges
 #define __glibcxx_want_erase_if
diff --git a/libstdc++-v3/include/std/forward_list b/libstdc++-v3/include/std/forward_list
index f3b90681d..dbd15fdf3 100644
--- a/libstdc++-v3/include/std/forward_list
+++ b/libstdc++-v3/include/std/forward_list
@@ -45,7 +45,6 @@
 # include <debug/forward_list>
 #endif
 
-#define __glibcxx_want_algorithm_default_value_type
 #define __glibcxx_want_allocator_traits_is_always_equal
 #define __glibcxx_want_containers_ranges
 #define __glibcxx_want_erase_if
diff --git a/libstdc++-v3/include/std/list b/libstdc++-v3/include/std/list
index 37cc3c83f..7ee8c3069 100644
--- a/libstdc++-v3/include/std/list
+++ b/libstdc++-v3/include/std/list
@@ -69,7 +69,6 @@
 # include <debug/list>
 #endif
 
-#define __glibcxx_want_algorithm_default_value_type
 #define __glibcxx_want_allocator_traits_is_always_equal
 #define __glibcxx_want_containers_ranges
 #define __glibcxx_want_erase_if
diff --git a/libstdc++-v3/include/std/string b/libstdc++-v3/include/std/string
index 9e4103413..c176dc5ff 100644
--- a/libstdc++-v3/include/std/string
+++ b/libstdc++-v3/include/std/string
@@ -54,6 +54,7 @@
 #include <bits/basic_string.h>
 #include <bits/basic_string.tcc>
 
+#define __glibcxx_want_allocator_traits_is_always_equal
 #define __glibcxx_want_constexpr_char_traits
 #define __glibcxx_want_constexpr_string
 #define __glibcxx_want_containers_ranges
diff --git a/libstdc++-v3/include/std/vector b/libstdc++-v3/include/std/vector
index f475d8735..32ba349d6 100644
--- a/libstdc++-v3/include/std/vector
+++ b/libstdc++-v3/include/std/vector
@@ -76,6 +76,7 @@
 # include <debug/vector>
 #endif
 
+#define __glibcxx_want_allocator_traits_is_always_equal
 #define __glibcxx_want_constexpr_vector
 #define __glibcxx_want_containers_ranges
 #define __glibcxx_want_erase_if
diff --git a/libstdc++-v3/testsuite/23_containers/headers/range-macros.cc b/libstdc++-v3/testsuite/23_containers/headers/range-macros.cc
new file mode 100644
index 000000000..db315fdfe
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/headers/range-macros.cc
@@ -0,0 +1,84 @@
+// { dg-do run { target c++11 } }
+
+#include <deque>
+#if !defined __cpp_lib_allocator_traits_is_always_equal || __cpp_lib_allocator_traits_is_always_equal != 201411L
+# error "missing allocator traits feature in <deque>"
+#endif
+#ifdef __glibcxx_want_algorithm_default_value_type
+# error "unconsumed feature request in <deque>"
+#endif
+#undef __cpp_lib_allocator_traits_is_always_equal
+
+#include <forward_list>
+#if !defined __cpp_lib_allocator_traits_is_always_equal || __cpp_lib_allocator_traits_is_always_equal != 201411L
+# error "missing allocator traits feature in <forward_list>"
+#endif
+#ifdef __glibcxx_want_algorithm_default_value_type
+# error "unconsumed feature request in <forward_list>"
+#endif
+#undef __cpp_lib_allocator_traits_is_always_equal
+
+#include <list>
+#if !defined __cpp_lib_allocator_traits_is_always_equal || __cpp_lib_allocator_traits_is_always_equal != 201411L
+# error "missing allocator traits feature in <list>"
+#endif
+#ifdef __glibcxx_want_algorithm_default_value_type
+# error "unconsumed feature request in <list>"
+#endif
+#undef __cpp_lib_allocator_traits_is_always_equal
+
+#include <map>
+#if !defined __cpp_lib_allocator_traits_is_always_equal || __cpp_lib_allocator_traits_is_always_equal != 201411L
+# error "missing allocator traits feature in <map>"
+#endif
+#ifdef __glibcxx_want_algorithm_default_value_type
+# error "unconsumed feature request in <map>"
+#endif
+#undef __cpp_lib_allocator_traits_is_always_equal
+
+#include <set>
+#if !defined __cpp_lib_allocator_traits_is_always_equal || __cpp_lib_allocator_traits_is_always_equal != 201411L
+# error "missing allocator traits feature in <set>"
+#endif
+#ifdef __glibcxx_want_algorithm_default_value_type
+# error "unconsumed feature request in <set>"
+#endif
+#undef __cpp_lib_allocator_traits_is_always_equal
+
+#include <unordered_map>
+#if !defined __cpp_lib_allocator_traits_is_always_equal || __cpp_lib_allocator_traits_is_always_equal != 201411L
+# error "missing allocator traits feature in <unordered_map>"
+#endif
+#ifdef __glibcxx_want_algorithm_default_value_type
+# error "unconsumed feature request in <unordered_map>"
+#endif
+#undef __cpp_lib_allocator_traits_is_always_equal
+
+#include <unordered_set>
+#if !defined __cpp_lib_allocator_traits_is_always_equal || __cpp_lib_allocator_traits_is_always_equal != 201411L
+# error "missing allocator traits feature in <unordered_set>"
+#endif
+#ifdef __glibcxx_want_algorithm_default_value_type
+# error "unconsumed feature request in <unordered_set>"
+#endif
+#undef __cpp_lib_allocator_traits_is_always_equal
+
+#include <vector>
+#if !defined __cpp_lib_allocator_traits_is_always_equal || __cpp_lib_allocator_traits_is_always_equal != 201411L
+# error "missing allocator traits feature in <vector>"
+#endif
+#ifdef __glibcxx_want_algorithm_default_value_type
+# error "unconsumed feature request in <vector>"
+#endif
+#undef __cpp_lib_allocator_traits_is_always_equal
+
+#include <string>
+#if !defined __cpp_lib_allocator_traits_is_always_equal || __cpp_lib_allocator_traits_is_always_equal != 201411L
+# error "missing allocator traits feature in <string>"
+#endif
+#ifdef __glibcxx_want_algorithm_default_value_type
+# error "unconsumed feature request in <string>"
+#endif
+#undef __cpp_lib_allocator_traits_is_always_equal
+
+int main() { }

```

### 0016-libstdc-Fix-return-value-of-vector-insert_range.patch

```diff
From 2c360bd99e480d29a86564854e1937367d83134b Mon Sep 17 00:00:00 2001
From: Patrick Palka <ppalka@redhat.com>
Date: Fri, 31 Jan 2025 15:53:10 -0500
Subject: [PATCH v4 16/25] libstdc++: Fix return value of vector::insert_range

Problem: Range insertion can return the end of the new elements.

Root cause: Copying advances the result iterator past the insertion.

Reproducer: Both insert_range.cc tests check the returned positions at
runtime and in constant evaluation.

Fix: Preserve the first position and use the intended input slice in both
regressions.

Upstream: ee797739606ce9b8cf6ebb0236977861e49aa0d1,
e320846fec00aaa3ca1f93790bc41dbc08503814

Take only part of e320846fec00aaa3ca1f93790bc41dbc08503814 here.
Include the two insert_range tests, both assign_range tests and the
packed-vector from_range test. Use the GCC 15 branch versions of the
latter three as run tests. Constructor and append coverage is split
across the corresponding fixes.

Verification: Compile and run the regression on both sides of this change.

Combined and adapted by: Hao Lin <hao.lin@samsung.com>

Upstream titles
ee797739606ce9b8cf6ebb0236977861e49aa0d1 libstdc++: Fix return value of vector::insert_range
e320846fec00aaa3ca1f93790bc41dbc08503814 libstdc++: Fix tests for std::vector range operations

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
diff --git a/libstdc++-v3/testsuite/23_containers/vector/bool/cons/from_range.cc b/libstdc++-v3/testsuite/23_containers/vector/bool/cons/from_range.cc
index 802a1b6e5..339c06bd7 100644
--- a/libstdc++-v3/testsuite/23_containers/vector/bool/cons/from_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/vector/bool/cons/from_range.cc
@@ -1,4 +1,4 @@
-// { dg-do compile { target c++23 } }
+// { dg-do run { target c++23 } }
 
 #include <unordered_set>
 
@@ -77,7 +77,7 @@ test_ranges()
     bool val;
   };
   using rvalue_input_range = test_range<C, input_iterator_wrapper_rval>;
-  do_test_a<rvalue_input_range>();
+  do_test<rvalue_input_range>(std::allocator<bool>());
 
   return true;
 }
@@ -86,7 +86,7 @@ constexpr bool
 test_constexpr()
 {
   // XXX: this doesn't test the non-forward_range code paths are constexpr.
-  do_test<std::span<bool>, std::allocator<bool>>;
+  do_test<std::span<bool>>(std::allocator<bool>());
   return true;
 }
 
diff --git a/libstdc++-v3/testsuite/23_containers/vector/bool/modifiers/assign/assign_range.cc b/libstdc++-v3/testsuite/23_containers/vector/bool/modifiers/assign/assign_range.cc
index a014dfe90..7e58700ff 100644
--- a/libstdc++-v3/testsuite/23_containers/vector/bool/modifiers/assign/assign_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/vector/bool/modifiers/assign/assign_range.cc
@@ -1,4 +1,4 @@
-// { dg-do compile { target c++23 } }
+// { dg-do run { target c++23 } }
 
 #include <vector>
 #include <span>
@@ -22,29 +22,37 @@ do_test()
     return true;
   };
 
-  Range r4(a, a+4);
-  Range r9(a);
-
+  // assign to empty vector
   std::vector<bool, Alloc> v;
   v.assign_range(Range(a, a));
   VERIFY( v.empty() );
   VERIFY( v.capacity() == 0 );
-  v.assign_range(r4);
+  v.assign_range(Range(a, a+4));
   VERIFY( eq(v, {a, 4}) );
   v.clear();
-  v.assign_range(r9); // larger than v.capacity()
+  v.assign_range(Range(a)); // larger than v.capacity()
   VERIFY( eq(v, a) );
-  v.assign_range(r9); // equal to size() and equal to capacity()
+  v.clear();
+  v.assign_range(Range(a, a+4)); // smaller than v.capacity()
+  VERIFY( eq(v, {a, 4}) );
+  v.clear();
+  v.assign_range(Range(a)); // equal to v.capacity()
+  VERIFY( eq(v, a) );
+
+  // assign to non-empty vector
+  v.assign_range(Range(a, a+4)); // smaller than size()
+  VERIFY( eq(v, {a, 4}) );
+  v.assign_range(Range(a)); // larger than size(), equal to capacity()
   VERIFY( eq(v, a) );
   v.resize(1);
-  v.assign_range(r4); // larger than size(), smaller than capacity()
+  v.assign_range(Range(a, a+4)); // larger than size(), smaller than capacity()
   VERIFY( eq(v, {a, 4}) );
   v.clear();
   v.resize(4);
-  v.assign_range(r4); // equal to size(), smaller than capacity()
+  v.assign_range(Range(a, a+4)); // equal to size(), smaller than capacity()
   VERIFY( eq(v, {a, 4}) );
   v.shrink_to_fit();
-  v.assign_range(r9); // larger than capacity()
+  v.assign_range(Range(a)); // larger than capacity()
   VERIFY( eq(v, a) );
   v.assign_range(Range(a, a));
   VERIFY( v.empty() );
@@ -95,7 +103,7 @@ constexpr bool
 test_constexpr()
 {
   // XXX: this doesn't test the non-forward_range code paths are constexpr.
-  do_test<std::span<short>, std::allocator<bool>>;
+  do_test<std::span<short>, std::allocator<bool>>();
   return true;
 }
 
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
 
diff --git a/libstdc++-v3/testsuite/23_containers/vector/modifiers/assign/assign_range.cc b/libstdc++-v3/testsuite/23_containers/vector/modifiers/assign/assign_range.cc
index c3302e988..db3b06cfb 100644
--- a/libstdc++-v3/testsuite/23_containers/vector/modifiers/assign/assign_range.cc
+++ b/libstdc++-v3/testsuite/23_containers/vector/modifiers/assign/assign_range.cc
@@ -1,4 +1,4 @@
-// { dg-do compile { target c++23 } }
+// { dg-do run { target c++23 } }
 
 #include <vector>
 #include <span>
@@ -26,40 +26,37 @@ do_test()
     return true;
   };
 
-  Range r4(a, a+4);
-  Range r9(a);
-
   // assign to empty vector
   std::vector<V, Alloc> v;
   v.assign_range(Range(a, a));
   VERIFY( v.empty() );
   VERIFY( v.capacity() == 0 );
-  v.assign_range(r4);
+  v.assign_range(Range(a, a+4));
   VERIFY( eq(v, {a, 4}) );
   v.clear();
-  v.assign_range(r9); // larger than v.capacity()
+  v.assign_range(Range(a)); // larger than v.capacity()
   VERIFY( eq(v, a) );
   v.clear();
-  v.assign_range(r4); // smaller than v.capacity()
+  v.assign_range(Range(a, a+4)); // smaller than v.capacity()
   VERIFY( eq(v, {a, 4}) );
   v.clear();
-  v.assign_range(r9); // equal to v.capacity()
+  v.assign_range(Range(a)); // equal to v.capacity()
   VERIFY( eq(v, a) );
 
   // assign to non-empty vector
-  v.assign_range(r4); // smaller than size()
+  v.assign_range(Range(a, a+4)); // smaller than size()
   VERIFY( eq(v, {a, 4}) );
-  v.assign_range(r9); // larger than size(), equal to capacity()
+  v.assign_range(Range(a)); // larger than size(), equal to capacity()
   VERIFY( eq(v, a) );
   v.resize(1);
-  v.assign_range(r4); // larger than size(), smaller than capacity()
+  v.assign_range(Range(a, a+4)); // larger than size(), smaller than capacity()
   VERIFY( eq(v, {a, 4}) );
   v.clear();
   v.resize(4);
-  v.assign_range(r4); // equal to size(), smaller than capacity()
+  v.assign_range(Range(a, a+4)); // equal to size(), smaller than capacity()
   VERIFY( eq(v, {a, 4}) );
   v.shrink_to_fit();
-  v.assign_range(r9); // larger than capacity()
+  v.assign_range(Range(a)); // larger than capacity()
   VERIFY( eq(v, a) );
   v.assign_range(Range(a, a));
   VERIFY( v.empty() );
@@ -93,7 +90,7 @@ test_ranges()
   do_test_a<test_forward_range<short>>();
   do_test_a<test_input_range<short>>();
 
-  // Not lvalue-convertible to bool
+  // Not lvalue-convertible to int
   struct C {
     C(int v) : val(v) { }
     operator int() && { return val; }
@@ -110,7 +107,7 @@ constexpr bool
 test_constexpr()
 {
   // XXX: this doesn't test the non-forward_range code paths are constexpr.
-  do_test<std::span<short>, std::allocator<int>>;
+  do_test<std::span<short>, std::allocator<int>>();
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

### 0018-libstdc-Fix-std-vector-append_range-for-overlapping-.patch

```diff
From b773327d7a31061924a24c6120016cfd5e91e7d2 Mon Sep 17 00:00:00 2001
From: Jonathan Wakely <jwakely@redhat.com>
Date: Fri, 21 Mar 2025 23:21:42 +0000
Subject: [PATCH v4 18/25] libstdc++: Fix std::vector::append_range for
 overlapping ranges
MIME-Version: 1.0
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

Problem: Appending a view of the vector can read invalidated elements.

Root cause: Growing the destination first invalidates the input.

Reproducer: Both append_range tests exercise overlapping sources.

Fix: Construct the suffix before relocating the prefix, or stage remaining
single-pass input. Preserve this branch’s allocation guard and prefer
copying when movement can throw.

Upstream: d4f7d18b3ed83a8265be913bb230f6efa395e527

Local adaptation: bracket the storage change with the ASan reinit
guard so unused capacity in the new allocation is poisoned. Check
that boundary and test copy order separately without a sanitizer.

Verification: Compile and run the regression on both sides of this change.

Compare capacities in debug mode so the wrapper never compares an
invalidated iterator after reallocation.

Combined and adapted by: Hao Lin <hao.lin@samsung.com>

Upstream titles
d4f7d18b3ed83a8265be913bb230f6efa395e527 libstdc++: Fix std::vector::append_range for overlapping ranges
2848b8dabcaca05563b92528206345f8f845daff libstdc++: Adjust how __gnu_debug::vector detects invalidation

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
index d04bc7c4a..dc67aebf7 100644
--- a/libstdc++-v3/include/bits/stl_vector.h
+++ b/libstdc++-v3/include/bits/stl_vector.h
@@ -1648,20 +1648,104 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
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
+	      _GLIBCXX_ASAN_ANNOTATE_REINIT;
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
diff --git a/libstdc++-v3/testsuite/23_containers/vector/modifiers/asan-append.cc b/libstdc++-v3/testsuite/23_containers/vector/modifiers/asan-append.cc
new file mode 100644
index 000000000..1f364a47d
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/vector/modifiers/asan-append.cc
@@ -0,0 +1,31 @@
+// { dg-do run { target c++23 } }
+// { dg-options "-D_GLIBCXX_SANITIZE_VECTOR" }
+
+#include <vector>
+#include <span>
+#include <testsuite_hooks.h>
+
+// When running with -fsanitize=address, check both sides of the boundary.
+#if defined __SANITIZE_ADDRESS__ && _GLIBCXX_SANITIZE_STD_ALLOCATOR
+extern "C" int __asan_address_is_poisoned(const volatile void*);
+#endif
+
+int main()
+{
+  std::vector<int> v(8, 42);
+  v.resize(v.capacity(), 42);
+  const auto n = v.size();
+  int a[] = { 7 };
+  v.append_range(std::span(a));
+  VERIFY( v.size() == n + 1 && v.capacity() > v.size() );
+  VERIFY( v.back() == 7 );
+#if defined __SANITIZE_ADDRESS__ && _GLIBCXX_SANITIZE_STD_ALLOCATOR
+  VERIFY( !__asan_address_is_poisoned(&v.back()) );
+  VERIFY( __asan_address_is_poisoned(v.data() + v.size()) );
+#endif
+  v.push_back(9);
+  VERIFY( v.back() == 9 );
+#if defined __SANITIZE_ADDRESS__ && _GLIBCXX_SANITIZE_STD_ALLOCATOR
+  VERIFY( !__asan_address_is_poisoned(&v.back()) );
+#endif
+}
diff --git a/libstdc++-v3/testsuite/23_containers/vector/modifiers/debug-append.cc b/libstdc++-v3/testsuite/23_containers/vector/modifiers/debug-append.cc
new file mode 100644
index 000000000..ad558f4be
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/vector/modifiers/debug-append.cc
@@ -0,0 +1,38 @@
+// { dg-do run { target c++23 } }
+
+#include <debug/vector>
+#include <ranges>
+#include <span>
+#include <testsuite_hooks.h>
+
+struct item
+{
+  int value;
+  bool relocated = false;
+  item(int n) : value(n) { }
+  item(const item&) = default;
+  item(item&& x) noexcept : value(x.value), relocated(true) { }
+};
+
+int main()
+{
+  __gnu_debug::vector<item> v;
+  v.reserve(4);
+  v.emplace_back(1);
+  v.emplace_back(2);
+  auto first = v.begin();
+  v.append_range(std::span(v.data(), 2));
+  VERIFY( first->value == 1 && v.size() == 4 && v.back().value == 2 );
+
+  // Look up each element by index so even a premature reallocation
+  // produces an observable result without reading a dangling pointer.
+  while (v.size() < v.capacity())
+    v.emplace_back(3);
+  const auto n = v.size();
+  auto src = std::views::iota(0, 2)
+    | std::views::transform([&](int i) -> const item& { return v[i]; });
+  v.append_range(src);
+  VERIFY( v.size() == n + 2 );
+  VERIFY( v[n].value == 1 && v[n+1].value == 2 );
+  VERIFY( !v[n].relocated && !v[n+1].relocated );
+}

```

### 0022-libstdc-Implement-missing-allocator-aware-constructo.patch

```diff
From f3025e3b7d8d951ae9ff95f97c52a804a0eceb4d Mon Sep 17 00:00:00 2001
From: =?UTF-8?q?Tomasz=20Kami=C5=84ski?= <tkaminsk@redhat.com>
Date: Tue, 18 Mar 2025 16:10:48 +0100
Subject: [PATCH v4 22/25] libstdc++: Implement missing allocator-aware
 constructors for unordered containers.

Problem: Iterator pairs plus an allocator are rejected despite matching
guides.

Root cause: The LWG 2713 implementation covers only part of the overload
set.

Reproducer: 66055.cc and deduction.cc cover maps, sets and their multi
variants.

Fix: Add the missing delegating constructors and corresponding guides
including debug wrappers.

Upstream: 1ecd95ea1e0b36e289061262639460d6dc5fd209

The unordered map overloads and deduction tests from this change
are already included in patch 0004. Complete the set overloads here
and update the remaining allocator tests.

Verification: Compile the allocator and deduction tests in C++17 and C++20.

Upstream titles
1ecd95ea1e0b36e289061262639460d6dc5fd209 libstdc++: Implement missing allocator-aware constructors for unordered containers.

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

### 0024-libstdc-Fix-std-string-construction-from-volatile-ch.patch

```diff
From 27dfe6f2d1c98aa6e585a2ab3b83a830193ba009 Mon Sep 17 00:00:00 2001
From: Jonathan Wakely <jwakely@redhat.com>
Date: Fri, 11 Apr 2025 22:13:14 +0100
Subject: [PATCH v4 24/25] libstdc++: Fix std::string construction from
 volatile char* [PR119748]

Problem: Passing an owning temporary range to a string range member
can fail for either string ABI.

Root cause: A contiguous range need not permit ranges::data on an
rvalue. Its data pointer also need not convert to const CharT*.

Reproducer: rvalue-range.cc constructs a string with ranges::to and
passes temporaries to all four range modifiers.

Fix: Require the forwarded data expression and pointer conversion.
Otherwise iterate over the named range and explicitly convert each
element before assigning it.

Upstream: 05d3aebe24be1177851574ab224f16492c5050fd (PR119748).
Partial backport to GCC 14.2. Take only basic_string::_S_copy_range
and the copy loop in the COW from_range constructor. The iterator
optimizations from 648d5c26e25 are absent here. Leave _S_copy_chars
and _M_construct unchanged and test the affected range interfaces.

Verification: Run in C++23 for both string ABIs with and without
debug containers.

Upstream titles
05d3aebe24be1177851574ab224f16492c5050fd libstdc++: Fix std::string construction from volatile char* [PR119748]

diff --git a/libstdc++-v3/include/bits/basic_string.h b/libstdc++-v3/include/bits/basic_string.h
index 37be55f6c..1ba38e989 100644
--- a/libstdc++-v3/include/bits/basic_string.h
+++ b/libstdc++-v3/include/bits/basic_string.h
@@ -499,12 +499,19 @@ _GLIBCXX_BEGIN_NAMESPACE_CXX11
 	static constexpr void
 	_S_copy_range(pointer __p, _Rg&& __rg, size_type __n)
 	{
-	  if constexpr (ranges::contiguous_range<_Rg>
-			  && is_same_v<ranges::range_value_t<_Rg>, _CharT>)
+	  if constexpr (requires {
+			  requires ranges::contiguous_range<_Rg>;
+			  { ranges::data(std::forward<_Rg>(__rg)) }
+			    -> convertible_to<const _CharT*>;
+			})
 	    _S_copy(__p, ranges::data(std::forward<_Rg>(__rg)), __n);
 	  else
-	    for (auto&& __e : __rg)
-	      traits_type::assign(*__p++, std::forward<decltype(__e)>(__e));
+	    {
+	      auto __first = ranges::begin(__rg);
+	      const auto __last = ranges::end(__rg);
+	      for (; __first != __last; ++__first)
+		traits_type::assign(*__p++, static_cast<_CharT>(*__first));
+	    }
 	}
 #endif
 
diff --git a/libstdc++-v3/include/bits/cow_string.h b/libstdc++-v3/include/bits/cow_string.h
index 6597b2d2c..3717a8eb5 100644
--- a/libstdc++-v3/include/bits/cow_string.h
+++ b/libstdc++-v3/include/bits/cow_string.h
@@ -651,12 +651,19 @@ _GLIBCXX_BEGIN_NAMESPACE_VERSION
 
 	      reserve(__n);
 	      pointer __p = _M_data();
-	      if constexpr (ranges::contiguous_range<_Rg>
-			      && is_same_v<ranges::range_value_t<_Rg>, _CharT>)
+	      if constexpr (requires {
+			      requires ranges::contiguous_range<_Rg>;
+			      { ranges::data(std::forward<_Rg>(__rg)) }
+				-> convertible_to<const _CharT*>;
+			    })
 		_M_copy(__p, ranges::data(std::forward<_Rg>(__rg)), __n);
 	      else
-		for (auto&& __e : __rg)
-		  traits_type::assign(*__p++, std::forward<decltype(__e)>(__e));
+		{
+		  auto __first = ranges::begin(__rg);
+		  const auto __last = ranges::end(__rg);
+		  for (; __first != __last; ++__first)
+		    traits_type::assign(*__p++, static_cast<_CharT>(*__first));
+		}
 	      _M_rep()->_M_set_length_and_sharable(__n);
 	    }
 	  else
diff --git a/libstdc++-v3/testsuite/21_strings/basic_string/cons/char/rvalue-range.cc b/libstdc++-v3/testsuite/21_strings/basic_string/cons/char/rvalue-range.cc
new file mode 100644
index 000000000..43efe4d5e
--- /dev/null
+++ b/libstdc++-v3/testsuite/21_strings/basic_string/cons/char/rvalue-range.cc
@@ -0,0 +1,20 @@
+// { dg-do run { target c++23 } }
+
+#include <ranges>
+#include <string>
+#include <vector>
+#include <testsuite_hooks.h>
+
+int main()
+{
+  std::string s = std::vector<char>{'a', 'b'} | std::ranges::to<std::string>();
+  VERIFY( s == "ab" );
+  s.append_range(std::string("x"));
+  VERIFY( s == "abx" );
+  s.insert_range(s.begin() + 1, std::vector<char>{'y'});
+  VERIFY( s == "aybx" );
+  s.assign_range(std::string("abc"));
+  VERIFY( s == "abc" );
+  s.replace_with_range(s.begin() + 1, s.begin() + 2, std::string("zz"));
+  VERIFY( s == "azzc" );
+}

```

### 0025-libstdc-Fix-std-deque-insert-pos-first-last-undefine.patch

```diff
From 018be1453ec4fe22611fc214b8130a622cfaa730 Mon Sep 17 00:00:00 2001
From: Jonathan Wakely <jwakely@redhat.com>
Date: Mon, 16 Dec 2024 17:42:24 +0000
Subject: [PATCH v4 25/25] libstdc++: Fix std::deque::insert(pos, first, last)
 undefined behaviour [PR118035]

Problem: An empty iterator pair can cause self assignment.

Root cause: The middle insertion path shifts existing elements even for
zero distance.

Reproducer: 118035.cc detects assignments to the same object.

Fix: Return early in the forward-iterator helper before dispatch.

Upstream: b273e25e11c842a5729d0e03c85088cf5ba8e06c

Also check two middle insertions into a deque of vectors in C++11,
C++17 and C++23.

Verification: Compile and run the regression on both sides of this change.

Upstream titles
b273e25e11c842a5729d0e03c85088cf5ba8e06c libstdc++: Fix std::deque::insert(pos, first, last) undefined behaviour [PR118035]

diff --git a/libstdc++-v3/include/bits/deque.tcc b/libstdc++-v3/include/bits/deque.tcc
index 247e8e7a3..09431a7aa 100644
--- a/libstdc++-v3/include/bits/deque.tcc
+++ b/libstdc++-v3/include/bits/deque.tcc
@@ -646,6 +646,9 @@ _GLIBCXX_BEGIN_NAMESPACE_CONTAINER
 			  std::forward_iterator_tag)
       {
 	const size_type __n = std::distance(__first, __last);
+	if (__builtin_expect(__n == 0, 0))
+	  return;
+
 	if (__pos._M_cur == this->_M_impl._M_start._M_cur)
 	  _M_range_prepend(__first, __last, __n);
 	else if (__pos._M_cur == this->_M_impl._M_finish._M_cur)
diff --git a/libstdc++-v3/testsuite/23_containers/deque/modifiers/insert/118035.cc b/libstdc++-v3/testsuite/23_containers/deque/modifiers/insert/118035.cc
new file mode 100644
index 000000000..a37d3dc3d
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/deque/modifiers/insert/118035.cc
@@ -0,0 +1,26 @@
+// { dg-do run }
+
+#include <deque>
+#include <testsuite_hooks.h>
+
+struct Sparks
+{
+  Sparks& operator=(const Sparks& s)
+  {
+    VERIFY( this != &s ); // This town ain't big enough for the both of us.
+    return *this;
+  }
+};
+
+void
+test_pr118035()
+{
+  std::deque<Sparks> d(3, Sparks());
+  Sparks s[1];
+  d.insert(d.begin() + 1, s, s);
+}
+
+int main()
+{
+  test_pr118035();
+}
diff --git a/libstdc++-v3/testsuite/23_containers/deque/modifiers/insert/empty-twice.cc b/libstdc++-v3/testsuite/23_containers/deque/modifiers/insert/empty-twice.cc
new file mode 100644
index 000000000..2b0dcbd32
--- /dev/null
+++ b/libstdc++-v3/testsuite/23_containers/deque/modifiers/insert/empty-twice.cc
@@ -0,0 +1,17 @@
+// { dg-do run { target c++11 } }
+
+#include <deque>
+#include <vector>
+#include <testsuite_hooks.h>
+
+int main()
+{
+  using V = std::vector<int>;
+  std::deque<V> d{{1}, {2, 3}, {4}, {5, 6}, {7}};
+  const auto saved = d;
+  const V empty[1] = {};
+  d.insert(d.begin() + 1, empty, empty);
+  VERIFY( d == saved );
+  d.insert(d.end() - 1, empty, empty);
+  VERIFY( d == saved );
+}

```
