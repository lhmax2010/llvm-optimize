// { dg-do run { target c++23 } }
// 0018 debug wrapper: singular state of iterators after append_range/assign_range with and without reallocation
#include <debug/vector>
#include <span>
#include <testsuite_hooks.h>
int main() {
  int a[] = {1, 2, 3};
  __gnu_debug::vector<int> v; v.reserve(6); v.push_back(0);
  auto it = v.begin(); v.append_range(a); VERIFY( !it._M_singular() && *it == 0 );
  v.append_range(std::span(a)); VERIFY( v.size() == 7 && it._M_singular() );
  it = v.begin(); auto last = v.end() - 1; v.assign_range(std::span(a, 2)); VERIFY( !it._M_singular() && last._M_singular() );
  __gnu_debug::vector<int> w; auto e = w.begin(); w.append_range(a); VERIFY( e._M_singular() );
}
