#include <flat_map>
#include <ranges>
#include <memory>
int main() {
  std::flat_map<int,std::unique_ptr<int>> m;
  int k[]{4,2,4};
  m.insert_range(k | std::views::transform([](int i){return std::pair(i,std::make_unique<int>(i));}));
  return m.size()!=2 || *m.at(2)!=2;
}
