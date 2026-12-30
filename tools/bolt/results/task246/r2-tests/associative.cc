// Distinguish unavailable C++23 APIs from successful runtime coverage.
#include <map>
#include <unordered_set>
#include <unordered_map>
#include <cassert>
#include <cstdio>
#if __cplusplus >= 202002L
#include <ranges>
#include <version>
#endif
#if defined(__cpp_lib_containers_ranges) && __cpp_lib_containers_ranges >= 202202L
static void check_ranges() {
  int v[] = {1,2,3,4,5,6,7};
  std::pair<int,int> data[]={{1,2},{2,3},{1,2}};
  std::map<int,int> m(std::from_range,data);
  std::unordered_map<int,int> u;
  u.insert_range(data);
  assert(m.size()==2 && m.at(2)==3 && u.size()==2 && u.at(2)==3);
  std::unordered_set<int> s;
  s.insert_range(v);
  assert(s.size()==7 && s.count(6));
  auto k=s.bucket_count();
  s.insert_range(std::views::empty<int>);
  assert(s.size()==7);
  std::printf("empty buckets %zu -> %zu\n",k,s.bucket_count());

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
