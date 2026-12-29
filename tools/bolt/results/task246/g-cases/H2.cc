#include <algorithm>
#include <random>
#include <ranges>
int main() {
  int a[]{1,2,3,0};
  auto r=a | std::views::take_while([](int n){return n!=0;});
  return std::ranges::shuffle(r,std::minstd_rand{11})!=a+3;
}
