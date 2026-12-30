// Distinguish unavailable C++23 APIs from successful runtime coverage.
#include <vector>
#include <queue>
#include <cassert>
#include <cstdio>
#if __cplusplus >= 202002L
#include <ranges>
#include <version>
#endif
#if defined(__cpp_lib_containers_ranges) && __cpp_lib_containers_ranges >= 202202L
static void check_ranges() {
  std::vector<int> v{1,2,3,4};
  std::priority_queue<int> q;
  q.push_range(v);
  assert(q.size()==4 && q.top()==4);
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
