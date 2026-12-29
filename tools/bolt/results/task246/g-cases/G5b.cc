#include <ranges>
#include <unordered_set>
int main() {
  auto v = std::views::iota(__int128(1),__int128(3));
  std::unordered_multiset<int> s;
  s.insert_range(v);
  return s.size()!=2;
}
