# Range containers and stage-one backport notes

## Verified patch series

Series 1 applies to 0d24f8c06f5fdd7a6b87b832dc3afacf07328fb4.
Series 2 applies to 80b525d8a3b4a373fa3605ab1f9e9f03e2a5ce5c or the equivalent first-series tip ad71fe4e52ee693e2569a8f0b75f469b347823f0.
Both series applied in a clean checkout with the expected file trees.

The five corrections are distributed as:

- 0001-libstdc-Keep-equivalent-keys-together-on-list-assign.patch
- 0002-libstdc-Fix-C-98-uninitialized_fill-with-forward-ite.patch
- 0003-libstdc-Fix-deque-range-insertion-overload-selection.patch
- 0004-libstdc-Normalize-key-and-value-types-in-map-deducti.patch
- 0005-libstdc-Preserve-the-including-file-s-pedantic-diagn.patch

The second cover letter, 0000-cover-letter.patch, lists all 59 patches in application order.

## Verification

The versioned-export comparison used 47 source files per header tree. No exported symbol was added or removed.
The existing test sets recorded 790 and 846 passes for the corrected first and second trees. They had 0 and 0 regressions against the reference. Four tests require the ia32 effective target and one requires stacktrace support.
The layout comparison covers x86_64 and armv7l. Runtime and mixed-header sanitizer checks use the x86_64 reference runtime. The five new regression tests were exercised before and after the changes in their supported language modes.

The listed upstream revisions were checked at the source level. Local acceptance used the reference GCC 14.2 runtime and reconstructed headers. The installed later backport RPM independently reproduced the unordered-container defect.

## Findings and fixes

| Problem | Root cause | Fix and regression test |
| --- | --- | --- |
| Initializer-list assignment to unordered multiset or multimap drops equivalent keys from lookup ranges when unequal keys collide. | The common assignment loop inserts all nodes through the unique-key insertion path. It keeps the number of stored nodes but can split an equivalent-key group. | Use equivalent-key insertion for multi containers and retain guarded node reuse. The regression covers equal, distinct and colliding keys, size and equivalent-key adjacency. |
| In C++98, uninitialized_fill rejects narrow character types with a general forward iterator. | The fallback calls the copy helper with the fill value as its output iterator. | Backport PR120931 and its compile regression. Include the header that declares the generic iterator helper in C++98 on this base and use the two-iterator constructor supported by its test utilities. |
| C++23 deque range insertion can fail for an array and for a single-pass range. | The variadic single-element helper competes with the forward-range overload, and the input branch calls an unavailable emplace helper. | Backport the helper split from PR90389 and exercise both insertions. |
| From-range construction deduces an incorrect map type from const pairs or fails on tuples. | The shared deduction aliases retain qualifiers and depend on member typedefs instead of tuple traits. | Normalize both element types and the iterator deduction guides. Check all four map containers and a tuple range. |
| Including ranges suppresses later pedantic diagnostics in the user translation unit. | The backport introduced an unmatched diagnostic push and ignored warning. | Remove the extra pragmas and the unused adjacent macro. The regression checks for a diagnostic after the include. |

The stage-one replay retains the independent deque and deduction-guide tests. Their implementation changes are already present in the corrected first series. The stage-one payload adds flat containers, mdspan and their prerequisites.

## Draft upstream bug report

**Title:** Initializer-list assignment can split equivalent keys in unordered multiset and unordered multimap

**Expected:** Both occurrences of key 1 are returned by count and equal_range, and they are adjacent in iteration.

**Observed:** The tested libstdc++ packages retain all three nodes, but count and equal_range report only one occurrence of key 1. The failure was reproduced with GCC 14.2 backported headers in C++11, C++17 and C++23. Source inspection found the same unique-key insertion path in GCC 15.1.0, 16.1.0, 16.2.0 and development revision 47ed7821b813d0b1e0bf876bcc62d607c5519bf2. Runtime reproduction on those upstream releases is pending.

~~~cpp
#include <cassert>
#include <iterator>
#include <unordered_map>
#include <unordered_set>

struct Collide {
  unsigned operator()(int) const { return 0; }
};

int main() {
  std::unordered_multiset<int, Collide> s;
  s = {1, 2, 1};
  const auto r = s.equal_range(1);
  assert(s.size() == 3);
  assert(s.count(1) == 2);
  assert(std::distance(r.first, r.second) == 2);

  std::unordered_multimap<int, int, Collide> m;
  m = {{1, 10}, {2, 20}, {1, 11}};
  const auto p = m.equal_range(1);
  assert(m.size() == 3);
  assert(m.count(1) == 2);
  assert(std::distance(p.first, p.second) == 2);
}
~~~

**Cause:** The common initializer-list assignment loop calls the unique-key insertion primitive for equivalent-key containers as well. It inserts at the beginning of a bucket without preserving an existing equivalent-key group.

**Suggested fix:** Dispatch the equivalent-key case to the existing group-preserving insertion primitive, keeping node reuse and acquiring each reused node with an exception guard. Add a regression for colliding unequal keys interleaved with equivalent keys.
