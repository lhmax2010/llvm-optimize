#include <cstdio>
#include <iterator>
#include <unordered_map>
#include <unordered_set>

struct Collide { unsigned operator()(int) const { return 0; } };

int main() {
  std::unordered_multiset<int, Collide> s;
  s = {1, 2, 1};
  std::unordered_multimap<int, int, Collide> m;
  m = {{1, 10}, {2, 20}, {1, 11}};
  const auto sr = s.equal_range(1);
  const auto mr = m.equal_range(1);
  const auto sn = std::distance(sr.first, sr.second);
  const auto mn = std::distance(mr.first, mr.second);
  std::printf("set size=%zu count(1)=%zu equal_range(1)=%td\n", s.size(), s.count(1), sn);
  std::printf("map size=%zu count(1)=%zu equal_range(1)=%td\n", m.size(), m.count(1), mn);
  return s.size() != 3 || m.size() != 3 || sn != 2 || mn != 2;
}
