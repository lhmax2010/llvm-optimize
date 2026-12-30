// Distinguish unavailable C++23 APIs from successful runtime coverage.
#include <vector>
#include <cassert>
#include <cstdio>
#if __cplusplus >= 202002L
#include <ranges>
#include <version>
#endif
#if defined(__cpp_lib_containers_ranges) && __cpp_lib_containers_ranges >= 202202L
static void check_ranges() {
  std::vector<int> v{1,4};
  int a[]={2,3};
  auto i=v.insert_range(v.begin()+1,a);
  assert(i==v.begin()+1 && *i==2);
  v.reserve(30);
  auto cap=v.capacity();
  i=v.insert_range(v.begin()+1,std::views::empty<int>);
  assert(i==v.begin()+1 && cap==v.capacity() && v.size()==4);

}
#endif
int main() {
#if defined(__cpp_lib_containers_ranges) && __cpp_lib_containers_ranges >= 202202L
  check_ranges();
  std::puts("ranges ok");
#else
  std::puts("containers_ranges unavailable");
#endif
}
