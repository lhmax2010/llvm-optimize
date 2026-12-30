// Compare representative layouts, exception specifications and public names.
#include <array>
#include <cstdio>
#include <deque>
#include <map>
#include <queue>
#include <type_traits>
#include <unordered_map>
#include <unordered_set>
#include <vector>

template<class T> void observe(const T&) {
  std::printf("%zu %zu %d %d %d %d\n", sizeof(T),alignof(T),
              int(std::is_nothrow_move_constructible<T>::value),
              int(std::is_nothrow_move_assignable<T>::value),
              int(std::is_nothrow_default_constructible<T>::value),
              int(std::is_aggregate<T>::value));
}
int main() {
#ifdef __cpp_lib_containers_ranges
  std::printf("containers_ranges %ld\n",long(__cpp_lib_containers_ranges));
#else
  std::puts("containers_ranges absent");
#endif
  observe(std::vector<int>{});
  observe(std::vector<bool>{});
  observe(std::deque<int>{});
  observe(std::map<int,int>{});
  observe(std::unordered_map<int,int>{});
  observe(std::unordered_set<int>{});
  observe(std::array<int,0>{});
  observe(std::array<int,2>{});
  observe(std::priority_queue<int>{});
}
