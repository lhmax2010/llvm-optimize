// Distinguish unavailable C++23 APIs from successful runtime coverage.
#include <vector>
#include <cassert>
#include <cstdio>
#if __cplusplus >= 202002L
#include <ranges>
#include <version>
#endif
#if defined(__cpp_lib_containers_ranges) && __cpp_lib_containers_ranges >= 202202L
#include <sstream>
static void check_ranges() {
  std::vector<int> v{1,2,3,4};
  std::istringstream input("5 6 7");
  v.append_range(std::ranges::istream_view<int>(input));
  assert((v==std::vector<int>{1,2,3,4,5,6,7}));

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
