// Distinguish unavailable C++23 APIs from successful runtime coverage.
#include <deque>
#include <cassert>
#include <cstdio>
#if __cplusplus >= 202002L
#include <ranges>
#include <version>
#endif
#if defined(__cpp_lib_containers_ranges) && __cpp_lib_containers_ranges >= 202202L
static void check_ranges() {
  int a[]={2,3};
  std::deque<int> d{1,4};
  auto di=d.insert_range(d.begin()+1,a);
  assert(di==d.begin()+1 && *di==2 && d.size()==4);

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
