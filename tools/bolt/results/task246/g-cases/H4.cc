#include <algorithm>
#include <ranges>
#include <memory>
int main() {
  std::unique_ptr<int> a[3],b[3];
  a[2]=std::make_unique<int>(9);
  auto x=std::views::zip(a), y=std::views::zip(b);
  std::ranges::move(x,y.begin());
  std::ranges::move_backward(y,x.end());
  std::ranges::unique(x);
  return !a[1];
}
