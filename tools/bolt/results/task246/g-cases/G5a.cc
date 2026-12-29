#include <ranges>
#include <vector>
#include <array>
int main() {
  static_assert([] {
    int in[]{5,7};
    auto x = in | std::views::transform([](int i){return std::array{i,i};})
                | std::views::join | std::ranges::to<std::vector<int>>();
    return x.size()==4 && x.back()==7;
  }());
}
