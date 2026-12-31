#include <vector>
#include <ranges>
#include <iterator>
#include <cassert>
int main() {
  std::vector<int> v{1,2,3,4};
  v.shrink_to_fit();
  auto r = std::ranges::subrange(std::counted_iterator(v.data(),3),
                                 std::default_sentinel);
  static_assert(!std::ranges::common_range<decltype(r)>);
  v.append_range(r);
  assert((v==std::vector<int>{1,2,3,4,1,2,3}));
}
